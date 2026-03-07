"""
SPECTRAL RGB SERVICE — Análisis multiespectral con iluminación LED secuencial
Cámara: Basler acA2 (color RGB)
Sistema: 3 fotos × iluminación R, G, B → 9 canales espectrales

Principio físico:
  - Foto con LED rojo   → reflectancia del material en banda roja
  - Foto con LED verde  → reflectancia en banda verde  
  - Foto con LED azul   → reflectancia en banda azul
  Cada foto en color da 3 canales → 9 canales totales
  Esto elimina la contaminación cruzada de la luz blanca y da
  una caracterización espectral precisa sin cámara hiperespectral.

Dos funciones principales:
  1. Clasificación de tonos    → fingerprint colorimétrico + agrupación por ΔE
  2. Detección de defectos     → comparación estructural contra idílico de referencia
"""

import numpy as np
import cv2
from typing import Optional, List, Tuple, Dict, Any
from dataclasses import dataclass, field
import math
import hashlib
import json


# ─────────────────────────────────────────────
# ESTRUCTURAS DE DATOS
# ─────────────────────────────────────────────

@dataclass
class SpectralFingerprint:
    """
    Huella espectral de una plancha.
    9 valores normalizados (0-1) que caracterizan el color con alta precisión.
    Es el dato que se guarda en BD y se usa para clasificar tonos.
    """
    # Reflectancia media por canal (foto_iluminacion_canal)
    r_r: float   # foto roja,   canal R
    r_g: float   # foto roja,   canal G
    r_b: float   # foto roja,   canal B
    g_r: float   # foto verde,  canal R
    g_g: float   # foto verde,  canal G
    g_b: float   # foto verde,  canal B
    b_r: float   # foto azul,   canal R
    b_g: float   # foto azul,   canal G
    b_b: float   # foto azul,   canal B

    # Lab derivado de los 9 canales (para ΔE2000)
    lab_L: float
    lab_a: float
    lab_b: float

    # Hash para comparación rápida de grupos tonales
    tone_hash: str = ""

    def as_vector(self) -> np.ndarray:
        return np.array([
            self.r_r, self.r_g, self.r_b,
            self.g_r, self.g_g, self.g_b,
            self.b_r, self.b_g, self.b_b
        ])

    def to_dict(self) -> dict:
        return {
            "r_r": self.r_r, "r_g": self.r_g, "r_b": self.r_b,
            "g_r": self.g_r, "g_g": self.g_g, "g_b": self.g_b,
            "b_r": self.b_r, "b_g": self.b_g, "b_b": self.b_b,
            "lab_L": self.lab_L, "lab_a": self.lab_a, "lab_b": self.lab_b,
            "tone_hash": self.tone_hash
        }


@dataclass
class ToneGroup:
    """Grupo tonal: conjunto de planchas con ΔE entre sí < umbral."""
    group_id: str          # ej. "A3", "B1"...
    reference_fingerprint: SpectralFingerprint
    delta_e_threshold: float = 1.5
    member_count: int = 0


@dataclass
class PrintDefect:
    """Defecto de impresión detectado comparando con el idílico."""
    zone_row: int          # zona del grid donde está el defecto (fila 0-N)
    zone_col: int          # zona del grid donde está el defecto (col 0-N)
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    deviation_score: float     # 0-1, cuánto se desvía del idílico (1=máximo)
    deviation_type: str        # "color" | "pattern" | "both"
    delta_e_local: float       # ΔE en esta zona vs idílico
    description: str


@dataclass
class SpectralAnalysisResult:
    """Resultado completo del análisis espectral de una plancha."""
    fingerprint: SpectralFingerprint

    # Clasificación tonal
    tone_group_id: Optional[str]       # grupo al que pertenece
    tone_group_delta_e: Optional[float] # ΔE respecto al centroide del grupo
    is_new_tone_group: bool = False     # si es una nueva variante tonal

    # Defectos de impresión
    print_defects: List[PrintDefect] = field(default_factory=list)
    print_quality_score: float = 100.0  # 0-100
    pattern_match_score: float = 1.0    # 0-1 vs idílico

    # Homogeneidad interna de la plancha
    # (variación de tono dentro de la misma plancha)
    internal_delta_e_mean: float = 0.0
    internal_delta_e_max: float = 0.0
    internal_homogeneity_score: float = 100.0

    # Status global
    status: str = "passed"   # passed | warning | rejected
    rejection_reasons: List[str] = field(default_factory=list)


# ─────────────────────────────────────────────
# CORRECCIÓN DE ILUMINACIÓN LED
# ─────────────────────────────────────────────

class LEDIlluminationCorrector:
    """
    Normaliza cada imagen según la intensidad del LED usado.
    
    El LED rojo no es perfectamente monocromático — tiene algo de
    spill en verde y azul. Esta corrección lo compensa usando
    un parche gris de referencia presente en cada foto.
    
    En producción: calibrar con espectrómetro para cada LED
    y guardar la matriz de corrección exacta.
    """

    # Matrices de corrección por LED (filas=canal medido, cols=canal real)
    # Valores típicos para LEDs industriales de alta pureza
    # En producción: medir con colorímetro y ajustar
    CORRECTION_MATRICES = {
        "red":   np.array([[1.000, 0.012, 0.008],   # R dominante
                           [0.015, 0.180, 0.010],   # G muy atenuado
                           [0.010, 0.008, 0.120]]), # B muy atenuado
        "green": np.array([[0.150, 0.018, 0.012],
                           [0.020, 1.000, 0.015],
                           [0.012, 0.010, 0.130]]),
        "blue":  np.array([[0.120, 0.010, 0.008],
                           [0.010, 0.160, 0.012],
                           [0.008, 0.010, 1.000]])
    }

    def normalize(
        self,
        image_bgr: np.ndarray,
        led_color: str,          # "red" | "green" | "blue"
        gray_patch_region: Optional[Tuple[int,int,int,int]] = None
    ) -> np.ndarray:
        """
        Normaliza la imagen de un LED específico.
        Retorna imagen flotante 0-1 por canal.
        """
        img_float = image_bgr.astype(float) / 255.0

        # Corrección de intensidad con parche gris si está disponible
        if gray_patch_region:
            x, y, w, h = gray_patch_region
            patch = img_float[y:y+h, x:x+w]
            if patch.size > 0:
                # En luz roja pura, el parche gris debería dar R~0.5, G~0.1, B~0.1
                # Normalizamos por el canal dominante
                dominant = {"red": 0, "green": 1, "blue": 2}[led_color]
                # BGR order
                dominant_bgr = {"red": 2, "green": 1, "blue": 0}[led_color]
                measured = patch[:, :, dominant_bgr].mean()
                expected = 0.50   # gris neutro refleja ~50% en el canal dominante
                if measured > 0.01:
                    scale = expected / measured
                    img_float = np.clip(img_float * scale, 0, 1)

        return img_float   # shape (H, W, 3) BGR float 0-1


# ─────────────────────────────────────────────
# EXTRACCIÓN DE FINGERPRINT ESPECTRAL
# ─────────────────────────────────────────────

class SpectralFingerprintExtractor:
    """
    Extrae el fingerprint de 9 canales de las 3 imágenes iluminadas.
    """

    def __init__(self):
        self.corrector = LEDIlluminationCorrector()

    def extract(
        self,
        img_red_bgr:   np.ndarray,   # foto con LED rojo
        img_green_bgr: np.ndarray,   # foto con LED verde
        img_blue_bgr:  np.ndarray,   # foto con LED azul
        gray_patch_region: Optional[Tuple[int,int,int,int]] = None,
        roi: Optional[Tuple[int,int,int,int]] = None   # región de interés (x,y,w,h)
    ) -> SpectralFingerprint:
        """
        Extrae el fingerprint espectral completo.
        roi: si se pasa, analiza solo esa región (ignora bordes y parche gris)
        """
        # Normalizar cada imagen por su LED
        r_norm = self.corrector.normalize(img_red_bgr,   "red",   gray_patch_region)
        g_norm = self.corrector.normalize(img_green_bgr, "green", gray_patch_region)
        b_norm = self.corrector.normalize(img_blue_bgr,  "blue",  gray_patch_region)

        # Aplicar ROI si se pasa
        if roi:
            x, y, w, h = roi
            r_norm = r_norm[y:y+h, x:x+w]
            g_norm = g_norm[y:y+h, x:x+w]
            b_norm = b_norm[y:y+h, x:x+w]

        # Extraer medias por canal (BGR order → reordenamos a RGB para claridad)
        def channel_means(img: np.ndarray) -> Tuple[float, float, float]:
            # img es BGR → [:,:,2]=R, [:,:,1]=G, [:,:,0]=B
            R = float(img[:, :, 2].mean())
            G = float(img[:, :, 1].mean())
            B = float(img[:, :, 0].mean())
            return round(R, 5), round(G, 5), round(B, 5)

        rR, rG, rB = channel_means(r_norm)
        gR, gG, gB = channel_means(g_norm)
        bR, bG, bB = channel_means(b_norm)

        # Convertir a XYZ y luego a Lab para ΔE2000
        lab_L, lab_a, lab_b = self._spectral_to_lab(
            rR, rG, rB, gR, gG, gB, bR, bG, bB
        )

        fp = SpectralFingerprint(
            r_r=rR, r_g=rG, r_b=rB,
            g_r=gR, g_g=gG, g_b=gB,
            b_r=bR, b_g=bG, b_b=bB,
            lab_L=round(lab_L, 3),
            lab_a=round(lab_a, 3),
            lab_b=round(lab_b, 3)
        )
        fp.tone_hash = self._compute_tone_hash(fp)
        return fp

    def _spectral_to_lab(
        self,
        rR: float, rG: float, rB: float,
        gR: float, gG: float, gB: float,
        bR: float, bG: float, bB: float
    ) -> Tuple[float, float, float]:
        """
        Convierte los 9 canales espectrales a CIELab.
        
        Usamos el canal dominante de cada foto como estimación de reflectancia:
        - Foto roja   → reflectancia R ≈ rR (canal R bajo iluminación R)
        - Foto verde  → reflectancia G ≈ gG
        - Foto azul   → reflectancia B ≈ bB
        
        Luego convertimos RGB → XYZ → Lab con iluminante D65.
        """
        # Reflectancias estimadas (canal dominante de cada iluminación)
        R_reflect = min(rR * 2.0, 1.0)   # ×2 porque LED no es 100% eficiente
        G_reflect = min(gG * 2.0, 1.0)
        B_reflect = min(bB * 2.0, 1.0)

        # Linearización (gamma sRGB inverso)
        def linearize(c):
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

        R_lin = linearize(R_reflect)
        G_lin = linearize(G_reflect)
        B_lin = linearize(B_reflect)

        # RGB → XYZ (matriz sRGB D65)
        X = R_lin * 0.4124564 + G_lin * 0.3575761 + B_lin * 0.1804375
        Y = R_lin * 0.2126729 + G_lin * 0.7151522 + B_lin * 0.0721750
        Z = R_lin * 0.0193339 + G_lin * 0.1191920 + B_lin * 0.9503041

        # XYZ → Lab (iluminante D65: Xn=0.95047, Yn=1.00000, Zn=1.08883)
        def f(t):
            return t ** (1/3) if t > 0.008856 else 7.787 * t + 16/116

        fx = f(X / 0.95047)
        fy = f(Y / 1.00000)
        fz = f(Z / 1.08883)

        L = 116 * fy - 16
        a = 500 * (fx - fy)
        b = 200 * (fy - fz)

        return L, a, b

    def _compute_tone_hash(self, fp: SpectralFingerprint) -> str:
        """
        Hash del fingerprint redondeado a 2 decimales.
        Dos planchas con el mismo hash son indistinguibles tonalmente.
        """
        vec = [round(v, 2) for v in fp.as_vector()]
        return hashlib.md5(json.dumps(vec).encode()).hexdigest()[:8]

    def extract_zone_map(
        self,
        img_red_bgr:   np.ndarray,
        img_green_bgr: np.ndarray,
        img_blue_bgr:  np.ndarray,
        grid_rows: int = 8,
        grid_cols: int = 8,
        gray_patch_region: Optional[Tuple] = None
    ) -> np.ndarray:
        """
        Extrae fingerprint zona por zona (grid NxM).
        Retorna array (grid_rows, grid_cols, 9) con los 9 canales por zona.
        Sirve para el mapa de homogeneidad interna y detección de defectos.
        """
        r_norm = self.corrector.normalize(img_red_bgr,   "red",   gray_patch_region)
        g_norm = self.corrector.normalize(img_green_bgr, "green", gray_patch_region)
        b_norm = self.corrector.normalize(img_blue_bgr,  "blue",  gray_patch_region)

        H, W = r_norm.shape[:2]
        zh, zw = H // grid_rows, W // grid_cols

        zone_map = np.zeros((grid_rows, grid_cols, 9), dtype=float)

        for row in range(grid_rows):
            for col in range(grid_cols):
                y1, y2 = row * zh, (row + 1) * zh
                x1, x2 = col * zw, (col + 1) * zw

                def zmean(img, ch_idx):
                    return float(img[y1:y2, x1:x2, ch_idx].mean())

                zone_map[row, col] = [
                    zmean(r_norm, 2), zmean(r_norm, 1), zmean(r_norm, 0),  # foto roja R,G,B
                    zmean(g_norm, 2), zmean(g_norm, 1), zmean(g_norm, 0),  # foto verde
                    zmean(b_norm, 2), zmean(b_norm, 1), zmean(b_norm, 0),  # foto azul
                ]

        return zone_map


# ─────────────────────────────────────────────
# CLASIFICADOR DE TONOS
# ─────────────────────────────────────────────

class ToneClassifier:
    """
    Agrupa planchas por similitud tonal usando ΔE2000.
    
    Lógica:
    - Cada plancha nueva se compara contra todos los grupos existentes
    - Si ΔE < umbral respecto al centroide de un grupo → entra en ese grupo
    - Si ΔE > umbral para todos → crea un grupo nuevo
    
    En producción: los grupos se persisten en BD y se cargan al arrancar.
    """

    def __init__(self, delta_e_threshold: float = 1.5):
        self.threshold = delta_e_threshold
        self.groups: List[ToneGroup] = []
        self._group_counter = 0

    def classify(self, fp: SpectralFingerprint) -> Tuple[str, float, bool]:
        """
        Clasifica una plancha en un grupo tonal.
        Retorna: (group_id, delta_e_to_centroid, is_new_group)
        """
        best_group = None
        best_delta_e = float("inf")

        for group in self.groups:
            de = self._delta_e_fingerprints(fp, group.reference_fingerprint)
            if de < best_delta_e:
                best_delta_e = de
                best_group = group

        if best_group and best_delta_e <= self.threshold:
            best_group.member_count += 1
            # Actualizar centroide del grupo (media móvil)
            self._update_centroid(best_group, fp)
            return best_group.group_id, round(best_delta_e, 4), False
        else:
            # Crear grupo nuevo
            new_group = self._create_group(fp)
            return new_group.group_id, 0.0, True

    def _create_group(self, fp: SpectralFingerprint) -> ToneGroup:
        self._group_counter += 1
        # Nombrar grupos: A1, A2... Z1, Z2... como lotes de color
        letter = chr(ord('A') + (self._group_counter - 1) // 9)
        number = ((self._group_counter - 1) % 9) + 1
        group_id = f"{letter}{number}"

        group = ToneGroup(
            group_id=group_id,
            reference_fingerprint=fp,
            delta_e_threshold=self.threshold,
            member_count=1
        )
        self.groups.append(group)
        return group

    def _update_centroid(self, group: ToneGroup, new_fp: SpectralFingerprint):
        """Media móvil exponencial del centroide (α=0.1 → centroide estable)."""
        alpha = 0.1
        ref = group.reference_fingerprint
        v_old = ref.as_vector()
        v_new = new_fp.as_vector()
        v_updated = (1 - alpha) * v_old + alpha * v_new

        # Actualizar campos del fingerprint de referencia
        fields = ['r_r','r_g','r_b','g_r','g_g','g_b','b_r','b_g','b_b']
        for i, f in enumerate(fields):
            setattr(ref, f, round(float(v_updated[i]), 5))

    def _delta_e_fingerprints(
        self,
        fp1: SpectralFingerprint,
        fp2: SpectralFingerprint
    ) -> float:
        """ΔE2000 entre dos fingerprints usando sus valores Lab."""
        return delta_e_2000(
            [fp1.lab_L, fp1.lab_a, fp1.lab_b],
            [fp2.lab_L, fp2.lab_a, fp2.lab_b]
        )

    def get_groups_summary(self) -> List[dict]:
        return [
            {
                "group_id": g.group_id,
                "member_count": g.member_count,
                "lab_L": g.reference_fingerprint.lab_L,
                "lab_a": g.reference_fingerprint.lab_a,
                "lab_b": g.reference_fingerprint.lab_b,
                "delta_e_threshold": g.delta_e_threshold
            }
            for g in self.groups
        ]


# ─────────────────────────────────────────────
# DETECTOR DE DEFECTOS DE IMPRESIÓN
# ─────────────────────────────────────────────

class PrintDefectDetector:
    """
    Compara zona por zona la plancha analizada contra el idílico de referencia.
    
    El "idílico" es el zone_map de una plancha perfecta del mismo color/patrón,
    guardado en BD cuando se certifica como referencia.
    
    Detecta dos tipos de desviación:
    - Color:   ΔE espectral de la zona vs idílico
    - Patrón:  diferencia estructural (gradientes) en la zona
    """

    def __init__(
        self,
        slab_width_mm: float,
        slab_height_mm: float,
        grid_rows: int = 8,
        grid_cols: int = 8
    ):
        self.slab_width_mm  = slab_width_mm
        self.slab_height_mm = slab_height_mm
        self.grid_rows = grid_rows
        self.grid_cols = grid_cols

    def detect(
        self,
        zone_map: np.ndarray,          # (R, C, 9) de la plancha analizada
        reference_zone_map: np.ndarray, # (R, C, 9) del idílico
        img_gray: np.ndarray,          # imagen gris para análisis estructural
        reference_gray: np.ndarray,    # imagen gris del idílico
        delta_e_threshold: float = 2.0  # umbral de defecto de impresión
    ) -> Tuple[List[PrintDefect], float, float]:
        """
        Retorna: (defectos, print_quality_score, pattern_match_score)
        """
        defects = []
        zone_h_mm = self.slab_height_mm / self.grid_rows
        zone_w_mm = self.slab_width_mm  / self.grid_cols

        H, W = img_gray.shape[:2]
        zh_px = H // self.grid_rows
        zw_px = W // self.grid_cols

        total_zones = self.grid_rows * self.grid_cols
        ok_zones = 0
        pattern_scores = []

        for row in range(self.grid_rows):
            for col in range(self.grid_cols):
                # ── Desviación de color espectral ──────────────────
                zone_vec = zone_map[row, col]        # 9 canales
                ref_vec  = reference_zone_map[row, col]

                # Lab aproximado de la zona: usamos canales dominantes
                zone_lab = self._vec_to_lab(zone_vec)
                ref_lab  = self._vec_to_lab(ref_vec)
                de = delta_e_2000(zone_lab, ref_lab)

                # ── Desviación de patrón estructural ───────────────
                y1, y2 = row * zh_px, (row + 1) * zh_px
                x1, x2 = col * zw_px, (col + 1) * zw_px

                zone_patch = img_gray[y1:y2, x1:x2]
                ref_patch  = reference_gray[y1:y2, x1:x2]

                pattern_score = self._structural_similarity(zone_patch, ref_patch)
                pattern_scores.append(pattern_score)

                # ── Clasificar zona ────────────────────────────────
                color_defect   = de > delta_e_threshold
                pattern_defect = pattern_score < 0.65

                if color_defect or pattern_defect:
                    deviation_type = (
                        "both"    if color_defect and pattern_defect else
                        "color"   if color_defect else
                        "pattern"
                    )
                    deviation_score = min(1.0, max(
                        de / (delta_e_threshold * 2),
                        (1 - pattern_score)
                    ))

                    defects.append(PrintDefect(
                        zone_row=row,
                        zone_col=col,
                        x_mm=round(col * zone_w_mm + zone_w_mm / 2, 1),
                        y_mm=round(row * zone_h_mm + zone_h_mm / 2, 1),
                        width_mm=round(zone_w_mm, 1),
                        height_mm=round(zone_h_mm, 1),
                        deviation_score=round(deviation_score, 3),
                        deviation_type=deviation_type,
                        delta_e_local=round(de, 3),
                        description=self._describe_defect(
                            deviation_type, de, pattern_score, row, col
                        )
                    ))
                else:
                    ok_zones += 1

        print_quality_score = round(ok_zones / total_zones * 100, 1)
        pattern_match_score = round(
            sum(pattern_scores) / len(pattern_scores) if pattern_scores else 1.0, 3
        )

        return defects, print_quality_score, pattern_match_score

    def _vec_to_lab(self, vec: np.ndarray) -> List[float]:
        """Convierte vector de 9 canales a Lab aproximado."""
        # Canales dominantes: rR(0), gG(4), bB(8)
        R = min(vec[0] * 2.0, 1.0)
        G = min(vec[4] * 2.0, 1.0)
        B = min(vec[8] * 2.0, 1.0)

        def lin(c):
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

        X = lin(R)*0.4124564 + lin(G)*0.3575761 + lin(B)*0.1804375
        Y = lin(R)*0.2126729 + lin(G)*0.7151522 + lin(B)*0.0721750
        Z = lin(R)*0.0193339 + lin(G)*0.1191920 + lin(B)*0.9503041

        def f(t): return t**(1/3) if t > 0.008856 else 7.787*t + 16/116

        L = 116*f(Y/1.0) - 16
        a = 500*(f(X/0.95047) - f(Y/1.0))
        b = 200*(f(Y/1.0) - f(Z/1.08883))
        return [L, a, b]

    def _structural_similarity(
        self, zone: np.ndarray, reference: np.ndarray
    ) -> float:
        """
        Similitud estructural simplificada (SSIM-like) entre dos zonas.
        Compara histogramas de gradientes para detectar diferencias de patrón.
        """
        if zone.size == 0 or reference.size == 0:
            return 1.0

        # Redimensionar al mismo tamaño
        target_size = (64, 64)
        z = cv2.resize(zone, target_size)
        r = cv2.resize(reference, target_size)

        # Gradientes (detectan bordes del patrón)
        gz = cv2.Sobel(z, cv2.CV_64F, 1, 0) + cv2.Sobel(z, cv2.CV_64F, 0, 1)
        gr = cv2.Sobel(r, cv2.CV_64F, 1, 0) + cv2.Sobel(r, cv2.CV_64F, 0, 1)

        # Correlación de gradientes
        gz_flat = gz.flatten().astype(float)
        gr_flat = gr.flatten().astype(float)

        std_z = gz_flat.std()
        std_r = gr_flat.std()

        if std_z < 1e-6 and std_r < 1e-6:
            return 1.0   # ambas zonas son uniformes → coinciden
        if std_z < 1e-6 or std_r < 1e-6:
            return 0.4   # una uniforme y otra no → diferencia de patrón

        corr = np.corrcoef(gz_flat, gr_flat)[0, 1]
        return float(np.clip((corr + 1) / 2, 0, 1))   # normalizar a 0-1

    def _describe_defect(
        self,
        deviation_type: str,
        de: float,
        pattern_score: float,
        row: int,
        col: int
    ) -> str:
        zone_name = f"zona ({row},{col})"
        if deviation_type == "color":
            return f"Desviación de color en {zone_name}: ΔE={de:.2f} (umbral 2.0)"
        elif deviation_type == "pattern":
            return f"Patrón incorrecto en {zone_name}: similitud={pattern_score:.0%}"
        else:
            return f"Defecto combinado en {zone_name}: ΔE={de:.2f}, patrón={pattern_score:.0%}"


# ─────────────────────────────────────────────
# ANALIZADOR DE HOMOGENEIDAD INTERNA
# ─────────────────────────────────────────────

def analyze_internal_homogeneity(
    zone_map: np.ndarray   # (R, C, 9)
) -> Tuple[float, float, float]:
    """
    Mide la variación tonal DENTRO de la misma plancha.
    Una plancha perfecta debería tener ΔE < 0.5 entre cualquier par de zonas.
    
    Retorna: (delta_e_mean, delta_e_max, homogeneity_score 0-100)
    """
    rows, cols, _ = zone_map.shape
    extractor = SpectralFingerprintExtractor()

    # Lab de cada zona
    lab_values = []
    for row in range(rows):
        for col in range(cols):
            vec = zone_map[row, col]
            # Construir fingerprint mínimo para obtener Lab
            fp = SpectralFingerprint(
                r_r=vec[0], r_g=vec[1], r_b=vec[2],
                g_r=vec[3], g_g=vec[4], g_b=vec[5],
                b_r=vec[6], b_g=vec[7], b_b=vec[8],
                lab_L=0, lab_a=0, lab_b=0
            )
            lab = extractor._spectral_to_lab(
                vec[0], vec[1], vec[2],
                vec[3], vec[4], vec[5],
                vec[6], vec[7], vec[8]
            )
            lab_values.append(lab)

    # Calcular ΔE entre todas las zonas y la media global
    lab_array = np.array(lab_values)
    mean_lab  = lab_array.mean(axis=0).tolist()

    delta_es = [delta_e_2000(lab, mean_lab) for lab in lab_values]
    de_mean  = round(float(np.mean(delta_es)), 4)
    de_max   = round(float(np.max(delta_es)), 4)

    # Score: 100 si ΔE_max < 0.5, cae linealmente hasta 0 en ΔE_max = 5.0
    score = round(max(0, 100 - de_max * 20), 1)

    return de_mean, de_max, score


# ─────────────────────────────────────────────
# ΔE2000 (reutilizado del módulo anterior)
# ─────────────────────────────────────────────

def delta_e_2000(lab1: List[float], lab2: List[float]) -> float:
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2

    C1 = math.sqrt(a1**2 + b1**2)
    C2 = math.sqrt(a2**2 + b2**2)
    C_avg = (C1 + C2) / 2

    G = 0.5 * (1 - math.sqrt(C_avg**7 / (C_avg**7 + 25**7)))
    a1p = a1 * (1 + G)
    a2p = a2 * (1 + G)

    C1p = math.sqrt(a1p**2 + b1**2)
    C2p = math.sqrt(a2p**2 + b2**2)

    def h_prime(a, b):
        if a == 0 and b == 0: return 0
        angle = math.degrees(math.atan2(b, a))
        return angle + 360 if angle < 0 else angle

    h1p = h_prime(a1p, b1)
    h2p = h_prime(a2p, b2)

    dLp = L2 - L1
    dCp = C2p - C1p

    if C1p * C2p == 0: dhp = 0
    elif abs(h2p - h1p) <= 180: dhp = h2p - h1p
    elif h2p - h1p > 180: dhp = h2p - h1p - 360
    else: dhp = h2p - h1p + 360

    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2))

    Lp_avg = (L1 + L2) / 2
    Cp_avg = (C1p + C2p) / 2

    if C1p * C2p == 0: hp_avg = h1p + h2p
    elif abs(h1p - h2p) <= 180: hp_avg = (h1p + h2p) / 2
    elif h1p + h2p < 360: hp_avg = (h1p + h2p + 360) / 2
    else: hp_avg = (h1p + h2p - 360) / 2

    T = (1 - 0.17*math.cos(math.radians(hp_avg-30))
           + 0.24*math.cos(math.radians(2*hp_avg))
           + 0.32*math.cos(math.radians(3*hp_avg+6))
           - 0.20*math.cos(math.radians(4*hp_avg-63)))

    SL = 1 + 0.015*(Lp_avg-50)**2 / math.sqrt(20+(Lp_avg-50)**2)
    SC = 1 + 0.045*Cp_avg
    SH = 1 + 0.015*Cp_avg*T

    RC = 2*math.sqrt(Cp_avg**7/(Cp_avg**7+25**7))
    d_theta = 30*math.exp(-((hp_avg-275)/25)**2)
    RT = -math.sin(math.radians(2*d_theta))*RC

    return round(math.sqrt(
        (dLp/SL)**2 + (dCp/SC)**2 + (dHp/SH)**2 + RT*(dCp/SC)*(dHp/SH)
    ), 4)


# ─────────────────────────────────────────────
# ORQUESTADOR PRINCIPAL
# ─────────────────────────────────────────────

# Instancia global del clasificador (persiste grupos en memoria durante la sesión)
# En producción: cargar/guardar grupos desde BD al arrancar/parar
_tone_classifier = ToneClassifier(delta_e_threshold=1.5)


def analyze_slab_spectral(
    img_red_bgr:            np.ndarray,
    img_green_bgr:          np.ndarray,
    img_blue_bgr:           np.ndarray,
    slab_width_mm:          float,
    slab_height_mm:         float,
    reference_zone_map:     Optional[np.ndarray] = None,   # idílico
    reference_gray:         Optional[np.ndarray] = None,   # idílico gris
    gray_patch_region:      Optional[Tuple] = None,
    print_defect_threshold: float = 2.0,
    grid_rows:              int = 8,
    grid_cols:              int = 8
) -> SpectralAnalysisResult:
    """
    Pipeline completo de análisis espectral.
    Entrada: 3 imágenes BGR de la Basler (iluminación R, G, B)
    Salida:  SpectralAnalysisResult con fingerprint + grupo tonal + defectos
    """
    extractor = SpectralFingerprintExtractor()

    # 1. Fingerprint global de la plancha
    fingerprint = extractor.extract(
        img_red_bgr, img_green_bgr, img_blue_bgr,
        gray_patch_region=gray_patch_region
    )

    # 2. Clasificación tonal
    group_id, group_de, is_new = _tone_classifier.classify(fingerprint)

    # 3. Zone map para análisis de homogeneidad y defectos
    zone_map = extractor.extract_zone_map(
        img_red_bgr, img_green_bgr, img_blue_bgr,
        grid_rows=grid_rows, grid_cols=grid_cols,
        gray_patch_region=gray_patch_region
    )

    # 4. Homogeneidad interna
    de_mean, de_max, homogeneity_score = analyze_internal_homogeneity(zone_map)

    # 5. Detección de defectos de impresión (solo si hay idílico)
    print_defects = []
    print_quality_score = 100.0
    pattern_match_score = 1.0

    if reference_zone_map is not None and reference_gray is not None:
        # Imagen gris combinada (promedio de las 3 fotos) para análisis estructural
        combined_gray = cv2.cvtColor(
            ((img_red_bgr.astype(float) +
              img_green_bgr.astype(float) +
              img_blue_bgr.astype(float)) / 3).astype(np.uint8),
            cv2.COLOR_BGR2GRAY
        )
        detector = PrintDefectDetector(
            slab_width_mm, slab_height_mm, grid_rows, grid_cols
        )
        print_defects, print_quality_score, pattern_match_score = detector.detect(
            zone_map, reference_zone_map,
            combined_gray, reference_gray,
            delta_e_threshold=print_defect_threshold
        )

    # 6. Status y razones de rechazo
    status, rejection_reasons = _compute_spectral_status(
        group_de, de_max, print_quality_score,
        pattern_match_score, len(print_defects)
    )

    return SpectralAnalysisResult(
        fingerprint=fingerprint,
        tone_group_id=group_id,
        tone_group_delta_e=group_de,
        is_new_tone_group=is_new,
        print_defects=print_defects,
        print_quality_score=print_quality_score,
        pattern_match_score=pattern_match_score,
        internal_delta_e_mean=de_mean,
        internal_delta_e_max=de_max,
        internal_homogeneity_score=homogeneity_score,
        status=status,
        rejection_reasons=rejection_reasons
    )


def _compute_spectral_status(
    group_de: float,
    internal_de_max: float,
    print_quality: float,
    pattern_score: float,
    defect_count: int
) -> Tuple[str, List[str]]:
    reasons = []

    if internal_de_max > 3.0:
        reasons.append(f"Variación tonal interna excesiva (ΔE_max={internal_de_max:.2f})")
    if print_quality < 70:
        reasons.append(f"Calidad de impresión baja ({print_quality:.0f}%)")
    if pattern_score < 0.5:
        reasons.append(f"Patrón muy diferente al idílico ({pattern_score:.0%})")
    if defect_count > 5:
        reasons.append(f"Demasiados defectos de impresión ({defect_count})")

    if reasons:
        return "rejected", reasons

    warn_reasons = []
    if internal_de_max > 1.5:
        warn_reasons.append(f"Variación tonal interna leve (ΔE_max={internal_de_max:.2f})")
    if print_quality < 90:
        warn_reasons.append(f"Calidad de impresión moderada ({print_quality:.0f}%)")
    if defect_count > 0:
        warn_reasons.append(f"{defect_count} zona(s) con desviación del patrón")

    if warn_reasons:
        return "warning", warn_reasons

    return "passed", []

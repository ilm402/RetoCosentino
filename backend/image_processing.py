"""
IMAGE PROCESSING SERVICE
Corrección de iluminación con parche gris, cálculo ΔE2000,
análisis de patrón y detección simulada de defectos.

Demo: usa OpenCV + scikit-image (numpy arrays)
Producción: sustituir la cámara simulada por el SDK de la cámara hiperespectral real
            (ej. Specim FX10 SDK o Headwall Photonics API)
"""

import numpy as np
import cv2
from typing import Optional, List, Tuple, Dict, Any
from dataclasses import dataclass
import math


# ─────────────────────────────────────────────
# ESTRUCTURAS DE DATOS DE PROCESAMIENTO
# ─────────────────────────────────────────────

@dataclass
class ColorMetrics:
    """Resultado del análisis de color de una imagen."""
    lab_L_mean: float
    lab_a_mean: float
    lab_b_mean: float
    delta_e_mean: float
    delta_e_max: float
    delta_e_std: float
    gray_patch_applied: bool


@dataclass
class DetectedDefect:
    """Defecto individual detectado en la imagen."""
    defect_type: str
    severity: str
    confidence: float
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    area_mm2: float
    delta_e_local: Optional[float]
    lab_L: Optional[float]
    lab_a: Optional[float]
    lab_b: Optional[float]
    pattern_zone: Optional[str]
    description: str


@dataclass
class ProcessingResult:
    """Resultado completo del procesamiento de una imagen."""
    color_metrics: ColorMetrics
    defects: List[DetectedDefect]
    pattern_match_score: float
    pattern_deviation: Dict[str, Any]
    overall_score: float
    status: str   # passed | warning | rejected
    processed_image: Optional[np.ndarray]


# ─────────────────────────────────────────────
# CORRECCIÓN DE ILUMINACIÓN — PARCHE GRIS
# ─────────────────────────────────────────────

class GrayPatchCorrector:
    """
    Corrige la iluminación no uniforme usando un parche gris de referencia.
    El parche gris tiene valores Lab conocidos (L=50, a=0, b=0 aproximadamente).
    
    En producción: el parche gris está físicamente en la línea de inspección,
    en una posición fija que la cámara siempre captura junto a la placa.
    """
    
    REFERENCE_GRAY_LAB = np.array([50.0, 0.0, 0.0])  # gris neutro D65
    
    def __init__(self, patch_region: Tuple[int, int, int, int] = None):
        """
        patch_region: (x, y, w, h) en píxeles donde está el parche gris.
        Si es None, se intenta detectar automáticamente.
        """
        self.patch_region = patch_region
    
    def detect_gray_patch(self, image_bgr: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
        """
        Detecta automáticamente el parche gris buscando la región más neutral
        (a* y b* cercanos a 0) en un área marginal de la imagen.
        """
        # Buscamos en los últimos 10% de la imagen (donde suele estar el parche)
        h, w = image_bgr.shape[:2]
        margin = image_bgr[int(h * 0.9):, :]
        
        lab = cv2.cvtColor(margin.astype(np.uint8), cv2.COLOR_BGR2LAB)
        
        # Región con menor desviación en a y b (más neutral)
        a_channel = lab[:, :, 1].astype(float) - 128
        b_channel = lab[:, :, 2].astype(float) - 128
        neutrality = np.abs(a_channel) + np.abs(b_channel)
        
        # Encontrar la región 20x20 más neutral
        best_y, best_x = np.unravel_index(neutrality.argmin(), neutrality.shape)
        
        return (best_x, int(h * 0.9) + best_y, 20, 20)
    
    def apply_correction(self, image_bgr: np.ndarray) -> Tuple[np.ndarray, bool]:
        """
        Aplica la corrección de iluminación.
        Retorna: (imagen_corregida, corrección_aplicada)
        """
        region = self.patch_region or self.detect_gray_patch(image_bgr)
        
        if region is None:
            return image_bgr, False
        
        x, y, w, h = region
        patch = image_bgr[y:y+h, x:x+w]
        
        if patch.size == 0:
            return image_bgr, False
        
        # Color medio del parche en Lab
        patch_lab = cv2.cvtColor(patch.astype(np.uint8), cv2.COLOR_BGR2LAB)
        measured_gray = patch_lab.reshape(-1, 3).mean(axis=0)
        measured_gray_norm = np.array([
            measured_gray[0] / 2.55,           # L: 0-255 → 0-100
            measured_gray[1] - 128,             # a
            measured_gray[2] - 128              # b
        ])
        
        # Factor de corrección por canal
        correction_L = self.REFERENCE_GRAY_LAB[0] / max(measured_gray_norm[0], 1)
        
        # Aplicar corrección de luminosidad
        corrected = image_bgr.astype(float)
        corrected = np.clip(corrected * correction_L, 0, 255).astype(np.uint8)
        
        return corrected, True


# ─────────────────────────────────────────────
# CÁLCULO ΔE2000
# ─────────────────────────────────────────────

def delta_e_2000(lab1: np.ndarray, lab2: np.ndarray) -> float:
    """
    Calcula la diferencia de color ΔE2000 entre dos colores Lab.
    Es la métrica estándar de la industria para diferencias de color perceptuales.
    
    Escala de referencia:
    ΔE < 1.0  → Imperceptible al ojo humano
    1.0–2.0   → Perceptible solo por expertos
    2.0–3.5   → Perceptible por el consumidor con observación directa
    3.5–5.0   → Claramente perceptible
    > 5.0     → Colores muy diferentes
    """
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    
    # C* (Chroma)
    C1 = math.sqrt(a1**2 + b1**2)
    C2 = math.sqrt(a2**2 + b2**2)
    C_avg = (C1 + C2) / 2
    
    # a' ajustado
    G = 0.5 * (1 - math.sqrt(C_avg**7 / (C_avg**7 + 25**7)))
    a1p = a1 * (1 + G)
    a2p = a2 * (1 + G)
    
    C1p = math.sqrt(a1p**2 + b1**2)
    C2p = math.sqrt(a2p**2 + b2**2)
    
    # h' (hue angle)
    def h_prime(a, b):
        if a == 0 and b == 0:
            return 0
        angle = math.degrees(math.atan2(b, a))
        return angle + 360 if angle < 0 else angle
    
    h1p = h_prime(a1p, b1)
    h2p = h_prime(a2p, b2)
    
    # Deltas
    dLp = L2 - L1
    dCp = C2p - C1p
    
    if C1p * C2p == 0:
        dhp = 0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2))
    
    # Medias
    Lp_avg = (L1 + L2) / 2
    Cp_avg = (C1p + C2p) / 2
    
    if C1p * C2p == 0:
        hp_avg = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hp_avg = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hp_avg = (h1p + h2p + 360) / 2
    else:
        hp_avg = (h1p + h2p - 360) / 2
    
    T = (1
         - 0.17 * math.cos(math.radians(hp_avg - 30))
         + 0.24 * math.cos(math.radians(2 * hp_avg))
         + 0.32 * math.cos(math.radians(3 * hp_avg + 6))
         - 0.20 * math.cos(math.radians(4 * hp_avg - 63)))
    
    SL = 1 + 0.015 * (Lp_avg - 50)**2 / math.sqrt(20 + (Lp_avg - 50)**2)
    SC = 1 + 0.045 * Cp_avg
    SH = 1 + 0.015 * Cp_avg * T
    
    RC = 2 * math.sqrt(Cp_avg**7 / (Cp_avg**7 + 25**7))
    d_theta = 30 * math.exp(-((hp_avg - 275) / 25)**2)
    RT = -math.sin(math.radians(2 * d_theta)) * RC
    
    dE = math.sqrt(
        (dLp / SL)**2 +
        (dCp / SC)**2 +
        (dHp / SH)**2 +
        RT * (dCp / SC) * (dHp / SH)
    )
    
    return round(dE, 4)


def compute_delta_e_map(image_lab: np.ndarray, reference_lab: np.ndarray) -> np.ndarray:
    """
    Calcula el mapa de ΔE2000 píxel a píxel.
    Retorna un array 2D con el ΔE en cada posición.
    """
    h, w = image_lab.shape[:2]
    delta_map = np.zeros((h, w), dtype=float)
    
    # Normalizar Lab de OpenCV a valores estándar
    L = image_lab[:, :, 0].astype(float) / 2.55
    a = image_lab[:, :, 1].astype(float) - 128
    b = image_lab[:, :, 2].astype(float) - 128
    
    ref_L, ref_a, ref_b = reference_lab
    
    # Aproximación vectorizada (simplificada para rendimiento)
    dL = L - ref_L
    da = a - ref_a
    db = b - ref_b
    
    # ΔE76 vectorizado (aproximación rápida para el mapa visual)
    # En producción: calcular ΔE2000 completo con paralelismo
    delta_map = np.sqrt(dL**2 + da**2 + db**2)
    
    return delta_map


# ─────────────────────────────────────────────
# ANÁLISIS DE PATRÓN (beta/veta)
# ─────────────────────────────────────────────

class PatternAnalyzer:
    """
    Analiza si el patrón de impresión (beta/veta) coincide con la referencia.
    Usa comparación de histogramas de gradientes orientados (HOG simplificado).
    
    Producción: usar template matching con invarianza a rotación leve
                o redes neuronales entrenadas con el catálogo de patrones.
    """
    
    def compare_pattern(
        self,
        image_gray: np.ndarray,
        reference_gray: np.ndarray
    ) -> Tuple[float, Dict]:
        """
        Compara el patrón de la imagen con la referencia.
        Retorna: (score 0-1, dict con zonas de desviación)
        """
        if reference_gray is None:
            return 1.0, {}
        
        # Redimensionar a tamaño común
        h, w = min(image_gray.shape[0], reference_gray.shape[0]), \
               min(image_gray.shape[1], reference_gray.shape[1])
        
        img_resized = cv2.resize(image_gray, (w, h))
        ref_resized = cv2.resize(reference_gray, (w, h))
        
        # Extraer gradientes (estructura del patrón)
        img_edges = cv2.Canny(img_resized, 50, 150)
        ref_edges = cv2.Canny(ref_resized, 50, 150)
        
        # Comparar histogramas de gradientes por zonas (3x3 grid)
        zone_scores = {}
        zone_h, zone_w = h // 3, w // 3
        total_score = 0
        
        for row in range(3):
            for col in range(3):
                y1, y2 = row * zone_h, (row + 1) * zone_h
                x1, x2 = col * zone_w, (col + 1) * zone_w
                
                img_zone = img_edges[y1:y2, x1:x2]
                ref_zone = ref_edges[y1:y2, x1:x2]
                
                # Correlación de la zona
                if img_zone.sum() == 0 and ref_zone.sum() == 0:
                    zone_score = 1.0
                elif img_zone.sum() == 0 or ref_zone.sum() == 0:
                    zone_score = 0.3
                else:
                    result = cv2.matchTemplate(
                        img_zone.astype(np.float32),
                        ref_zone.astype(np.float32),
                        cv2.TM_CCOEFF_NORMED
                    )
                    zone_score = float(np.clip(result.max(), 0, 1))
                
                zone_key = f"row{row}_col{col}"
                zone_scores[zone_key] = round(zone_score, 3)
                total_score += zone_score
        
        overall = total_score / 9
        
        # Zonas con desviación significativa
        deviations = {k: v for k, v in zone_scores.items() if v < 0.6}
        
        return round(overall, 3), {"zone_scores": zone_scores, "deviations": deviations}


# ─────────────────────────────────────────────
# DETECTOR DE DEFECTOS
# ─────────────────────────────────────────────

class DefectDetector:
    """
    Detecta defectos físicos (arañazos, fisuras, manchas, etc.)
    usando análisis morfológico y umbrales adaptativos.
    
    Producción: sustituir por modelo YOLO o Mask R-CNN entrenado
                con dataset de defectos reales de Cosentino.
    """
    
    def __init__(self, slab_width_mm: float, slab_height_mm: float):
        self.slab_width_mm  = slab_width_mm
        self.slab_height_mm = slab_height_mm
    
    def pixel_to_mm(
        self,
        px: float, py: float,
        img_w: int, img_h: int
    ) -> Tuple[float, float]:
        """Convierte coordenadas de píxel a mm sobre la placa."""
        x_mm = (px / img_w) * self.slab_width_mm
        y_mm = (py / img_h) * self.slab_height_mm
        return round(x_mm, 1), round(y_mm, 1)
    
    def detect(
        self,
        image_bgr: np.ndarray,
        delta_e_map: np.ndarray,
        delta_e_warning: float = 1.5,
        delta_e_reject: float  = 3.0
    ) -> List[DetectedDefect]:
        """
        Detecta todos los tipos de defectos en la imagen.
        """
        defects = []
        h, w = image_bgr.shape[:2]
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        
        # 1. Defectos físicos (arañazos, fisuras, chips) — detección morfológica
        defects += self._detect_physical_defects(image_bgr, gray, h, w)
        
        # 2. Desviaciones de color — del mapa ΔE
        defects += self._detect_tonal_deviations(
            delta_e_map, image_bgr, h, w,
            delta_e_warning, delta_e_reject
        )
        
        return defects
    
    def _detect_physical_defects(
        self, image_bgr, gray, h, w
    ) -> List[DetectedDefect]:
        defects = []
        
        # Umbral adaptativo para detectar anomalías locales
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        thresh = cv2.adaptiveThreshold(
            blur, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV, 21, 4
        )
        
        # Morfología para limpiar ruido
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        cleaned = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        
        contours, _ = cv2.findContours(
            cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        
        for cnt in contours:
            area_px = cv2.contourArea(cnt)
            if area_px < 20:  # filtrar ruido muy pequeño
                continue
            
            x, y, cw, ch = cv2.boundingRect(cnt)
            cx, cy = x + cw // 2, y + ch // 2
            
            # Clasificar por forma
            aspect_ratio = cw / max(ch, 1)
            defect_type, description = self._classify_physical(
                area_px, aspect_ratio, cw, ch
            )
            
            severity = self._severity_from_area(area_px, h * w)
            
            x_mm, y_mm = self.pixel_to_mm(cx, cy, w, h)
            w_mm = round((cw / w) * self.slab_width_mm, 1)
            h_mm = round((ch / h) * self.slab_height_mm, 1)
            area_mm2 = round((area_px / (h * w)) * self.slab_width_mm * self.slab_height_mm, 1)
            
            defects.append(DetectedDefect(
                defect_type=defect_type,
                severity=severity,
                confidence=0.75,
                x_mm=x_mm, y_mm=y_mm,
                width_mm=w_mm, height_mm=h_mm,
                area_mm2=area_mm2,
                delta_e_local=None,
                lab_L=None, lab_a=None, lab_b=None,
                pattern_zone=None,
                description=description
            ))
        
        return defects
    
    def _classify_physical(
        self, area_px: float, aspect_ratio: float, w: int, h: int
    ) -> Tuple[str, str]:
        if aspect_ratio > 4:
            return "scratch", f"Arañazo lineal detectado ({w}x{h}px)"
        elif aspect_ratio < 0.25:
            return "crack", f"Fisura vertical detectada ({w}x{h}px)"
        elif area_px < 100:
            return "pore", f"Poro abierto detectado (área {area_px:.0f}px²)"
        elif area_px < 500:
            return "chip", f"Desconchado pequeño detectado"
        else:
            return "stain", f"Mancha o irregularidad superficial detectada"
    
    def _severity_from_area(self, area_px: float, total_px: float) -> str:
        ratio = area_px / total_px
        if ratio < 0.0001:
            return "low"
        elif ratio < 0.001:
            return "medium"
        else:
            return "high"
    
    def _detect_tonal_deviations(
        self, delta_e_map, image_bgr, h, w,
        delta_e_warning, delta_e_reject
    ) -> List[DetectedDefect]:
        defects = []
        
        # Zonas con ΔE > umbral de rechazo
        reject_mask = (delta_e_map > delta_e_reject).astype(np.uint8) * 255
        warn_mask   = ((delta_e_map > delta_e_warning) &
                       (delta_e_map <= delta_e_reject)).astype(np.uint8) * 255
        
        for mask, severity, label in [
            (reject_mask, "high",   "Desviación de color grave"),
            (warn_mask,   "medium", "Desviación de color leve"),
        ]:
            contours, _ = cv2.findContours(
                mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            for cnt in contours:
                area_px = cv2.contourArea(cnt)
                if area_px < 50:
                    continue
                
                x, y, cw, ch = cv2.boundingRect(cnt)
                cx, cy = x + cw // 2, y + ch // 2
                
                x_mm, y_mm = self.pixel_to_mm(cx, cy, w, h)
                w_mm = round((cw / w) * self.slab_width_mm, 1)
                h_mm_val = round((ch / h) * self.slab_height_mm, 1)
                area_mm2 = round((area_px / (h * w)) * self.slab_width_mm * self.slab_height_mm, 1)
                
                local_de = float(delta_e_map[cy, cx])
                
                # Lab en el punto
                lab_img = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB)
                lab_pixel = lab_img[cy, cx].astype(float)
                
                defects.append(DetectedDefect(
                    defect_type="tonal_deviation",
                    severity=severity,
                    confidence=0.90,
                    x_mm=x_mm, y_mm=y_mm,
                    width_mm=w_mm, height_mm=h_mm_val,
                    area_mm2=area_mm2,
                    delta_e_local=round(local_de, 3),
                    lab_L=round(lab_pixel[0] / 2.55, 2),
                    lab_a=round(lab_pixel[1] - 128, 2),
                    lab_b=round(lab_pixel[2] - 128, 2),
                    pattern_zone=None,
                    description=f"{label} (ΔE={local_de:.2f})"
                ))
        
        return defects


# ─────────────────────────────────────────────
# ORQUESTADOR PRINCIPAL
# ─────────────────────────────────────────────

class ImageProcessor:
    """
    Pipeline completo de procesamiento de imagen.
    Entrada: imagen BGR + dimensiones de la placa + Lab de referencia
    Salida: ProcessingResult con todas las métricas
    """
    
    def __init__(self):
        self.gray_corrector  = GrayPatchCorrector()
        self.pattern_analyzer = PatternAnalyzer()
    
    def process(
        self,
        image_bgr: np.ndarray,
        slab_width_mm: float,
        slab_height_mm: float,
        reference_lab: List[float],         # [L, a, b] del color de referencia
        delta_e_warning: float = 1.5,
        delta_e_reject:  float = 3.0,
        reference_pattern_gray: Optional[np.ndarray] = None
    ) -> ProcessingResult:
        
        # 1. Corrección de iluminación
        corrected, patch_applied = self.gray_corrector.apply_correction(image_bgr)
        
        # 2. Convertir a Lab
        lab_image = cv2.cvtColor(corrected.astype(np.uint8), cv2.COLOR_BGR2LAB)
        
        # 3. Métricas de color globales
        L = lab_image[:, :, 0].astype(float) / 2.55
        a = lab_image[:, :, 1].astype(float) - 128
        b = lab_image[:, :, 2].astype(float) - 128
        
        ref_L, ref_a, ref_b = reference_lab
        
        delta_map = compute_delta_e_map(lab_image, np.array(reference_lab))
        
        color_metrics = ColorMetrics(
            lab_L_mean=round(float(L.mean()), 3),
            lab_a_mean=round(float(a.mean()), 3),
            lab_b_mean=round(float(b.mean()), 3),
            delta_e_mean=round(float(delta_map.mean()), 4),
            delta_e_max=round(float(delta_map.max()), 4),
            delta_e_std=round(float(delta_map.std()), 4),
            gray_patch_applied=patch_applied
        )
        
        # 4. Análisis de patrón
        gray_img = cv2.cvtColor(corrected.astype(np.uint8), cv2.COLOR_BGR2GRAY)
        pattern_score, pattern_deviation = self.pattern_analyzer.compare_pattern(
            gray_img, reference_pattern_gray
        )
        
        # 5. Detección de defectos
        detector = DefectDetector(slab_width_mm, slab_height_mm)
        defects = detector.detect(corrected, delta_map, delta_e_warning, delta_e_reject)
        
        # 6. Score global y status
        overall_score, status = self._compute_overall(
            color_metrics, defects, pattern_score,
            delta_e_warning, delta_e_reject
        )
        
        # 7. Imagen anotada (para el dashboard)
        annotated = self._annotate_image(corrected, defects, delta_map)
        
        return ProcessingResult(
            color_metrics=color_metrics,
            defects=defects,
            pattern_match_score=pattern_score,
            pattern_deviation=pattern_deviation,
            overall_score=overall_score,
            status=status,
            processed_image=annotated
        )
    
    def _compute_overall(
        self,
        metrics: ColorMetrics,
        defects: List[DetectedDefect],
        pattern_score: float,
        delta_e_warning: float,
        delta_e_reject: float
    ) -> Tuple[float, str]:
        
        high_defects = sum(1 for d in defects if d.severity == "high")
        med_defects  = sum(1 for d in defects if d.severity == "medium")
        
        # Penalizaciones
        score = 100.0
        score -= high_defects * 15
        score -= med_defects  * 5
        score -= max(0, (metrics.delta_e_mean - 1.0) * 10)
        score -= max(0, (1.0 - pattern_score) * 20)
        score = max(0, round(score, 1))
        
        if high_defects > 0 or metrics.delta_e_max > delta_e_reject or pattern_score < 0.5:
            status = "rejected"
        elif med_defects > 0 or metrics.delta_e_mean > delta_e_warning or pattern_score < 0.75:
            status = "warning"
        else:
            status = "passed"
        
        return score, status
    
    def _annotate_image(
        self,
        image: np.ndarray,
        defects: List[DetectedDefect],
        delta_map: np.ndarray
    ) -> np.ndarray:
        """Dibuja bounding boxes y ΔE heatmap sobre la imagen."""
        annotated = image.copy()
        h, w = image.shape[:2]
        
        # Heatmap ΔE superpuesto con transparencia
        de_normalized = np.clip(delta_map / 5.0, 0, 1)
        heatmap = cv2.applyColorMap(
            (de_normalized * 255).astype(np.uint8), cv2.COLORMAP_JET
        )
        annotated = cv2.addWeighted(annotated, 0.7, heatmap, 0.3, 0)
        
        # Bounding boxes por tipo
        colors = {
            "scratch": (0, 0, 255),
            "crack": (0, 0, 200),
            "chip": (0, 165, 255),
            "stain": (255, 0, 255),
            "pore": (255, 255, 0),
            "tonal_deviation": (0, 255, 255),
            "print_error": (255, 0, 0),
            "edge_defect": (128, 0, 128),
        }
        
        for d in defects:
            px = int((d.x_mm / (w or 1)) * w) if w > 0 else 0
            py = int((d.y_mm / (h or 1)) * h) if h > 0 else 0
            pw = int((d.width_mm / 3200) * w) if d.width_mm else 20
            ph = int((d.height_mm / 1440) * h) if d.height_mm else 20
            
            color = colors.get(d.defect_type, (255, 255, 255))
            cv2.rectangle(annotated,
                          (px - pw//2, py - ph//2),
                          (px + pw//2, py + ph//2),
                          color, 2)
            cv2.putText(annotated, d.defect_type[:6],
                        (px - pw//2, py - ph//2 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
        
        return annotated

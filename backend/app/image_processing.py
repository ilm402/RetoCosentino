"""
IMAGE PROCESSING SERVICE — PLACEHOLDER

TODO: Implementar cuando el equipo de sensores y cámaras proporcione imágenes reales.

Este módulo contendrá:
  - Corrección de iluminación con parche gris
  - Cálculo ΔE2000 (diferencia de color CIELab)
  - Detección de defectos físicos (arañazos, grietas, etc.)
  - Análisis de patrón de impresión (beta/veta)

Producción: sustituir la lógica simulada por el SDK de la cámara hiperespectral
            (ej. Specim FX10 SDK o Headwall Photonics API)
"""

from dataclasses import dataclass
from typing import Optional, List, Dict, Any


@dataclass
class MetricasColor:
    """Resultado del análisis de color de una imagen."""
    lab_L_medio: float
    lab_a_medio: float
    lab_b_medio: float
    delta_e_medio: float
    delta_e_maximo: float
    delta_e_desviacion: float
    parche_gris_aplicado: bool


@dataclass
class DefectoDetectado:
    """Defecto individual detectado en la imagen."""
    tipo_defecto: str
    gravedad: str
    confianza: float
    x_mm: float
    y_mm: float
    ancho_mm: float
    alto_mm: float
    area_mm2: float
    delta_e_local: Optional[float]
    descripcion: str


@dataclass
class ResultadoProcesamiento:
    """Resultado completo del procesamiento de una imagen."""
    metricas_color: MetricasColor
    defectos: List[DefectoDetectado]
    puntuacion_global: float
    estado: str  # aprobado | advertencia | rechazado

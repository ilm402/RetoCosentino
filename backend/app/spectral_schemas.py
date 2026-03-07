"""
SCHEMAS ESPECTRALES — Análisis RGB secuencial con Basler acA2
Añadir a schemas.py o importar desde aquí
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class SpectralFingerprintSchema(BaseModel):
    """9 canales espectrales + Lab derivado."""
    r_r: float; r_g: float; r_b: float
    g_r: float; g_g: float; g_b: float
    b_r: float; b_g: float; b_b: float
    lab_L: float
    lab_a: float
    lab_b: float
    tone_hash: str

    class Config:
        from_attributes = True


class PrintDefectSchema(BaseModel):
    zone_row: int
    zone_col: int
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    deviation_score: float = Field(..., ge=0, le=1)
    deviation_type: str    # "color" | "pattern" | "both"
    delta_e_local: float
    description: str


class SpectralAnalysisOut(BaseModel):
    """Respuesta completa del endpoint /analyze/spectral"""

    # Identificación
    slab_id:    str
    camera_id:  str
    created_at: datetime

    # Fingerprint
    fingerprint: SpectralFingerprintSchema

    # Clasificación tonal
    tone_group_id:      str
    tone_group_delta_e: float
    is_new_tone_group:  bool

    # Homogeneidad interna de la plancha
    internal_delta_e_mean:     float
    internal_delta_e_max:      float
    internal_homogeneity_score: float   # 0-100

    # Defectos de impresión
    print_defects:       List[PrintDefectSchema]
    print_quality_score: float   # 0-100
    pattern_match_score: float   # 0-1

    # Resultado global
    status:            str        # passed | warning | rejected
    rejection_reasons: List[str]

    class Config:
        from_attributes = True


class ToneGroupOut(BaseModel):
    """Grupo tonal para el dashboard de clasificación."""
    group_id:    str
    member_count: int
    lab_L: float
    lab_a: float
    lab_b: float
    delta_e_threshold: float


class ToneGroupsResponse(BaseModel):
    total_groups: int
    groups: List[ToneGroupOut]

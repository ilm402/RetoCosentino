"""
SCHEMAS - Validación de entrada/salida de la API (Pydantic v2)
Lo que el frontend recibe y envía.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


# ─── Enums (espejo de los de BD para la API) ───────────────────────────────

class MaterialType(str, Enum):
    SILESTONE = "silestone"
    DEKTON    = "dekton"

class InspectionStatus(str, Enum):
    PENDING  = "pending"
    PASSED   = "passed"
    WARNING  = "warning"
    REJECTED = "rejected"

class DefectType(str, Enum):
    SCRATCH         = "scratch"
    CHIP            = "chip"
    CRACK           = "crack"
    PRINT_ERROR     = "print_error"
    TONAL_DEVIATION = "tonal_deviation"
    STAIN           = "stain"
    PORE            = "pore"
    EDGE_DEFECT     = "edge_defect"

class DefectSeverity(str, Enum):
    LOW    = "low"
    MEDIUM = "medium"
    HIGH   = "high"


# ─── SLAB ──────────────────────────────────────────────────────────────────

class SlabCreate(BaseModel):
    batch_id:      str
    serial_number: str
    material_type: MaterialType
    color_ref:     str
    pattern_ref:   Optional[str] = None
    width_mm:      float = Field(..., gt=0, description="Anchura en mm")
    height_mm:     float = Field(..., gt=0, description="Altura en mm")
    thickness_mm:  float = Field(..., gt=0, description="Espesor en mm")
    weight_kg:     Optional[float] = None

class SlabOut(SlabCreate):
    id:         str
    created_at: datetime

    class Config:
        from_attributes = True


# ─── DEFECTO ───────────────────────────────────────────────────────────────

class DefectOut(BaseModel):
    id:            str
    defect_type:   DefectType
    severity:      DefectSeverity
    confidence:    float = Field(..., ge=0, le=1)

    # Localización en mm sobre la placa
    x_mm:          float
    y_mm:          float
    width_mm:      Optional[float] = None
    height_mm:     Optional[float] = None
    area_mm2:      Optional[float] = None

    # Color
    delta_e_local: Optional[float] = None
    lab_L:         Optional[float] = None
    lab_a:         Optional[float] = None
    lab_b:         Optional[float] = None

    pattern_zone:  Optional[str]  = None
    description:   Optional[str]  = None
    created_at:    datetime

    class Config:
        from_attributes = True


# ─── INSPECCIÓN ────────────────────────────────────────────────────────────

class InspectionCreate(BaseModel):
    """Lo que envía la cámara/sistema al crear una inspección."""
    slab_id:          str
    inspection_type:  str = "entry"
    operator_id:      Optional[str] = None
    camera_id:        str

    # Métricas de color (calculadas por el módulo de procesamiento)
    delta_e_mean:     Optional[float] = None
    delta_e_max:      Optional[float] = None
    delta_e_std:      Optional[float] = None
    lab_L_mean:       Optional[float] = None
    lab_a_mean:       Optional[float] = None
    lab_b_mean:       Optional[float] = None

    # Patrón
    pattern_match_score: Optional[float] = Field(None, ge=0, le=1)
    pattern_deviation:   Optional[dict]  = None

    # Captura
    raw_image_path:       Optional[str]   = None
    processed_image_path: Optional[str]   = None
    gray_patch_applied:   bool            = False
    illumination_lux:     Optional[float] = None
    camera_height_mm:     Optional[float] = None
    capture_metadata:     Optional[dict]  = None

class InspectionOut(BaseModel):
    id:                   str
    slab_id:              str
    inspection_type:      str
    operator_id:          Optional[str]
    camera_id:            str
    status:               InspectionStatus
    overall_score:        Optional[float]

    delta_e_mean:         Optional[float]
    delta_e_max:          Optional[float]
    delta_e_std:          Optional[float]
    lab_L_mean:           Optional[float]
    lab_a_mean:           Optional[float]
    lab_b_mean:           Optional[float]

    pattern_match_score:  Optional[float]
    pattern_deviation:    Optional[dict]

    raw_image_path:       Optional[str]
    processed_image_path: Optional[str]
    gray_patch_applied:   bool
    illumination_lux:     Optional[float]
    camera_height_mm:     Optional[float]
    capture_metadata:     Optional[dict]

    created_at:           datetime
    defects:              List[DefectOut] = []

    class Config:
        from_attributes = True


# ─── COLOR REFERENCE ───────────────────────────────────────────────────────

class ColorReferenceCreate(BaseModel):
    color_ref:        str
    material_type:    MaterialType
    finish:           Optional[str] = None
    lab_L:            float
    lab_a:            float
    lab_b:            float
    delta_e_warning:  float = 1.5
    delta_e_reject:   float = 3.0
    pattern_ref_path: Optional[str] = None

class ColorReferenceOut(ColorReferenceCreate):
    id:         str
    created_at: datetime

    class Config:
        from_attributes = True


# ─── RESPUESTAS COMPUESTAS (para el dashboard) ─────────────────────────────

class SlabWithLatestInspection(BaseModel):
    slab:              SlabOut
    latest_inspection: Optional[InspectionOut] = None

class BatchSummary(BaseModel):
    """Resumen de un lote completo — útil para el dashboard de producción."""
    batch_id:          str
    total_slabs:       int
    passed:            int
    warnings:          int
    rejected:          int
    pending:           int
    avg_delta_e:       Optional[float]
    avg_quality_score: Optional[float]
    most_common_defect: Optional[str]

class DefectCreate(BaseModel):
    """Para insertar defectos individuales desde el procesador de imagen."""
    inspection_id: str
    defect_type:   DefectType
    severity:      DefectSeverity
    confidence:    float = Field(..., ge=0, le=1)
    x_mm:          float
    y_mm:          float
    width_mm:      Optional[float] = None
    height_mm:     Optional[float] = None
    area_mm2:      Optional[float] = None
    delta_e_local: Optional[float] = None
    lab_L:         Optional[float] = None
    lab_a:         Optional[float] = None
    lab_b:         Optional[float] = None
    pattern_zone:  Optional[str]   = None
    description:   Optional[str]   = None

"""
SCHEMAS — Validación de entrada/salida de la API (Pydantic v2)
Importa los enums directamente de database.py para no duplicarlos.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

from app.database import (
    TipoMaterial, EstadoInspeccion, TipoDefecto, GravedadDefecto
)


# ─── PLACA ──────────────────────────────────────────────────────────────

class PlacaCrear(BaseModel):
    lote_id:          str
    numero_serie:     str
    tipo_material:    TipoMaterial
    referencia_color: str
    ancho_mm:         float = Field(..., gt=0, description="Anchura en mm")
    alto_mm:          float = Field(..., gt=0, description="Altura en mm")
    espesor_mm:       float = Field(..., gt=0, description="Espesor en mm")
    peso_kg:          Optional[float] = None


class PlacaOut(PlacaCrear):
    id:        str
    creado_en: datetime

    class Config:
        from_attributes = True


# ─── DEFECTO ────────────────────────────────────────────────────────────

class DefectoCrear(BaseModel):
    inspeccion_id: str
    tipo_defecto:  TipoDefecto
    gravedad:      GravedadDefecto
    confianza:     float = Field(..., ge=0, le=1)
    x_mm:          float
    y_mm:          float
    ancho_mm:      Optional[float] = None
    alto_mm:       Optional[float] = None
    area_mm2:      Optional[float] = None
    delta_e_local: Optional[float] = None
    descripcion:   Optional[str]   = None


class DefectoOut(BaseModel):
    id:            str
    tipo_defecto:  TipoDefecto
    gravedad:      GravedadDefecto
    confianza:     float
    x_mm:          float
    y_mm:          float
    ancho_mm:      Optional[float] = None
    alto_mm:       Optional[float] = None
    area_mm2:      Optional[float] = None
    delta_e_local: Optional[float] = None
    descripcion:   Optional[str]   = None
    creado_en:     datetime

    class Config:
        from_attributes = True


# ─── INSPECCIÓN ─────────────────────────────────────────────────────────

class InspeccionCrear(BaseModel):
    placa_id:          str
    tipo_inspeccion:   str = "entrada"
    operario_id:       Optional[str] = None
    camara_id:         Optional[str] = None
    delta_e_medio:     Optional[float] = None
    delta_e_maximo:    Optional[float] = None
    delta_e_desviacion: Optional[float] = None
    lab_L_medio:       Optional[float] = None
    lab_a_medio:       Optional[float] = None
    lab_b_medio:       Optional[float] = None
    parche_gris_aplicado: bool = False


class InspeccionOut(BaseModel):
    id:                    str
    placa_id:              str
    tipo_inspeccion:       str
    operario_id:           Optional[str]
    camara_id:             Optional[str]
    estado:                EstadoInspeccion
    puntuacion_global:     Optional[float]
    delta_e_medio:         Optional[float]
    delta_e_maximo:        Optional[float]
    delta_e_desviacion:    Optional[float]
    lab_L_medio:           Optional[float]
    lab_a_medio:           Optional[float]
    lab_b_medio:           Optional[float]
    ruta_imagen_procesada: Optional[str]
    parche_gris_aplicado:  bool
    creado_en:             datetime
    defectos:              List[DefectoOut] = []

    class Config:
        from_attributes = True


# ─── REFERENCIA DE COLOR ────────────────────────────────────────────────

class ReferenciaColorCrear(BaseModel):
    referencia_color:    str
    tipo_material:       TipoMaterial
    acabado:             Optional[str] = None
    lab_L:               float
    lab_a:               float
    lab_b:               float
    delta_e_advertencia: float = 1.5
    delta_e_rechazo:     float = 3.0


class ReferenciaColorOut(ReferenciaColorCrear):
    id:        str
    creado_en: datetime

    class Config:
        from_attributes = True


# ─── RESPUESTAS COMPUESTAS (Dashboard) ──────────────────────────────────

class PlacaConUltimaInspeccion(BaseModel):
    placa:              PlacaOut
    ultima_inspeccion:  Optional[InspeccionOut] = None


class ResumenLote(BaseModel):
    lote_id:              str
    total_placas:         int
    aprobadas:            int
    advertencias:         int
    rechazadas:           int
    pendientes:           int
    delta_e_medio_lote:   Optional[float]
    puntuacion_media:     Optional[float]
    defecto_mas_comun:    Optional[str]

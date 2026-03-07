"""
SCHEMAS — Validación de entrada/salida de la API (Pydantic v2)
Alineado al modelo de datos del frontend v0.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

from app.database import TipoMaterial, EstadoPlaca, TipoDefecto


# ─── DEFECTO ────────────────────────────────────────────────────────────

class CoordenadaDefecto(BaseModel):
    x: float
    y: float
    width: float = Field(..., alias="ancho", gt=0)
    height: float = Field(..., alias="alto", gt=0)

    class Config:
        populate_by_name = True


class DefectoCrear(BaseModel):
    type: TipoDefecto = Field(..., alias="tipo_defecto")
    coordinates: CoordenadaDefecto = Field(..., alias="coordenadas")
    area: float = Field(..., gt=0)

    class Config:
        populate_by_name = True


class DefectoOut(BaseModel):
    type: TipoDefecto
    coordinates: CoordenadaDefecto
    area: float

    class Config:
        from_attributes = True


# ─── PLACA ──────────────────────────────────────────────────────────────

class PlacaCrear(BaseModel):
    type: TipoMaterial = Field(..., alias="tipo")
    name: Optional[str] = Field(None, alias="nombre")
    lot: str = Field(..., alias="lote")
    tone: str = Field(..., alias="tono")
    status: EstadoPlaca = Field(EstadoPlaca.OK, alias="estado")
    size: str = Field(..., alias="tamano")
    thickness: float = Field(..., gt=0, alias="espesor")
    imageUrl: Optional[str] = Field(None, alias="url_imagen")
    defects: Optional[List[DefectoCrear]] = Field(None, alias="defectos")

    class Config:
        populate_by_name = True


class PlacaOut(BaseModel):
    """Formato de salida compatible 1:1 con el tipo Slab del frontend."""
    id: str
    type: str
    imageUrl: str
    name: Optional[str] = None
    lot: str
    tone: str
    date: str
    time: str
    status: str
    size: str
    thickness: float
    defects: Optional[List[DefectoOut]] = None

    class Config:
        from_attributes = True

"""
MODELOS DE BASE DE DATOS — Cosentino Quality Vision System
Conexión: PostgreSQL en Supabase
"""

from sqlalchemy import (
    create_engine, Column, String, Float,
    DateTime, Enum, ForeignKey, Boolean, Text
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime, timezone
import uuid
import enum
import os
from pathlib import Path
from dotenv import load_dotenv

# Cargar .env desde la carpeta backend/ (un nivel arriba de app/)
_backend_dir = Path(__file__).resolve().parent.parent
load_dotenv(_backend_dir / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("Falta la variable DATABASE_URL en el archivo .env")

# Supabase a veces devuelve postgres:// en lugar de postgresql://
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    connect_args={"sslmode": "require"},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─── ENUMS (en español para operarios) ──────────────────────────────────

class TipoMaterial(str, enum.Enum):
    SILESTONE = "silestone"
    DEKTON = "dekton"


class EstadoInspeccion(str, enum.Enum):
    PENDIENTE  = "pendiente"
    APROBADO   = "aprobado"
    ADVERTENCIA = "advertencia"
    RECHAZADO  = "rechazado"


class TipoDefecto(str, enum.Enum):
    ARAÑAZO          = "arañazo"
    DESCONCHADO      = "desconchado"
    GRIETA           = "grieta"
    ERROR_IMPRESION  = "error_impresion"
    DESVIACION_TONAL = "desviacion_tonal"
    MANCHA           = "mancha"
    PORO             = "poro"
    DEFECTO_BORDE    = "defecto_borde"


class GravedadDefecto(str, enum.Enum):
    BAJA  = "baja"
    MEDIA = "media"
    ALTA  = "alta"


# ─── TABLA: PLACAS ──────────────────────────────────────────────────────

class Placa(Base):
    __tablename__ = "placas"

    id             = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    lote_id        = Column(String, nullable=False, index=True)
    numero_serie   = Column(String, unique=True, nullable=False)
    tipo_material  = Column(Enum(TipoMaterial), nullable=False)
    referencia_color = Column(String, nullable=False)
    ancho_mm       = Column(Float, nullable=False)
    alto_mm        = Column(Float, nullable=False)
    espesor_mm     = Column(Float, nullable=False)
    peso_kg        = Column(Float, nullable=True)
    creado_en      = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    inspecciones   = relationship("Inspeccion", back_populates="placa")


# ─── TABLA: INSPECCIONES ────────────────────────────────────────────────

class Inspeccion(Base):
    __tablename__ = "inspecciones"

    id                    = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    placa_id              = Column(String, ForeignKey("placas.id"), nullable=False, index=True)
    tipo_inspeccion       = Column(String, default="entrada")
    operario_id           = Column(String, nullable=True)
    camara_id             = Column(String, nullable=True)
    estado                = Column(Enum(EstadoInspeccion), default=EstadoInspeccion.PENDIENTE)
    puntuacion_global     = Column(Float, nullable=True)
    delta_e_medio         = Column(Float, nullable=True)
    delta_e_maximo        = Column(Float, nullable=True)
    delta_e_desviacion    = Column(Float, nullable=True)
    lab_L_medio           = Column(Float, nullable=True)
    lab_a_medio           = Column(Float, nullable=True)
    lab_b_medio           = Column(Float, nullable=True)
    ruta_imagen_procesada = Column(String, nullable=True)
    parche_gris_aplicado  = Column(Boolean, default=False)
    creado_en             = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    placa    = relationship("Placa", back_populates="inspecciones")
    defectos = relationship("Defecto", back_populates="inspeccion")


# ─── TABLA: DEFECTOS ────────────────────────────────────────────────────

class Defecto(Base):
    __tablename__ = "defectos"

    id              = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    inspeccion_id   = Column(String, ForeignKey("inspecciones.id"), nullable=False, index=True)
    tipo_defecto    = Column(Enum(TipoDefecto), nullable=False)
    gravedad        = Column(Enum(GravedadDefecto), nullable=False)
    confianza       = Column(Float, nullable=False)
    x_mm            = Column(Float, nullable=False)
    y_mm            = Column(Float, nullable=False)
    ancho_mm        = Column(Float, nullable=True)
    alto_mm         = Column(Float, nullable=True)
    area_mm2        = Column(Float, nullable=True)
    delta_e_local   = Column(Float, nullable=True)
    descripcion     = Column(Text, nullable=True)
    creado_en       = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    inspeccion      = relationship("Inspeccion", back_populates="defectos")


# ─── TABLA: REFERENCIAS DE COLOR ────────────────────────────────────────

class ReferenciaColor(Base):
    __tablename__ = "referencias_color"

    id               = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    referencia_color = Column(String, unique=True, nullable=False)
    tipo_material    = Column(Enum(TipoMaterial), nullable=False)
    acabado          = Column(String, nullable=True)
    lab_L            = Column(Float, nullable=False)
    lab_a            = Column(Float, nullable=False)
    lab_b            = Column(Float, nullable=False)
    delta_e_advertencia = Column(Float, default=1.5)
    delta_e_rechazo     = Column(Float, default=3.0)
    creado_en        = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ─── UTILIDADES ─────────────────────────────────────────────────────────

def crear_tablas():
    Base.metadata.create_all(bind=engine)


def borrar_tablas():
    Base.metadata.drop_all(bind=engine)

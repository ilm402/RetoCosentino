"""
MODELOS DE BASE DE DATOS — Cosentino Quality Vision System
Conexión: PostgreSQL en Supabase
Esquema alineado al frontend v0
"""

from sqlalchemy import (
    create_engine, Column, String, Float,
    DateTime, Enum, ForeignKey, Text
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime, timezone
import uuid
import enum
import os
from pathlib import Path
from dotenv import load_dotenv

# Cargar .env desde backend/
_backend_dir = Path(__file__).resolve().parent.parent
load_dotenv(_backend_dir / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("Falta la variable DATABASE_URL en el archivo .env")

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


# ─── ENUMS ──────────────────────────────────────────────────────────────

class TipoMaterial(str, enum.Enum):
    SILESTONE = "silestone"
    DEKTON = "dekton"


class EstadoPlaca(str, enum.Enum):
    OK = "ok"
    DEFECTUOSA = "defectuosa"


class TipoDefecto(str, enum.Enum):
    SUPERFICIE = "superficie"
    PATRON = "patron"
    ESTRUCTURAL = "estructural"
    GEOMETRICO = "geometrico"


# ─── TABLA: PLACAS ──────────────────────────────────────────────────────

class Placa(Base):
    __tablename__ = "placas"

    id            = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tipo          = Column(Enum(TipoMaterial), nullable=False)
    nombre        = Column(String, nullable=True)          # ej. "Kedar", "Nebu"
    lote          = Column(String, nullable=False)
    tono          = Column(String, nullable=False)          # "1" a "10"
    estado        = Column(Enum(EstadoPlaca), default=EstadoPlaca.OK)
    tamano        = Column(String, nullable=False)          # "320x140", "320x80", "120x140"
    espesor       = Column(Float, nullable=False)           # mm
    url_imagen    = Column(Text, nullable=True)             # URL completa de la imagen
    fecha         = Column(String, nullable=True)           # "06/03/2026" formato español
    hora          = Column(String, nullable=True)           # "08:10"
    creado_en     = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    defectos      = relationship("Defecto", back_populates="placa", cascade="all, delete-orphan")


# ─── TABLA: DEFECTOS ────────────────────────────────────────────────────

class Defecto(Base):
    __tablename__ = "defectos"

    id            = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    placa_id      = Column(String, ForeignKey("placas.id"), nullable=False, index=True)
    tipo_defecto  = Column(Enum(TipoDefecto), nullable=False)
    x             = Column(Float, nullable=False)           # cm
    y             = Column(Float, nullable=False)           # cm
    ancho         = Column(Float, nullable=False)           # cm
    alto          = Column(Float, nullable=False)           # cm
    area          = Column(Float, nullable=False)           # cm²
    creado_en     = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    placa         = relationship("Placa", back_populates="defectos")


# ─── TABLA: CATALOGO (COLORES/MODELOS) ──────────────────────────────────

class MaterialColor(Base):
    __tablename__ = "material_colors"

    id            = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tipo          = Column(Enum(TipoMaterial), nullable=False)
    nombre        = Column(String, nullable=False)          # ej. "Kedar"
    url_imagen    = Column(Text, nullable=False)
    creado_en     = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ─── UTILIDADES ─────────────────────────────────────────────────────────

def crear_tablas():
    Base.metadata.create_all(bind=engine)


def borrar_tablas():
    Base.metadata.drop_all(bind=engine)

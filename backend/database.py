"""
DATABASE MODELS - Cosentino Quality Vision System
Demo: SQLite | Producción recomendada: PostgreSQL 15+ con TimescaleDB para series temporales
"""

from sqlalchemy import (
    create_engine, Column, String, Float, Integer,
    DateTime, JSON, Enum, ForeignKey, Boolean, Text
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import uuid
import enum
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./cosentino_quality.db")

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

if "sqlite" in DATABASE_URL:
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─────────────────────────────────────────────
# ENUMS
# ─────────────────────────────────────────────

class MaterialType(str, enum.Enum):
    SILESTONE = "silestone"
    DEKTON = "dekton"

class InspectionStatus(str, enum.Enum):
    PENDING   = "pending"
    PASSED    = "passed"
    WARNING   = "warning"   # diferencia leve de tono
    REJECTED  = "rejected"  # defecto grave o patrón incorrecto

class DefectType(str, enum.Enum):
    SCRATCH         = "scratch"          # arañazo
    CHIP            = "chip"             # desconchado
    CRACK           = "crack"            # fisura
    PRINT_ERROR     = "print_error"      # error en el patrón impreso (beta)
    TONAL_DEVIATION = "tonal_deviation"  # desviación de color (ΔE > umbral)
    STAIN           = "stain"            # mancha
    PORE            = "pore"             # poro abierto
    EDGE_DEFECT     = "edge_defect"      # defecto en canto

class DefectSeverity(str, enum.Enum):
    LOW      = "low"      # estético menor
    MEDIUM   = "medium"   # visible en condiciones normales
    HIGH     = "high"     # inaceptable para cliente final


# ─────────────────────────────────────────────
# TABLA: PLACAS (slab)
# ─────────────────────────────────────────────

class Slab(Base):
    """
    Representa una tabla/placa individual de Silestone o Dekton.
    Identificada desde que entra al taller, antes de cualquier corte.
    """
    __tablename__ = "slabs"

    id             = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Identificación
    batch_id       = Column(String, nullable=False, index=True)   # lote de producción
    serial_number  = Column(String, unique=True, nullable=False)   # p.ej. DKT-2026-003-0042
    material_type  = Column(Enum(MaterialType), nullable=False)
    color_ref      = Column(String, nullable=False)                # ref catálogo: "ET-Khali White"
    pattern_ref    = Column(String, nullable=True)                 # ref patrón beta esperado
    
    # Dimensiones (mm) — formato real Cosentino
    width_mm       = Column(Float, nullable=False)   # ej. 3200
    height_mm      = Column(Float, nullable=False)   # ej. 1440 (Dekton) / 1590 (Silestone)
    thickness_mm   = Column(Float, nullable=False)   # 8, 12, 20, 30
    weight_kg      = Column(Float, nullable=True)
    
    # Timestamps
    created_at     = Column(DateTime, default=datetime.utcnow)
    
    # Relaciones
    inspections    = relationship("Inspection", back_populates="slab")


# ─────────────────────────────────────────────
# TABLA: INSPECCIONES
# ─────────────────────────────────────────────

class Inspection(Base):
    """
    Cada pasada de la cámara hiperespectral sobre una placa.
    Una placa puede tener múltiples inspecciones (entrada, post-corte, reclamación).
    """
    __tablename__ = "inspections"

    id                  = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    slab_id             = Column(String, ForeignKey("slabs.id"), nullable=False, index=True)
    
    # Contexto de la inspección
    inspection_type     = Column(String, default="entry")   # entry | post_cut | claim | manual
    operator_id         = Column(String, nullable=True)      # quien inicia la inspección manual
    camera_id           = Column(String, nullable=False)     # ID de la cámara hiperespectral
    
    # Resultado global
    status              = Column(Enum(InspectionStatus), default=InspectionStatus.PENDING)
    overall_score       = Column(Float, nullable=True)       # 0-100, score de calidad global
    
    # Color — métricas espectrales normalizadas (post parche gris)
    # ΔE2000: diferencia de color perceptual. <1 imperceptible, 1-3 leve, >3 notable
    delta_e_mean        = Column(Float, nullable=True)   # ΔE medio respecto al color de referencia
    delta_e_max         = Column(Float, nullable=True)   # ΔE máximo detectado
    delta_e_std         = Column(Float, nullable=True)   # desviación estándar (homogeneidad)
    
    # Color Lab (D65 iluminante estándar, post-corrección)
    lab_L_mean          = Column(Float, nullable=True)   # luminosidad media
    lab_a_mean          = Column(Float, nullable=True)   # eje verde-rojo
    lab_b_mean          = Column(Float, nullable=True)   # eje azul-amarillo
    
    # Patrón de impresión (beta)
    pattern_match_score = Column(Float, nullable=True)   # 0-1, similitud con patrón de referencia
    pattern_deviation   = Column(JSON, nullable=True)    # zonas con desviación del patrón
    
    # Imagen
    raw_image_path      = Column(String, nullable=True)       # path imagen hiperespectral raw
    processed_image_path= Column(String, nullable=True)       # path imagen con anotaciones
    gray_patch_applied  = Column(Boolean, default=False)      # si se aplicó corrección parche gris
    
    # Metadatos de captura
    illumination_lux    = Column(Float, nullable=True)        # luxes en el momento de captura
    camera_height_mm    = Column(Float, nullable=True)        # altura de la cámara sobre la placa
    capture_metadata    = Column(JSON, nullable=True)         # resto de metadatos del sensor
    
    created_at          = Column(DateTime, default=datetime.utcnow)
    
    # Relaciones
    slab                = relationship("Slab", back_populates="inspections")
    defects             = relationship("Defect", back_populates="inspection")


# ─────────────────────────────────────────────
# TABLA: DEFECTOS
# ─────────────────────────────────────────────

class Defect(Base):
    """
    Cada defecto individual detectado en una inspección, con su localización exacta.
    Coordenadas en mm desde la esquina superior izquierda de la placa.
    """
    __tablename__ = "defects"

    id                 = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    inspection_id      = Column(String, ForeignKey("inspections.id"), nullable=False, index=True)
    
    # Tipo y severidad
    defect_type        = Column(Enum(DefectType), nullable=False)
    severity           = Column(Enum(DefectSeverity), nullable=False)
    confidence         = Column(Float, nullable=False)   # 0-1, confianza del modelo
    
    # Localización (mm sobre la placa)
    x_mm               = Column(Float, nullable=False)   # centro del defecto
    y_mm               = Column(Float, nullable=False)
    width_mm           = Column(Float, nullable=True)    # bounding box
    height_mm          = Column(Float, nullable=True)
    area_mm2           = Column(Float, nullable=True)    # área afectada
    
    # Color en el punto del defecto (útil para tonal_deviation)
    delta_e_local      = Column(Float, nullable=True)    # ΔE en este punto concreto
    lab_L              = Column(Float, nullable=True)
    lab_a              = Column(Float, nullable=True)
    lab_b              = Column(Float, nullable=True)
    
    # Para defectos de patrón
    pattern_zone       = Column(String, nullable=True)   # zona del patrón afectada
    
    description        = Column(Text, nullable=True)     # descripción libre generada por el sistema
    created_at         = Column(DateTime, default=datetime.utcnow)
    
    inspection         = relationship("Inspection", back_populates="defects")


# ─────────────────────────────────────────────
# TABLA: REFERENCIAS DE COLOR (ground truth)
# ─────────────────────────────────────────────

class ColorReference(Base):
    """
    Color de referencia certificado por Cosentino para cada color/acabado del catálogo.
    Es el ground truth contra el que se compara cada inspección.
    """
    __tablename__ = "color_references"

    id              = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    color_ref       = Column(String, unique=True, nullable=False)   # mismo código que Slab.color_ref
    material_type   = Column(Enum(MaterialType), nullable=False)
    finish          = Column(String, nullable=True)   # polished, suede, volcanic...
    
    # Valores Lab certificados (D65, 10° observador estándar CIE)
    lab_L           = Column(Float, nullable=False)
    lab_a           = Column(Float, nullable=False)
    lab_b           = Column(Float, nullable=False)
    
    # Tolerancias admitidas (ΔE2000)
    delta_e_warning  = Column(Float, default=1.5)   # por encima → WARNING
    delta_e_reject   = Column(Float, default=3.0)   # por encima → REJECTED
    
    pattern_ref_path = Column(String, nullable=True)   # imagen de referencia del patrón
    created_at       = Column(DateTime, default=datetime.utcnow)


def create_tables():
    Base.metadata.create_all(bind=engine)

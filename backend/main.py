"""
COSENTINO QUALITY VISION SYSTEM — API PRINCIPAL
FastAPI backend para el sistema integrado Reto 5 + Reto 6

Endpoints:
  /slabs          → gestión de placas
  /inspections    → inspecciones e ingesta de imágenes
  /defects        → consulta de defectos
  /references     → referencias de color del catálogo
  /dashboard      → métricas agregadas para el frontend
  /analyze        → pipeline completo (imagen → resultado)
"""

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import numpy as np
import cv2
import json
import uuid
from datetime import datetime

from database import (
    create_tables, get_db,
    Slab, Inspection, Defect, ColorReference,
    InspectionStatus, DefectType, DefectSeverity, MaterialType
)
from schemas import (
    SlabCreate, SlabOut, SlabWithLatestInspection,
    InspectionCreate, InspectionOut,
    DefectCreate, DefectOut,
    ColorReferenceCreate, ColorReferenceOut,
    BatchSummary
)
from image_processing import ImageProcessor

# ─── App ───────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Cosentino Quality Vision System",
    description="API para el sistema de inspección hiperespectral de placas Silestone y Dekton",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # En producción: ["https://tu-frontend.vercel.app"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

processor = ImageProcessor()


@app.on_event("startup")
def startup():
    create_tables()
    _seed_demo_data()


@app.get("/", tags=["General"])
def read_root():
    """Endpoint raíz para confirmar que la API funciona."""
    return {"status": "ok", "message": "Cosentino Quality Vision System API is running", "docs_url": "/docs"}


# ─────────────────────────────────────────────
# SLABS — Placas
# ─────────────────────────────────────────────

@app.post("/slabs", response_model=SlabOut, tags=["Slabs"])
def create_slab(slab: SlabCreate, db: Session = Depends(get_db)):
    """Registra una nueva placa en el sistema. Se llama cuando entra al taller."""
    db_slab = Slab(**slab.model_dump())
    db.add(db_slab)
    db.commit()
    db.refresh(db_slab)
    return db_slab


@app.get("/slabs", response_model=List[SlabOut], tags=["Slabs"])
def list_slabs(
    batch_id: Optional[str] = None,
    material_type: Optional[str] = None,
    skip: int = 0, limit: int = 50,
    db: Session = Depends(get_db)
):
    """Lista placas con filtros opcionales."""
    query = db.query(Slab)
    if batch_id:
        query = query.filter(Slab.batch_id == batch_id)
    if material_type:
        query = query.filter(Slab.material_type == material_type)
    return query.offset(skip).limit(limit).all()


@app.get("/slabs/{slab_id}", response_model=SlabWithLatestInspection, tags=["Slabs"])
def get_slab(slab_id: str, db: Session = Depends(get_db)):
    """Devuelve una placa con su última inspección."""
    slab = db.query(Slab).filter(Slab.id == slab_id).first()
    if not slab:
        raise HTTPException(404, "Placa no encontrada")
    
    latest = (
        db.query(Inspection)
        .filter(Inspection.slab_id == slab_id)
        .order_by(Inspection.created_at.desc())
        .first()
    )
    
    return {"slab": slab, "latest_inspection": latest}


# ─────────────────────────────────────────────
# INSPECCIONES
# ─────────────────────────────────────────────

@app.post("/inspections", response_model=InspectionOut, tags=["Inspections"])
def create_inspection(data: InspectionCreate, db: Session = Depends(get_db)):
    """
    Crea una inspección con métricas ya calculadas.
    Útil cuando la cámara envía los datos procesados directamente.
    """
    slab = db.query(Slab).filter(Slab.id == data.slab_id).first()
    if not slab:
        raise HTTPException(404, "Placa no encontrada")
    
    # Determinar status automáticamente si hay métricas
    status = _compute_status(data, db)
    overall_score = _compute_score(data)
    
    inspection = Inspection(
        **data.model_dump(),
        status=status,
        overall_score=overall_score
    )
    db.add(inspection)
    db.commit()
    db.refresh(inspection)
    return inspection


@app.get("/inspections/{inspection_id}", response_model=InspectionOut, tags=["Inspections"])
def get_inspection(inspection_id: str, db: Session = Depends(get_db)):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(404, "Inspección no encontrada")
    return insp


@app.get("/slabs/{slab_id}/inspections", response_model=List[InspectionOut], tags=["Inspections"])
def get_slab_inspections(slab_id: str, db: Session = Depends(get_db)):
    """Historial completo de inspecciones de una placa."""
    return (
        db.query(Inspection)
        .filter(Inspection.slab_id == slab_id)
        .order_by(Inspection.created_at.desc())
        .all()
    )


# ─────────────────────────────────────────────
# ANALYZE — Pipeline completo con imagen
# ─────────────────────────────────────────────

@app.post("/analyze", response_model=InspectionOut, tags=["Analysis"])
async def analyze_image(
    slab_id:         str = Form(...),
    camera_id:       str = Form(...),
    inspection_type: str = Form("entry"),
    operator_id:     Optional[str] = Form(None),
    image:           UploadFile = File(...),
    db:              Session = Depends(get_db)
):
    """
    Pipeline completo: recibe imagen de la cámara hiperespectral,
    la procesa y guarda el resultado como inspección.
    
    Este es el endpoint principal que llama la cámara automáticamente
    o el operario desde la app al hacer una inspección manual.
    """
    slab = db.query(Slab).filter(Slab.id == slab_id).first()
    if not slab:
        raise HTTPException(404, "Placa no encontrada")
    
    # Leer imagen
    contents = await image.read()
    nparr = np.frombuffer(contents, np.uint8)
    img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img_bgr is None:
        raise HTTPException(400, "No se pudo decodificar la imagen")
    
    # Obtener referencia de color
    ref = db.query(ColorReference).filter(
        ColorReference.color_ref == slab.color_ref
    ).first()
    
    reference_lab = [ref.lab_L, ref.lab_a, ref.lab_b] if ref else [50.0, 0.0, 0.0]
    delta_e_warning = ref.delta_e_warning if ref else 1.5
    delta_e_reject  = ref.delta_e_reject  if ref else 3.0
    
    # Procesar
    result = processor.process(
        image_bgr=img_bgr,
        slab_width_mm=slab.width_mm,
        slab_height_mm=slab.height_mm,
        reference_lab=reference_lab,
        delta_e_warning=delta_e_warning,
        delta_e_reject=delta_e_reject
    )
    
    # Guardar imagen procesada
    import os
    os.makedirs("../data/processed_images", exist_ok=True)
    processed_path = f"../data/processed_images/processed_{slab_id}_{uuid.uuid4().hex[:8]}.jpg"
    if result.processed_image is not None:
        cv2.imwrite(processed_path, result.processed_image)
    
    # Crear inspección
    inspection = Inspection(
        slab_id=slab_id,
        inspection_type=inspection_type,
        operator_id=operator_id,
        camera_id=camera_id,
        status=result.status,
        overall_score=result.overall_score,
        delta_e_mean=result.color_metrics.delta_e_mean,
        delta_e_max=result.color_metrics.delta_e_max,
        delta_e_std=result.color_metrics.delta_e_std,
        lab_L_mean=result.color_metrics.lab_L_mean,
        lab_a_mean=result.color_metrics.lab_a_mean,
        lab_b_mean=result.color_metrics.lab_b_mean,
        pattern_match_score=result.pattern_match_score,
        pattern_deviation=result.pattern_deviation,
        processed_image_path=processed_path,
        gray_patch_applied=result.color_metrics.gray_patch_applied,
    )
    db.add(inspection)
    db.flush()
    
    # Guardar defectos
    for d in result.defects:
        defect = Defect(
            inspection_id=inspection.id,
            defect_type=d.defect_type,
            severity=d.severity,
            confidence=d.confidence,
            x_mm=d.x_mm, y_mm=d.y_mm,
            width_mm=d.width_mm, height_mm=d.height_mm,
            area_mm2=d.area_mm2,
            delta_e_local=d.delta_e_local,
            lab_L=d.lab_L, lab_a=d.lab_a, lab_b=d.lab_b,
            pattern_zone=d.pattern_zone,
            description=d.description
        )
        db.add(defect)
    
    db.commit()
    db.refresh(inspection)
    return inspection


# ─────────────────────────────────────────────
# DEFECTOS
# ─────────────────────────────────────────────

@app.post("/defects", response_model=DefectOut, tags=["Defects"])
def add_defect(defect: DefectCreate, db: Session = Depends(get_db)):
    """Añade un defecto manualmente (para corrección del operario)."""
    db_defect = Defect(**defect.model_dump())
    db.add(db_defect)
    db.commit()
    db.refresh(db_defect)
    return db_defect


@app.get("/inspections/{inspection_id}/defects", response_model=List[DefectOut], tags=["Defects"])
def get_defects(
    inspection_id: str,
    defect_type: Optional[str] = None,
    severity: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Lista defectos de una inspección con filtros opcionales."""
    query = db.query(Defect).filter(Defect.inspection_id == inspection_id)
    if defect_type:
        query = query.filter(Defect.defect_type == defect_type)
    if severity:
        query = query.filter(Defect.severity == severity)
    return query.all()


# ─────────────────────────────────────────────
# REFERENCIAS DE COLOR
# ─────────────────────────────────────────────

@app.post("/references", response_model=ColorReferenceOut, tags=["References"])
def create_reference(ref: ColorReferenceCreate, db: Session = Depends(get_db)):
    """Registra un color de referencia del catálogo Cosentino."""
    db_ref = ColorReference(**ref.model_dump())
    db.add(db_ref)
    db.commit()
    db.refresh(db_ref)
    return db_ref


@app.get("/references", response_model=List[ColorReferenceOut], tags=["References"])
def list_references(db: Session = Depends(get_db)):
    return db.query(ColorReference).all()


# ─────────────────────────────────────────────
# DASHBOARD — Métricas agregadas
# ─────────────────────────────────────────────

@app.get("/dashboard/batch/{batch_id}", response_model=BatchSummary, tags=["Dashboard"])
def batch_summary(batch_id: str, db: Session = Depends(get_db)):
    """Resumen de calidad de un lote completo. Endpoint principal del dashboard."""
    slabs = db.query(Slab).filter(Slab.batch_id == batch_id).all()
    if not slabs:
        raise HTTPException(404, "Lote no encontrado")
    
    slab_ids = [s.id for s in slabs]
    
    # Última inspección de cada placa
    status_counts = {"passed": 0, "warning": 0, "rejected": 0, "pending": 0}
    delta_e_values = []
    score_values = []
    defect_type_counts: dict = {}
    
    for slab_id in slab_ids:
        insp = (
            db.query(Inspection)
            .filter(Inspection.slab_id == slab_id)
            .order_by(Inspection.created_at.desc())
            .first()
        )
        if insp:
            status_counts[insp.status] += 1
            if insp.delta_e_mean:
                delta_e_values.append(insp.delta_e_mean)
            if insp.overall_score:
                score_values.append(insp.overall_score)
            
            for defect in insp.defects:
                defect_type_counts[defect.defect_type] = \
                    defect_type_counts.get(defect.defect_type, 0) + 1
        else:
            status_counts["pending"] += 1
    
    most_common = max(defect_type_counts, key=defect_type_counts.get) \
                  if defect_type_counts else None
    
    return BatchSummary(
        batch_id=batch_id,
        total_slabs=len(slabs),
        passed=status_counts["passed"],
        warnings=status_counts["warning"],
        rejected=status_counts["rejected"],
        pending=status_counts["pending"],
        avg_delta_e=round(sum(delta_e_values)/len(delta_e_values), 3) if delta_e_values else None,
        avg_quality_score=round(sum(score_values)/len(score_values), 1) if score_values else None,
        most_common_defect=most_common
    )


@app.get("/dashboard/stats", tags=["Dashboard"])
def global_stats(db: Session = Depends(get_db)):
    """Estadísticas globales para la pantalla principal del dashboard."""
    total_slabs = db.query(Slab).count()
    total_inspections = db.query(Inspection).count()
    
    passed  = db.query(Inspection).filter(Inspection.status == "passed").count()
    warning = db.query(Inspection).filter(Inspection.status == "warning").count()
    rejected = db.query(Inspection).filter(Inspection.status == "rejected").count()
    
    total_defects = db.query(Defect).count()
    
    return {
        "total_slabs": total_slabs,
        "total_inspections": total_inspections,
        "status_distribution": {
            "passed": passed,
            "warning": warning,
            "rejected": rejected
        },
        "total_defects": total_defects,
        "pass_rate": round(passed / total_inspections * 100, 1) if total_inspections else 0
    }


@app.get("/dashboard/recent", tags=["Dashboard"])
def recent_inspections(limit: int = 10, db: Session = Depends(get_db)):
    """Últimas inspecciones para el feed en tiempo real del dashboard."""
    inspections = (
        db.query(Inspection)
        .order_by(Inspection.created_at.desc())
        .limit(limit)
        .all()
    )
    
    result = []
    for insp in inspections:
        slab = db.query(Slab).filter(Slab.id == insp.slab_id).first()
        result.append({
            "inspection_id": insp.id,
            "slab_serial":   slab.serial_number if slab else "N/A",
            "color_ref":     slab.color_ref if slab else "N/A",
            "material":      slab.material_type if slab else "N/A",
            "status":        insp.status,
            "overall_score": insp.overall_score,
            "delta_e_mean":  insp.delta_e_mean,
            "defect_count":  len(insp.defects),
            "created_at":    insp.created_at.isoformat()
        })
    
    return result


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def _compute_status(data: InspectionCreate, db: Session) -> str:
    if data.delta_e_mean is None:
        return InspectionStatus.PENDING
    
    slab = db.query(Slab).filter(Slab.id == data.slab_id).first()
    ref = db.query(ColorReference).filter(
        ColorReference.color_ref == slab.color_ref
    ).first() if slab else None
    
    w = ref.delta_e_warning if ref else 1.5
    r = ref.delta_e_reject  if ref else 3.0
    
    if data.delta_e_max and data.delta_e_max > r:
        return InspectionStatus.REJECTED
    if data.delta_e_mean > w:
        return InspectionStatus.WARNING
    if data.pattern_match_score and data.pattern_match_score < 0.5:
        return InspectionStatus.REJECTED
    return InspectionStatus.PASSED


def _compute_score(data: InspectionCreate) -> Optional[float]:
    if data.delta_e_mean is None:
        return None
    score = 100.0
    score -= max(0, (data.delta_e_mean - 1.0) * 10)
    if data.pattern_match_score:
        score -= max(0, (1.0 - data.pattern_match_score) * 20)
    return round(max(0, score), 1)


def _seed_demo_data():
    """Inserta datos de demo para que el frontend tenga algo que mostrar."""
    from database import SessionLocal
    db = SessionLocal()
    try:
        if db.query(ColorReference).count() > 0:
            return  # ya hay datos
        
        # Referencias de color reales del catálogo Cosentino
        refs = [
            ColorReference(id=str(uuid.uuid4()), color_ref="SL-Blanco-Zeus",
                           material_type="silestone", finish="polished",
                           lab_L=94.2, lab_a=-0.5, lab_b=2.1,
                           delta_e_warning=1.5, delta_e_reject=3.0),
            ColorReference(id=str(uuid.uuid4()), color_ref="DK-Kelya",
                           material_type="dekton", finish="natural",
                           lab_L=22.3, lab_a=0.8, lab_b=1.2,
                           delta_e_warning=1.5, delta_e_reject=3.0),
            ColorReference(id=str(uuid.uuid4()), color_ref="SL-Gris-Expo",
                           material_type="silestone", finish="suede",
                           lab_L=58.7, lab_a=-1.2, lab_b=-3.4,
                           delta_e_warning=1.5, delta_e_reject=3.0),
        ]
        
        slabs = [
            Slab(id=str(uuid.uuid4()), batch_id="DKT-2026-003",
                 serial_number="DKT-2026-003-0001", material_type="dekton",
                 color_ref="DK-Kelya", width_mm=3200, height_mm=1440, thickness_mm=12),
            Slab(id=str(uuid.uuid4()), batch_id="DKT-2026-003",
                 serial_number="DKT-2026-003-0002", material_type="dekton",
                 color_ref="DK-Kelya", width_mm=3200, height_mm=1440, thickness_mm=12),
            Slab(id=str(uuid.uuid4()), batch_id="SL-2026-011",
                 serial_number="SL-2026-011-0001", material_type="silestone",
                 color_ref="SL-Blanco-Zeus", width_mm=3250, height_mm=1590, thickness_mm=20),
        ]
        
        for r in refs: db.add(r)
        for s in slabs: db.add(s)
        db.commit()
        
        # Inspecciones de demo
        inspections_data = [
            (slabs[0].id, "passed",  95.0, 0.8,  1.2,  0.3, 0.98),
            (slabs[1].id, "warning", 72.0, 1.8,  2.9,  0.6, 0.91),
            (slabs[2].id, "rejected",45.0, 3.4,  5.1,  1.2, 0.60),
        ]
        
        insp_ids = []
        for slab_id, status, score, de_mean, de_max, de_std, pattern in inspections_data:
            slab = next(s for s in slabs if s.id == slab_id)
            ref  = next((r for r in refs if r.color_ref == slab.color_ref), refs[0])
            insp = Inspection(
                id=str(uuid.uuid4()), slab_id=slab_id,
                inspection_type="entry", camera_id="CAM-HYPER-01",
                status=status, overall_score=score,
                delta_e_mean=de_mean, delta_e_max=de_max, delta_e_std=de_std,
                lab_L_mean=ref.lab_L + 0.5, lab_a_mean=ref.lab_a, lab_b_mean=ref.lab_b,
                pattern_match_score=pattern, gray_patch_applied=True
            )
            db.add(insp)
            db.flush()
            insp_ids.append(insp.id)
        
        # Defectos de demo
        demo_defects = [
            Defect(id=str(uuid.uuid4()), inspection_id=insp_ids[1],
                   defect_type="tonal_deviation", severity="medium",
                   confidence=0.88, x_mm=450.0, y_mm=320.0,
                   width_mm=120.0, height_mm=80.0, area_mm2=9600.0,
                   delta_e_local=2.1, description="Desviación tonal leve zona central"),
            Defect(id=str(uuid.uuid4()), inspection_id=insp_ids[2],
                   defect_type="scratch", severity="high",
                   confidence=0.95, x_mm=780.0, y_mm=190.0,
                   width_mm=340.0, height_mm=4.0, area_mm2=1360.0,
                   description="Arañazo lineal profundo"),
            Defect(id=str(uuid.uuid4()), inspection_id=insp_ids[2],
                   defect_type="print_error", severity="high",
                   confidence=0.82, x_mm=1200.0, y_mm=700.0,
                   width_mm=200.0, height_mm=200.0, area_mm2=40000.0,
                   description="Patrón de impresión incorrecto zona inferior derecha"),
        ]
        for d in demo_defects: db.add(d)
        db.commit()
        
    finally:
        db.close()

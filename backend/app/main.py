"""
COSENTINO QUALITY VISION SYSTEM — API
FastAPI backend alineado al frontend v0
"""

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from app.schemas.spectral_schemas import SpectralAnalysisOut, ToneGroupsResponse
from app.services.spectral_analysis import analyze_slab_spectral, _tone_classifier
from typing import List, Optional
from datetime import datetime, timezone
import uuid
import os

from app.database import (
    crear_tablas, borrar_tablas, get_db,
    Placa, Defecto, MaterialColor
)

# ─── App ───────────────────────────────────────────────────────────────

app = FastAPI(
    title="Cosentino Quality Vision System",
    description="API para inspección de calidad de placas Silestone® y Dekton®",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    crear_tablas()
    _seed_demo_data()

# ─── Helpers ──────────────────────────────────────────────────────────

def _placa_to_out(placa: Placa) -> dict:
    """Convierte un ORM Placa al formato exacto que espera el frontend."""
    defects = None
    if placa.defectos:
        defects = [
            {
                "type": d.tipo_defecto,
                "coordinates": {
                    "x": d.x,
                    "y": d.y,
                    "width": d.ancho,
                    "height": d.alto,
                },
                "area": d.area,
            }
            for d in placa.defectos
        ]

    return {
        "id": placa.id,
        "type": placa.tipo,
        "imageUrl": placa.url_imagen or "",
        "name": placa.nombre,
        "lot": placa.lote,
        "tone": placa.tono,
        "date": placa.fecha or "",
        "time": placa.hora or "",
        "status": placa.estado,
        "size": placa.tamano,
        "thickness": placa.espesor,
        "defects": defects,
    }

# ─── Endpoints: PLACAS ───────────────────────────────────────────────

@app.get("/", tags=["General"])
def raiz():
    return {"estado": "ok", "mensaje": "API activa"}

@app.get("/placas", tags=["Placas"])
def listar_placas(tipo: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Placa)
    if tipo:
        query = query.filter(Placa.tipo == tipo)
    placas = query.order_by(Placa.creado_en.desc()).all()
    return [_placa_to_out(p) for p in placas]

@app.post("/placas", tags=["Placas"])
def crear_placa(data: dict, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    placa = Placa(
        id=data.get("id", str(uuid.uuid4())),
        tipo=data.get("type", "dekton"),
        nombre=data.get("name"),
        lote=data.get("lot", ""),
        tono=data.get("tone", ""),
        estado=data.get("status", "ok"),
        tamano=data.get("size", "320x140"),
        espesor=data.get("thickness", 12),
        url_imagen=data.get("imageUrl"),
        fecha=data.get("date", now.strftime("%d/%m/%Y")),
        hora=data.get("time", now.strftime("%H:%M")),
    )
    db.add(placa)
    db.flush()

    for d in data.get("defects", []):
        coords = d.get("coordinates", {})
        defecto = Defecto(
            placa_id=placa.id,
            tipo_defecto=d.get("type", "superficie"),
            x=coords.get("x", 0),
            y=coords.get("y", 0),
            ancho=coords.get("width", 10),
            alto=coords.get("height", 10),
            area=d.get("area", 0)
        )
        db.add(defecto)
    
    db.commit()
    db.refresh(placa)
    return _placa_to_out(placa)

@app.delete("/placas/{placa_id}", tags=["Placas"])
def eliminar_placa(placa_id: str, db: Session = Depends(get_db)):
    placa = db.query(Placa).filter(Placa.id == placa_id).first()
    if not placa: raise HTTPException(404, "No encontrada")
    db.delete(placa)
    db.commit()
    return {"mensaje": "Eliminada"}

@app.patch("/placas/{placa_id}", tags=["Placas"])
def modificar_placa(placa_id: str, data: dict, db: Session = Depends(get_db)):
    placa = db.query(Placa).filter(Placa.id == placa_id).first()
    if not placa: raise HTTPException(404, "No encontrada")
    
    if "type" in data: placa.tipo = data["type"]
    if "status" in data: placa.estado = data["status"]
    if "lot" in data: placa.lote = data["lot"]
    
    db.commit()
    db.refresh(placa)
    return _placa_to_out(placa)

# ─── Endpoints: CATALOGO ─────────────────────────────────────────────

@app.get("/catalogo", tags=["Catalogo"])
def listar_catalogo(tipo: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(MaterialColor)
    if tipo:
        query = query.filter(MaterialColor.tipo == tipo)
    return query.all()

@app.post("/catalogo", tags=["Catalogo"])
def añadir_catalogo(data: dict, db: Session = Depends(get_db)):
    item = MaterialColor(
        tipo=data.get("tipo"),
        nombre=data.get("nombre"),
        url_imagen=data.get("url_imagen")
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item

@app.delete("/catalogo/{item_id}", tags=["Catalogo"])
def borrar_catalogo(item_id: str, db: Session = Depends(get_db)):
    item = db.query(MaterialColor).filter(MaterialColor.id == item_id).first()
    if not item: raise HTTPException(404)
    db.delete(item)
    db.commit()
    return {"mensaje": "Borrado"}

# ─── Dashboard ───────────────────────────────────────────────────────

@app.get("/estadisticas", tags=["Dashboard"])
def estadisticas(db: Session = Depends(get_db)):
    return {
        "total": db.query(Placa).count(),
        "dekton": db.query(Placa).filter(Placa.tipo == "dekton").count(),
        "silestone": db.query(Placa).filter(Placa.tipo == "silestone").count(),
        "defectos": db.query(Defecto).count()
    }

# ─── Seeding ─────────────────────────────────────────────────────────

IMG = {
    "kedar": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Dekton-Kedar-bfafhk9UrtTfzJoCZXnbexgnWjco1X.avif",
    "nebu": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Dekton-Nebu-6HLZcX6qPvMSELWSZcMPu9wk3cl3mp.avif",
    "evok": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Dekton-Evok-Y8y8rgHrFyve3jYthyc9vEfp62ZsrM.avif",
    "romanticAsh": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Silestone-RomanticAsh-mYTMflZoT2MyCGy9JVJVAanQPNvpbJ.avif",
    "jardinEmerald": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Silestone-JardinEmerald-WbjDkCcVBOcgt4pak12SO94G7tH43H.avif",
    "bronzeRivers": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Silestone-Bronze%20Rivers-iQj4ModeLcFFXuwKkrV0FudpUJ3xki.avif",
    "calacattaTova": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Silestone-Calacatta%20Tova-Vx5DHQmR8gTyQbJovDX2eSDz603z6q.avif",
}

def _seed_demo_data():
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        if db.query(MaterialColor).count() == 0:
            for k, v in IMG.items():
                tipo = "dekton" if k in ["kedar", "nebu", "evok"] else "silestone"
                nombre = k.capitalize()
                db.add(MaterialColor(tipo=tipo, nombre=nombre, url_imagen=v))
            db.commit()
    finally:
        db.close()

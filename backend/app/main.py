"""
COSENTINO QUALITY VISION SYSTEM — API
FastAPI backend alineado al frontend v0

Endpoints:
  GET  /placas              → listar todas las placas
  POST /placas              → crear placa (con defectos opcionales)
  GET  /placas/{id}         → obtener placa por ID
  GET  /estadisticas        → resumen para dashboard
"""

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timezone
import uuid

from app.database import (
    crear_tablas, borrar_tablas, get_db,
    Placa, Defecto, TipoMaterial, EstadoPlaca, TipoDefecto,
)
from app.schemas import PlacaCrear, PlacaOut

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


# ─── Helpers de serialización ───────────────────────────────────────────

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
        "defects": defects if defects else None,
    }


# ─── Endpoints ──────────────────────────────────────────────────────────

@app.get("/", tags=["General"])
def raiz():
    return {
        "estado": "ok",
        "mensaje": "Cosentino Quality Vision System API activa",
        "documentacion": "/docs",
    }


@app.get("/placas", tags=["Placas"])
def listar_placas(
    tipo: Optional[str] = None,
    estado: Optional[str] = None,
    lote: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Lista todas las placas con filtros opcionales."""
    query = db.query(Placa)
    if tipo:
        query = query.filter(Placa.tipo == tipo)
    if estado:
        query = query.filter(Placa.estado == estado)
    if lote:
        query = query.filter(Placa.lote.ilike(f"%{lote}%"))
    placas = query.order_by(Placa.creado_en.desc()).all()
    return [_placa_to_out(p) for p in placas]


@app.get("/placas/{placa_id}", tags=["Placas"])
def obtener_placa(placa_id: str, db: Session = Depends(get_db)):
    placa = db.query(Placa).filter(Placa.id == placa_id).first()
    if not placa:
        raise HTTPException(404, "Placa no encontrada")
    return _placa_to_out(placa)


@app.post("/placas", tags=["Placas"])
def crear_placa(data: dict, db: Session = Depends(get_db)):
    """
    Crea una placa nueva. Acepta el formato del frontend directamente:
    {type, lot, tone, size, thickness, status, imageUrl, name, defects}
    """
    now = datetime.now(timezone.utc)
    fecha = now.strftime("%d/%m/%Y")
    hora = now.strftime("%H:%M")

    placa = Placa(
        id=data.get("id", str(uuid.uuid4())),
        tipo=data.get("type", "dekton"),
        nombre=data.get("name"),
        lote=data.get("lot", ""),
        tono=data.get("tone", ""),
        estado="defectuosa" if data.get("defects") else data.get("status", "ok"),
        tamano=data.get("size", "320x140"),
        espesor=data.get("thickness", 12),
        url_imagen=data.get("imageUrl"),
        fecha=data.get("date", fecha),
        hora=data.get("time", hora),
    )
    db.add(placa)
    db.flush()

    # Añadir defectos si los hay
    defects = data.get("defects") or []
    for d in defects:
        coords = d.get("coordinates", {})
        defecto = Defecto(
            placa_id=placa.id,
            tipo_defecto=d.get("type", "superficie"),
            x=coords.get("x", 0),
            y=coords.get("y", 0),
            ancho=coords.get("width", 10),
            alto=coords.get("height", 10),
            area=d.get("area", 0),
        )
        db.add(defecto)

    db.commit()
    db.refresh(placa)
    return _placa_to_out(placa)


@app.get("/estadisticas", tags=["Dashboard"])
def estadisticas(db: Session = Depends(get_db)):
    """Estadísticas globales para el dashboard."""
    total = db.query(Placa).count()
    dekton = db.query(Placa).filter(Placa.tipo == "dekton").count()
    silestone = db.query(Placa).filter(Placa.tipo == "silestone").count()
    ok = db.query(Placa).filter(Placa.estado == "ok").count()
    defectuosa = db.query(Placa).filter(Placa.estado == "defectuosa").count()
    total_defectos = db.query(Defecto).count()

    return {
        "total": total,
        "dekton": dekton,
        "silestone": silestone,
        "ok": ok,
        "defectuosa": defectuosa,
        "total_defectos": total_defectos,
    }


# ─── Seed data (mismos datos que mock-data.ts del frontend) ─────────────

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
    """Inserta los datos mock del frontend en Supabase."""
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        if db.query(Placa).count() > 0:
            return

        slabs_data = [
            # DEKTON · KEDAR
            {"id": "dk-kedar-1", "type": "dekton", "imageUrl": IMG["kedar"], "name": "Kedar", "lot": "DK-KED-001", "tone": "1", "date": "06/03/2026", "time": "08:10", "status": "ok", "size": "320x140", "thickness": 12},
            {"id": "dk-kedar-2", "type": "dekton", "imageUrl": IMG["kedar"], "name": "Kedar", "lot": "DK-KED-002", "tone": "1", "date": "06/03/2026", "time": "09:05", "status": "defectuosa", "size": "320x80", "thickness": 8,
             "defects": [{"type": "superficie", "coordinates": {"x": 240, "y": 15, "width": 50, "height": 35}, "area": 17.5}]},
            {"id": "dk-kedar-3", "type": "dekton", "imageUrl": IMG["kedar"], "name": "Kedar", "lot": "DK-KED-003", "tone": "1", "date": "05/03/2026", "time": "14:30", "status": "defectuosa", "size": "120x140", "thickness": 20,
             "defects": [
                 {"type": "estructural", "coordinates": {"x": 10, "y": 100, "width": 25, "height": 20}, "area": 5.0},
                 {"type": "geometrico", "coordinates": {"x": 95, "y": 0, "width": 8, "height": 140}, "area": 11.2},
             ]},
            # DEKTON · NEBU
            {"id": "dk-nebu-1", "type": "dekton", "imageUrl": IMG["nebu"], "name": "Nebu", "lot": "DK-NEB-001", "tone": "4", "date": "06/03/2026", "time": "10:20", "status": "ok", "size": "320x140", "thickness": 8},
            {"id": "dk-nebu-2", "type": "dekton", "imageUrl": IMG["nebu"], "name": "Nebu", "lot": "DK-NEB-002", "tone": "4", "date": "05/03/2026", "time": "11:45", "status": "defectuosa", "size": "320x80", "thickness": 20,
             "defects": [{"type": "patron", "coordinates": {"x": 80, "y": 10, "width": 70, "height": 45}, "area": 31.5}]},
            {"id": "dk-nebu-3", "type": "dekton", "imageUrl": IMG["nebu"], "name": "Nebu", "lot": "DK-NEB-003", "tone": "4", "date": "04/03/2026", "time": "16:00", "status": "ok", "size": "120x140", "thickness": 12},
            # DEKTON · EVOK
            {"id": "dk-evok-1", "type": "dekton", "imageUrl": IMG["evok"], "name": "Evok", "lot": "DK-EVK-001", "tone": "6", "date": "06/03/2026", "time": "07:50", "status": "ok", "size": "320x140", "thickness": 20},
            {"id": "dk-evok-2", "type": "dekton", "imageUrl": IMG["evok"], "name": "Evok", "lot": "DK-EVK-002", "tone": "6", "date": "05/03/2026", "time": "09:30", "status": "defectuosa", "size": "320x140", "thickness": 8,
             "defects": [
                 {"type": "superficie", "coordinates": {"x": 150, "y": 90, "width": 40, "height": 30}, "area": 12.0},
                 {"type": "patron", "coordinates": {"x": 260, "y": 110, "width": 35, "height": 25}, "area": 8.75},
             ]},
            {"id": "dk-evok-3", "type": "dekton", "imageUrl": IMG["evok"], "name": "Evok", "lot": "DK-EVK-003", "tone": "6", "date": "04/03/2026", "time": "13:15", "status": "ok", "size": "320x80", "thickness": 12},
            # SILESTONE · ROMANTIC ASH
            {"id": "sl-rash-1", "type": "silestone", "imageUrl": IMG["romanticAsh"], "name": "Romantic Ash", "lot": "SL-RSH-001", "tone": "5", "date": "06/03/2026", "time": "08:40", "status": "ok", "size": "320x140", "thickness": 20},
            {"id": "sl-rash-2", "type": "silestone", "imageUrl": IMG["romanticAsh"], "name": "Romantic Ash", "lot": "SL-RSH-002", "tone": "5", "date": "06/03/2026", "time": "10:55", "status": "defectuosa", "size": "320x80", "thickness": 12,
             "defects": [{"type": "superficie", "coordinates": {"x": 190, "y": 30, "width": 45, "height": 30}, "area": 13.5}]},
            {"id": "sl-rash-3", "type": "silestone", "imageUrl": IMG["romanticAsh"], "name": "Romantic Ash", "lot": "SL-RSH-003", "tone": "5", "date": "05/03/2026", "time": "15:20", "status": "ok", "size": "120x140", "thickness": 30},
            # SILESTONE · JARDIN EMERALD
            {"id": "sl-jem-1", "type": "silestone", "imageUrl": IMG["jardinEmerald"], "name": "Jardin Emerald", "lot": "SL-JEM-001", "tone": "3", "date": "06/03/2026", "time": "09:10", "status": "ok", "size": "320x140", "thickness": 12},
            {"id": "sl-jem-2", "type": "silestone", "imageUrl": IMG["jardinEmerald"], "name": "Jardin Emerald", "lot": "SL-JEM-002", "tone": "3", "date": "05/03/2026", "time": "12:00", "status": "defectuosa", "size": "120x140", "thickness": 20,
             "defects": [
                 {"type": "patron", "coordinates": {"x": 30, "y": 50, "width": 55, "height": 40}, "area": 22.0},
                 {"type": "estructural", "coordinates": {"x": 85, "y": 110, "width": 20, "height": 18}, "area": 3.6},
             ]},
            {"id": "sl-jem-3", "type": "silestone", "imageUrl": IMG["jardinEmerald"], "name": "Jardin Emerald", "lot": "SL-JEM-003", "tone": "3", "date": "04/03/2026", "time": "08:00", "status": "ok", "size": "320x80", "thickness": 30},
            # SILESTONE · BRONZE RIVERS
            {"id": "sl-brv-1", "type": "silestone", "imageUrl": IMG["bronzeRivers"], "name": "Bronze Rivers", "lot": "SL-BRV-001", "tone": "7", "date": "06/03/2026", "time": "11:30", "status": "ok", "size": "320x140", "thickness": 30},
            {"id": "sl-brv-2", "type": "silestone", "imageUrl": IMG["bronzeRivers"], "name": "Bronze Rivers", "lot": "SL-BRV-002", "tone": "7", "date": "05/03/2026", "time": "14:10", "status": "defectuosa", "size": "320x80", "thickness": 20,
             "defects": [{"type": "geometrico", "coordinates": {"x": 0, "y": 60, "width": 12, "height": 20}, "area": 2.4}]},
            {"id": "sl-brv-3", "type": "silestone", "imageUrl": IMG["bronzeRivers"], "name": "Bronze Rivers", "lot": "SL-BRV-003", "tone": "7", "date": "03/03/2026", "time": "16:45", "status": "defectuosa", "size": "120x140", "thickness": 12,
             "defects": [
                 {"type": "superficie", "coordinates": {"x": 45, "y": 20, "width": 30, "height": 25}, "area": 7.5},
                 {"type": "patron", "coordinates": {"x": 70, "y": 90, "width": 40, "height": 30}, "area": 12.0},
             ]},
            # SILESTONE · CALACATTA TOVA
            {"id": "sl-ctv-1", "type": "silestone", "imageUrl": IMG["calacattaTova"], "name": "Calacatta Tova", "lot": "SL-CTV-001", "tone": "9", "date": "06/03/2026", "time": "07:30", "status": "ok", "size": "320x140", "thickness": 20},
            {"id": "sl-ctv-2", "type": "silestone", "imageUrl": IMG["calacattaTova"], "name": "Calacatta Tova", "lot": "SL-CTV-002", "tone": "9", "date": "06/03/2026", "time": "13:00", "status": "ok", "size": "320x80", "thickness": 30},
            {"id": "sl-ctv-3", "type": "silestone", "imageUrl": IMG["calacattaTova"], "name": "Calacatta Tova", "lot": "SL-CTV-003", "tone": "9", "date": "05/03/2026", "time": "10:05", "status": "defectuosa", "size": "120x140", "thickness": 12,
             "defects": [{"type": "estructural", "coordinates": {"x": 55, "y": 75, "width": 22, "height": 18}, "area": 3.96}]},
        ]

        for slab in slabs_data:
            placa = Placa(
                id=slab["id"],
                tipo=slab["type"],
                nombre=slab.get("name"),
                lote=slab["lot"],
                tono=slab["tone"],
                estado=slab["status"],
                tamano=slab["size"],
                espesor=slab["thickness"],
                url_imagen=slab.get("imageUrl"),
                fecha=slab.get("date"),
                hora=slab.get("time"),
            )
            db.add(placa)
            db.flush()

            for d in slab.get("defects", []):
                coords = d["coordinates"]
                defecto = Defecto(
                    placa_id=placa.id,
                    tipo_defecto=d["type"],
                    x=coords["x"],
                    y=coords["y"],
                    ancho=coords["width"],
                    alto=coords["height"],
                    area=d["area"],
                )
                db.add(defecto)

        db.commit()
    finally:
        db.close()

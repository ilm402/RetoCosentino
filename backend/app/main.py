"""
COSENTINO QUALITY VISION SYSTEM — API
FastAPI backend alineado al frontend v0
"""

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from app.spectral_schemas import SpectralAnalysisOut, ToneGroupsResponse
from app.spectral_analysis import analyze_slab_spectral, _tone_classifier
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
                "type": d.tipo_defecto.value if hasattr(d.tipo_defecto, 'value') else d.tipo_defecto,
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
        "type": placa.tipo.value if hasattr(placa.tipo, 'value') else placa.tipo,
        "imageUrl": placa.url_imagen or "",
        "name": placa.nombre,
        "lot": placa.lote,
        "tone": placa.tono,
        "date": placa.fecha or "",
        "time": placa.hora or "",
        "status": placa.estado.value if hasattr(placa.estado, 'value') else placa.estado,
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
    from sqlalchemy.orm import joinedload
    query = db.query(Placa).options(joinedload(Placa.defectos))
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
    from sqlalchemy import func
    from app.database import EstadoPlaca, TipoDefecto
    
    # 1. Totales básicos
    total_placas = db.query(Placa).count()
    total_defectos = db.query(Defecto).count()
    
    # 2. Producción por día
    # Normalizamos el nombre del campo para el frontend
    produccion_raw = db.query(
        Placa.fecha, 
        func.count(Placa.id).label("total")
    ).group_by(Placa.fecha).order_by(Placa.fecha).all()
    
    # 3. Distribución por tipo de material
    materiales = [
        {"name": "Dekton", "value": db.query(Placa).filter(Placa.tipo == "dekton").count()},
        {"name": "Silestone", "value": db.query(Placa).filter(Placa.tipo == "silestone").count()}
    ]
    
    # 4. Distribución de tipos de defectos (usando .value para asegurar strings en el JSON)
    defectos_dist = db.query(
        Defecto.tipo_defecto,
        func.count(Defecto.id).label("count")
    ).group_by(Defecto.tipo_defecto).all()
    
    # 5. Calidad (OK vs Defectuosa)
    calidad = [
        {"name": "OK", "value": db.query(Placa).filter(Placa.estado == EstadoPlaca.OK).count()},
        {"name": "Defectuosa", "value": db.query(Placa).filter(Placa.estado == EstadoPlaca.DEFECTUOSA).count()}
    ]

    return {
        "resumen": {
            "total_placas": total_placas,
            "total_defectos": total_defectos,
            "ratio_defectos": round(total_defectos / total_placas, 2) if total_placas > 0 else 0
        },
        "produccion": [{"fecha": p[0] if p[0] else "S/F", "total": p[1]} for p in produccion_raw],
        "materiales": materiales,
        "defectos": [{"tipo": str(d[0].value if hasattr(d[0], 'value') else d[0]), "total": d[1]} for d in defectos_dist],
        "calidad": calidad
    }

# ─── Seeding ─────────────────────────────────────────────────────────

IMG = {
    "kedar": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Dekton-Kedar-bfafhk9UrtTfzJoCZXnbexgnWjco1X.avif",
    "nebu": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Dekton-Nebu-6HLZcX6qPvMSELWSZcMPu9wk3cl3mp.avif",
    "evok": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Dekton-Evok-Y8y8rgHrFyve3jYthyc9vEfp62ZsrM.avif",
    "romanticash": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Silestone-RomanticAsh-mYTMflZoT2MyCGy9JVJVAanQPNvpbJ.avif",
    "jardinemerald": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Silestone-JardinEmerald-WbjDkCcVBOcgt4pak12SO94G7tH43H.avif",
    "bronzerivers": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Silestone-Bronze%20Rivers-iQj4ModeLcFFXuwKkrV0FudpUJ3xki.avif",
    "calacattatova": "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/Silestone-Calacatta%20Tova-Vx5DHQmR8gTyQbJovDX2eSDz603z6q.avif",
}

def _seed_demo_data():
    from app.database import SessionLocal, Placa, Defecto, MaterialColor, EstadoPlaca, TipoMaterial, TipoDefecto
    import random
    db = SessionLocal()
    try:
        # 1. Seed Catalogo (Siempre necesario para que el frontend tenga colores)
        if db.query(MaterialColor).count() == 0:
            for k, v in IMG.items():
                tipo = "dekton" if k in ["kedar", "nebu", "evok"] else "silestone"
                nombre = k.capitalize()
                db.add(MaterialColor(tipo=tipo, nombre=nombre, url_imagen=v))
            db.commit()
        
        # 2. Seed Placas demo (Distribución Realista Solicitada: 108 total)
        # 74 OK, 34 Defectuosas
        # 63% Silestone (~68), 37% Dekton (~40)
        if db.query(Placa).count() == 0:
            from datetime import datetime, timedelta
            now = datetime.now()
            
            # Definir pools por material
            colors_silestone = ["Romanticash", "Jardinemerald", "Bronzerivers", "Calacattatova"]
            colors_dekton = ["Kedar", "Nebu", "Evok"]
            
            # Preparar lista de estados (34 defectuosas repartidas)
            estados = ([EstadoPlaca.OK] * 74) + ([EstadoPlaca.DEFECTUOSA] * 34)
            random.shuffle(estados)
            
            # Preparar tipos de defectos (14 superficie, 10 estructural, 8 patron, 2 geometrico = 34)
            defectos_pool = (
                [TipoDefecto.SUPERFICIE] * 14 + 
                [TipoDefecto.ESTRUCTURAL] * 10 + 
                [TipoDefecto.PATRON] * 8 + 
                [TipoDefecto.GEOMETRICO] * 2
            )
            random.shuffle(defectos_pool)
            defect_idx = 0
            
            # Repartir materiales (68 Silestone, 40 Dekton)
            materiales = ([TipoMaterial.SILESTONE] * 68) + ([TipoMaterial.DEKTON] * 40)
            random.shuffle(materiales)
            
            for i in range(108):
                mat = materiales[i]
                status = estados[i]
                color_name = random.choice(colors_silestone if mat == TipoMaterial.SILESTONE else colors_dekton)
                
                # Fecha aleatoria en los últimos 30 días
                fecha_obj = now - timedelta(days=random.randint(0, 30))
                fecha_str = fecha_obj.strftime("%d/%m/%Y")
                hora_str = f"{random.randint(6, 22):02d}:{random.randint(0, 59):02d}"
                
                placa = Placa(
                    id=str(uuid.uuid4()),
                    tipo=mat,
                    nombre=color_name,
                    lote=f"LOT-{random.randint(1000, 9999)}",
                    tono=str(random.randint(1, 5)),
                    estado=status,
                    tamano=random.choice(["320x140", "320x80"]),
                    espesor=random.choice([12, 20]),
                    url_imagen=IMG.get(color_name.lower(), list(IMG.values())[0]),
                    fecha=fecha_str,
                    hora=hora_str
                )
                db.add(placa)
                db.flush() # Para tener el ID para el defecto
                
                if status == EstadoPlaca.DEFECTUOSA:
                    tipo_def = defectos_pool[defect_idx]
                    defect_idx += 1
                    
                    db.add(Defecto(
                        placa_id=placa.id,
                        tipo_defecto=tipo_def,
                        x=round(random.uniform(10, 300), 1),
                        y=round(random.uniform(10, 130), 1),
                        ancho=round(random.uniform(2, 15), 1),
                        alto=round(random.uniform(2, 10), 1),
                        area=round(random.uniform(10, 100), 1)
                    ))
            
            db.commit()
    finally:
        db.close()

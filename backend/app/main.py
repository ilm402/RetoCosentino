"""
COSENTINO QUALITY VISION SYSTEM — API PRINCIPAL
FastAPI backend para el sistema integrado Reto 5 + Reto 6

Endpoints:
  /placas           → gestión de placas
  /inspecciones     → inspecciones
  /defectos         → consulta de defectos
  /referencias      → referencias de color del catálogo
  /dashboard        → métricas agregadas para el frontend
"""

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
import uuid

from app.database import (
    crear_tablas, borrar_tablas, get_db,
    Placa, Inspeccion, Defecto, ReferenciaColor,
    EstadoInspeccion, TipoDefecto, GravedadDefecto,
)
from app.schemas import (
    PlacaCrear, PlacaOut, PlacaConUltimaInspeccion,
    InspeccionCrear, InspeccionOut,
    DefectoCrear, DefectoOut,
    ReferenciaColorCrear, ReferenciaColorOut,
    ResumenLote,
)

# ─── App ───────────────────────────────────────────────────────────────

app = FastAPI(
    title="Cosentino Quality Vision System",
    description="API para inspección de calidad de placas Silestone® y Dekton®",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción: ["https://tu-frontend.vercel.app"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    crear_tablas()
    _seed_demo_data()


@app.get("/", tags=["General"])
def raiz():
    return {
        "estado": "ok",
        "mensaje": "Cosentino Quality Vision System API activa",
        "documentacion": "/docs",
    }


# ─── PLACAS ─────────────────────────────────────────────────────────────

@app.post("/placas", response_model=PlacaOut, tags=["Placas"])
def crear_placa(placa: PlacaCrear, db: Session = Depends(get_db)):
    """Registra una nueva placa en el sistema."""
    db_placa = Placa(**placa.model_dump())
    db.add(db_placa)
    db.commit()
    db.refresh(db_placa)
    return db_placa


@app.get("/placas", response_model=List[PlacaOut], tags=["Placas"])
def listar_placas(
    lote_id: Optional[str] = None,
    tipo_material: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """Lista placas con filtros opcionales."""
    query = db.query(Placa)
    if lote_id:
        query = query.filter(Placa.lote_id == lote_id)
    if tipo_material:
        query = query.filter(Placa.tipo_material == tipo_material)
    return query.offset(skip).limit(limit).all()


@app.get("/placas/{placa_id}", response_model=PlacaConUltimaInspeccion, tags=["Placas"])
def obtener_placa(placa_id: str, db: Session = Depends(get_db)):
    """Devuelve una placa con su última inspección."""
    placa = db.query(Placa).filter(Placa.id == placa_id).first()
    if not placa:
        raise HTTPException(404, "Placa no encontrada")

    ultima = (
        db.query(Inspeccion)
        .filter(Inspeccion.placa_id == placa_id)
        .order_by(Inspeccion.creado_en.desc())
        .first()
    )
    return {"placa": placa, "ultima_inspeccion": ultima}


# ─── INSPECCIONES ───────────────────────────────────────────────────────

@app.post("/inspecciones", response_model=InspeccionOut, tags=["Inspecciones"])
def crear_inspeccion(data: InspeccionCrear, db: Session = Depends(get_db)):
    """Crea una inspección con métricas ya calculadas."""
    placa = db.query(Placa).filter(Placa.id == data.placa_id).first()
    if not placa:
        raise HTTPException(404, "Placa no encontrada")

    estado = _calcular_estado(data, db)
    puntuacion = _calcular_puntuacion(data)

    inspeccion = Inspeccion(
        **data.model_dump(),
        estado=estado,
        puntuacion_global=puntuacion,
    )
    db.add(inspeccion)
    db.commit()
    db.refresh(inspeccion)
    return inspeccion


@app.get("/inspecciones/{inspeccion_id}", response_model=InspeccionOut, tags=["Inspecciones"])
def obtener_inspeccion(inspeccion_id: str, db: Session = Depends(get_db)):
    insp = db.query(Inspeccion).filter(Inspeccion.id == inspeccion_id).first()
    if not insp:
        raise HTTPException(404, "Inspección no encontrada")
    return insp


@app.get("/placas/{placa_id}/inspecciones", response_model=List[InspeccionOut], tags=["Inspecciones"])
def historial_inspecciones(placa_id: str, db: Session = Depends(get_db)):
    """Historial completo de inspecciones de una placa."""
    return (
        db.query(Inspeccion)
        .filter(Inspeccion.placa_id == placa_id)
        .order_by(Inspeccion.creado_en.desc())
        .all()
    )


# ─── DEFECTOS ───────────────────────────────────────────────────────────

@app.post("/defectos", response_model=DefectoOut, tags=["Defectos"])
def crear_defecto(defecto: DefectoCrear, db: Session = Depends(get_db)):
    """Añade un defecto manualmente (corrección del operario)."""
    db_defecto = Defecto(**defecto.model_dump())
    db.add(db_defecto)
    db.commit()
    db.refresh(db_defecto)
    return db_defecto


@app.get("/inspecciones/{inspeccion_id}/defectos", response_model=List[DefectoOut], tags=["Defectos"])
def listar_defectos(
    inspeccion_id: str,
    tipo_defecto: Optional[str] = None,
    gravedad: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Lista defectos de una inspección."""
    query = db.query(Defecto).filter(Defecto.inspeccion_id == inspeccion_id)
    if tipo_defecto:
        query = query.filter(Defecto.tipo_defecto == tipo_defecto)
    if gravedad:
        query = query.filter(Defecto.gravedad == gravedad)
    return query.all()


# ─── REFERENCIAS DE COLOR ───────────────────────────────────────────────

@app.post("/referencias", response_model=ReferenciaColorOut, tags=["Referencias"])
def crear_referencia(ref: ReferenciaColorCrear, db: Session = Depends(get_db)):
    """Registra un color de referencia del catálogo Cosentino."""
    db_ref = ReferenciaColor(**ref.model_dump())
    db.add(db_ref)
    db.commit()
    db.refresh(db_ref)
    return db_ref


@app.get("/referencias", response_model=List[ReferenciaColorOut], tags=["Referencias"])
def listar_referencias(db: Session = Depends(get_db)):
    return db.query(ReferenciaColor).all()


# ─── DASHBOARD ──────────────────────────────────────────────────────────

@app.get("/dashboard/lote/{lote_id}", response_model=ResumenLote, tags=["Dashboard"])
def resumen_lote(lote_id: str, db: Session = Depends(get_db)):
    """Resumen de calidad de un lote completo."""
    placas = db.query(Placa).filter(Placa.lote_id == lote_id).all()
    if not placas:
        raise HTTPException(404, "Lote no encontrado")

    conteo = {"aprobado": 0, "advertencia": 0, "rechazado": 0, "pendiente": 0}
    valores_de = []
    valores_punt = []
    conteo_defectos: dict = {}

    for placa in placas:
        insp = (
            db.query(Inspeccion)
            .filter(Inspeccion.placa_id == placa.id)
            .order_by(Inspeccion.creado_en.desc())
            .first()
        )
        if insp:
            conteo[insp.estado] += 1
            if insp.delta_e_medio is not None:
                valores_de.append(insp.delta_e_medio)
            if insp.puntuacion_global is not None:
                valores_punt.append(insp.puntuacion_global)
            for d in insp.defectos:
                conteo_defectos[d.tipo_defecto] = conteo_defectos.get(d.tipo_defecto, 0) + 1
        else:
            conteo["pendiente"] += 1

    mas_comun = max(conteo_defectos, key=conteo_defectos.get) if conteo_defectos else None

    return ResumenLote(
        lote_id=lote_id,
        total_placas=len(placas),
        aprobadas=conteo["aprobado"],
        advertencias=conteo["advertencia"],
        rechazadas=conteo["rechazado"],
        pendientes=conteo["pendiente"],
        delta_e_medio_lote=round(sum(valores_de) / len(valores_de), 3) if valores_de else None,
        puntuacion_media=round(sum(valores_punt) / len(valores_punt), 1) if valores_punt else None,
        defecto_mas_comun=mas_comun,
    )


@app.get("/dashboard/estadisticas", tags=["Dashboard"])
def estadisticas_globales(db: Session = Depends(get_db)):
    """Estadísticas globales para la pantalla principal del dashboard."""
    total_placas = db.query(Placa).count()
    total_inspecciones = db.query(Inspeccion).count()

    aprobadas = db.query(Inspeccion).filter(Inspeccion.estado == "aprobado").count()
    advertencias = db.query(Inspeccion).filter(Inspeccion.estado == "advertencia").count()
    rechazadas = db.query(Inspeccion).filter(Inspeccion.estado == "rechazado").count()

    total_defectos = db.query(Defecto).count()

    return {
        "total_placas": total_placas,
        "total_inspecciones": total_inspecciones,
        "distribucion_estado": {
            "aprobadas": aprobadas,
            "advertencias": advertencias,
            "rechazadas": rechazadas,
        },
        "total_defectos": total_defectos,
        "tasa_aprobacion": round(aprobadas / total_inspecciones * 100, 1) if total_inspecciones else 0,
    }


@app.get("/dashboard/recientes", tags=["Dashboard"])
def inspecciones_recientes(limite: int = 10, db: Session = Depends(get_db)):
    """Últimas inspecciones para el feed en tiempo real."""
    inspecciones = (
        db.query(Inspeccion)
        .order_by(Inspeccion.creado_en.desc())
        .limit(limite)
        .all()
    )

    resultado = []
    for insp in inspecciones:
        placa = db.query(Placa).filter(Placa.id == insp.placa_id).first()
        resultado.append({
            "inspeccion_id":     insp.id,
            "numero_serie":      placa.numero_serie if placa else "N/A",
            "referencia_color":  placa.referencia_color if placa else "N/A",
            "tipo_material":     placa.tipo_material if placa else "N/A",
            "estado":            insp.estado,
            "puntuacion_global": insp.puntuacion_global,
            "delta_e_medio":     insp.delta_e_medio,
            "num_defectos":      len(insp.defectos),
            "creado_en":         insp.creado_en.isoformat(),
        })

    return resultado


# ─── HELPERS ────────────────────────────────────────────────────────────

def _calcular_estado(data: InspeccionCrear, db: Session) -> str:
    if data.delta_e_medio is None:
        return EstadoInspeccion.PENDIENTE

    placa = db.query(Placa).filter(Placa.id == data.placa_id).first()
    ref = (
        db.query(ReferenciaColor)
        .filter(ReferenciaColor.referencia_color == placa.referencia_color)
        .first()
    ) if placa else None

    umbral_adv = ref.delta_e_advertencia if ref else 1.5
    umbral_rec = ref.delta_e_rechazo if ref else 3.0

    if data.delta_e_maximo and data.delta_e_maximo > umbral_rec:
        return EstadoInspeccion.RECHAZADO
    if data.delta_e_medio > umbral_adv:
        return EstadoInspeccion.ADVERTENCIA
    return EstadoInspeccion.APROBADO


def _calcular_puntuacion(data: InspeccionCrear) -> Optional[float]:
    if data.delta_e_medio is None:
        return None
    score = 100.0
    score -= max(0.0, (data.delta_e_medio - 1.0) * 10)
    return round(max(0.0, score), 1)


def _seed_demo_data():
    """Inserta datos de demo en español para que el frontend tenga contenido."""
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        if db.query(ReferenciaColor).count() > 0:
            return  # ya hay datos

        # Referencias de color del catálogo Cosentino
        refs = [
            ReferenciaColor(
                id=str(uuid.uuid4()), referencia_color="SL-Blanco-Zeus",
                tipo_material="silestone", acabado="pulido",
                lab_L=94.2, lab_a=-0.5, lab_b=2.1,
                delta_e_advertencia=1.5, delta_e_rechazo=3.0,
            ),
            ReferenciaColor(
                id=str(uuid.uuid4()), referencia_color="DK-Kelya",
                tipo_material="dekton", acabado="natural",
                lab_L=22.3, lab_a=0.8, lab_b=1.2,
                delta_e_advertencia=1.5, delta_e_rechazo=3.0,
            ),
            ReferenciaColor(
                id=str(uuid.uuid4()), referencia_color="SL-Gris-Expo",
                tipo_material="silestone", acabado="suede",
                lab_L=58.7, lab_a=-1.2, lab_b=-3.4,
                delta_e_advertencia=1.5, delta_e_rechazo=3.0,
            ),
        ]

        placas = [
            Placa(
                id=str(uuid.uuid4()), lote_id="DKT-2026-003",
                numero_serie="DKT-2026-003-0001", tipo_material="dekton",
                referencia_color="DK-Kelya", ancho_mm=3200, alto_mm=1440, espesor_mm=12,
            ),
            Placa(
                id=str(uuid.uuid4()), lote_id="DKT-2026-003",
                numero_serie="DKT-2026-003-0002", tipo_material="dekton",
                referencia_color="DK-Kelya", ancho_mm=3200, alto_mm=1440, espesor_mm=12,
            ),
            Placa(
                id=str(uuid.uuid4()), lote_id="SL-2026-011",
                numero_serie="SL-2026-011-0001", tipo_material="silestone",
                referencia_color="SL-Blanco-Zeus", ancho_mm=3250, alto_mm=1590, espesor_mm=20,
            ),
        ]

        for r in refs:
            db.add(r)
        for s in placas:
            db.add(s)
        db.commit()

        # Inspecciones de demo
        datos_insp = [
            (placas[0].id, "aprobado", 95.0, 0.8, 1.2, 0.3),
            (placas[1].id, "advertencia", 72.0, 1.8, 2.9, 0.6),
            (placas[2].id, "rechazado", 45.0, 3.4, 5.1, 1.2),
        ]

        insp_ids = []
        for placa_id, estado, score, de_medio, de_max, de_std in datos_insp:
            placa = next(p for p in placas if p.id == placa_id)
            ref = next((r for r in refs if r.referencia_color == placa.referencia_color), refs[0])
            insp = Inspeccion(
                id=str(uuid.uuid4()), placa_id=placa_id,
                tipo_inspeccion="entrada", camara_id="CAM-HYPER-01",
                estado=estado, puntuacion_global=score,
                delta_e_medio=de_medio, delta_e_maximo=de_max, delta_e_desviacion=de_std,
                lab_L_medio=ref.lab_L + 0.5, lab_a_medio=ref.lab_a, lab_b_medio=ref.lab_b,
                parche_gris_aplicado=True,
            )
            db.add(insp)
            db.flush()
            insp_ids.append(insp.id)

        # Defectos de demo
        demo_defectos = [
            Defecto(
                id=str(uuid.uuid4()), inspeccion_id=insp_ids[1],
                tipo_defecto="desviacion_tonal", gravedad="media",
                confianza=0.88, x_mm=450.0, y_mm=320.0,
                ancho_mm=120.0, alto_mm=80.0, area_mm2=9600.0,
                delta_e_local=2.1, descripcion="Desviación tonal leve en zona central",
            ),
            Defecto(
                id=str(uuid.uuid4()), inspeccion_id=insp_ids[2],
                tipo_defecto="arañazo", gravedad="alta",
                confianza=0.95, x_mm=780.0, y_mm=190.0,
                ancho_mm=340.0, alto_mm=4.0, area_mm2=1360.0,
                descripcion="Arañazo lineal profundo",
            ),
            Defecto(
                id=str(uuid.uuid4()), inspeccion_id=insp_ids[2],
                tipo_defecto="error_impresion", gravedad="alta",
                confianza=0.82, x_mm=1200.0, y_mm=700.0,
                ancho_mm=200.0, alto_mm=200.0, area_mm2=40000.0,
                descripcion="Patrón de impresión incorrecto en zona inferior derecha",
            ),
        ]
        for d in demo_defectos:
            db.add(d)
        db.commit()

    finally:
        db.close()

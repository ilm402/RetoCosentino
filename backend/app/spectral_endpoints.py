"""
ENDPOINTS ESPECTRALES — Añadir a main.py
Pegar después de los endpoints existentes, antes de los helpers.

Imports adicionales necesarios al principio de main.py:
  from spectral_schemas import SpectralAnalysisOut, ToneGroupsResponse
  from services.spectral_analysis import analyze_slab_spectral, _tone_classifier
"""

# ─────────────────────────────────────────────
# ANALYZE/SPECTRAL — Pipeline Basler RGB
# ─────────────────────────────────────────────

@app.post("/analyze/spectral", response_model=SpectralAnalysisOut, tags=["Spectral"])
async def analyze_spectral(
    slab_id:   str          = Form(...),
    camera_id: str          = Form(...),
    img_red:   UploadFile   = File(..., description="Foto con LED rojo"),
    img_green: UploadFile   = File(..., description="Foto con LED verde"),
    img_blue:  UploadFile   = File(..., description="Foto con LED azul"),
    has_reference: bool     = Form(False, description="Si True, las fotos son el idílico de referencia"),
    db: Session             = Depends(get_db)
):
    """
    Pipeline espectral completo con iluminación LED secuencial.
    
    Recibe 3 fotos de la Basler acA2 (una por cada LED: rojo, verde, azul)
    y devuelve:
    - Fingerprint espectral de 9 canales
    - Grupo tonal asignado (o nuevo grupo creado)
    - Defectos de impresión vs idílico (si existe referencia)
    - Homogeneidad interna de la plancha
    
    Si has_reference=True, las fotos se guardan como idílico de referencia
    para este color y se usan en futuras comparaciones.
    """
    slab = db.query(Slab).filter(Slab.id == slab_id).first()
    if not slab:
        raise HTTPException(404, "Placa no encontrada")

    # Leer las 3 imágenes
    async def read_img(upload: UploadFile) -> np.ndarray:
        data = await upload.read()
        arr  = np.frombuffer(data, np.uint8)
        img  = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise HTTPException(400, f"No se pudo decodificar {upload.filename}")
        return img

    ir = await read_img(img_red)
    ig = await read_img(img_green)
    ib = await read_img(img_blue)

    # Cargar idílico de referencia si existe
    ref_zone_map = None
    ref_gray     = None
    ref_key = f"reference_{slab.color_ref}"

    if ref_key in _spectral_references:
        ref_zone_map = _spectral_references[ref_key]["zone_map"]
        ref_gray     = _spectral_references[ref_key]["gray"]

    # Si esta es la referencia, no comparamos contra nada
    if has_reference:
        ref_zone_map = None
        ref_gray     = None

    # Ejecutar pipeline
    result = analyze_slab_spectral(
        img_red_bgr=ir,
        img_green_bgr=ig,
        img_blue_bgr=ib,
        slab_width_mm=slab.width_mm,
        slab_height_mm=slab.height_mm,
        reference_zone_map=ref_zone_map,
        reference_gray=ref_gray
    )

    # Si es referencia, guardarla en memoria para futuras comparaciones
    if has_reference:
        from app.services.spectral_analysis import SpectralFingerprintExtractor
        extractor = SpectralFingerprintExtractor()
        zone_map = extractor.extract_zone_map(ir, ig, ib)
        combined_gray = cv2.cvtColor(
            ((ir.astype(float) + ig.astype(float) + ib.astype(float)) / 3
             ).astype(np.uint8),
            cv2.COLOR_BGR2GRAY
        )
        _spectral_references[ref_key] = {
            "zone_map": zone_map,
            "gray": combined_gray,
            "color_ref": slab.color_ref
        }

    # Guardar fingerprint en la BD (en la inspección)
    inspection = Inspection(
        slab_id=slab_id,
        inspection_type="spectral",
        camera_id=camera_id,
        status=result.status,
        overall_score=result.print_quality_score,
        delta_e_mean=result.internal_delta_e_mean,
        delta_e_max=result.internal_delta_e_max,
        pattern_match_score=result.pattern_match_score,
        gray_patch_applied=True,
        capture_metadata={
            "fingerprint":       result.fingerprint.to_dict(),
            "tone_group_id":     result.tone_group_id,
            "tone_group_delta_e": result.tone_group_delta_e,
            "is_new_tone_group": result.is_new_tone_group,
            "internal_homogeneity_score": result.internal_homogeneity_score,
            "rejection_reasons": result.rejection_reasons
        }
    )
    db.add(inspection)
    db.flush()

    # Guardar defectos de impresión
    for pd in result.print_defects:
        defect = Defect(
            inspection_id=inspection.id,
            defect_type="print_error",
            severity="high" if pd.deviation_score > 0.6 else "medium",
            confidence=pd.deviation_score,
            x_mm=pd.x_mm, y_mm=pd.y_mm,
            width_mm=pd.width_mm, height_mm=pd.height_mm,
            delta_e_local=pd.delta_e_local,
            description=pd.description
        )
        db.add(defect)

    db.commit()

    return SpectralAnalysisOut(
        slab_id=slab_id,
        camera_id=camera_id,
        created_at=inspection.created_at,
        fingerprint=result.fingerprint,
        tone_group_id=result.tone_group_id,
        tone_group_delta_e=result.tone_group_delta_e or 0.0,
        is_new_tone_group=result.is_new_tone_group,
        internal_delta_e_mean=result.internal_delta_e_mean,
        internal_delta_e_max=result.internal_delta_e_max,
        internal_homogeneity_score=result.internal_homogeneity_score,
        print_defects=result.print_defects,
        print_quality_score=result.print_quality_score,
        pattern_match_score=result.pattern_match_score,
        status=result.status,
        rejection_reasons=result.rejection_reasons
    )


@app.get("/tone-groups", response_model=ToneGroupsResponse, tags=["Spectral"])
def get_tone_groups():
    """
    Lista todos los grupos tonales detectados en la sesión.
    Útil para el dashboard de clasificación de planchas.
    Permite al cliente saber qué planchas juntar en la misma obra.
    """
    groups = _tone_classifier.get_groups_summary()
    return ToneGroupsResponse(
        total_groups=len(groups),
        groups=groups
    )


@app.get("/tone-groups/{group_id}/slabs", tags=["Spectral"])
def get_slabs_by_tone_group(group_id: str, db: Session = Depends(get_db)):
    """
    Lista las planchas clasificadas en un grupo tonal específico.
    Endpoint clave para el operario que prepara un pedido de obra.
    """
    # Buscar inspecciones espectrales con este grupo tonal
    inspections = db.query(Inspection).filter(
        Inspection.inspection_type == "spectral"
    ).all()

    matching_slabs = []
    for insp in inspections:
        if not insp.capture_metadata:
            continue
        meta = insp.capture_metadata
        if meta.get("tone_group_id") == group_id:
            slab = db.query(Slab).filter(Slab.id == insp.slab_id).first()
            if slab:
                matching_slabs.append({
                    "slab_id":       slab.id,
                    "serial_number": slab.serial_number,
                    "color_ref":     slab.color_ref,
                    "material":      slab.material_type,
                    "tone_delta_e":  meta.get("tone_group_delta_e"),
                    "inspected_at":  insp.created_at.isoformat()
                })

    return {
        "group_id": group_id,
        "total": len(matching_slabs),
        "slabs": matching_slabs
    }


# ─── Almacén en memoria de idílicos de referencia ──────────────────────────
# En producción: guardar zone_maps en BD o en almacenamiento de objetos (S3/Supabase Storage)
_spectral_references: dict = {}

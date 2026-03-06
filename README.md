# Cosentino Quality Vision System — Backend

Sistema integrado para los **Retos 5 y 6** del hackathon Cosentino.
Inspección automática de placas Silestone® y Dekton® mediante visión hiperespectral.

---

## Arquitectura

```
┌─────────────────────────────────────────────────────────────────┐
│                    CÁMARA HIPERESPECTRAL                        │
│              (Specim FX10 / Headwall Photonics)                 │
└───────────────────────┬─────────────────────────────────────────┘
                        │ imagen RAW + metadatos
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│                  PIPELINE DE PROCESAMIENTO                       │
│                                                                 │
│  1. Corrección iluminación (parche gris → normalización Lab)    │
│  2. Mapa ΔE2000 (píxel a píxel vs. color de referencia)        │
│  3. Detección morfológica de defectos físicos                   │
│  4. Análisis de patrón de impresión (beta/veta)                 │
│  5. Score global de calidad (0–100)                             │
└───────────────────────┬─────────────────────────────────────────┘
                        │ InspectionOut + DefectOut[]
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI REST API                              │
│                                                                 │
│  POST /analyze          ← endpoint principal (cámara)          │
│  GET  /dashboard/stats  ← métricas globales                    │
│  GET  /dashboard/batch  ← resumen por lote                     │
│  GET  /slabs            ← gestión de placas                    │
│  GET  /inspections      ← historial de inspecciones            │
│  GET  /defects          ← defectos con coordenadas mm          │
└───────────────────────┬─────────────────────────────────────────┘
                        │ JSON
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│              FRONTEND (vercel/v0 — tu compañero)                │
│                                                                 │
│  Dashboard de producción    App del operario                    │
│  · Mapa de defectos         · Registro de incidencias          │
│  · Histórico por lote       · Comparativa tonal                │
│  · Alertas en tiempo real   · Trazabilidad placa               │
└─────────────────────────────────────────────────────────────────┘
```

---

## Estructura del proyecto (Monorepo)

```
RetoCosentino/
├── backend/                     # FastAPI app + Base de Datos
│   ├── main.py                  # Endpoints (FastAPI)
│   ├── database.py              # Modelos SQLAlchemy + conexión a Supabase
│   ├── schemas.py               # Esquemas Pydantic
│   ├── image_processing.py      # Lógica de visión por computador
│   ├── requirements.txt         # Dependencias Python
│   └── .env                     # Credenciales (Supabase)
├── frontend/                    # App Web (React / Next.js / v0)
├── data/                        # Datos y assets
│   └── processed_images/        # Resultados del análisis de calidad
├── infra/                       # Infraestructura y despliegue (Docker, etc.)
├── docs/                        # Documentación del hackathon
└── README.md
```

---

## Datos que recoge el sistema por placa

### Identificación
| Campo | Descripción |
|---|---|
| `serial_number` | Identificador único de la placa (ej. DKT-2026-003-0042) |
| `batch_id` | Lote de producción |
| `material_type` | silestone / dekton |
| `color_ref` | Referencia del catálogo Cosentino |

### Dimensiones
| Campo | Descripción |
|---|---|
| `width_mm` / `height_mm` | Dimensiones reales en mm |
| `thickness_mm` | Espesor (8, 12, 20, 30 mm) |

### Métricas de color (post-corrección parche gris)
| Campo | Descripción |
|---|---|
| `delta_e_mean` | ΔE2000 medio vs. referencia. <1=ok, 1-3=warning, >3=reject |
| `delta_e_max` | ΔE máximo detectado en cualquier punto |
| `delta_e_std` | Desviación estándar (homogeneidad de la placa) |
| `lab_L/a/b_mean` | Valores CIELab medios (iluminante D65) |

### Análisis de patrón
| Campo | Descripción |
|---|---|
| `pattern_match_score` | 0–1, coincidencia con la beta de referencia |
| `pattern_deviation` | Mapa de zonas con desviación del patrón |

### Defectos (coordenadas en mm sobre la placa)
| Campo | Descripción |
|---|---|
| `defect_type` | scratch / chip / crack / print_error / tonal_deviation / stain / pore / edge_defect |
| `severity` | low / medium / high |
| `x_mm`, `y_mm` | Centro del defecto en mm desde esquina superior izquierda |
| `width_mm`, `height_mm` | Bounding box del defecto |
| `area_mm2` | Área afectada |
| `delta_e_local` | ΔE en el punto exacto del defecto |
| `confidence` | Confianza del detector (0–1) |

---

## Setup y arranque

```bash
# 1. Entrar a la carpeta del backend
cd backend

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Arrancar servidor
uvicorn main:app --reload --port 8000

# 4. Documentación interactiva
# http://localhost:8000/docs
```

---

## Endpoints principales para el frontend

```
# Dashboard principal
GET  /dashboard/stats
GET  /dashboard/recent?limit=10
GET  /dashboard/batch/{batch_id}

# Detalle de una placa
GET  /slabs/{slab_id}
GET  /slabs/{slab_id}/inspections
GET  /inspections/{id}/defects

# Inspección automática (desde cámara)
POST /analyze
  Form: slab_id, camera_id, inspection_type
  File: image (JPG/PNG de la cámara hiperespectral)

# Catálogo de referencias
GET  /references
```

---

## Demo vs. Producción

| | Demo (hackathon) | Producción recomendada |
|---|---|---|
| Base de datos | SQLite (un archivo) | PostgreSQL 15 + TimescaleDB |
| Procesamiento | Síncrono en request | Celery + Redis (workers async) |
| ΔE2000 | Aproximación vectorizada | Implementación full CIE2000 |
| Detección defectos | OpenCV morfológico | YOLO v8 / Mask R-CNN entrenado |
| Cámara | Imagen simulada | SDK Specim FX10 / Headwall |
| Deploy | Local / uvicorn | Docker + Kubernetes |

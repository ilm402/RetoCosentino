# Cosentino Quality Vision System

Sistema para los **Retos 5 y 6** del hackathon Cosentino.
Inspección de calidad de placas Silestone® y Dekton®.

---

## Estructura del proyecto (Monorepo)

```
RetoCosentino/
├── backend/                          # FastAPI + Supabase
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                   # Endpoints de la API
│   │   ├── database.py               # Modelos SQLAlchemy + conexión
│   │   ├── schemas.py                # Esquemas Pydantic
│   │   └── image_processing.py       # Placeholder (pendiente de cámaras)
│   ├── requirements.txt
│   └── .env                          # Credenciales Supabase (no se sube)
├── frontend/                         # App Web (Vercel/v0)
├── data/                             # Retos del hackathon
├── infra/                            # Infraestructura
├── docs/                             # Documentación
└── README.md
```

---

## Setup y arranque

```bash
# 1. Entrar al backend
cd backend

# 2. Crear entorno virtual e instalar dependencias
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2.5. Parar el proceso 8000 para asegurarnos que no este en uso
Stop-Process -Id (Get-NetTCPConnection -LocalPort 8000).OwningProcess -Force

# 3. Arrancar servidor
uvicorn app.main:app --reload --port 8000

# 4. Documentación interactiva
# http://localhost:8000/docs
```

---

## Endpoints principales

```
GET  /                              → Estado de la API
GET  /placas                        → Listar placas
POST /placas                        → Crear placa
GET  /placas/{id}                   → Placa + última inspección

POST /inspecciones                  → Crear inspección
GET  /inspecciones/{id}             → Detalle inspección
GET  /placas/{id}/inspecciones      → Historial

POST /defectos                      → Registrar defecto
GET  /inspecciones/{id}/defectos    → Defectos de una inspección

GET  /referencias                   → Catálogo de colores
POST /referencias                   → Nuevo color de referencia

GET  /dashboard/estadisticas        → Métricas globales
GET  /dashboard/recientes           → Últimas inspecciones
GET  /dashboard/lote/{lote_id}      → Resumen por lote
```

---

## Esquema de la base de datos

### Placas (`placas`)
| Campo | Tipo | Descripción |
|---|---|---|
| `numero_serie` | string | Identificador único (ej. DKT-2026-003-0042) |
| `lote_id` | string | Lote de producción |
| `tipo_material` | enum | `silestone` / `dekton` |
| `referencia_color` | string | Color del catálogo Cosentino |
| `ancho_mm` / `alto_mm` / `espesor_mm` | float | Dimensiones |

### Inspecciones (`inspecciones`)
| Campo | Tipo | Descripción |
|---|---|---|
| `estado` | enum | `pendiente` / `aprobado` / `advertencia` / `rechazado` |
| `puntuacion_global` | float | Score de calidad (0–100) |
| `delta_e_medio` | float | ΔE medio vs referencia |
| `delta_e_maximo` | float | ΔE máximo detectado |

### Defectos (`defectos`)
| Campo | Tipo | Descripción |
|---|---|---|
| `tipo_defecto` | enum | `arañazo` / `desconchado` / `grieta` / `mancha` / `poro` / ... |
| `gravedad` | enum | `baja` / `media` / `alta` |
| `x_mm` / `y_mm` | float | Coordenadas del defecto sobre la placa |
| `confianza` | float | Confianza del detector (0–1) |

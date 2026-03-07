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
# 1. Configuración de Variables de Entorno (.env)
En la carpeta `backend/`, crea un archivo llamado `.env` con el siguiente contenido:
```env
DATABASE_URL=postgresql://<usuario>:<password>@<host>:<puerto>/postgres
```
*Nota: Reemplaza con tus credenciales de Supabase o tu base de datos local.*

# 2. Setup del Backend
```bash
# Entrar al backend
cd backend

# Crear entorno virtual e instalar dependencias
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Generar datos de prueba realistas (108 planchas: 74 OK / 34 Defectuosas)
python -c "from app.main import _seed_demo_data; _seed_demo_data()"

# Arrancar servidor
uvicorn app.main:app --reload --port 8000
```
*La documentación interactiva estará en [http://localhost:8000/docs](http://localhost:8000/docs)*

# 3. Setup del Frontend
```bash
# Entrar al frontend
cd ../frontend

# Instalar dependencias
npm install

# Arrancar entorno de desarrollo
npm run dev
```
*La aplicación estará en [http://localhost:3000](http://localhost:3000)*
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

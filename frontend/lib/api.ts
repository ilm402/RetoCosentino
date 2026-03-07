/**
 * API client — centraliza las llamadas al backend FastAPI.
 * En desarrollo: proxy via Next.js rewrites → http://localhost:8000
 */

import type { Slab } from "@/lib/types"

const API_BASE = "/api"

export async function fetchPlacas(): Promise<Slab[]> {
  const res = await fetch(`${API_BASE}/placas`, { cache: "no-store" })
  if (!res.ok) throw new Error("Error al cargar placas")
  return res.json()
}

export async function crearPlaca(slab: Slab): Promise<Slab> {
  const res = await fetch(`${API_BASE}/placas`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(slab),
  })
  if (!res.ok) throw new Error("Error al crear placa")
  return res.json()
}

export async function fetchEstadisticas() {
  const res = await fetch(`${API_BASE}/estadisticas`, { cache: "no-store" })
  if (!res.ok) throw new Error("Error al cargar estadísticas")
  return res.json()
}

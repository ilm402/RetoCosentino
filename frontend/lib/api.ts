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

export async function eliminarPlaca(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/placas/${id}`, {
    method: "DELETE",
  })
  if (!res.ok) throw new Error("Error al eliminar placa")
}

export async function actualizarPlaca(id: string, slab: Partial<Slab>): Promise<Slab> {
  const res = await fetch(`${API_BASE}/placas/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(slab),
  })
  if (!res.ok) throw new Error("Error al actualizar placa")
  return res.json()
}

// CATALOGO
export async function fetchCatalogo(tipo?: string): Promise<any[]> {
  const url = tipo ? `${API_BASE}/catalogo?tipo=${tipo}` : `${API_BASE}/catalogo`
  const res = await fetch(url)
  if (!res.ok) throw new Error("Error al cargar el catálogo")
  return res.json()
}

export async function añadirAlCatalogo(data: { tipo: string, nombre: string, url_imagen: string }): Promise<any> {
  const res = await fetch(`${API_BASE}/catalogo`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  })
  if (!res.ok) throw new Error("Error al añadir al catálogo")
  return res.json()
}

export async function borrarDelCatalogo(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/catalogo/${id}`, {
    method: "DELETE",
  })
  if (!res.ok) throw new Error("Error al borrar del catálogo")
}

export async function fetchEstadisticas() {
  const res = await fetch(`${API_BASE}/estadisticas`, { cache: "no-store" })
  if (!res.ok) throw new Error("Error al cargar estadísticas")
  return res.json()
}

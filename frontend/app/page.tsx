"use client"

import { useState, useEffect } from "react"
import { Header } from "@/components/header"
import { StatsCards } from "@/components/stats-cards"
import { SlabGrid } from "@/components/slab-grid"
import { AddSlabDialog } from "@/components/add-slab-dialog"
import { fetchPlacas, crearPlaca } from "@/lib/api"
import { mockSlabs as fallbackSlabs } from "@/lib/mock-data"
import type { Slab } from "@/lib/types"

export default function HomePage() {
  const [slabs, setSlabs] = useState<Slab[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchPlacas()
      .then(setSlabs)
      .catch(() => setSlabs(fallbackSlabs))  // fallback a datos mock si la API falla
      .finally(() => setLoading(false))
  }, [])

  const today = new Date().toLocaleDateString("es-ES", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  })

  const handleAddSlab = async (newSlab: Slab) => {
    try {
      const saved = await crearPlaca(newSlab)
      setSlabs(prev => [saved, ...prev])
    } catch {
      // Si falla la API, al menos lo añadimos localmente
      setSlabs(prev => [newSlab, ...prev])
    }
  }

  const dektonCount = slabs.filter((s) => s.type === "dekton").length
  const silestoneCount = slabs.filter((s) => s.type === "silestone").length
  const todayCount = slabs.filter((s) => s.date === today).length
  const okCount = slabs.filter((s) => s.status === "ok").length
  const defectuosaCount = slabs.filter((s) => s.status === "defectuosa").length

  if (loading) {
    return (
      <div className="min-h-screen bg-[#f5f5f5] flex items-center justify-center">
        <p className="text-muted-foreground">Cargando planchas...</p>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-[#f5f5f5]">
      <Header />
      
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <h1 className="text-2xl font-bold text-foreground">
              Registro de Planchas
            </h1>
            <p className="text-muted-foreground mt-1">
              Gestion y visualizacion de planchas Dekton y Silestone
            </p>
          </div>
          <AddSlabDialog onAddSlab={handleAddSlab} />
        </div>

        <StatsCards
          total={slabs.length}
          dektonCount={dektonCount}
          silestoneCount={silestoneCount}
          todayCount={todayCount}
          okCount={okCount}
          defectuosaCount={defectuosaCount}
        />

        <SlabGrid slabs={slabs} />
      </main>

      <footer className="bg-[#1a1a1a] text-white/60 py-4 mt-8">
        <div className="container mx-auto px-4 text-center text-sm">
          <p>Cosentino - Sistema de Registro de Planchas</p>
        </div>
      </footer>
    </div>
  )
}

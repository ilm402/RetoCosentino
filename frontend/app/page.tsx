"use client"

import { useState, useEffect } from "react"
import { Header } from "@/components/header"
import { StatsCards } from "@/components/stats-cards"
import { SlabGrid } from "@/components/slab-grid"
import { AddSlabDialog } from "@/components/add-slab-dialog"
import { fetchPlacas } from "@/lib/api"
import { mockSlabs as fallbackSlabs } from "@/lib/mock-data"
import type { Slab } from "@/lib/types"

export default function HomePage() {
  const [slabs, setSlabs] = useState<Slab[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchPlacas()
      .then(setSlabs)
      .catch((err) => {
        console.error("API Error:", err)
        setSlabs(fallbackSlabs)
      })
      .finally(() => setLoading(false))
  }, [])

  const today = new Date().toLocaleDateString("es-ES", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  })

  const handleAddSlab = (newSlab: Slab) => {
    setSlabs(prev => [newSlab, ...prev])
  }

  const dektonCount = slabs.filter((s) => s.type === "dekton").length
  const silestoneCount = slabs.filter((s) => s.type === "silestone").length
  const todayCount = slabs.filter((s) => s.date === today).length
  const okCount = slabs.filter((s) => s.status === "ok").length
  const defectuosaCount = slabs.filter((s) => s.status === "defectuosa").length

  if (loading) {
    return (
      <div className="min-h-screen bg-[#f5f5f5] flex items-center justify-center">
        <div className="text-center space-y-4">
          <div className="animate-spin h-8 w-8 border-4 border-[#1a1a1a] border-t-transparent rounded-full mx-auto" />
          <p className="text-muted-foreground animate-pulse">Sincronizando con Supabase...</p>
        </div>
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
              Gestion y visualizacion de planchas Dekton® y Silestone®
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

        <SlabGrid slabs={slabs} setSlabs={setSlabs} />
      </main>

      <footer className="bg-[#1a1a1a] text-white/60 py-4 mt-8">
        <div className="container mx-auto px-4 text-center text-sm">
          <p>Cosentino - Calidad Visión Artificial</p>
        </div>
      </footer>
    </div>
  )
}

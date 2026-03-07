"use client"

import { useState, useEffect } from "react"
import { Header } from "@/components/header"
import { DesignerSearch } from "@/components/designer-search"
import { fetchPlacas } from "@/lib/api"
import { mockSlabs as fallbackSlabs } from "@/lib/mock-data"
import type { Slab } from "@/lib/types"

export default function BuscadorPage() {
  const [slabs, setSlabs] = useState<Slab[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchPlacas()
      .then(setSlabs)
      .catch(() => setSlabs(fallbackSlabs))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="min-h-screen bg-[#f5f5f5]">
      <Header />
      
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div>
          <h1 className="text-2xl font-bold text-foreground">
            Buscador de Planchas para Diseño
          </h1>
          <p className="text-muted-foreground mt-1">
            Selecciona el área que necesitas y encuentra planchas compatibles
          </p>
        </div>

        {loading ? (
          <p className="text-muted-foreground text-center py-12">Cargando planchas...</p>
        ) : (
          <DesignerSearch slabs={slabs} />
        )}
      </main>

      <footer className="bg-[#1a1a1a] text-white/60 py-4 mt-8">
        <div className="container mx-auto px-4 text-center text-sm">
          <p>Cosentino - Sistema de Registro de Planchas</p>
        </div>
      </footer>
    </div>
  )
}

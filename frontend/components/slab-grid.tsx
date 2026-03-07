"use client"

import { useState } from "react"
import { Search, SlidersHorizontal } from "lucide-react"
import { Input } from "@/components/ui/input"
import { SlabCard } from "@/components/slab-card"
import { FilterTabs, type FilterType, type StatusFilter, type DefectFilter } from "@/components/filter-tabs"
import type { Slab, DefectType } from "@/lib/types"

interface SlabGridProps {
  slabs: Slab[]
}

export function SlabGrid({ slabs }: SlabGridProps) {
  const [activeFilter, setActiveFilter] = useState<FilterType>("all")
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all")
  const [defectFilter, setDefectFilter] = useState<DefectFilter>("all")
  const [searchQuery, setSearchQuery] = useState("")

  const filteredSlabs = slabs.filter((slab) => {
    const matchesType = activeFilter === "all" || slab.type === activeFilter
    const matchesStatus = statusFilter === "all" || slab.status === statusFilter
    const matchesDefect = 
      defectFilter === "all" || 
      (slab.defects && slab.defects.some(d => d.type === defectFilter))
    const matchesSearch =
      slab.lot.toLowerCase().includes(searchQuery.toLowerCase()) ||
      slab.tone.toLowerCase().includes(searchQuery.toLowerCase())
    
    return matchesType && matchesStatus && matchesDefect && matchesSearch
  })

  // Filtrar por tipo de material primero para contar defectos
  const slabsForCounting = activeFilter === "all" 
    ? slabs 
    : slabs.filter(s => s.type === activeFilter)

  // Contar defectos por tipo (basado en el filtro de material activo)
  const defectTypeCounts: Record<DefectType, number> = {
    superficie: 0,
    patron: 0,
    estructural: 0,
    geometrico: 0,
  }
  
  slabsForCounting.forEach(slab => {
    if (slab.defects) {
      slab.defects.forEach(defect => {
        defectTypeCounts[defect.type]++
      })
    }
  })

  const counts = {
    all: slabs.length,
    dekton: slabs.filter((s) => s.type === "dekton").length,
    silestone: slabs.filter((s) => s.type === "silestone").length,
    ok: slabs.filter((s) => s.status === "ok").length,
    defectuosa: slabs.filter((s) => s.status === "defectuosa").length,
    defectTypes: defectTypeCounts,
  }

  // Reset defect filter when status filter changes
  const handleStatusFilterChange = (filter: StatusFilter) => {
    setStatusFilter(filter)
    if (filter !== "defectuosa") {
      setDefectFilter("all")
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4">
        <FilterTabs
          activeFilter={activeFilter}
          onFilterChange={setActiveFilter}
          statusFilter={statusFilter}
          onStatusFilterChange={handleStatusFilterChange}
          defectFilter={defectFilter}
          onDefectFilterChange={setDefectFilter}
          counts={counts}
        />
        
        <div className="relative w-full sm:w-72">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Buscar por lote o tono..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-10"
          />
        </div>
      </div>

      {filteredSlabs.length === 0 ? (
        <div className="text-center py-12 text-muted-foreground">
          <SlidersHorizontal className="h-12 w-12 mx-auto mb-4 opacity-50" />
          <p className="text-lg">No se encontraron planchas</p>
          <p className="text-sm">Prueba con otros filtros o términos de búsqueda</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {filteredSlabs.map((slab) => (
            <SlabCard key={slab.id} slab={slab} />
          ))}
        </div>
      )}
    </div>
  )
}

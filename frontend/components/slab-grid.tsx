"use client"

import { useState, useMemo, useEffect } from "react"
import { Search, Package } from "lucide-react"
import { Input } from "@/components/ui/input"
import { SlabCard } from "@/components/slab-card"
import { FilterTabs, type FilterType, type StatusFilter, type DefectFilter } from "@/components/filter-tabs"
import { AddSlabDialog } from "@/components/add-slab-dialog"
import { eliminarPlaca, fetchCatalogo } from "@/lib/api"
import type { Slab, DefectType } from "@/lib/types"

interface SlabGridProps {
  slabs: Slab[]
  setSlabs?: (slabs: Slab[] | ((prev: Slab[]) => Slab[])) => void
}

export function SlabGrid({ slabs, setSlabs }: SlabGridProps) {
  const [activeFilter, setActiveFilter] = useState<FilterType>("all")
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all")
  const [defectFilter, setDefectFilter] = useState<DefectFilter>("all")
  const [colorFilter, setColorFilter] = useState<string | "all">("all")
  const [availableColors, setAvailableColors] = useState<any[]>([])
  const [searchQuery, setSearchQuery] = useState("")
  
  // Edit state
  const [editingSlab, setEditingSlab] = useState<Slab | null>(null)
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false)

  // Fetch available colors for the selected material
  useEffect(() => {
    if (activeFilter !== "all") {
      fetchCatalogo(activeFilter)
        .then(setAvailableColors)
        .catch(console.error)
    } else {
      setAvailableColors([])
      setColorFilter("all")
    }
  }, [activeFilter])

  const filteredSlabs = slabs.filter((slab) => {
    // Filter by material type
    if (activeFilter !== "all" && slab.type !== activeFilter) return false

    // Filter by color - Use case-insensitive comparison or trim if necessary
    if (activeFilter !== "all" && colorFilter !== "all") {
      if (!slab.name || slab.name.toLowerCase() !== colorFilter.toLowerCase()) return false
    }

    // Filter by status
    if (statusFilter !== "all" && slab.status !== statusFilter) return false
    
    // Filter by specific defect type
    if (statusFilter === "defectuosa" && defectFilter !== "all") {
      const hasDefectType = slab.defects?.some(d => d.type === defectFilter)
      if (!hasDefectType) return false
    }
    
    // Filter by search query (lot or name)
    if (searchQuery) {
      const query = searchQuery.toLowerCase()
      const lotMatch = slab.lot.toLowerCase().includes(query)
      const nameMatch = slab.name?.toLowerCase().includes(query)
      if (!lotMatch && !nameMatch) return false
    }
    
    return true
  })

  const counts = useMemo(() => {
    const defectTypes: Record<DefectType, number> = {
      superficie: 0,
      patron: 0,
      estructural: 0,
      geometrico: 0
    }

    slabs.forEach(slab => {
      if (slab.status === "defectuosa" && slab.defects) {
        const types = new Set(slab.defects.map(d => d.type))
        types.forEach(t => { defectTypes[t]++ })
      }
    })

    return {
      all: slabs.length,
      dekton: slabs.filter(s => s.type === "dekton").length,
      silestone: slabs.filter(s => s.type === "silestone").length,
      ok: slabs.filter(s => s.status === "ok").length,
      defectuosa: slabs.filter(s => s.status === "defectuosa").length,
      defectTypes
    }
  }, [slabs])

  const handleDelete = async (id: string) => {
    try {
      await eliminarPlaca(id)
      setSlabs?.((prev: Slab[]) => prev.filter(s => s.id !== id))
    } catch (error) {
      console.error("Error deleting slab:", error)
      alert("No se pudo eliminar la plancha")
    }
  }

  const handleEdit = (slab: Slab) => {
    setEditingSlab(slab)
    setIsEditDialogOpen(true)
  }

  const handleSlabUpdate = (updatedSlab: Slab) => {
    setSlabs?.((prev: Slab[]) => {
      const exists = prev.find(s => s.id === updatedSlab.id)
      if (exists) {
        return prev.map(s => s.id === updatedSlab.id ? updatedSlab : s)
      } else {
        return [updatedSlab, ...prev]
      }
    })
  }

  return (
    <div className="space-y-6">
      <FilterTabs 
        activeFilter={activeFilter}
        onFilterChange={setActiveFilter}
        statusFilter={statusFilter}
        onStatusFilterChange={setStatusFilter}
        onDefectFilterChange={setDefectFilter}
        defectFilter={defectFilter}
        onColorFilterChange={setColorFilter}
        colorFilter={colorFilter}
        availableColors={availableColors}
        counts={counts}
      />

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Buscar por lote o nombre..."
          className="pl-10 h-11 bg-white border-0 shadow-sm"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
      </div>

      {filteredSlabs.length === 0 ? (
        <div className="text-center py-16 bg-white rounded-2xl border-2 border-dashed shadow-sm">
          <Package className="h-12 w-12 mx-auto text-muted-foreground opacity-20 mb-4" />
          <p className="text-muted-foreground">No se encontraron planchas con estos filtros</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredSlabs.map((slab) => (
            <SlabCard 
              key={slab.id} 
              slab={slab} 
              onDelete={handleDelete} 
              onEdit={handleEdit}
            />
          ))}
        </div>
      )}

      {/* Hidden Edit Dialog */}
      {editingSlab && (
        <AddSlabDialog 
          open={isEditDialogOpen}
          onOpenChange={setIsEditDialogOpen}
          mode="edit"
          slab={editingSlab}
          onAddSlab={handleSlabUpdate}
        />
      )}
    </div>
  )
}

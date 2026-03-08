"use client"

import { useState, useMemo } from "react"
import { Search, Filter, Plus, ChevronDown, ChevronUp } from "lucide-react"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { SlabCard } from "@/components/slab-card"
import { FilterTabs } from "@/components/filter-tabs"
import { StatsCards } from "@/components/stats-cards"
import { AddSlabDialog } from "@/components/add-slab-dialog"
import type { Slab, SlabType, SlabStatus, DefectType } from "@/lib/types"
import { cn } from "@/lib/utils"

interface SlabGridProps {
  slabs: Slab[]
  setSlabs: React.Dispatch<React.SetStateAction<Slab[]>>
  onAddSlab: (slab: Slab) => void
}

export function SlabGrid({ slabs, setSlabs, onAddSlab }: SlabGridProps) {
  const [searchTerm, setSearchTerm] = useState("")
  const [activeFilter, setActiveFilter] = useState<SlabType | "all">("all")
  const [statusFilter, setStatusFilter] = useState<SlabStatus | "all">("all")
  const [defectFilter, setDefectFilter] = useState<DefectType | "all">("all")
  const [colorFilter, setColorFilter] = useState<string | "all">("all")
  const [showFilters, setShowFilters] = useState(false)
  const [activeToday, setActiveToday] = useState(false)
  const [editingSlab, setEditingSlab] = useState<Slab | null>(null)
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false)

  const todayStr = new Date().toLocaleDateString("es-ES", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  })

  // Estadísticas para las tarjetas superiores
  const stats = useMemo(() => {
    return {
      total: slabs.length,
      dekton: slabs.filter(s => s.type === "dekton").length,
      silestone: slabs.filter(s => s.type === "silestone").length,
      ok: slabs.filter(s => s.status === "ok").length,
      defectuosa: slabs.filter(s => s.status === "defectuosa").length,
      today: slabs.filter(s => s.date === todayStr).length,
    }
  }, [slabs, todayStr])

  const filteredSlabs = useMemo(() => {
    return slabs.filter((slab) => {
      const matchesSearch = 
        slab.lot.toLowerCase().includes(searchTerm.toLowerCase()) ||
        slab.name.toLowerCase().includes(searchTerm.toLowerCase())
      
      const matchesType = activeFilter === "all" || slab.type === activeFilter
      const matchesStatus = statusFilter === "all" || slab.status === statusFilter
      const matchesDefect = 
        defectFilter === "all" || 
        (slab.defects && slab.defects.some(d => d.type === defectFilter))
      const matchesColor = colorFilter === "all" || slab.name === colorFilter
      const matchesToday = !activeToday || slab.date === todayStr
      
      return matchesSearch && matchesType && matchesStatus && matchesDefect && matchesColor && matchesToday
    })
  }, [slabs, searchTerm, activeFilter, statusFilter, defectFilter, colorFilter, activeToday, todayStr])

  const availableColors = useMemo(() => {
    if (activeFilter === "all") return []
    const colorsMap = new Map()
    slabs
      .filter(s => s.type === activeFilter)
      .forEach(s => {
        if (!colorsMap.has(s.name)) {
          colorsMap.set(s.name, { id: s.name, nombre: s.name, url_imagen: s.imageUrl })
        }
      })
    return Array.from(colorsMap.values())
  }, [slabs, activeFilter])

  const counts = useMemo(() => ({
    all: slabs.length,
    dekton: slabs.filter(s => s.type === "dekton").length,
    silestone: slabs.filter(s => s.type === "silestone").length,
    ok: slabs.filter(s => s.status === "ok").length,
    defectuosa: slabs.filter(s => s.status === "defectuosa").length,
    defectTypes: {
      superficie: slabs.filter(s => s.defects?.some(d => d.type === "superficie")).length,
      patron: slabs.filter(s => s.defects?.some(d => d.type === "patron")).length,
      estructural: slabs.filter(s => s.defects?.some(d => d.type === "estructural")).length,
      geometrico: slabs.filter(s => s.defects?.some(d => d.type === "geometrico")).length,
    }
  }), [slabs])

  const handleStatFilter = (type: string, value: any) => {
    if (type === 'material') {
      setActiveFilter(value);
      if (value === 'all') {
        setStatusFilter('all');
        setActiveToday(false);
      }
    } else if (type === 'status') {
      setStatusFilter(value);
    } else if (type === 'today') {
      setActiveToday(value);
    }
  }

  const handleDeleteSlab = (id: string) => {
    setSlabs(prev => prev.filter(s => s.id !== id))
  }

  const handleEditSlab = (updatedSlab: Slab) => {
    setSlabs(prev => prev.map(s => s.id === updatedSlab.id ? updatedSlab : s))
    setEditingSlab(null)
    setIsEditDialogOpen(false)
  }

  const startEditSlab = (slab: Slab) => {
    setEditingSlab(slab)
    setIsEditDialogOpen(true)
  }

  return (
    <div className="space-y-6">
      {/* 1. Tarjetas de Estadísticas Interactuables (Actúan como filtros rápidos) */}
      <StatsCards 
        total={stats.total}
        dektonCount={stats.dekton}
        silestoneCount={stats.silestone}
        okCount={stats.ok}
        defectuosaCount={stats.defectuosa}
        todayCount={stats.today}
        activeMaterial={activeFilter}
        activeStatus={statusFilter}
        activeToday={activeToday}
        onFilterChange={handleStatFilter}
      />

      {/* 2. Barra de Acciones Unificada (Search + Add + Options) */}
      <div className="flex flex-col md:flex-row gap-4 items-center bg-white p-4 rounded-xl shadow-sm border border-gray-100">
        <div className="relative flex-1 w-full">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Buscar por lote o modelo..."
            className="pl-10 h-11 bg-gray-50/50 border-gray-200 focus:bg-white transition-all rounded-lg"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>
        
        <div className="flex gap-2 w-full md:w-auto">
          <Button 
            variant={showFilters ? "default" : "outline"} 
            className={cn(
              "h-11 px-4 gap-2 font-medium rounded-lg transition-all",
              showFilters ? "bg-[#1a1a1a] text-white" : "hover:bg-gray-100"
            )}
            onClick={() => setShowFilters(!showFilters)}
          >
            <Filter className="h-4 w-4" />
            <span>Filtros</span>
            {showFilters ? <ChevronUp className="h-4 w-4 ml-1" /> : <ChevronDown className="h-4 w-4 ml-1" />}
          </Button>
          
          <AddSlabDialog 
            onAddSlab={onAddSlab}
            trigger={
              <Button className="h-11 px-6 bg-[#1a1a1a] hover:bg-[#333] text-white gap-2 font-bold rounded-lg shadow-md transition-all active:scale-95">
                <Plus className="h-5 w-5" />
                <span>Nueva Plancha</span>
              </Button>
            }
          />
        </div>
      </div>

      {/* 3. Filtros Avanzados Colapsables */}
      {showFilters && (
        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100 animate-in fade-in slide-in-from-top-4 duration-300">
          <FilterTabs
            activeFilter={activeFilter}
            onFilterChange={setActiveFilter}
            statusFilter={statusFilter}
            onStatusFilterChange={setStatusFilter}
            defectFilter={defectFilter}
            onDefectFilterChange={setDefectFilter}
            colorFilter={colorFilter}
            onColorFilterChange={setColorFilter}
            availableColors={availableColors}
            counts={counts}
          />
          
          <div className="mt-4 flex justify-end">
            <Button 
              variant="ghost" 
              size="sm" 
              className="text-muted-foreground text-xs"
              onClick={() => {
                setActiveFilter("all")
                setStatusFilter("all")
                setDefectFilter("all")
                setColorFilter("all")
                setSearchTerm("")
                setActiveToday(false)
              }}
            >
              Restablecer filtros
            </Button>
          </div>
        </div>
      )}

      {/* 4. Grid de Resultados */}
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-bold text-muted-foreground uppercase tracking-widest">
          Resultados ({filteredSlabs.length})
        </h2>
      </div>

      {filteredSlabs.length === 0 ? (
        <div className="text-center py-20 bg-white rounded-xl shadow-sm border border-dashed border-gray-300">
          <div className="bg-gray-100 h-16 w-16 rounded-full flex items-center justify-center mx-auto mb-4">
            <Search className="h-8 w-8 text-gray-400" />
          </div>
          <p className="text-gray-500 font-medium">No se encontraron planchas con estos filtros</p>
          <Button 
            variant="link" 
            className="text-blue-600 mt-2"
            onClick={() => {
              setActiveFilter("all")
              setStatusFilter("all")
              setSearchTerm("")
              setActiveToday(false)
            }}
          >
            Limpiar filtros
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
          {filteredSlabs.map((slab) => (
            <SlabCard 
              key={slab.id} 
              slab={slab} 
              onDelete={handleDeleteSlab}
              onEdit={startEditSlab}
            />
          ))}
        </div>
      )}

      {/* 5. Diálogo de edición (se abre desde las tarjetas) */}
      {editingSlab && (
        <AddSlabDialog
          mode="edit"
          slab={editingSlab}
          open={isEditDialogOpen}
          onOpenChange={setIsEditDialogOpen}
          onAddSlab={handleEditSlab}
        />
      )}
    </div>
  )
}

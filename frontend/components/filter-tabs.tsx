"use client"

import { cn } from "@/lib/utils"
import { CheckCircle2, AlertTriangle } from "lucide-react"
import type { SlabType, SlabStatus, DefectType } from "@/lib/types"
import { DEFECT_LABELS } from "@/lib/types"

export type FilterType = SlabType | "all"
export type StatusFilter = SlabStatus | "all"
export type DefectFilter = DefectType | "all"

interface FilterTabsProps {
  activeFilter: FilterType
  onFilterChange: (filter: FilterType) => void
  statusFilter: StatusFilter
  onStatusFilterChange: (filter: StatusFilter) => void
  defectFilter: DefectFilter
  onDefectFilterChange: (filter: DefectFilter) => void
  counts: {
    all: number
    dekton: number
    silestone: number
    ok: number
    defectuosa: number
    defectTypes: Record<DefectType, number>
  }
}

export function FilterTabs({ 
  activeFilter, 
  onFilterChange, 
  statusFilter, 
  onStatusFilterChange,
  defectFilter,
  onDefectFilterChange,
  counts 
}: FilterTabsProps) {
  const typeTabs = [
    { id: "all" as const, label: "Todas", count: counts.all },
    { id: "dekton" as const, label: "Dekton", count: counts.dekton },
    { id: "silestone" as const, label: "Silestone", count: counts.silestone },
  ]

  const statusTabs = [
    { id: "all" as const, label: "Todos", count: counts.all, icon: null },
    { id: "ok" as const, label: "OK", count: counts.ok, icon: CheckCircle2, color: "text-emerald-600" },
    { id: "defectuosa" as const, label: "Defectuosas", count: counts.defectuosa, icon: AlertTriangle, color: "text-amber-500" },
  ]

  const defectTabs: { id: DefectFilter; label: string; count: number }[] = [
    { id: "all", label: "Todos los defectos", count: counts.defectuosa },
    { id: "superficie", label: "Superficie", count: counts.defectTypes.superficie },
    { id: "patron", label: "Patrón", count: counts.defectTypes.patron },
    { id: "estructural", label: "Estructural", count: counts.defectTypes.estructural },
    { id: "geometrico", label: "Geométrico", count: counts.defectTypes.geometrico },
  ]

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-4">
        {/* Filtro por tipo de material */}
        <div className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">Material</p>
          <div className="flex gap-1 p-1 bg-muted rounded-lg">
            {typeTabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => onFilterChange(tab.id)}
                className={cn(
                  "px-3 py-1.5 rounded-md text-sm font-medium transition-all flex items-center gap-2",
                  activeFilter === tab.id
                    ? "bg-[#1a1a1a] text-white shadow-sm"
                    : "text-muted-foreground hover:text-foreground hover:bg-background"
                )}
              >
                {tab.label}
                <span
                  className={cn(
                    "px-1.5 py-0.5 rounded-full text-xs",
                    activeFilter === tab.id
                      ? "bg-white/20 text-white"
                      : "bg-muted-foreground/20"
                  )}
                >
                  {tab.count}
                </span>
              </button>
            ))}
          </div>
        </div>

        {/* Filtro por estado */}
        <div className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">Estado</p>
          <div className="flex gap-1 p-1 bg-muted rounded-lg">
            {statusTabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => onStatusFilterChange(tab.id)}
                className={cn(
                  "px-3 py-1.5 rounded-md text-sm font-medium transition-all flex items-center gap-2",
                  statusFilter === tab.id
                    ? tab.id === "ok" 
                      ? "bg-emerald-600 text-white shadow-sm"
                      : tab.id === "defectuosa"
                      ? "bg-amber-500 text-white shadow-sm"
                      : "bg-[#1a1a1a] text-white shadow-sm"
                    : "text-muted-foreground hover:text-foreground hover:bg-background"
                )}
              >
                {tab.icon && <tab.icon className={cn("h-3.5 w-3.5", statusFilter !== tab.id && tab.color)} />}
                {tab.label}
                <span
                  className={cn(
                    "px-1.5 py-0.5 rounded-full text-xs",
                    statusFilter === tab.id
                      ? "bg-white/20 text-white"
                      : "bg-muted-foreground/20"
                  )}
                >
                  {tab.count}
                </span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Filtro por tipo de defecto - solo visible si está filtrado por defectuosas */}
      {statusFilter === "defectuosa" && (
        <div className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">Tipo de defecto</p>
          <div className="flex flex-wrap gap-1 p-1 bg-amber-50 border border-amber-200 rounded-lg">
            {defectTabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => onDefectFilterChange(tab.id)}
                className={cn(
                  "px-3 py-1.5 rounded-md text-sm font-medium transition-all flex items-center gap-2",
                  defectFilter === tab.id
                    ? "bg-amber-500 text-white shadow-sm"
                    : "text-amber-700 hover:text-amber-900 hover:bg-amber-100"
                )}
              >
                {tab.label}
                <span
                  className={cn(
                    "px-1.5 py-0.5 rounded-full text-xs",
                    defectFilter === tab.id
                      ? "bg-white/20 text-white"
                      : "bg-amber-200"
                  )}
                >
                  {tab.count}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

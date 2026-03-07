"use client"

import { Package, Layers, Clock, CheckCircle2, AlertTriangle } from "lucide-react"
import { Card, CardContent } from "@/components/ui/card"

interface StatsCardsProps {
  total: number
  dektonCount: number
  silestoneCount: number
  todayCount: number
  okCount: number
  defectuosaCount: number
  activeMaterial?: string
  activeStatus?: string
  activeToday?: boolean
  onFilterChange?: (type: 'material' | 'status' | 'today', value: any) => void
}

export function StatsCards({ 
  total, dektonCount, silestoneCount, todayCount, okCount, defectuosaCount,
  activeMaterial, activeStatus, activeToday, onFilterChange 
}: StatsCardsProps) {
  const stats = [
    {
      id: "all",
      type: "all",
      label: "Total Planchas",
      value: total,
      icon: Package,
      color: "bg-[#1a1a1a]",
      active: !activeMaterial || activeMaterial === 'all' && !activeStatus || activeStatus === 'all' && !activeToday
    },
    {
      id: "dekton",
      type: "material",
      label: "Dekton",
      value: dektonCount,
      icon: Layers,
      color: "bg-[#2d3748]",
      active: activeMaterial === 'dekton'
    },
    {
      id: "silestone",
      type: "material",
      label: "Silestone",
      value: silestoneCount,
      icon: Layers,
      color: "bg-[#4a5568]",
      active: activeMaterial === 'silestone'
    },
    {
      id: "ok",
      type: "status",
      label: "OK",
      value: okCount,
      icon: CheckCircle2,
      color: "bg-emerald-600",
      active: activeStatus === 'ok'
    },
    {
      id: "defectuosa",
      type: "status",
      label: "Defectuosas",
      value: defectuosaCount,
      icon: AlertTriangle,
      color: "bg-amber-500",
      active: activeStatus === 'defectuosa'
    },
    {
      id: "today",
      type: "today",
      label: "Hoy",
      value: todayCount,
      icon: Clock,
      color: "bg-[#718096]",
      active: activeToday
    },
  ]

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
      {stats.map((stat) => (
        <Card 
          key={stat.label} 
          className={cn(
            "border-0 shadow-sm cursor-pointer transition-all hover:shadow-md hover:scale-[1.03] active:scale-95",
            stat.active ? "ring-2 ring-[#1a1a1a] shadow-md bg-white" : "bg-white/80"
          )}
          onClick={() => {
            if (stat.id === "all") {
              onFilterChange?.('material', 'all');
              onFilterChange?.('status', 'all');
              onFilterChange?.('today', false);
            } else {
              onFilterChange?.(stat.type as any, stat.id === 'today' ? !activeToday : stat.id);
            }
          }}
        >
          <CardContent className="p-4 flex items-center gap-4">
            <div className={cn(
              stat.color, 
              "p-3 rounded-lg transition-transform",
              stat.active && "scale-110 shadow-lg"
            )}>
              <stat.icon className="h-5 w-5 text-white" />
            </div>
            <div>
              <p className="text-2xl font-bold">{stat.value}</p>
              <p className="text-xs text-muted-foreground font-medium">{stat.label}</p>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

import { cn } from "@/lib/utils"

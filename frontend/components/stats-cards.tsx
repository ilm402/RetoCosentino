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
}

export function StatsCards({ total, dektonCount, silestoneCount, todayCount, okCount, defectuosaCount }: StatsCardsProps) {
  const stats = [
    {
      label: "Total Planchas",
      value: total,
      icon: Package,
      color: "bg-[#1a1a1a]",
    },
    {
      label: "Dekton",
      value: dektonCount,
      icon: Layers,
      color: "bg-[#2d3748]",
    },
    {
      label: "Silestone",
      value: silestoneCount,
      icon: Layers,
      color: "bg-[#4a5568]",
    },
    {
      label: "OK",
      value: okCount,
      icon: CheckCircle2,
      color: "bg-emerald-600",
    },
    {
      label: "Defectuosas",
      value: defectuosaCount,
      icon: AlertTriangle,
      color: "bg-amber-500",
    },
    {
      label: "Registradas Hoy",
      value: todayCount,
      icon: Clock,
      color: "bg-[#718096]",
    },
  ]

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
      {stats.map((stat) => (
        <Card key={stat.label} className="border-0 shadow-md">
          <CardContent className="p-4 flex items-center gap-4">
            <div className={`${stat.color} p-3 rounded-lg`}>
              <stat.icon className="h-5 w-5 text-white" />
            </div>
            <div>
              <p className="text-2xl font-bold">{stat.value}</p>
              <p className="text-xs text-muted-foreground">{stat.label}</p>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

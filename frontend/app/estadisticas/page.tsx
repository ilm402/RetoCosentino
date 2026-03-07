"use client"

import { useState, useEffect } from "react"
import { Header } from "@/components/header"
import { fetchEstadisticas } from "@/lib/api"
import { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, 
  LineChart, Line, PieChart, Pie, Cell, Legend 
} from "recharts"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { 
  Activity, Package, AlertTriangle, TrendingUp, 
  Database, ArrowUpRight, CheckCircle2 
} from "lucide-react"
import { cn } from "@/lib/utils"

const COLORS = ["#1a1a1a", "#3b82f6", "#ef4444", "#f59e0b", "#10b981"]

export default function EstadisticasPage() {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchEstadisticas()
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div className="min-h-screen bg-[#f5f5f5]">
        <Header />
        <main className="container mx-auto px-4 py-12 text-center">
          <p className="text-muted-foreground animate-pulse">Cargando análisis de datos...</p>
        </main>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-[#f5f5f5]">
      <Header />
      
      <main className="container mx-auto px-4 py-8 space-y-8">
        {/* Header Section */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-primary font-semibold text-sm uppercase tracking-wider mb-1">
              <Database className="h-4 w-4" />
              Data Insights & Integration
            </div>
            <h1 className="text-3xl font-bold text-foreground">Panel de Análisis de Calidad</h1>
            <p className="text-muted-foreground mt-1 max-w-2xl">
              Visualización en tiempo real de métricas de inspección. Estos datos alimentan automáticamente 
              nuestro Data Warehouse para análisis predictivo y optimización de producción.
            </p>
          </div>
          <div className="bg-white border rounded-lg px-4 py-2 flex items-center gap-3 shadow-sm">
            <div className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            <span className="text-xs font-medium text-muted-foreground">Sincronizado con Linea de Producción</span>
          </div>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KPICard 
            title="Total Planchas" 
            value={data?.resumen?.total_placas || 0} 
            icon={Package} 
            trend="+12%" 
            desc="Inspeccionadas este mes"
          />
          <KPICard 
            title="Defectos Totales" 
            value={data?.resumen?.total_defectos || 0} 
            icon={AlertTriangle} 
            trend="-5%" 
            desc="Detectados por el sistema"
            color="text-amber-600"
          />
          <KPICard 
            title="Ratio de Defectos" 
            value={`${data?.resumen?.ratio_defectos || 0}`} 
            icon={TrendingUp} 
            trend="Estable" 
            desc="Defectos por placa"
          />
          <KPICard 
            title="Estado del Sistema" 
            value="Activo" 
            icon={Activity} 
            trend="100%" 
            desc="Disponibilidad del sensor"
            color="text-emerald-600"
          />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Production Chart */}
          <Card className="border-0 shadow-md">
            <CardHeader>
              <CardTitle>Histórico de Producción</CardTitle>
              <CardDescription>Volumen de inspección diaria</CardDescription>
            </CardHeader>
            <CardContent className="h-[300px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data?.produccion}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#eee" />
                  <XAxis dataKey="fecha" axisLine={false} tickLine={false} tick={{fontSize: 12}} />
                  <YAxis axisLine={false} tickLine={false} tick={{fontSize: 12}} />
                  <Tooltip 
                    contentStyle={{borderRadius: '8px', border: 'none', boxShadow: '0 4px 12px rgba(0,0,0,0.1)'}}
                  />
                  <Line 
                    type="monotone" 
                    dataKey="total" 
                    stroke="#1a1a1a" 
                    strokeWidth={3} 
                    dot={{fill: '#1a1a1a', strokeWidth: 2, r: 4}} 
                    activeDot={{r: 6}}
                  />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Calidad Pie Chart */}
          <Card className="border-0 shadow-md">
            <CardHeader>
              <CardTitle>Control de Calidad</CardTitle>
              <CardDescription>Distribución de estados OK vs Defectuosa</CardDescription>
            </CardHeader>
            <CardContent className="h-[300px] flex items-center">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data?.calidad}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={80}
                    paddingAngle={5}
                    dataKey="value"
                  >
                    <Cell fill="#10b981" /> {/* OK */}
                    <Cell fill="#f59e0b" /> {/* Defectuosa */}
                  </Pie>
                  <Tooltip />
                  <Legend verticalAlign="bottom" height={36}/>
                </PieChart>
              </ResponsiveContainer>
              <div className="hidden sm:block w-1/3 space-y-4 pr-4">
                <div className="space-y-1">
                  <p className="text-2xl font-bold text-emerald-600">
                    {Math.round((data?.calidad?.find((c: any) => c.name === 'OK')?.value / data?.resumen?.total_placas) * 100) || 0}%
                  </p>
                  <p className="text-xs text-muted-foreground uppercase font-semibold">Tasa de Aprobación</p>
                </div>
                <div className="space-y-1">
                  <p className="text-2xl font-bold text-amber-500">
                    {Math.round((data?.calidad?.find((c: any) => c.name === 'Defectuosa')?.value / data?.resumen?.total_placas) * 100) || 0}%
                  </p>
                  <p className="text-xs text-muted-foreground uppercase font-semibold">Tasa de Rechazo</p>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Defects Bar Chart */}
          <Card className="border-0 shadow-md">
            <CardHeader>
              <CardTitle>Tipología de Defectos</CardTitle>
              <CardDescription>Clasificación automática por Visión Artificial</CardDescription>
            </CardHeader>
            <CardContent className="h-[300px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.defectos}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#eee" />
                  <XAxis dataKey="tipo" axisLine={false} tickLine={false} tick={{fontSize: 12}} />
                  <YAxis axisLine={false} tickLine={false} tick={{fontSize: 12}} />
                  <Tooltip 
                    cursor={{fill: '#f5f5f5'}}
                    contentStyle={{borderRadius: '8px', border: 'none', boxShadow: '0 4px 12px rgba(0,0,0,0.1)'}}
                  />
                  <Bar dataKey="total" fill="#3b82f6" radius={[4, 4, 0, 0]} barSize={40} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Material Mix */}
          <Card className="border-0 shadow-md">
            <CardHeader>
              <CardTitle>Producción por Material</CardTitle>
              <CardDescription>Balance Dekton vs Silestone</CardDescription>
            </CardHeader>
            <CardContent className="h-[300px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data?.materiales} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#eee" />
                  <XAxis type="number" hide />
                  <YAxis dataKey="name" type="category" axisLine={false} tickLine={false} width={80} />
                  <Tooltip cursor={{fill: 'transparent'}} />
                  <Bar dataKey="value" radius={[0, 4, 4, 0]} barSize={30}>
                    {data?.materiales?.map((entry: any, index: number) => (
                      <Cell key={`cell-${index}`} fill={index === 0 ? "#1a1a1a" : "#4a5568"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
              <div className="mt-4 p-4 bg-muted/30 rounded-lg flex items-start gap-3">
                <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0 mt-0.5" />
                <p className="text-xs text-muted-foreground leading-relaxed">
                  <span className="font-bold text-foreground">Nota de Integración:</span> Estos datos se exportan cada 15 minutos en formato Parquet a nuestro repositorio S3, donde el motor Spark los procesa para detectar derivas en la calidad de las mezclas.
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      </main>

      <footer className="bg-[#1a1a1a] text-white/60 py-4 mt-8">
        <div className="container mx-auto px-4 text-center text-sm">
          <p>Cosentino - Inteligencia de Datos de Producción</p>
        </div>
      </footer>
    </div>
  )
}

function KPICard({ title, value, icon: Icon, trend, desc, color = "text-foreground" }: any) {
  return (
    <Card className="border-0 shadow-sm overflow-hidden">
      <CardContent className="p-5">
        <div className="flex justify-between items-start">
          <div className="bg-muted p-2 rounded-lg">
            <Icon className="h-5 w-5 text-muted-foreground" />
          </div>
          <div className={cn(
            "flex items-center gap-0.5 text-[10px] font-bold px-1.5 py-0.5 rounded-full",
            trend.startsWith('+') ? "bg-emerald-100 text-emerald-700" : 
            trend.startsWith('-') ? "bg-red-100 text-red-700" : "bg-blue-100 text-blue-700"
          )}>
            {trend}
            <ArrowUpRight className="h-2.5 w-2.5" />
          </div>
        </div>
        <div className="mt-4 space-y-1">
          <h3 className="text-3xl font-bold tracking-tight">{value}</h3>
          <p className="text-xs font-medium text-muted-foreground uppercase">{title}</p>
        </div>
        <p className="text-[10px] text-muted-foreground mt-4 border-t pt-2 italic">
          {desc}
        </p>
      </CardContent>
    </Card>
  )
}

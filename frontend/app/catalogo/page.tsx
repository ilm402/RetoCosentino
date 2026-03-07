"use client"

import { useState, useEffect, useMemo } from "react"
import Image from "next/image"
import { Header } from "@/components/header"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Card, CardContent } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Trash2, Plus, Loader2, ImageIcon, Filter } from "lucide-react"
import { fetchCatalogo, añadirAlCatalogo, borrarDelCatalogo } from "@/lib/api"
import type { SlabType } from "@/lib/types"

export default function CatalogoPage() {
  const [colors, setColors] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [materialFilter, setMaterialFilter] = useState<string>("all")
  
  // Form state
  const [nuevaTipo, setNuevaTipo] = useState<SlabType>("dekton")
  const [nuevoNombre, setNuevoNombre] = useState("")
  const [nuevaUrlImagen, setNuevaUrlImagen] = useState("")

  useEffect(() => {
    loadCatalogo()
  }, [])

  const loadCatalogo = async () => {
    try {
      const data = await fetchCatalogo()
      setColors(data)
    } catch (error) {
      console.error(error)
    } finally {
      setLoading(false)
    }
  }

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!nuevoNombre || !nuevaUrlImagen) return
    
    setIsSubmitting(true)
    try {
      await añadirAlCatalogo({ tipo: nuevaTipo, nombre: nuevoNombre, url_imagen: nuevaUrlImagen })
      setNuevoNombre("")
      setNuevaUrlImagen("")
      setDialogOpen(false)
      loadCatalogo()
    } catch (error) {
      alert("Error al añadir color")
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleDelete = async (id: string) => {
    if (!window.confirm("¿Seguro que quieres eliminar este color del catálogo?")) return
    try {
      await borrarDelCatalogo(id)
      setColors(colors.filter(c => c.id !== id))
    } catch (error) {
      alert("Error al borrar")
    }
  }

  const filteredColors = useMemo(() => {
    if (materialFilter === "all") return colors
    return colors.filter(c => c.tipo === materialFilter)
  }, [colors, materialFilter])

  return (
    <div className="min-h-screen bg-[#f5f5f5]">
      <Header />
      
      <main className="container mx-auto px-4 py-8 space-y-8">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-foreground">Gestión del Catálogo</h1>
            <p className="text-muted-foreground mt-1">
              Administra las variantes de materiales y colores disponibles
            </p>
          </div>

          <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
            <DialogTrigger asChild>
              <Button className="bg-[#1a1a1a] hover:bg-[#333] text-white gap-2">
                <Plus className="h-4 w-4" />
                Nuevo Color
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Añadir Variante al Catálogo</DialogTitle>
              </DialogHeader>
              <form onSubmit={handleAdd} className="space-y-4 pt-4">
                <div className="space-y-2">
                  <Label>Tipo de Material</Label>
                  <RadioGroup value={nuevaTipo} onValueChange={(v) => setNuevaTipo(v as SlabType)} className="flex gap-4">
                    <div className="flex items-center space-x-2">
                      <RadioGroupItem value="dekton" id="d" />
                      <Label htmlFor="d">Dekton</Label>
                    </div>
                    <div className="flex items-center space-x-2">
                      <RadioGroupItem value="silestone" id="s" />
                      <Label htmlFor="s">Silestone</Label>
                    </div>
                  </RadioGroup>
                </div>
                
                <div className="space-y-2">
                  <Label htmlFor="nombre">Nombre del Color</Label>
                  <Input 
                    id="nombre" 
                    placeholder="Ej. Kedar, Romantic Ash..." 
                    value={nuevoNombre}
                    onChange={(e) => setNuevoNombre(e.target.value)}
                    required
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="url">URL de la Imagen</Label>
                  <Input 
                    id="url" 
                    placeholder="https://..." 
                    value={nuevaUrlImagen}
                    onChange={(e) => setNuevaUrlImagen(e.target.value)}
                    required
                  />
                </div>

                {nuevaUrlImagen && (
                  <div className="aspect-video relative rounded-lg overflow-hidden border">
                    <Image src={nuevaUrlImagen} alt="Preview" fill className="object-cover" />
                  </div>
                )}

                <Button type="submit" className="w-full bg-[#1a1a1a]" disabled={isSubmitting}>
                  {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <Plus className="h-4 w-4 mr-2" />}
                  Añadir al Catálogo
                </Button>
              </form>
            </DialogContent>
          </Dialog>
        </div>

        <div className="space-y-6">
          <div className="flex items-center justify-between border-b pb-4">
            <Tabs value={materialFilter} onValueChange={setMaterialFilter} className="w-full">
              <TabsList className="bg-white border text-muted-foreground">
                <TabsTrigger value="all">Todos</TabsTrigger>
                <TabsTrigger value="dekton">Dekton</TabsTrigger>
                <TabsTrigger value="silestone">Silestone</TabsTrigger>
              </TabsList>
            </Tabs>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6">
            {loading ? (
              <div className="col-span-full py-12 text-center text-muted-foreground flex flex-col items-center gap-2">
                <Loader2 className="h-8 w-8 animate-spin opacity-20" />
                Cargando catálogo...
              </div>
            ) : filteredColors.length === 0 ? (
              <div className="col-span-full py-12 text-center text-muted-foreground bg-white rounded-2xl border-2 border-dashed shadow-sm">
                No hay colores en esta categoría
              </div>
            ) : (
              filteredColors.map((color) => (
                <Card key={color.id} className="overflow-hidden group relative aspect-square border-0 shadow-lg hover:scale-[1.02] transition-all">
                  <Image 
                    src={color.url_imagen} 
                    alt={color.nombre} 
                    fill 
                    className="object-cover" 
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent" />
                  
                  <div className="absolute inset-0 p-4 flex flex-col justify-end">
                    <span className="text-[10px] uppercase font-bold text-white/70 tracking-widest">{color.tipo}</span>
                    <h3 className="text-white font-bold text-lg leading-tight">{color.nombre}</h3>
                  </div>

                  <Button 
                    variant="destructive" 
                    size="icon" 
                    className="absolute top-2 right-2 h-8 w-8 opacity-0 group-hover:opacity-100 transition-opacity bg-red-600/80 hover:bg-red-600 backdrop-blur-sm shadow-lg border-0"
                    onClick={() => handleDelete(color.id)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </Card>
              ))
            )}
          </div>
        </div>
      </main>
    </div>
  )
}

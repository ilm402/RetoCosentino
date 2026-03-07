"use client"

import { useState, useCallback, useEffect } from "react"
import Image from "next/image"
import { useDropzone } from "react-dropzone"
import { X, Upload, Image as ImageIcon, Plus, Loader2, Check } from "lucide-react"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Checkbox } from "@/components/ui/checkbox"
import { cn } from "@/lib/utils"
import type { Slab, SlabType, SlabStatus, SlabSizeId, SlabThickness, DefectType, Defect } from "@/lib/types"
import { SLAB_SIZES, DEKTON_THICKNESSES, SILESTONE_THICKNESSES, DEFECT_LABELS } from "@/lib/types"
import { crearPlaca, fetchCatalogo } from "@/lib/api"

interface AddSlabDialogProps {
  onAddSlab: (slab: Slab) => void
  slab?: Slab
  mode?: "add" | "edit"
  trigger?: React.ReactNode
  open?: boolean
  onOpenChange?: (open: boolean) => void
}

export function AddSlabDialog({ onAddSlab, slab, mode = "add", trigger, open: externalOpen, onOpenChange }: AddSlabDialogProps) {
  const [internalOpen, setInternalOpen] = useState(false)
  const open = externalOpen !== undefined ? externalOpen : internalOpen
  const setOpen = onOpenChange !== undefined ? onOpenChange : setInternalOpen
  
  const [isSubmitting, setIsSubmitting] = useState(false)
  
  // Form state
  const [type, setType] = useState<SlabType>(slab?.type || "dekton")
  const [colors, setColors] = useState<any[]>([])
  const [selectedColor, setSelectedColor] = useState<any | null>(null)
  const [lot, setLot] = useState(slab?.lot || "")
  const [tone, setTone] = useState(slab?.tone || "")
  const [size, setSize] = useState<SlabSizeId>(slab?.size as SlabSizeId || "320x140")
  const [thickness, setThickness] = useState<string>(slab?.thickness?.toString() || "")
  const [status, setStatus] = useState<SlabStatus>(slab?.status || "ok")
  const [hasDefects, setHasDefects] = useState(!!slab?.defects?.length)
  const [defects, setDefects] = useState<Partial<Defect>[]>(slab?.defects || [])

  const thicknessOptions = type === "dekton" ? DEKTON_THICKNESSES : SILESTONE_THICKNESSES

  // Load colors from backend
  useEffect(() => {
    fetchCatalogo(type).then(newColors => {
      setColors(newColors)
      // If editing, find the color in the list
      if (slab && mode === "edit") {
        const found = newColors.find(c => c.nombre === slab.name)
        if (found) setSelectedColor(found)
      }
    }).catch(console.error)
  }, [type, slab, mode])

  const addDefect = () => {
    setDefects([...defects, { type: "superficie", coordinates: { x: 0, y: 0, width: 10, height: 10 }, area: 0 }])
  }

  const removeDefect = (index: number) => {
    setDefects(defects.filter((_, i) => i !== index))
  }

  const updateDefect = (index: number, field: string, value: any) => {
    const newDefects = [...defects]
    if (field.includes(".")) {
      const [parent, child] = field.split(".")
      newDefects[index] = {
        ...newDefects[index],
        [parent]: {
          ...(newDefects[index][parent as keyof Partial<Defect>] as any),
          [child]: value
        }
      }
    } else {
      newDefects[index] = { ...newDefects[index], [field]: value }
    }
    setDefects(newDefects)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedColor) {
      alert("Por favor selecciona un color")
      return
    }
    
    setIsSubmitting(true)
    
    const now = new Date()
    const slabData: Slab = {
      id: mode === "edit" ? slab!.id : Math.random().toString(36).substr(2, 9),
      type,
      name: selectedColor.nombre,
      imageUrl: selectedColor.url_imagen,
      lot,
      tone,
      date: mode === "edit" ? slab!.date : now.toLocaleDateString("es-ES"),
      time: mode === "edit" ? slab!.time : now.toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" }),
      status: hasDefects ? "defectuosa" : status,
      size,
      thickness: Number(thickness) as SlabThickness,
      defects: hasDefects ? (defects as Defect[]) : undefined,
    }

    try {
      if (mode === "edit") {
        const { actualizarPlaca } = await import("@/lib/api")
        await actualizarPlaca(slab!.id, slabData)
      } else {
        await crearPlaca(slabData)
      }
      
      onAddSlab(slabData)
      setOpen(false)
      
      if (mode === "add") {
        setLot("")
        setTone("")
        setThickness("")
        setHasDefects(false)
        setDefects([])
        setSelectedColor(null)
      }
    } catch (error) {
      console.error("Error saving slab:", error)
      alert("Error al guardar en el servidor.")
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        {trigger || (
          <Button className="bg-[#1a1a1a] hover:bg-[#333] text-white gap-2">
            <Plus className="h-4 w-4" />
            Nueva Plancha
          </Button>
        )}
      </DialogTrigger>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{mode === "edit" ? "Editar Plancha" : "Registrar Nueva Plancha"}</DialogTitle>
        </DialogHeader>
        
        <form onSubmit={handleSubmit} className="space-y-6 pt-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Left Column: Essential Info */}
            <div className="space-y-4">
              <div className="space-y-2">
                <Label>Tipo de Material</Label>
                <RadioGroup value={type} onValueChange={(v) => setType(v as SlabType)} className="flex gap-4">
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="dekton" id="dekton-new" />
                    <Label htmlFor="dekton-new" className="cursor-pointer">Dekton</Label>
                  </div>
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="silestone" id="silestone-new" />
                    <Label htmlFor="silestone-new" className="cursor-pointer">Silestone</Label>
                  </div>
                </RadioGroup>
              </div>

              <div className="space-y-2">
                <Label>Color / Modelo</Label>
                <div className="grid grid-cols-3 gap-2">
                  {colors.map((color) => (
                    <button
                      key={color.id}
                      type="button"
                      onClick={() => setSelectedColor(color)}
                      className={cn(
                        "relative aspect-square rounded-lg overflow-hidden border-2 transition-all",
                        selectedColor?.id === color.id ? "border-blue-600 ring-2 ring-blue-100" : "border-transparent hover:border-gray-200"
                      )}
                    >
                      <Image src={color.url_imagen} alt={color.nombre} fill className="object-cover" />
                      <div className="absolute inset-0 bg-black/20 flex flex-col items-center justify-end p-1">
                        <span className="text-[10px] font-bold text-white text-center leading-tight drop-shadow-md">
                          {color.nombre}
                        </span>
                      </div>
                      {selectedColor?.id === color.id && (
                        <div className="absolute top-1 right-1 bg-blue-600 rounded-full p-0.5">
                          <Check className="h-3 w-3 text-white" />
                        </div>
                      )}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="lot">Número de Lote</Label>
                  <Input id="lot" placeholder="Lote" value={lot} onChange={(e) => setLot(e.target.value)} required />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="tone">Tono (1-10)</Label>
                  <Input id="tone" placeholder="Tono" value={tone} onChange={(e) => setTone(e.target.value)} required />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="size">Tamaño (cm)</Label>
                  <Select value={size} onValueChange={(v) => setSize(v as SlabSizeId)}>
                    <SelectTrigger id="size">
                      <SelectValue placeholder="Tamaño" />
                    </SelectTrigger>
                    <SelectContent>
                      {SLAB_SIZES.map((s) => (
                        <SelectItem key={s.id} value={s.id}>{s.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="thickness">Espesor (mm)</Label>
                  <Select value={thickness} onValueChange={setThickness}>
                    <SelectTrigger id="thickness">
                      <SelectValue placeholder="Espesor" />
                    </SelectTrigger>
                    <SelectContent>
                      {thicknessOptions.map((t) => (
                        <SelectItem key={t} value={t.toString()}>{t} mm</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </div>

            {/* Right Column: Image Preview & Status */}
            <div className="space-y-4">
              <div className="space-y-2">
                <Label>Vista Previa del Material</Label>
                <div className="aspect-video relative rounded-xl overflow-hidden border bg-muted flex items-center justify-center">
                  {selectedColor ? (
                    <Image src={selectedColor.url_imagen} alt={selectedColor.nombre} fill className="object-cover" />
                  ) : (
                    <div className="flex flex-col items-center gap-2 text-muted-foreground">
                      <ImageIcon className="h-8 w-8 opacity-20" />
                      <span className="text-xs">Selecciona un color</span>
                    </div>
                  )}
                </div>
              </div>

              <div className="space-y-3">
                <Label>Estado de Calidad</Label>
                <RadioGroup value={status} onValueChange={(v) => setStatus(v as SlabStatus)} disabled={hasDefects}>
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="ok" id="status-ok" />
                    <Label htmlFor="status-ok" className="cursor-pointer text-emerald-700 font-medium">Sin defectos (OK)</Label>
                  </div>
                  <div className="flex items-center space-x-2">
                    <RadioGroupItem value="defectuosa" id="status-def" />
                    <Label htmlFor="status-def" className="cursor-pointer text-amber-700 font-medium">Con defectos</Label>
                  </div>
                </RadioGroup>
              </div>

              <div className="flex items-center space-x-2 pt-2">
                <Checkbox id="defects" checked={hasDefects} onCheckedChange={(checked) => setHasDefects(!!checked)} />
                <Label htmlFor="defects" className="cursor-pointer font-medium">Añadir detalles de defectos</Label>
              </div>
            </div>
          </div>

          {/* Defects Section */}
          {hasDefects && (
            <div className="space-y-4 border-t pt-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold">Listado de Defectos</h3>
                <Button type="button" variant="outline" size="sm" onClick={addDefect} className="h-8 gap-2">
                  <Plus className="h-4 w-4" />
                  Añadir
                </Button>
              </div>
              
              <div className="space-y-3">
                {defects.map((defect, index) => (
                  <div key={index} className="grid grid-cols-1 md:grid-cols-6 gap-3 p-3 bg-amber-50 rounded-xl relative border border-amber-100">
                    <div className="md:col-span-2 space-y-1">
                      <Label className="text-[10px]">Tipo de Defecto</Label>
                      <Select value={defect.type} onValueChange={(v) => updateDefect(index, "type", v)}>
                        <SelectTrigger className="h-8">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {Object.entries(DEFECT_LABELS).map(([key, label]) => (
                            <SelectItem key={key} value={key}>{label}</SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[10px]">Coord X (cm)</Label>
                      <Input type="number" className="h-8" value={defect.coordinates?.x} onChange={(e) => updateDefect(index, "coordinates.x", Number(e.target.value))} />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[10px]">Coord Y (cm)</Label>
                      <Input type="number" className="h-8" value={defect.coordinates?.y} onChange={(e) => updateDefect(index, "coordinates.y", Number(e.target.value))} />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[10px]">Área (cm²)</Label>
                      <Input type="number" className="h-8" value={defect.area} onChange={(e) => updateDefect(index, "area", Number(e.target.value))} />
                    </div>
                    <div className="flex items-end justify-end">
                      <Button type="button" variant="ghost" size="icon" onClick={() => removeDefect(index)} className="h-8 w-8 text-red-500">
                        <X className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="flex justify-end gap-3 pt-4 border-t">
            <Button type="button" variant="outline" onClick={() => setOpen(false)} disabled={isSubmitting}>
              Cancelar
            </Button>
            <Button type="submit" className="bg-[#1a1a1a] hover:bg-[#333] text-white min-w-[120px]" disabled={isSubmitting}>
              {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : null}
              {isSubmitting ? "Guardando..." : "Guardar Plancha"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

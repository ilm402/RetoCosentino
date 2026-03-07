"use client"

import { useState, useCallback } from "react"
import { useDropzone } from "react-dropzone"
import { X, Upload, Image as ImageIcon, Plus, Loader2 } from "lucide-react"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Checkbox } from "@/components/ui/checkbox"
import type { Slab, SlabType, SlabStatus, SlabSizeId, SlabThickness, DefectType, Defect } from "@/lib/types"
import { SLAB_SIZES, DEKTON_THICKNESSES, SILESTONE_THICKNESSES, DEFECT_LABELS } from "@/lib/types"
import { crearPlaca } from "@/lib/api"

interface AddSlabDialogProps {
  onAddSlab: (slab: Slab) => void
}

export function AddSlabDialog({ onAddSlab }: AddSlabDialogProps) {
  const [open, setOpen] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  
  // Form state
  const [imageFile, setImageFile] = useState<File | null>(null)
  const [imagePreview, setImagePreview] = useState<string | null>(null)
  const [type, setType] = useState<SlabType>("dekton")
  const [lot, setLot] = useState("")
  const [tone, setTone] = useState("")
  const [size, setSize] = useState<SlabSizeId>("320x140")
  const [thickness, setThickness] = useState<string>("")
  const [status, setStatus] = useState<SlabStatus>("ok")
  const [hasDefects, setHasDefects] = useState(false)
  const [defects, setDefects] = useState<Partial<Defect>[]>([])

  const thicknessOptions = type === "dekton" ? DEKTON_THICKNESSES : SILESTONE_THICKNESSES

  const onDrop = useCallback((acceptedFiles: File[]) => {
    const file = acceptedFiles[0]
    if (file) {
      setImageFile(file)
      const reader = new FileReader()
      reader.onload = () => setImagePreview(reader.result as string)
      reader.readAsDataURL(file)
    }
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "image/*": [".jpeg", ".jpg", ".png", ".webp"] },
    maxFiles: 1,
  })

  const resetForm = () => {
    setImageFile(null)
    setImagePreview(null)
    setType("dekton")
    setLot("")
    setTone("")
    setSize("320x140")
    setThickness("")
    setStatus("ok")
    setHasDefects(false)
    setDefects([])
  }

  const addDefect = () => {
    setDefects([...defects, { type: "superficie", coordinates: { x: 0, y: 0, width: 10, height: 10 }, area: 0 }])
  }

  const updateDefect = (index: number, field: string, value: unknown) => {
    const updated = [...defects]
    if (field === "type") {
      updated[index] = { ...updated[index], type: value as DefectType }
    } else if (field === "x" || field === "y" || field === "width" || field === "height") {
      updated[index] = {
        ...updated[index],
        coordinates: {
          ...updated[index].coordinates!,
          [field]: Number(value),
        },
      }
    } else if (field === "area") {
      updated[index] = { ...updated[index], area: Number(value) }
    }
    setDefects(updated)
  }

  const removeDefect = (index: number) => {
    setDefects(defects.filter((_, i) => i !== index))
  }

  const isFormValid = () => {
    if (!imageFile || !lot.trim() || !thickness) return false
    const toneNum = parseFloat(tone)
    if (isNaN(toneNum) || toneNum < 0 || toneNum > 10) return false
    if (hasDefects && defects.length > 0) {
      return defects.every(d => d.type && d.coordinates && d.area !== undefined && d.area > 0)
    }
    return true
  }

  const handleSubmit = async () => {
    if (!isFormValid()) return
    
    setIsSubmitting(true)
    
    // Simulate upload delay
    await new Promise(resolve => setTimeout(resolve, 500))
    
    const now = new Date()
    const newSlab: Slab = {
      id: `manual-${Date.now()}`,
      type,
      imageUrl: imagePreview || "",
      lot: lot.trim(),
      tone: tone.trim(),
      date: now.toLocaleDateString("es-ES", { day: "2-digit", month: "2-digit", year: "numeric" }),
      time: now.toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" }),
      status: hasDefects ? "defectuosa" : "ok",
      size,
      thickness: Number(thickness) as SlabThickness,
      defects: hasDefects ? defects as Defect[] : undefined,
    }
    
    onAddSlab(newSlab)
    setIsSubmitting(false)
    resetForm()
    setOpen(false)
  }

  return (
    <Dialog open={open} onOpenChange={(o) => { setOpen(o); if (!o) resetForm() }}>
      <DialogTrigger asChild>
        <Button className="bg-[#1a1a1a] hover:bg-[#333] text-white">
          <Plus className="h-4 w-4 mr-2" />
          Añadir plancha
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Añadir nueva plancha</DialogTitle>
        </DialogHeader>
        
        <div className="space-y-6 py-4">
          {/* Image upload */}
          <div className="space-y-2">
            <Label>Foto de la plancha *</Label>
            {imagePreview ? (
              <div className="relative aspect-video rounded-lg overflow-hidden border">
                <img src={imagePreview} alt="Preview" className="w-full h-full object-cover" />
                <button
                  onClick={() => { setImageFile(null); setImagePreview(null) }}
                  className="absolute top-2 right-2 p-1 bg-black/50 rounded-full hover:bg-black/70 transition-colors"
                >
                  <X className="h-4 w-4 text-white" />
                </button>
              </div>
            ) : (
              <div
                {...getRootProps()}
                className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
                  isDragActive ? "border-blue-500 bg-blue-50" : "border-border hover:border-foreground/50"
                }`}
              >
                <input {...getInputProps()} />
                <Upload className="h-10 w-10 mx-auto mb-4 text-muted-foreground" />
                <p className="text-sm text-muted-foreground">
                  {isDragActive ? "Suelta la imagen aquí" : "Arrastra una imagen o haz clic para seleccionar"}
                </p>
                <p className="text-xs text-muted-foreground mt-1">JPG, PNG, WEBP</p>
              </div>
            )}
          </div>

          {/* Material type */}
          <div className="space-y-2">
            <Label>Tipo de material *</Label>
            <RadioGroup value={type} onValueChange={(v) => { setType(v as SlabType); setThickness("") }} className="flex gap-6">
              <div className="flex items-center space-x-2">
                <RadioGroupItem value="dekton" id="add-dekton" />
                <Label htmlFor="add-dekton" className="cursor-pointer">Dekton</Label>
              </div>
              <div className="flex items-center space-x-2">
                <RadioGroupItem value="silestone" id="add-silestone" />
                <Label htmlFor="add-silestone" className="cursor-pointer">Silestone</Label>
              </div>
            </RadioGroup>
          </div>

          {/* Lot and Tone */}
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="lot">Lote *</Label>
              <Input
                id="lot"
                value={lot}
                onChange={(e) => setLot(e.target.value)}
                placeholder={type === "dekton" ? "DK-2024-XXX" : "SL-2024-XXX"}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="tone">Tono (0 – 10) *</Label>
              <Input
                id="tone"
                type="number"
                min={0}
                max={10}
                step={0.1}
                value={tone}
                onChange={(e) => setTone(e.target.value)}
                placeholder="0 – 10"
              />
            </div>
          </div>

          {/* Size and Thickness */}
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label>Tamaño *</Label>
              <Select value={size} onValueChange={(v) => setSize(v as SlabSizeId)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {SLAB_SIZES.map(s => (
                    <SelectItem key={s.id} value={s.id}>{s.label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label>Grosor *</Label>
              <Select value={thickness} onValueChange={setThickness}>
                <SelectTrigger><SelectValue placeholder="Seleccionar grosor" /></SelectTrigger>
                <SelectContent>
                  {thicknessOptions.map(t => (
                    <SelectItem key={t} value={String(t)}>{t} mm</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          {/* Has defects */}
          <div className="flex items-center space-x-2 pt-2">
            <Checkbox
              id="has-defects"
              checked={hasDefects}
              onCheckedChange={(c) => { setHasDefects(!!c); if (!c) setDefects([]) }}
            />
            <Label htmlFor="has-defects" className="cursor-pointer">La plancha tiene defectos</Label>
          </div>

          {/* Defects list */}
          {hasDefects && (
            <div className="space-y-4 border rounded-lg p-4 bg-amber-50/50">
              <div className="flex items-center justify-between">
                <Label className="text-amber-900">Defectos</Label>
                <Button variant="outline" size="sm" onClick={addDefect} className="border-amber-300 text-amber-700 hover:bg-amber-100">
                  <Plus className="h-4 w-4 mr-1" />
                  Añadir defecto
                </Button>
              </div>
              
              {defects.length === 0 && (
                <p className="text-sm text-amber-700">Añade al menos un defecto</p>
              )}
              
              {defects.map((defect, index) => (
                <div key={index} className="space-y-3 p-3 bg-white rounded-lg border border-amber-200">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">Defecto {index + 1}</span>
                    <button onClick={() => removeDefect(index)} className="text-red-500 hover:text-red-700">
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                  
                  <div className="space-y-2">
                    <Label className="text-xs">Tipo de defecto</Label>
                    <Select value={defect.type || "superficie"} onValueChange={(v) => updateDefect(index, "type", v)}>
                      <SelectTrigger className="h-9"><SelectValue /></SelectTrigger>
                      <SelectContent>
                        {(Object.keys(DEFECT_LABELS) as DefectType[]).map(dt => (
                          <SelectItem key={dt} value={dt}>{DEFECT_LABELS[dt]}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  
                  <div className="grid grid-cols-5 gap-2">
                    <div className="space-y-1">
                      <Label className="text-xs">X (cm)</Label>
                      <Input
                        type="number"
                        min={0}
                        value={defect.coordinates?.x || 0}
                        onChange={(e) => updateDefect(index, "x", e.target.value)}
                        className="h-8"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Y (cm)</Label>
                      <Input
                        type="number"
                        min={0}
                        value={defect.coordinates?.y || 0}
                        onChange={(e) => updateDefect(index, "y", e.target.value)}
                        className="h-8"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Ancho</Label>
                      <Input
                        type="number"
                        min={1}
                        value={defect.coordinates?.width || 10}
                        onChange={(e) => updateDefect(index, "width", e.target.value)}
                        className="h-8"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Alto</Label>
                      <Input
                        type="number"
                        min={1}
                        value={defect.coordinates?.height || 10}
                        onChange={(e) => updateDefect(index, "height", e.target.value)}
                        className="h-8"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">Area cm²</Label>
                      <Input
                        type="number"
                        min={0.1}
                        step={0.1}
                        value={defect.area || ""}
                        onChange={(e) => updateDefect(index, "area", e.target.value)}
                        className="h-8"
                        placeholder="0"
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Submit */}
          <div className="flex justify-end gap-3 pt-4 border-t">
            <Button variant="outline" onClick={() => setOpen(false)}>Cancelar</Button>
            <Button
              onClick={handleSubmit}
              disabled={!isFormValid() || isSubmitting}
              className="bg-[#1a1a1a] hover:bg-[#333]"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  Guardando...
                </>
              ) : (
                <>
                  <Plus className="h-4 w-4 mr-2" />
                  Añadir plancha
                </>
              )}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  )
}

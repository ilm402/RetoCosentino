"use client"

import { useState, useRef, useCallback, useEffect, useMemo } from "react"
import Image from "next/image"
import {
  Search, RotateCcw, CheckCircle2, AlertTriangle, Package, Palette,
  Info, Square, Circle, Pentagon, Minus, Upload, FileUp, Layers, Maximize2
} from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { cn } from "@/lib/utils"
import type { Slab, SlabType, SlabSizeId, DektonThickness, SilestoneThickness } from "@/lib/types"
import { SLAB_SIZES, DEKTON_THICKNESSES, SILESTONE_THICKNESSES } from "@/lib/types"
import { fetchCatalogo } from "@/lib/api"

// ─── Types ──────────────────────────────────────────────────────────────────

interface DesignerSearchProps { slabs: Slab[] }
type DefectFilterType = "all" | "ok" | "defectuosa"
type Tool = "rect" | "ellipse" | "poly" | "subtract"

interface ShapeBase { id: string; subtract: boolean }
interface RectShape extends ShapeBase { kind: "rect"; x: number; y: number; w: number; h: number }
interface EllipseShape extends ShapeBase { kind: "ellipse"; cx: number; cy: number; rx: number; ry: number }
interface PolyShape extends ShapeBase { kind: "poly"; points: { x: number; y: number }[] }
type Shape = RectShape | EllipseShape | PolyShape

// ─── Canvas rendering ────────────────────────────────────────────────────────

const SCALE = 2 // px per cm

function drawShapeToCtx(ctx: CanvasRenderingContext2D, shape: Shape) {
  ctx.beginPath()
  if (shape.kind === "rect") {
    ctx.rect(shape.x * SCALE, shape.y * SCALE, shape.w * SCALE, shape.h * SCALE)
  } else if (shape.kind === "ellipse") {
    ctx.ellipse(shape.cx * SCALE, shape.cy * SCALE, shape.rx * SCALE, shape.ry * SCALE, 0, 0, Math.PI * 2)
  } else if (shape.kind === "poly") {
    if (shape.points.length < 2) return
    ctx.moveTo(shape.points[0].x * SCALE, shape.points[0].y * SCALE)
    shape.points.slice(1).forEach(p => ctx.lineTo(p.x * SCALE, p.y * SCALE))
    ctx.closePath()
  }
}

function renderCanvas(
  canvas: HTMLCanvasElement,
  canvasW: number, canvasH: number,
  shapes: Shape[],
  preview: Shape | null
) {
  const ctx = canvas.getContext("2d")!
  ctx.clearRect(0, 0, canvasW, canvasH)

  // Stone background texture
  ctx.fillStyle = "#e8e4de"
  ctx.fillRect(0, 0, canvasW, canvasH)

  // Subtle veining lines for marble texture feel
  ctx.strokeStyle = "rgba(160,155,148,0.25)"
  ctx.lineWidth = 1
  for (let i = 0; i < 8; i++) {
    ctx.beginPath()
    ctx.moveTo(Math.random() * canvasW, 0)
    ctx.bezierCurveTo(
      Math.random() * canvasW, canvasH * 0.3,
      Math.random() * canvasW, canvasH * 0.7,
      Math.random() * canvasW, canvasH
    )
    ctx.stroke()
  }

  // Grid
  ctx.strokeStyle = "rgba(100,100,100,0.12)"
  ctx.lineWidth = 1
  for (let x = SCALE * 20; x < canvasW; x += SCALE * 20) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, canvasH); ctx.stroke()
  }
  for (let y = SCALE * 20; y < canvasH; y += SCALE * 20) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(canvasW, y); ctx.stroke()
  }

  // Committed shapes — use clipping to handle subtract
  const offscreen = document.createElement("canvas")
  offscreen.width = canvasW; offscreen.height = canvasH
  const off = offscreen.getContext("2d")!
  off.fillStyle = "black"

  shapes.forEach(shape => {
    if (!shape.subtract) {
      drawShapeToCtx(off, shape)
      off.fill()
    }
  })

  // Second pass: subtract shapes (cut holes)
  off.globalCompositeOperation = "destination-out"
  shapes.forEach(shape => {
    if (shape.subtract) {
      drawShapeToCtx(off, shape)
      off.fill()
    }
  })
  off.globalCompositeOperation = "source-over"

  // Render selection mask as blue tint
  ctx.save()
  ctx.globalAlpha = 0.35
  ctx.fillStyle = "#3b82f6"
  ctx.drawImage(offscreen, 0, 0)
  ctx.restore()

  // Stroke borders for all shapes
  shapes.forEach(shape => {
    ctx.save()
    drawShapeToCtx(ctx, shape)
    ctx.strokeStyle = shape.subtract ? "#ef4444" : "#2563eb"
    ctx.lineWidth = 2
    ctx.setLineDash(shape.subtract ? [6, 3] : [])
    ctx.stroke()
    ctx.restore()
  })

  // Preview shape (in-progress)
  if (preview) {
    ctx.save()
    drawShapeToCtx(ctx, preview)
    ctx.fillStyle = preview.subtract ? "rgba(239,68,68,0.15)" : "rgba(59,130,246,0.25)"
    ctx.fill()
    ctx.strokeStyle = preview.subtract ? "#ef4444" : "#2563eb"
    ctx.lineWidth = 2
    ctx.setLineDash([5, 4])
    ctx.stroke()
    ctx.restore()
  }
}

// ─── Area calculation (pixel-level) ─────────────────────────────────────────

function computeSelectionPixelMask(shapes: Shape[], canvasW: number, canvasH: number): ImageData {
  const off = document.createElement("canvas")
  off.width = canvasW; off.height = canvasH
  const ctx = off.getContext("2d")!

  ctx.fillStyle = "white"
  shapes.forEach(shape => {
    if (!shape.subtract) { drawShapeToCtx(ctx, shape); ctx.fill() }
  })
  ctx.globalCompositeOperation = "destination-out"
  shapes.forEach(shape => {
    if (shape.subtract) { drawShapeToCtx(ctx, shape); ctx.fill() }
  })

  return ctx.getImageData(0, 0, canvasW, canvasH)
}

function countSelectedPixels(mask: ImageData): number {
  let count = 0
  for (let i = 3; i < mask.data.length; i += 4) if (mask.data[i] > 128) count++
  return count
}

// Check whether the selection (shifted by dx,dy cm) avoids all defect rectangles on slab
function selectionFitsAtOffset(
  shapes: Shape[], canvasW: number, canvasH: number,
  dxCm: number, dyCm: number,
  defectRects: { x: number; y: number; width: number; height: number }[]
): boolean {
  // Build defect mask
  const off = document.createElement("canvas")
  off.width = canvasW; off.height = canvasH
  const ctx = off.getContext("2d")!
  ctx.fillStyle = "red"
  defectRects.forEach(d => {
    ctx.fillRect(d.x * SCALE, d.y * SCALE, d.width * SCALE, d.height * SCALE)
  })
  const defectMask = ctx.getImageData(0, 0, canvasW, canvasH)

  // Build selection mask shifted
  const sel = document.createElement("canvas")
  sel.width = canvasW; sel.height = canvasH
  const sctx = sel.getContext("2d")!
  sctx.translate(dxCm * SCALE, dyCm * SCALE)
  sctx.fillStyle = "white"
  shapes.forEach(shape => {
    if (!shape.subtract) { drawShapeToCtx(sctx, shape); sctx.fill() }
  })
  sctx.globalCompositeOperation = "destination-out"
  shapes.forEach(shape => {
    if (shape.subtract) { drawShapeToCtx(sctx, shape); sctx.fill() }
  })
  const selMask = sctx.getImageData(0, 0, canvasW, canvasH)

  // Check overlap
  for (let i = 0; i < selMask.data.length; i += 4) {
    const selA = selMask.data[i + 3]
    const defR = defectMask.data[i]
    if (selA > 128 && defR > 128) return false
  }
  return true
}

// id generator
let _id = 0
const uid = () => `s${++_id}`

// ─── Tools config ────────────────────────────────────────────────────────────
const TOOLS: { id: Tool; label: string; icon: React.ComponentType<{ className?: string }>; desc: string }[] = [
  { id: "rect",     label: "Rectangulo", icon: Square,       desc: "Dibuja un area rectangular" },
  { id: "ellipse",  label: "Elipse",     icon: Circle,       desc: "Dibuja un area ovalada o circular" },
  { id: "poly",     label: "Poligono",   icon: Pentagon,     desc: "Dibuja forma libre con clics. Doble-clic para cerrar" },
  { id: "subtract", label: "Excluir",    icon: Minus,        desc: "Recorta zonas que no se van a usar (ej: agujero)" },
]

// ─── Component ────────────────────────────────────────────────────────────────

export function DesignerSearch({ slabs }: DesignerSearchProps) {
  const [materialType, setMaterialType] = useState<SlabType>("dekton")
  const [slabSize, setSlabSize] = useState<SlabSizeId>("320x140")
  const [thickness, setThickness] = useState<string>("all")
  const [defectFilter, setDefectFilter] = useState<DefectFilterType>("all")
  const [colorFilter, setColorFilter] = useState<string | "all">("all")
  const [availableColors, setAvailableColors] = useState<any[]>([])
  const [activeTool, setActiveTool] = useState<Tool>("rect")
  const [toneFilter, setToneFilter] = useState<string>("all")
  const [shapes, setShapes] = useState<Shape[]>([])

  // Fetch available colors when material changes
  useEffect(() => {
    fetchCatalogo(materialType)
      .then(setAvailableColors)
      .catch(console.error)
    setColorFilter("all")
  }, [materialType])

  // Drawing state
  const [isDrawing, setIsDrawing] = useState(false)
  const [dragStart, setDragStart] = useState<{ x: number; y: number } | null>(null)
  const [polyPoints, setPolyPoints] = useState<{ x: number; y: number }[]>([])
  const [preview, setPreview] = useState<Shape | null>(null)

  // AutoCAD import
  const fileInputRef = useRef<HTMLInputElement>(null)

  const canvasRef = useRef<HTMLCanvasElement>(null)
  const selectedSize = SLAB_SIZES.find(s => s.id === slabSize)!
  const canvasW = selectedSize.width * SCALE
  const canvasH = selectedSize.height * SCALE

  const thicknessOptions = materialType === "dekton" ? DEKTON_THICKNESSES : SILESTONE_THICKNESSES

  // Re-render canvas whenever shapes or preview change
  useEffect(() => {
    if (!canvasRef.current) return
    renderCanvas(canvasRef.current, canvasW, canvasH, shapes, preview)
  }, [shapes, preview, canvasW, canvasH])

  // Seeded texture lines only once per size change
  useEffect(() => {
    if (!canvasRef.current) return
    renderCanvas(canvasRef.current, canvasW, canvasH, shapes, preview)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slabSize])

  const getCmPos = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = canvasRef.current!.getBoundingClientRect()
    const scaleX = canvasW / rect.width
    const scaleY = canvasH / rect.height
    const px = (e.clientX - rect.left) * scaleX
    const py = (e.clientY - rect.top) * scaleY
    return {
      x: Math.max(0, Math.min(px / SCALE, selectedSize.width)),
      y: Math.max(0, Math.min(py / SCALE, selectedSize.height)),
    }
  }, [canvasW, canvasH, selectedSize])

  // ── Mouse handlers ──────────────────────────────────────────────────────────
  const handleMouseDown = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const pos = getCmPos(e)

    if (activeTool === "rect" || activeTool === "ellipse") {
      setIsDrawing(true)
      setDragStart(pos)
    } else if (activeTool === "poly") {
      if (e.detail === 2 && polyPoints.length >= 2) {
        const shape: PolyShape = { id: uid(), kind: "poly", subtract: false, points: polyPoints }
        setShapes(prev => [...prev, shape])
        setPolyPoints([])
        setPreview(null)
      } else {
        setPolyPoints(prev => [...prev, pos])
      }
    } else if (activeTool === "subtract") {
      if (e.detail === 2 && polyPoints.length >= 2) {
        const shape: PolyShape = { id: uid(), kind: "poly", subtract: true, points: polyPoints }
        setShapes(prev => [...prev, shape])
        setPolyPoints([])
        setPreview(null)
      } else if (polyPoints.length === 0) {
        setIsDrawing(true)
        setDragStart(pos)
      } else {
        setPolyPoints(prev => [...prev, pos])
      }
    }
  }, [activeTool, getCmPos, polyPoints])

  const handleMouseMove = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const pos = getCmPos(e)
    const isSub = activeTool === "subtract"

    if (isDrawing && dragStart) {
      const x = Math.min(dragStart.x, pos.x)
      const y = Math.min(dragStart.y, pos.y)
      const w = Math.abs(pos.x - dragStart.x)
      const h = Math.abs(pos.y - dragStart.y)

      if (activeTool === "rect" || activeTool === "subtract") {
        setPreview({ id: "preview", kind: "rect", subtract: isSub, x, y, w, h })
      } else if (activeTool === "ellipse") {
        setPreview({
          id: "preview", kind: "ellipse", subtract: false,
          cx: dragStart.x + (pos.x - dragStart.x) / 2,
          cy: dragStart.y + (pos.y - dragStart.y) / 2,
          rx: Math.abs(pos.x - dragStart.x) / 2,
          ry: Math.abs(pos.y - dragStart.y) / 2,
        })
      }
    } else if ((activeTool === "poly") && polyPoints.length > 0) {
      setPreview({
        id: "preview", kind: "poly", subtract: false,
        points: [...polyPoints, pos],
      })
    } else if (activeTool === "subtract" && polyPoints.length > 0) {
      setPreview({
        id: "preview", kind: "poly", subtract: true,
        points: [...polyPoints, pos],
      })
    } else {
      setPreview(null)
    }
  }, [isDrawing, dragStart, activeTool, getCmPos, polyPoints])

  const handleMouseUp = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDrawing || !dragStart) return
    const pos = getCmPos(e)
    const isSub = activeTool === "subtract"

    const x = Math.min(dragStart.x, pos.x)
    const y = Math.min(dragStart.y, pos.y)
    const w = Math.abs(pos.x - dragStart.x)
    const h = Math.abs(pos.y - dragStart.y)

    if (w < 2 || h < 2) { setIsDrawing(false); setDragStart(null); setPreview(null); return }

    if (activeTool === "rect" || (activeTool === "subtract" && polyPoints.length === 0)) {
      const shape: RectShape = { id: uid(), kind: "rect", subtract: isSub, x, y, w, h }
      setShapes(prev => [...prev, shape])
    } else if (activeTool === "ellipse") {
      const shape: EllipseShape = {
        id: uid(), kind: "ellipse", subtract: false,
        cx: dragStart.x + (pos.x - dragStart.x) / 2,
        cy: dragStart.y + (pos.y - dragStart.y) / 2,
        rx: w / 2, ry: h / 2,
      }
      setShapes(prev => [...prev, shape])
    }

    setIsDrawing(false)
    setDragStart(null)
    setPreview(null)
  }, [isDrawing, dragStart, activeTool, getCmPos, polyPoints])

  const resetAll = () => {
    setShapes([])
    setPolyPoints([])
    setPreview(null)
    setIsDrawing(false)
    setDragStart(null)
  }

  // ── AutoCAD import handler ──────────────────────────────────────────────────
  const handleFileImport = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    
    // DXF/DWG parsing would happen here - for now we show a placeholder
    const reader = new FileReader()
    reader.onload = (event) => {
      const content = event.target?.result as string
      
      // Simple DXF parsing for POLYLINE entities (basic implementation)
      // Real implementation would use a proper DXF parser library
      if (file.name.toLowerCase().endsWith('.dxf')) {
        try {
          const lines = content.split('\n')
          const points: { x: number; y: number }[] = []
          let inVertex = false
          let currentX = 0
          let currentY = 0
          
          for (let i = 0; i < lines.length; i++) {
            const line = lines[i].trim()
            if (line === 'VERTEX') inVertex = true
            if (inVertex && line === '10') {
              currentX = parseFloat(lines[i + 1]?.trim() || '0')
            }
            if (inVertex && line === '20') {
              currentY = parseFloat(lines[i + 1]?.trim() || '0')
              points.push({ x: currentX, y: currentY })
              inVertex = false
            }
          }
          
          if (points.length >= 3) {
            // Normalize coordinates to fit canvas
            const minX = Math.min(...points.map(p => p.x))
            const minY = Math.min(...points.map(p => p.y))
            const maxX = Math.max(...points.map(p => p.x))
            const maxY = Math.max(...points.map(p => p.y))
            const scaleX = selectedSize.width / (maxX - minX || 1)
            const scaleY = selectedSize.height / (maxY - minY || 1)
            const scale = Math.min(scaleX, scaleY) * 0.8
            
            const normalizedPoints = points.map(p => ({
              x: (p.x - minX) * scale + selectedSize.width * 0.1,
              y: (p.y - minY) * scale + selectedSize.height * 0.1,
            }))
            
            const shape: PolyShape = { id: uid(), kind: "poly", subtract: false, points: normalizedPoints }
            setShapes(prev => [...prev, shape])
          }
        } catch (err) {
          console.error("Error parsing DXF:", err)
          alert("No se pudo procesar el archivo DXF. Verifica que sea un formato valido.")
        }
      } else {
        alert("Formato no soportado. Por favor usa archivos .dxf")
      }
    }
    reader.readAsText(file)
    
    // Reset input
    if (fileInputRef.current) fileInputRef.current.value = ""
  }

  // ── Selection stats ─────────────────────────────────────────────────────────
  const { selectedCm2, selectionReady } = useMemo(() => {
    if (shapes.length === 0) return { selectedCm2: 0, selectionReady: false }
    const mask = computeSelectionPixelMask(shapes, canvasW, canvasH)
    const px = countSelectedPixels(mask)
    return { selectedCm2: Math.round(px / (SCALE * SCALE)), selectionReady: px > SCALE * SCALE * 4 }
  }, [shapes, canvasW, canvasH])

  // ── Matching slabs ───────────────────────────────────────────────────────────
  const matchingSlabs = useMemo(() => {
    if (!selectionReady) return []

    // Bounding box of selection to limit search space
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity
    shapes.filter(s => !s.subtract).forEach(s => {
      if (s.kind === "rect") {
        minX = Math.min(minX, s.x); minY = Math.min(minY, s.y)
        maxX = Math.max(maxX, s.x + s.w); maxY = Math.max(maxY, s.y + s.h)
      } else if (s.kind === "ellipse") {
        minX = Math.min(minX, s.cx - s.rx); minY = Math.min(minY, s.cy - s.ry)
        maxX = Math.max(maxX, s.cx + s.rx); maxY = Math.max(maxY, s.cy + s.ry)
      } else if (s.kind === "poly") {
        s.points.forEach(p => {
          minX = Math.min(minX, p.x); minY = Math.min(minY, p.y)
          maxX = Math.max(maxX, p.x); maxY = Math.max(maxY, p.y)
        })
      }
    })

    const selW = maxX - minX
    const selH = maxY - minY

    return slabs.filter(slab => {
      if (slab.type !== materialType) return false
      if (slab.size !== slabSize) return false
      if (thickness !== "all" && slab.thickness !== Number(thickness)) return false
      if (defectFilter === "ok" && slab.status !== "ok") return false
      if (defectFilter === "defectuosa" && slab.status !== "defectuosa") return false
      
      // Color filter
      if (colorFilter !== "all" && slab.name?.toLowerCase() !== colorFilter.toLowerCase()) return false

      // Tone filter
      if (toneFilter !== "all" && slab.tone !== toneFilter) return false

      const defects = slab.defects?.map(d => d.coordinates) ?? []

      // Slide the selection over the slab
      const step = 10
      const maxDx = selectedSize.width - selW
      const maxDy = selectedSize.height - selH

      for (let dx = -minX; dx <= maxDx - minX; dx += step) {
        for (let dy = -minY; dy <= maxDy - minY; dy += step) {
          if (selectionFitsAtOffset(shapes, canvasW, canvasH, dx, dy, defects)) return true
        }
      }
      return false
    })
  }, [shapes, selectionReady, slabs, materialType, slabSize, thickness, defectFilter, selectedSize, canvasW, canvasH])

  const availableTones = useMemo(() => {
    const tones = new Set<string>()
    slabs.filter(s => s.type === materialType && s.size === slabSize).forEach(s => tones.add(s.tone))
    return Array.from(tones)
  }, [slabs, materialType, slabSize])

  const isPolyDrawing = (activeTool === "poly" || activeTool === "subtract") && polyPoints.length > 0
  const cursorStyle = isDrawing ? "crosshair" : activeTool === "poly" ? "cell" : "crosshair"

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* ── Left panel: filters ───────────────────────────────────────── */}
        <Card className="border-0 shadow-md">
          <CardHeader className="pb-4">
            <CardTitle className="text-lg">Configuracion</CardTitle>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="space-y-3">
              <Label className="text-sm font-medium">Tipo de material</Label>
              <RadioGroup value={materialType} onValueChange={v => { setMaterialType(v as SlabType); setThickness("all") }} className="flex gap-4">
                <div className="flex items-center space-x-2">
                  <RadioGroupItem value="dekton" id="dekton" />
                  <Label htmlFor="dekton" className="cursor-pointer">Dekton</Label>
                </div>
                <div className="flex items-center space-x-2">
                  <RadioGroupItem value="silestone" id="silestone" />
                  <Label htmlFor="silestone" className="cursor-pointer">Silestone</Label>
                </div>
              </RadioGroup>
            </div>

            <div className="space-y-3">
              <Label className="text-sm font-medium">Color / Modelo</Label>
              <Select value={colorFilter} onValueChange={setColorFilter}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Todos los colores</SelectItem>
                  {availableColors.map(c => (
                    <SelectItem key={c.id} value={c.nombre}>{c.nombre}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-3">
              <Label className="text-sm font-medium">Tamano de tabla</Label>
              <Select value={slabSize} onValueChange={v => { setSlabSize(v as SlabSizeId); resetAll() }}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {SLAB_SIZES.map(s => (
                    <SelectItem key={s.id} value={s.id}>{s.label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-3">
              <Label className="text-sm font-medium">Grosor</Label>
              <Select value={thickness} onValueChange={setThickness}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Todos los grosores</SelectItem>
                  {thicknessOptions.map(t => (
                    <SelectItem key={t} value={String(t)}>{t} mm</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-3">
              <Label className="text-sm font-medium">Filtrar por tono</Label>
              <Select value={toneFilter} onValueChange={setToneFilter}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Todos los tonos</SelectItem>
                  {availableTones.map(t => (
                    <SelectItem key={t} value={t}>Tono {t}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-3">
              <Label className="text-sm font-medium">Estado de planchas</Label>
              <RadioGroup value={defectFilter} onValueChange={v => setDefectFilter(v as DefectFilterType)} className="space-y-2">
                {[
                  { v: "all", label: "Todas las planchas", icon: null },
                  { v: "ok", label: "Sin defectos", icon: <CheckCircle2 className="h-4 w-4 text-emerald-600" /> },
                  { v: "defectuosa", label: "Con defectos", icon: <AlertTriangle className="h-4 w-4 text-amber-500" /> },
                ].map(opt => (
                  <div key={opt.v} className="flex items-center space-x-2">
                    <RadioGroupItem value={opt.v} id={`df-${opt.v}`} />
                    <Label htmlFor={`df-${opt.v}`} className="cursor-pointer flex items-center gap-2">
                      {opt.icon}{opt.label}
                    </Label>
                  </div>
                ))}
              </RadioGroup>
            </div>

            <div className="bg-muted/50 rounded-lg p-3 space-y-2">
              <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">Tonos disponibles</p>
              <div className="flex flex-wrap gap-1">
                {availableTones.map(t => <Badge key={t} variant="secondary" className="text-xs">{t}</Badge>)}
              </div>
            </div>

            {shapes.length > 0 && (
              <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 space-y-2 text-sm">
                <p className="font-medium text-blue-900">Resumen de seleccion</p>
                <p className="text-blue-700">
                  {shapes.filter(s => !s.subtract).length} zona{shapes.filter(s => !s.subtract).length !== 1 ? "s" : ""} seleccionada{shapes.filter(s => !s.subtract).length !== 1 ? "s" : ""}
                  {shapes.filter(s => s.subtract).length > 0 && `, ${shapes.filter(s => s.subtract).length} exclusion${shapes.filter(s => s.subtract).length > 1 ? "es" : ""}`}
                </p>
                <p className="font-semibold text-blue-900">Area neta: {selectedCm2} cm2</p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* ── Right panel: canvas ───────────────────────────────────────── */}
        <Card className="lg:col-span-2 border-0 shadow-md">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <CardTitle className="text-lg">Selecciona el area de diseno</CardTitle>
              <div className="flex items-center gap-2">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".dxf,.dwg"
                  onChange={handleFileImport}
                  className="hidden"
                />
                <Button variant="outline" size="sm" onClick={() => fileInputRef.current?.click()}>
                  <FileUp className="h-4 w-4 mr-2" />
                  Importar AutoCAD
                </Button>
                <Button variant="outline" size="sm" onClick={resetAll}>
                  <RotateCcw className="h-4 w-4 mr-2" />
                  Limpiar
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">

            {/* Tool selector */}
            <div className="flex flex-wrap gap-2">
              {TOOLS.map(tool => (
                <button
                  key={tool.id}
                  onClick={() => { setActiveTool(tool.id); setPolyPoints([]); setPreview(null) }}
                  title={tool.desc}
                  className={cn(
                    "flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium border transition-all",
                    activeTool === tool.id
                      ? tool.id === "subtract"
                        ? "bg-red-600 text-white border-red-600"
                        : "bg-[#1a1a1a] text-white border-[#1a1a1a]"
                      : "bg-white text-muted-foreground border-border hover:border-foreground hover:text-foreground"
                  )}
                >
                  <tool.icon className="h-4 w-4" />
                  {tool.label}
                </button>
              ))}
            </div>

            {/* Hint */}
            <div className="flex items-start gap-2 text-xs text-muted-foreground bg-muted/60 px-3 py-2 rounded-lg">
              <Info className="h-3.5 w-3.5 mt-0.5 shrink-0" />
              {activeTool === "rect" && "Haz clic y arrastra para trazar un rectangulo."}
              {activeTool === "ellipse" && "Haz clic y arrastra para trazar una elipse u ovalo."}
              {activeTool === "poly" && (
                isPolyDrawing
                  ? `${polyPoints.length} punto${polyPoints.length !== 1 ? "s" : ""} anadido${polyPoints.length !== 1 ? "s" : ""}. Sigue haciendo clic para anadir vertices. Doble-clic para cerrar la forma.`
                  : "Haz clic para anadir vertices. Doble-clic en el ultimo punto para cerrar el poligono."
              )}
              {activeTool === "subtract" && (
                isPolyDrawing
                  ? `Modo exclusion — ${polyPoints.length} punto${polyPoints.length !== 1 ? "s" : ""}. Doble-clic para cerrar. Puedes tambien arrastrar para excluir un rectangulo.`
                  : "Arrastra para excluir un area rectangular, o haz clic para trazar un poligono de exclusion (agujero)."
              )}
            </div>

            {/* Canvas */}
            <div className="overflow-auto rounded-xl border border-border bg-muted/20">
              <div className="relative inline-block">
                {/* Ruler top */}
                <div className="h-6 flex items-end pb-0.5 pl-6 text-[10px] text-muted-foreground select-none" style={{ width: canvasW }}>
                  {Array.from({ length: Math.floor(selectedSize.width / 40) }, (_, i) => (
                    <span key={i} style={{ position: "absolute", left: (i + 1) * 40 * SCALE + 24 - 8, bottom: 2 }}>
                      {(i + 1) * 40}
                    </span>
                  ))}
                  <span className="absolute right-2 bottom-1 font-medium">{selectedSize.width} cm</span>
                </div>
                <div className="flex">
                  {/* Ruler left */}
                  <div className="w-6 relative" style={{ height: canvasH }}>
                    {Array.from({ length: Math.floor(selectedSize.height / 40) }, (_, i) => (
                      <span key={i} className="absolute text-[10px] text-muted-foreground select-none"
                        style={{ top: (i + 1) * 40 * SCALE - 6, right: 2 }}>
                        {(i + 1) * 40}
                      </span>
                    ))}
                  </div>
                  <canvas
                    ref={canvasRef}
                    width={canvasW}
                    height={canvasH}
                    style={{ cursor: cursorStyle, display: "block", maxWidth: "100%" }}
                    onMouseDown={handleMouseDown}
                    onMouseMove={handleMouseMove}
                    onMouseUp={handleMouseUp}
                    onMouseLeave={() => { if (!isPolyDrawing) { setPreview(null); if (isDrawing) { setIsDrawing(false); setDragStart(null) } } }}
                  />
                </div>
              </div>
            </div>

            {/* Selection info bar */}
            {selectionReady && (
              <div className="flex flex-wrap items-center justify-between gap-2 bg-muted/50 rounded-lg px-4 py-3">
                <div>
                  <p className="text-sm font-medium">Area neta seleccionada</p>
                  <p className="text-xs text-muted-foreground">{selectedCm2} cm2</p>
                </div>
                <div className="text-right">
                  <p className="text-sm font-medium">{matchingSlabs.length} plancha{matchingSlabs.length !== 1 ? "s" : ""} compatible{matchingSlabs.length !== 1 ? "s" : ""}</p>
                  <p className="text-xs text-muted-foreground">
                    de {slabs.filter(s => s.type === materialType && s.size === slabSize).length} {materialType === "dekton" ? "Dekton" : "Silestone"} ({selectedSize.label})
                  </p>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* ── Results ─────────────────────────────────────────────────────────── */}
      {selectionReady && (
        <Card className="border-0 shadow-md">
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <Search className="h-5 w-5" />
              Planchas disponibles ({matchingSlabs.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            {matchingSlabs.length === 0 ? (
              <div className="text-center py-12 text-muted-foreground">
                <Package className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p className="text-lg">No se encontraron planchas compatibles</p>
                <p className="text-sm">Intenta ajustar la seleccion o los filtros</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                {matchingSlabs.map(slab => (
                  <Card key={slab.id} className="overflow-hidden border shadow-sm hover:shadow-md transition-shadow">
                    <div className="relative aspect-[4/3] overflow-hidden">
                      <Image src={slab.imageUrl} alt={`Plancha ${slab.lot}`} fill className="object-cover" />
                      <div className="absolute top-2 left-2">
                        <Badge className={slab.status === "ok" ? "bg-emerald-600 border-0" : "bg-amber-500 border-0"}>
                          {slab.status === "ok"
                            ? <span className="flex items-center gap-1"><CheckCircle2 className="h-3 w-3" />OK</span>
                            : <span className="flex items-center gap-1"><AlertTriangle className="h-3 w-3" />{slab.defects?.length} defecto{slab.defects && slab.defects.length > 1 ? "s" : ""}</span>
                          }
                        </Badge>
                      </div>
                    </div>
                    <CardContent className="p-3 space-y-1.5">
                      <div className="flex items-center gap-2 text-sm">
                        <Package className="h-4 w-4 text-muted-foreground" />
                        <span className="font-medium">{slab.lot}</span>
                      </div>
                      <div className="flex items-center gap-2 text-sm text-muted-foreground">
                        <Palette className="h-4 w-4" />
                        <span>{slab.name} - <span className="opacity-70 font-normal">Tono {slab.tone}</span></span>
                      </div>
                      <div className="flex items-center gap-3 text-xs text-muted-foreground">
                        <span className="flex items-center gap-1">
                          <Maximize2 className="h-3 w-3" />
                          {SLAB_SIZES.find(s => s.id === slab.size)?.label}
                        </span>
                        <span className="flex items-center gap-1">
                          <Layers className="h-3 w-3" />
                          {slab.thickness} mm
                        </span>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}

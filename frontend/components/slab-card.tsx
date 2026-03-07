"use client"

import { useState } from "react"
import Image from "next/image"
import { 
  Calendar, Clock, Palette, Package, CheckCircle2, AlertTriangle, 
  MapPin, Ruler, ChevronDown, ChevronUp, Maximize2, Layers,
  Trash2, Edit2
} from "lucide-react"
import { Card, CardContent } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import type { Slab } from "@/lib/types"
import { DEFECT_LABELS, SLAB_SIZES } from "@/lib/types"

interface SlabCardProps {
  slab: Slab
  onDelete?: (id: string) => void
  onEdit?: (slab: Slab) => void
}

export function SlabCard({ slab, onDelete, onEdit }: SlabCardProps) {
  const [showDefects, setShowDefects] = useState(false)
  const hasDefects = slab.status === "defectuosa" && slab.defects && slab.defects.length > 0
  const totalDefectArea = slab.defects?.reduce((sum, d) => sum + d.area, 0) || 0
  const sizeLabel = SLAB_SIZES.find(s => s.id === slab.size)?.label || slab.size

  return (
    <Card className={`overflow-hidden transition-all hover:shadow-lg hover:scale-[1.02] border-0 shadow-md ${hasDefects ? "ring-2 ring-amber-400" : ""}`}>
      <div className="relative aspect-[4/3] overflow-hidden">
        <Image
          src={slab.imageUrl}
          alt={`Plancha ${slab.lot}`}
          fill
          className="object-cover"
        />
        <div className="absolute top-3 left-3 right-3 flex justify-between items-start">
          <Badge
            className={`${
              slab.status === "ok"
                ? "bg-emerald-600 hover:bg-emerald-700"
                : "bg-amber-500 hover:bg-amber-600"
            } text-white border-0`}
          >
            {slab.status === "ok" ? (
              <span className="flex items-center gap-1">
                <CheckCircle2 className="h-3 w-3" />
                OK
              </span>
            ) : (
              <span className="flex items-center gap-1">
                <AlertTriangle className="h-3 w-3" />
                DEFECTUOSA
              </span>
            )}
          </Badge>
          
          <div className="flex flex-col items-end gap-1.5">
            <div className="flex gap-2">
              <Badge
                className={`${
                  slab.type === "dekton"
                    ? "bg-[#1a1a1a] hover:bg-[#333]"
                    : "bg-[#4a5568] hover:bg-[#5a6578]"
                } text-white border-0`}
              >
                {slab.type === "dekton" ? "DEKTON" : "SILESTONE"}
              </Badge>

              <Button
                variant="secondary"
                size="icon"
                className="h-8 w-8 bg-white/90 hover:bg-white text-blue-600 rounded-full shadow-sm"
                title="Editar"
                onClick={(e) => {
                  e.stopPropagation();
                  onEdit?.(slab);
                }}
              >
                <Edit2 className="h-4 w-4" />
              </Button>
              
              <Button
                variant="secondary"
                size="icon"
                className="h-8 w-8 bg-white/90 hover:bg-white text-red-600 rounded-full shadow-sm"
                onClick={(e) => {
                  e.stopPropagation();
                  if (window.confirm("¿Estás seguro de que quieres eliminar esta plancha?")) {
                    onDelete?.(slab.id)
                  }
                }}
                title="Eliminar"
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
            <div className="px-2 py-0.5 bg-white/90 rounded text-[10px] font-bold text-[#1a1a1a] shadow-sm uppercase">
              {slab.name}
            </div>
          </div>
        </div>
      </div>
      <CardContent className="p-4 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Package className="h-4 w-4" />
            <span className="font-medium text-foreground">Lote: {slab.lot}</span>
          </div>
        </div>
        
        <div className="flex items-center gap-2 text-sm">
          <Palette className="h-4 w-4 text-muted-foreground" />
          <span>Tono: <span className="font-medium">{slab.tone}</span></span>
        </div>
        
        <div className="flex items-center gap-4 text-sm">
          <div className="flex items-center gap-2">
            <Maximize2 className="h-4 w-4 text-muted-foreground" />
            <span className="text-xs">{sizeLabel}</span>
          </div>
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-muted-foreground" />
            <span className="text-xs">{slab.thickness} mm</span>
          </div>
        </div>

        {hasDefects && (
          <div className="border-t pt-3 space-y-2">
            <button
              onClick={() => setShowDefects(!showDefects)}
              className="flex items-center justify-between w-full text-sm text-amber-700 font-medium hover:text-amber-800 transition-colors"
            >
              <span className="flex items-center gap-1">
                <AlertTriangle className="h-4 w-4" />
                {slab.defects!.length} defecto{slab.defects!.length > 1 ? "s" : ""} detectado{slab.defects!.length > 1 ? "s" : ""}
              </span>
              {showDefects ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>
            
            {showDefects && (
              <div className="space-y-2 mt-2">
                {slab.defects!.map((defect, index) => (
                  <div key={index} className="bg-amber-50 rounded-lg p-2 text-xs space-y-1">
                    <p className="font-semibold text-amber-900">{DEFECT_LABELS[defect.type]}</p>
                    <div className="flex items-center gap-3 text-amber-700">
                      <span className="flex items-center gap-1">
                        <MapPin className="h-3 w-3" />
                        ({defect.coordinates.x}, {defect.coordinates.y})
                      </span>
                      <span className="flex items-center gap-1">
                        <Ruler className="h-3 w-3" />
                        {defect.area} cm²
                      </span>
                    </div>
                  </div>
                ))}
                <div className="text-xs text-muted-foreground pt-1 border-t border-amber-200">
                  Area total afectada: <span className="font-semibold">{totalDefectArea} cm²</span>
                </div>
              </div>
            )}
          </div>
        )}
        
        <div className="flex items-center gap-4 text-xs text-muted-foreground border-t pt-3">
          <div className="flex items-center gap-1">
            <Calendar className="h-3 w-3" />
            <span>{slab.date}</span>
          </div>
          <div className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            <span>{slab.time}</span>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

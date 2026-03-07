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
    <Card className={`overflow-hidden transition-all hover:shadow-lg hover:scale-[1.02] border-0 shadow-md group ${hasDefects ? "ring-2 ring-amber-400" : ""}`}>
      <div className="relative aspect-square overflow-hidden">
        <Image
          src={slab.imageUrl}
          alt={`Plancha ${slab.lot}`}
          fill
          className="object-cover transition-transform duration-500 group-hover:scale-110"
        />
        {/* Gradient Overlay */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-black/20" />

        {/* Top left: Status Badge (Icon only) */}
        <div className="absolute top-3 left-3">
          <Badge
            className={`${slab.status === "ok"
                ? "bg-emerald-600/90 hover:bg-emerald-600"
                : "bg-amber-500/90 hover:bg-amber-500"
              } text-white border-0 backdrop-blur-sm p-1.5 rounded-full shadow-lg`}
          >
            {slab.status === "ok" ? (
              <CheckCircle2 className="h-4 w-4" />
            ) : (
              <AlertTriangle className="h-4 w-4" />
            )}
          </Badge>
        </div>

        {/* Top right: Hover Actions */}
        <div className="absolute top-3 right-3 flex gap-2 opacity-0 group-hover:opacity-100 transition-opacity duration-200">
          <Button
            variant="secondary"
            size="icon"
            className="h-8 w-8 bg-white/90 hover:bg-white text-blue-600 rounded-full shadow-lg backdrop-blur-sm"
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
            className="h-8 w-8 bg-white/90 hover:bg-white text-red-600 rounded-full shadow-lg backdrop-blur-sm"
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

        {/* Bottom Left: Material & Color Overlay (Matching Catalog) */}
        <div className="absolute bottom-3 left-3 flex flex-col pointer-events-none">
          <span className="text-[10px] uppercase font-bold text-white/70 tracking-widest leading-none mb-0.5">
            {slab.type}
          </span>
          <h3 className="text-white font-bold text-lg leading-tight uppercase">
            {slab.name}
          </h3>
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

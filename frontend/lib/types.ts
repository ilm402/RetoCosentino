export type SlabType = "dekton" | "silestone"

export type DefectType = 
  | "superficie" 
  | "patron" 
  | "estructural" 
  | "geometrico"

export type SlabStatus = "ok" | "defectuosa"

export type SlabSizeId = "320x140" | "320x80" | "120x140"

export type DektonThickness = 8 | 12 | 20
export type SilestoneThickness = 12 | 20 | 30
export type SlabThickness = DektonThickness | SilestoneThickness

export interface DefectCoordinate {
  x: number
  y: number
  width: number
  height: number
}

export interface Defect {
  type: DefectType
  coordinates: DefectCoordinate
  area: number // en cm²
}

export interface Slab {
  id: string
  type: SlabType
  imageUrl: string
  name: string
  lot: string
  tone: string
  date: string
  time: string
  status: SlabStatus
  size: SlabSizeId
  thickness: SlabThickness
  defects?: Defect[]
}

export const DEFECT_LABELS: Record<DefectType, string> = {
  superficie: "Defecto de superficie",
  patron: "Defecto de patrón",
  estructural: "Defecto estructural",
  geometrico: "Defecto geométrico",
}

export const DEKTON_THICKNESSES: DektonThickness[] = [8, 12, 20]
export const SILESTONE_THICKNESSES: SilestoneThickness[] = [12, 20, 30]

export const SLAB_SIZES = [
  { id: "320x140" as const, label: "320 x 140 cm", width: 320, height: 140 },
  { id: "320x80" as const, label: "320 x 80 cm", width: 320, height: 80 },
  { id: "120x140" as const, label: "120 x 140 cm", width: 120, height: 140 },
]

import {
  Cloud, FileImage, FileOutput, FileText, FileType, Film, HardDrive, Image, Images, Info, Layers, Merge, Minimize2,
  QrCode, RefreshCw, RotateCw, Sheet, Split, Stamp, Table, Tag, Trash2, Upload, Wrench,
} from '@lucide/vue'
import type { Component } from 'vue'

export type IconAnim = 'spin' | 'bounce' | 'tilt' | 'squeeze' | 'wiggle' | 'pop'

export interface IconDef {
  component: Component
  anim: IconAnim
}

// Keys are the `icon` names in registry.py. The animation plays while the card or menu row is hovered or focused.
export const ICONS: Record<string, IconDef> = {
  compress: { component: Minimize2, anim: 'squeeze' },
  csv: { component: Table, anim: 'wiggle' },
  drive: { component: HardDrive, anim: 'bounce' },
  extract: { component: FileOutput, anim: 'bounce' },
  film: { component: Film, anim: 'wiggle' },
  image: { component: Image, anim: 'pop' },
  'images-to-pdf': { component: Images, anim: 'pop' },
  info: { component: Info, anim: 'pop' },
  label: { component: Tag, anim: 'tilt' },
  layers: { component: Layers, anim: 'squeeze' },
  merge: { component: Merge, anim: 'squeeze' },
  pdf: { component: FileText, anim: 'wiggle' },
  'pdf-to-images': { component: FileImage, anim: 'pop' },
  qr: { component: QrCode, anim: 'pop' },
  refresh: { component: RefreshCw, anim: 'spin' },
  rotate: { component: RotateCw, anim: 'spin' },
  sheet: { component: Sheet, anim: 'wiggle' },
  split: { component: Split, anim: 'squeeze' },
  stamp: { component: Stamp, anim: 'tilt' },
  text: { component: FileType, anim: 'wiggle' },
  trash: { component: Trash2, anim: 'tilt' },
  upload: { component: Upload, anim: 'bounce' },
  cloud: { component: Cloud, anim: 'bounce' },
}

const FALLBACK: IconDef = { component: Wrench, anim: 'wiggle' }

export const iconFor = (name: string): IconDef => ICONS[name] ?? FALLBACK

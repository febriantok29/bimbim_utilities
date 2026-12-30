import { definePreset, palette, updatePrimaryPalette } from '@primeuix/themes'
import type { PaletteDesignToken } from '@primeuix/themes/types'
import Aura from '@primeuix/themes/aura'
import type { ThemeMode } from './types'

export interface Accent {
  id: string
  label: string
  color: string
}

export const ACCENTS: Accent[] = [
  { id: 'terracotta', label: 'Terakota', color: '#C2703A' }, // the brand color of the existing pages
  { id: 'amber', label: 'Amber', color: '#D99A1E' },
  { id: 'green', label: 'Hijau', color: '#2F9E6B' },
  { id: 'teal', label: 'Teal', color: '#1F9AA6' },
  { id: 'blue', label: 'Biru', color: '#3B7BE0' },
  { id: 'violet', label: 'Ungu', color: '#7C5CE0' },
  { id: 'rose', label: 'Mawar', color: '#E0507A' },
  { id: 'slate', label: 'Abu', color: '#64748B' },
]
export const DEFAULT_ACCENT = ACCENTS[0].color

export const isHex = (s: unknown): s is string => typeof s === 'string' && /^#[0-9a-fA-F]{6}$/.test(s)

// palette() returns a color scale; the preset and updatePrimaryPalette type it as a token map, which it is at runtime
const scale = (hex: string) => palette(hex) as PaletteDesignToken

export const preset = definePreset(Aura, { semantic: { primary: scale(DEFAULT_ACCENT) } })

export function applyAccent(hex: string): void {
  updatePrimaryPalette(scale(isHex(hex) ? hex : DEFAULT_ACCENT))
}

export const resolveDark = (mode: ThemeMode, systemDark: boolean): boolean => mode === 'dark' || (mode === 'system' && systemDark)

type ViewTransitionDoc = Document & { startViewTransition?: (cb: () => void) => unknown }

/** Switch the color scheme; with `animate` the browser cross-fades the change (skipped for reduced motion). */
export function applyMode(mode: ThemeMode, animate = false): void {
  const dark = resolveDark(mode, matchMedia('(prefers-color-scheme: dark)').matches)
  const run = () => {
    document.documentElement.classList.toggle('app-dark', dark)
    document.documentElement.style.colorScheme = dark ? 'dark' : 'light'
  }
  const doc = document as ViewTransitionDoc
  if (animate && doc.startViewTransition && !matchMedia('(prefers-reduced-motion: reduce)').matches) doc.startViewTransition(run)
  else run()
}

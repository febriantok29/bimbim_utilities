import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { load, KEYS, save } from '../lib/storage'
import { DEFAULT_ACCENT, isHex } from '../theme'
import type { Density, ThemeMode } from '../types'

const MODES: ThemeMode[] = ['system', 'light', 'dark']
const DENSITIES: Density[] = ['compact', 'normal', 'roomy']

export interface SettingsSnapshot {
  mode: ThemeMode
  accent: string
  density: Density
  sidebarCollapsed: boolean
}

export const useSettings = defineStore('settings', () => {
  const saved = load<Partial<SettingsSnapshot>>(KEYS.settings, {})
  const mode = ref<ThemeMode>(MODES.includes(saved.mode as ThemeMode) ? (saved.mode as ThemeMode) : 'system')
  const accent = ref<string>(isHex(saved.accent) ? saved.accent : DEFAULT_ACCENT)
  const density = ref<Density>(DENSITIES.includes(saved.density as Density) ? (saved.density as Density) : 'normal')
  const sidebarCollapsed = ref(saved.sidebarCollapsed === true)

  const snapshot = (): SettingsSnapshot => ({ mode: mode.value, accent: accent.value, density: density.value, sidebarCollapsed: sidebarCollapsed.value })

  /** Apply values from a backup; anything invalid keeps its current value. Returns false if the input is not an object. */
  function restore(data: unknown): boolean {
    if (!data || typeof data !== 'object') return false
    const d = data as Partial<SettingsSnapshot>
    if (MODES.includes(d.mode as ThemeMode)) mode.value = d.mode as ThemeMode
    if (isHex(d.accent)) accent.value = d.accent
    if (DENSITIES.includes(d.density as Density)) density.value = d.density as Density
    if (typeof d.sidebarCollapsed === 'boolean') sidebarCollapsed.value = d.sidebarCollapsed
    return true
  }

  function reset(): void {
    mode.value = 'system'
    accent.value = DEFAULT_ACCENT
    density.value = 'normal'
    sidebarCollapsed.value = false
  }

  watch([mode, accent, density, sidebarCollapsed], () => save(KEYS.settings, snapshot()))

  return { mode, accent, density, sidebarCollapsed, snapshot, restore, reset }
})

import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { load, KEYS, save } from '../lib/storage'

export type WidgetId = 'favorites' | 'recent' | 'groups'
export interface Widget {
  id: WidgetId
  visible: boolean
}

export const WIDGET_TITLES: Record<WidgetId, string> = { favorites: 'Favorit', recent: 'Terakhir dipakai', groups: 'Semua tool' }
const DEFAULT: Widget[] = [
  { id: 'favorites', visible: true },
  { id: 'recent', visible: true },
  { id: 'groups', visible: true },
]

/** Keep the saved order and visibility for known widgets; add any widget that is missing; drop unknown ones. */
export function reconcileWidgets(saved: unknown): Widget[] {
  const list = Array.isArray(saved) ? saved : []
  const out: Widget[] = []
  for (const item of list) {
    const id = (item as Widget)?.id
    if (DEFAULT.some((d) => d.id === id) && !out.some((o) => o.id === id)) out.push({ id, visible: (item as Widget).visible !== false })
  }
  for (const d of DEFAULT) if (!out.some((o) => o.id === d.id)) out.push({ ...d })
  return out
}

export const useDashboard = defineStore('dashboard', () => {
  const widgets = ref<Widget[]>(reconcileWidgets(load(KEYS.dashboard, [])))
  const reset = () => (widgets.value = DEFAULT.map((d) => ({ ...d })))
  const restore = (data: unknown) => (widgets.value = reconcileWidgets(data))
  watch(widgets, (v) => save(KEYS.dashboard, v), { deep: true })
  return { widgets, reset, restore }
})

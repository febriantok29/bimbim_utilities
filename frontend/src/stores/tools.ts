import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { load, KEYS, save } from '../lib/storage'
import type { Category, Tool } from '../types'

export const MAX_RECENT = 8

async function fetchTools(): Promise<{ categories: Category[]; tools: Tool[] }> {
  const res = await fetch('/api/tools')
  if (!res.ok) throw new Error(`Server menjawab ${res.status}`)
  return res.json()
}

const strings = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : [])

export const useTools = defineStore('tools', () => {
  const tools = ref<Tool[]>([])
  const categories = ref<Category[]>([])
  const status = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const error = ref('')
  const favorites = ref<string[]>(strings(load(KEYS.favorites, [])))
  const recents = ref<string[]>(strings(load(KEYS.recents, [])).slice(0, MAX_RECENT))

  const byKey = computed(() => Object.fromEntries(tools.value.map((t) => [t.key, t])) as Record<string, Tool>)
  const pick = (keys: string[]) => keys.map((k) => byKey.value[k]).filter((t): t is Tool => !!t)
  const favoriteTools = computed(() => pick(favorites.value))
  const recentTools = computed(() => pick(recents.value))

  async function load_(fetcher: typeof fetchTools = fetchTools): Promise<void> {
    status.value = 'loading'
    try {
      const data = await fetcher()
      categories.value = data.categories
      tools.value = data.tools
      status.value = 'ready'
      error.value = ''
    } catch (e) {
      status.value = 'error'
      error.value = e instanceof Error ? e.message : String(e)
    }
  }

  const isFavorite = (key: string) => favorites.value.includes(key)
  function toggleFavorite(key: string): void {
    favorites.value = isFavorite(key) ? favorites.value.filter((k) => k !== key) : [...favorites.value, key]
  }
  /** Remember that a tool was opened: it moves to the front of the recent list. */
  function touch(key: string): void {
    recents.value = [key, ...recents.value.filter((k) => k !== key)].slice(0, MAX_RECENT)
  }

  function restore(data: { favorites?: unknown; recents?: unknown }): void {
    if (data.favorites !== undefined) favorites.value = strings(data.favorites)
    if (data.recents !== undefined) recents.value = strings(data.recents).slice(0, MAX_RECENT)
  }

  // sync: a tool that opens an old page navigates away right after touch(), so the write must not wait for the next tick
  watch(favorites, (v) => save(KEYS.favorites, v), { deep: true, flush: 'sync' })
  watch(recents, (v) => save(KEYS.recents, v), { deep: true, flush: 'sync' })

  return { tools, categories, status, error, favorites, recents, byKey, favoriteTools, recentTools, load: load_, isFavorite, toggleFavorite, touch, restore }
})

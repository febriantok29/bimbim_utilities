import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { load, KEYS, save } from '../lib/storage'
import type { Category, Tool } from '../types'

export interface MenuGroup {
  id: string
  title: string
  tools: string[]
  custom: boolean
}

interface Saved {
  groups?: MenuGroup[]
  hidden?: string[]
}

const isGroup = (g: unknown): g is MenuGroup =>
  !!g && typeof g === 'object' && typeof (g as MenuGroup).id === 'string' && typeof (g as MenuGroup).title === 'string' && Array.isArray((g as MenuGroup).tools)

export const useMenu = defineStore('menu', () => {
  const saved = load<Saved>(KEYS.menu, {})
  const groups = ref<MenuGroup[]>((saved.groups ?? []).filter(isGroup).map((g) => ({ ...g, tools: g.tools.filter((k) => typeof k === 'string') })))
  const hidden = ref<string[]>(Array.isArray(saved.hidden) ? saved.hidden.filter((k) => typeof k === 'string') : [])
  const editing = ref(false)
  let catalog: { tools: Tool[]; categories: Category[] } = { tools: [], categories: [] }

  /** Make the saved layout match the tools the server knows: drop removed tools, append new ones to their own category. */
  function reconcile(tools: Tool[], categories: Category[]): void {
    catalog = { tools, categories }
    const known = new Set(tools.map((t) => t.key))
    const next: MenuGroup[] = groups.value.map((g) => ({ ...g, tools: [...new Set(g.tools)].filter((k) => known.has(k)) }))
    for (const c of categories) if (!next.some((g) => g.id === c.key)) next.push({ id: c.key, title: c.title, tools: [], custom: false })
    const placed = new Set(next.flatMap((g) => g.tools))
    for (const t of tools) {
      if (placed.has(t.key)) continue
      const home = next.find((g) => g.id === t.category) ?? next[0]
      home?.tools.push(t.key)
    }
    // built-in groups keep the server's titles; custom groups keep the user's
    for (const g of next) if (!g.custom) g.title = categories.find((c) => c.key === g.id)?.title ?? g.title
    groups.value = next.filter((g) => g.custom || categories.some((c) => c.key === g.id))
    hidden.value = hidden.value.filter((k) => known.has(k))
  }

  const isHidden = (key: string) => hidden.value.includes(key)
  function toggleHidden(key: string): void {
    hidden.value = isHidden(key) ? hidden.value.filter((k) => k !== key) : [...hidden.value, key]
  }

  function addGroup(title: string): void {
    const clean = title.trim().slice(0, 40)
    if (!clean) return
    groups.value = [...groups.value, { id: `custom-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`, title: clean, tools: [], custom: true }]
  }
  function renameGroup(id: string, title: string): void {
    const g = groups.value.find((x) => x.id === id)
    const clean = title.trim().slice(0, 40)
    if (g?.custom && clean) g.title = clean
  }
  /** Delete a custom group; its tools go back to their own category. */
  function removeGroup(id: string): void {
    const g = groups.value.find((x) => x.id === id)
    if (!g?.custom) return
    groups.value = groups.value.filter((x) => x.id !== id)
    reconcile(catalog.tools, catalog.categories)
  }

  function reset(): void {
    groups.value = []
    hidden.value = []
    reconcile(catalog.tools, catalog.categories)
  }

  /** Groups as the sidebar and dashboard show them: hidden tools removed, empty groups dropped (kept while editing). */
  const visibleGroups = computed(() =>
    groups.value
      .map((g) => ({ ...g, tools: editing.value ? g.tools : g.tools.filter((k) => !isHidden(k)) }))
      .filter((g) => editing.value || g.tools.length),
  )

  const snapshot = () => ({ groups: groups.value, hidden: hidden.value })
  function restore(data: Saved): void {
    if (Array.isArray(data.groups)) groups.value = data.groups.filter(isGroup)
    if (Array.isArray(data.hidden)) hidden.value = data.hidden.filter((k) => typeof k === 'string')
    reconcile(catalog.tools, catalog.categories)
  }

  watch([groups, hidden], () => save(KEYS.menu, snapshot()), { deep: true })

  return { groups, hidden, editing, visibleGroups, reconcile, isHidden, toggleHidden, addGroup, renameGroup, removeGroup, reset, snapshot, restore }
})

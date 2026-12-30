<script setup lang="ts">
import { useEventListener } from '@vueuse/core'
import Dialog from 'primevue/dialog'
import { computed, nextTick, ref, watch } from 'vue'
import { Laptop } from '@lucide/vue'
import { useOpenTool } from '../composables/openTool'
import { searchTools } from '../lib/search'
import { useTools } from '../stores/tools'
import { useUi } from '../stores/ui'
import type { Tool } from '../types'
import ToolIcon from './ToolIcon.vue'

const ui = useUi()
const tools = useTools()
const { go } = useOpenTool()
const query = ref('')
const active = ref(0)
const input = ref<HTMLInputElement | null>(null)

// hidden-from-menu tools are still searchable: hiding only tidies the sidebar
const results = computed<Tool[]>(() => {
  if (query.value.trim()) return searchTools(tools.tools, query.value, tools.categories).slice(0, 30)
  const seen = new Set<string>()
  return [...tools.favoriteTools, ...tools.recentTools, ...tools.tools].filter((t) => !seen.has(t.key) && seen.add(t.key)).slice(0, 12)
})
const categoryTitle = (t: Tool) => tools.categories.find((c) => c.key === t.category)?.title ?? ''

watch(query, () => (active.value = 0))
watch(() => ui.paletteOpen, (open) => {
  if (open) {
    query.value = ''
    active.value = 0
    nextTick(() => input.value?.focus())
  }
})

useEventListener(window, 'keydown', (e: KeyboardEvent) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    ui.paletteOpen = !ui.paletteOpen
  }
})

function onKey(e: KeyboardEvent) {
  const n = results.value.length
  if (e.key === 'ArrowDown') (e.preventDefault(), (active.value = n ? (active.value + 1) % n : 0))
  else if (e.key === 'ArrowUp') (e.preventDefault(), (active.value = n ? (active.value - 1 + n) % n : 0))
  else if (e.key === 'Enter' && results.value[active.value]) (e.preventDefault(), go(results.value[active.value]))
  else return
  nextTick(() => document.querySelector('.palette-item.active')?.scrollIntoView({ block: 'nearest' }))
}
</script>

<template>
  <Dialog v-model:visible="ui.paletteOpen" modal dismissable-mask :closable="false" :show-header="false" :draggable="false" class="palette" position="top" :pt="{ content: { class: 'palette-content' } }" @show="input?.focus()">
    <input ref="input" v-model="query" class="palette-input" type="text" placeholder="Cari tool… (mis. kompres, pecah, watermark)" aria-label="Cari tool" role="combobox" aria-expanded="true" aria-controls="palette-list" autocomplete="off" @keydown="onKey" />
    <ul id="palette-list" class="palette-list" role="listbox">
      <li v-for="(t, i) in results" :key="t.key" role="option" :aria-selected="i === active" class="palette-item" :class="{ active: i === active }" @mousemove="active = i" @click="go(t)">
        <span class="p-icon"><ToolIcon :name="t.icon" :size="18" /></span>
        <span class="p-text"><strong>{{ t.title }}</strong><small>{{ t.desc }}</small></span>
        <span v-if="t.host" class="mac-badge"><Laptop :size="12" /> Mac</span>
        <span class="p-cat">{{ categoryTitle(t) }}</span>
      </li>
      <li v-if="!results.length" class="palette-empty">Tidak ada tool yang cocok dengan “{{ query }}”.</li>
    </ul>
    <footer class="palette-foot"><span><kbd>↑</kbd><kbd>↓</kbd> pilih</span><span><kbd>Enter</kbd> buka</span><span><kbd>Esc</kbd> tutup</span></footer>
  </Dialog>
</template>

<script setup lang="ts">
import { Search } from '@lucide/vue'
import { computed } from 'vue'
import ToolGrid from '../components/ToolGrid.vue'
import { WIDGET_TITLES, useDashboard } from '../stores/dashboard'
import { useMenu } from '../stores/menu'
import { useTools } from '../stores/tools'
import { useUi } from '../stores/ui'
import type { Tool } from '../types'

const tools = useTools()
const menu = useMenu()
const dashboard = useDashboard()
const ui = useUi()

const shown = computed(() => dashboard.widgets.filter((w) => w.visible))
const groups = computed(() =>
  menu.visibleGroups.map((g) => ({ id: g.id, title: g.title, tools: g.tools.map((k) => tools.byKey[k]).filter((t): t is Tool => !!t) })),
)
</script>

<template>
  <div class="home">
    <button type="button" class="home-search" @click="ui.paletteOpen = true">
      <Search :size="18" /><span>Cari tool, mis. “kompres PDF”</span><kbd>⌘K</kbd>
    </button>
    <p v-if="tools.status === 'ready'" class="home-count">{{ tools.tools.length }} tool dalam {{ tools.categories.length }} kelompok. Semua berjalan di mesin ini.</p>

    <template v-if="tools.status === 'ready'">
      <section v-for="w in shown" :key="w.id" class="widget">
        <template v-if="w.id === 'favorites'">
          <h3 class="widget-title">{{ WIDGET_TITLES.favorites }}</h3>
          <ToolGrid v-if="tools.favoriteTools.length" :tools="tools.favoriteTools" />
          <p v-else class="widget-empty">Klik bintang di kartu tool untuk menyematkannya di sini dan di menu.</p>
        </template>
        <template v-else-if="w.id === 'recent'">
          <h3 class="widget-title">{{ WIDGET_TITLES.recent }}</h3>
          <ToolGrid v-if="tools.recentTools.length" :tools="tools.recentTools" />
          <p v-else class="widget-empty">Tool yang baru Anda buka akan muncul di sini.</p>
        </template>
        <template v-else>
          <div v-for="g in groups" :key="g.id" class="group-block">
            <h3 class="widget-title">{{ g.title }}</h3>
            <ToolGrid :tools="g.tools" />
          </div>
        </template>
      </section>
      <p v-if="!shown.length" class="widget-empty">Semua bagian beranda disembunyikan. Aktifkan lagi lewat Pengaturan tampilan.</p>
    </template>
    <div v-else-if="tools.status === 'loading' || tools.status === 'idle'" class="skeleton-grid" aria-busy="true" aria-label="Memuat daftar tool">
      <div v-for="n in 8" :key="n" class="skeleton-card" />
    </div>
  </div>
</template>

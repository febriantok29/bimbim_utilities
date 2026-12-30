<script setup lang="ts">
import { House, PanelLeftClose, PanelLeftOpen, Pencil, Check, Search, Laptop } from '@lucide/vue'
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { useOpenTool } from '../composables/openTool'
import { useMenu } from '../stores/menu'
import { useSettings } from '../stores/settings'
import { useTools } from '../stores/tools'
import { useUi } from '../stores/ui'
import type { Tool } from '../types'
import MenuEditor from './MenuEditor.vue'
import ToolIcon from './ToolIcon.vue'

const props = defineProps<{ collapsed?: boolean; mobile?: boolean }>()
const tools = useTools()
const menu = useMenu()
const settings = useSettings()
const ui = useUi()
const route = useRoute()
const { hrefOf, open } = useOpenTool()

const favorites = computed(() => tools.favoriteTools.filter((t) => !menu.isHidden(t.key)))
const activeKey = computed(() => (route.name === 'tool' ? String(route.params.key) : ''))
const resolve = (keys: string[]): Tool[] => keys.map((k) => tools.byKey[k]).filter((t): t is Tool => !!t)
const compact = computed(() => props.collapsed && !props.mobile)
</script>

<template>
  <div class="nav" :class="{ compact }">
    <RouterLink to="/" class="brand" @click="ui.navOpen = false">
      <span class="brand-mark">b</span>
      <span v-if="!compact" class="brand-name">bimbim<span class="brand-dot">.utilities</span></span>
    </RouterLink>

    <button type="button" class="nav-search" :title="compact ? 'Cari tool (⌘K)' : undefined" @click="ui.paletteOpen = true">
      <Search :size="16" />
      <template v-if="!compact"><span>Cari tool…</span><kbd>⌘K</kbd></template>
    </button>

    <nav class="nav-scroll" aria-label="Menu tool">
      <MenuEditor v-if="menu.editing && !compact" />
      <template v-else>
        <RouterLink to="/" class="nav-item" exact-active-class="active" :title="compact ? 'Beranda' : undefined" @click="ui.navOpen = false">
          <House :size="18" class="tool-icon" /><span class="label">Beranda</span>
        </RouterLink>

        <div v-if="favorites.length" class="nav-group">
          <h2 v-if="!compact" class="nav-title">Favorit</h2>
          <hr v-else />
          <a v-for="t in favorites" :key="`fav-${t.key}`" class="nav-item" :class="{ active: activeKey === t.key }" :href="hrefOf(t)" :title="compact ? t.title : undefined" @click="open($event, t)">
            <ToolIcon :name="t.icon" :size="18" /><span class="label">{{ t.title }}</span>
          </a>
        </div>

        <div v-for="g in menu.visibleGroups" :key="g.id" class="nav-group">
          <h2 v-if="!compact" class="nav-title">{{ g.title }}</h2>
          <hr v-else />
          <a v-for="t in resolve(g.tools)" :key="t.key" class="nav-item" :class="{ active: activeKey === t.key }" :href="hrefOf(t)" :title="compact ? t.title : undefined" @click="open($event, t)">
            <ToolIcon :name="t.icon" :size="18" /><span class="label">{{ t.title }}</span>
            <span v-if="t.host && !compact" class="mac-dot" title="Berjalan di Mac lewat agen host"><Laptop :size="12" /></span>
          </a>
        </div>
      </template>
    </nav>

    <footer class="nav-foot">
      <button v-if="!compact" type="button" class="foot-btn" :aria-pressed="menu.editing" @click="menu.editing = !menu.editing">
        <component :is="menu.editing ? Check : Pencil" :size="15" /> {{ menu.editing ? 'Selesai' : 'Atur menu' }}
      </button>
      <button v-if="!mobile" type="button" class="foot-btn icon-only" :aria-label="settings.sidebarCollapsed ? 'Lebarkan menu' : 'Ciutkan menu'" @click="settings.sidebarCollapsed = !settings.sidebarCollapsed">
        <component :is="settings.sidebarCollapsed ? PanelLeftOpen : PanelLeftClose" :size="16" />
      </button>
    </footer>
  </div>
</template>

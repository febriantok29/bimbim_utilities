<script setup lang="ts">
import { useMediaQuery } from '@vueuse/core'
import { Menu, Moon, Search, Settings, Sun } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useSettings } from '../stores/settings'
import { useTools } from '../stores/tools'
import { useUi } from '../stores/ui'
import { resolveDark } from '../theme'

const ui = useUi()
const settings = useSettings()
const route = useRoute()
const tools = useTools()
const narrow = useMediaQuery('(max-width: 900px)')
const systemDark = useMediaQuery('(prefers-color-scheme: dark)')

const dark = computed(() => resolveDark(settings.mode, systemDark.value))
// one click flips what you see now; the choice is then explicit (light or dark), not "system"
const flip = () => (settings.mode = dark.value ? 'light' : 'dark')
const title = computed(() => (route.name === 'tool' ? tools.byKey[String(route.params.key)]?.title : undefined) ?? String(route.meta.title ?? ''))
</script>

<template>
  <header class="topbar">
    <button v-if="narrow" type="button" class="bar-btn" aria-label="Buka menu" @click="ui.navOpen = true"><Menu :size="20" /></button>
    <h1 class="bar-title">{{ title }}</h1>
    <span class="bar-spacer" />
    <button type="button" class="bar-search" @click="ui.paletteOpen = true"><Search :size="15" /><span>Cari tool</span><kbd>⌘K</kbd></button>
    <button type="button" class="bar-btn theme-btn" :aria-label="dark ? 'Pakai tema terang' : 'Pakai tema gelap'" :aria-pressed="dark" @click="flip">
      <Sun v-if="dark" :size="19" class="spin-in" /><Moon v-else :size="19" class="spin-in" />
    </button>
    <button type="button" class="bar-btn gear-btn" aria-label="Pengaturan tampilan" @click="ui.settingsOpen = true"><Settings :size="19" /></button>
  </header>
</template>

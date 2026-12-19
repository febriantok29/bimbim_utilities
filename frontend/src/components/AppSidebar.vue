<script setup lang="ts">
import { useMediaQuery } from '@vueuse/core'
import Drawer from 'primevue/drawer'
import { useSettings } from '../stores/settings'
import { useUi } from '../stores/ui'
import SidebarNav from './SidebarNav.vue'

const settings = useSettings()
const ui = useUi()
const narrow = useMediaQuery('(max-width: 900px)')
</script>

<template>
  <aside v-if="!narrow" class="sidebar" :class="{ collapsed: settings.sidebarCollapsed }">
    <SidebarNav :collapsed="settings.sidebarCollapsed" />
  </aside>
  <Drawer v-else v-model:visible="ui.navOpen" position="left" header="Menu" class="nav-drawer">
    <SidebarNav mobile />
  </Drawer>
</template>

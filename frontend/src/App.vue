<script setup lang="ts">
import Toast from 'primevue/toast'
import { onMounted, watch } from 'vue'
import { RouterView } from 'vue-router'
import AppSidebar from './components/AppSidebar.vue'
import CommandPalette from './components/CommandPalette.vue'
import SettingsDrawer from './components/SettingsDrawer.vue'
import TopBar from './components/TopBar.vue'
import { useMenu } from './stores/menu'
import { useSettings } from './stores/settings'
import { useTools } from './stores/tools'

const tools = useTools()
const menu = useMenu()
const settings = useSettings()

onMounted(() => tools.load())
// the saved menu is matched to the server's tool list once it arrives
watch(() => tools.status, (s) => s === 'ready' && menu.reconcile(tools.tools, tools.categories), { immediate: true })
</script>

<template>
  <div class="shell" :class="{ collapsed: settings.sidebarCollapsed }">
    <a class="skip" href="#main">Lewati ke konten</a>
    <AppSidebar />
    <div class="content">
      <TopBar />
      <main id="main" class="main">
        <div v-if="tools.status === 'error'" class="notice" role="alert">
          <p>Daftar tool gagal dimuat: {{ tools.error }}</p>
          <button type="button" @click="tools.load()">Coba lagi</button>
        </div>
        <RouterView v-slot="{ Component, route }">
          <Transition name="page" mode="out-in"><component :is="Component" :key="route.path" /></Transition>
        </RouterView>
      </main>
    </div>
    <CommandPalette />
    <SettingsDrawer />
    <Toast position="bottom-right" />
  </div>
</template>

<script setup lang="ts">
import { ArrowUpRight } from '@lucide/vue'
import { computed, defineAsyncComponent } from 'vue'
import { useRoute } from 'vue-router'
import ToolIcon from '../components/ToolIcon.vue'
import { toolPages } from '../tools/registry'
import { useTools } from '../stores/tools'

const route = useRoute()
const tools = useTools()
const tool = computed(() => tools.byKey[String(route.params.key)])
const page = computed(() => {
  const load = toolPages[String(route.params.key)]
  return load ? defineAsyncComponent(load) : null
})
</script>

<template>
  <component :is="page" v-if="page" />
  <div v-else-if="tool" class="tool-page">
    <div class="tool-head">
      <span class="card-icon big"><ToolIcon :name="tool.icon" :size="28" /></span>
      <div>
        <span class="mono tag">{{ tool.tag }}</span>
        <h2>{{ tool.title }}</h2>
        <p>{{ tool.desc }}</p>
      </div>
    </div>
    <!-- Tools get their own page here as they are migrated; until then the existing page does the work. -->
    <div class="notice">
      <p>Tool ini belum dipindah ke tampilan baru. Halaman yang sekarang tetap berfungsi penuh.</p>
      <a class="primary-link" :href="tool.href">Buka halaman tool <ArrowUpRight :size="16" /></a>
    </div>
  </div>
  <div v-else-if="tools.status === 'ready'" class="notice"><p>Tool “{{ route.params.key }}” tidak dikenal.</p><RouterLink to="/">Kembali ke beranda</RouterLink></div>
</template>

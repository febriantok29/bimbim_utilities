<script setup lang="ts">
import { Laptop, Star } from '@lucide/vue'
import { useOpenTool } from '../composables/openTool'
import { useTools } from '../stores/tools'
import type { Tool } from '../types'
import ToolIcon from './ToolIcon.vue'

defineProps<{ tool: Tool }>()
const tools = useTools()
const { hrefOf, open } = useOpenTool()
</script>

<template>
  <article class="tool-card">
    <a class="card-link" :href="hrefOf(tool)" @click="open($event, tool)">
      <span class="card-icon"><ToolIcon :name="tool.icon" :size="22" /></span>
      <span class="card-text">
        <span class="card-title">
          {{ tool.title }}
          <span v-if="tool.host" class="mac-badge" title="Berjalan di Mac lewat agen host"><Laptop :size="12" /> Mac</span>
        </span>
        <span class="card-desc">{{ tool.desc }}</span>
      </span>
      <span class="card-tag mono">{{ tool.tag }}</span>
    </a>
    <button
      type="button"
      class="fav-btn"
      :class="{ on: tools.isFavorite(tool.key) }"
      :aria-pressed="tools.isFavorite(tool.key)"
      :aria-label="tools.isFavorite(tool.key) ? `Hapus ${tool.title} dari favorit` : `Jadikan ${tool.title} favorit`"
      @click="tools.toggleFavorite(tool.key)"
    >
      <Star :size="16" :fill="tools.isFavorite(tool.key) ? 'currentColor' : 'none'" />
    </button>
  </article>
</template>

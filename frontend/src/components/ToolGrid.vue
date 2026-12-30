<script setup lang="ts">
import type { Tool } from '../types'
import ToolCard from './ToolCard.vue'

defineProps<{ tools: Tool[] }>()
</script>

<template>
  <div class="tool-grid">
    <ToolCard v-for="t in tools" :key="t.key" :tool="t" />
  </div>
</template>

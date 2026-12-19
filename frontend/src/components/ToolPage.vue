<script setup lang="ts">
import { computed } from 'vue'
import { useTools } from '../stores/tools'
import ToolIcon from './ToolIcon.vue'

const props = defineProps<{ toolKey: string }>()
const tool = computed(() => useTools().byKey[props.toolKey])
</script>

<template>
  <div class="tool-page">
    <header v-if="tool" class="tool-head">
      <span class="card-icon big"><ToolIcon :name="tool.icon" :size="26" /></span>
      <div>
        <span class="mono tag">{{ tool.tag }}</span>
        <h2>{{ tool.title }}</h2>
        <p>{{ tool.desc }}</p>
      </div>
    </header>
    <slot />
  </div>
</template>

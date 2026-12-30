<script setup lang="ts">
import { computed } from 'vue'
import { iconFor } from '../lib/icons'

const props = withDefaults(defineProps<{ name: string; size?: number }>(), { size: 20 })
const def = computed(() => iconFor(props.name))
</script>

<template>
  <!-- the animation plays when an ancestor card or menu row is hovered or focused (styles/main.css) -->
  <component :is="def.component" :size="size" :stroke-width="1.8" :class="['tool-icon', `anim-${def.anim}`]" aria-hidden="true" />
</template>

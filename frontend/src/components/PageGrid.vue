<script setup lang="ts">
import { Check, RotateCw } from '@lucide/vue'
import { ref } from 'vue'

const props = defineProps<{ source: string; pageCount: number; mode: 'select' | 'rotate' }>()
const selected = defineModel<number[]>('selected', { default: () => [] })
const rotations = defineModel<Record<number, number>>('rotations', { default: () => ({}) })
const last = ref(0)

const pages = () => Array.from({ length: props.pageCount }, (_, i) => i + 1)
const isOn = (n: number) => selected.value.includes(n)
const angle = (n: number) => rotations.value[n] ?? 0

function click(e: MouseEvent, n: number) {
  if (props.mode === 'rotate') {
    rotations.value = { ...rotations.value, [n]: (angle(n) + 90) % 360 }
    return
  }
  const set = new Set(selected.value)
  if (e.shiftKey && last.value) {
    const [a, b] = [Math.min(last.value, n), Math.max(last.value, n)]
    const on = !isOn(n)
    for (let k = a; k <= b; k++) (on ? set.add(k) : set.delete(k))
  } else {
    isOn(n) ? set.delete(n) : set.add(n)
  }
  last.value = n
  selected.value = [...set].sort((x, y) => x - y)
}

// a sideways page is drawn smaller so it stays inside its card
const style = (n: number) => ({ transform: `rotate(${angle(n)}deg)${angle(n) % 180 ? ' scale(0.72)' : ''}` })
</script>

<template>
  <div class="page-grid" role="group" :aria-label="mode === 'rotate' ? 'Halaman, klik untuk memutar' : 'Halaman, klik untuk memilih'">
    <button
      v-for="n in pages()"
      :key="n"
      type="button"
      class="page-card"
      :class="{ on: mode === 'select' && isOn(n), turned: mode === 'rotate' && angle(n) }"
      :aria-pressed="mode === 'select' ? isOn(n) : undefined"
      :aria-label="mode === 'rotate' ? `Halaman ${n}, putar 90 derajat (sekarang ${angle(n)})` : `Halaman ${n}`"
      @click="click($event, n)"
    >
      <span class="thumb"><img :src="`/api/pdf/thumb/${source}/${n}`" :style="style(n)" :alt="`Halaman ${n}`" loading="lazy" /></span>
      <span class="page-no">{{ n }}</span>
      <span v-if="mode === 'select' && isOn(n)" class="page-badge"><Check :size="13" /></span>
      <span v-if="mode === 'rotate' && angle(n)" class="page-badge"><RotateCw :size="12" /> {{ angle(n) }}°</span>
    </button>
  </div>
</template>

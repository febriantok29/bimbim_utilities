<script setup lang="ts">
import InputText from 'primevue/inputtext'
import Button from 'primevue/button'
import { ref, watch } from 'vue'
import { formatRanges, parseRanges } from '../lib/pages'
import PageGrid from './PageGrid.vue'

const props = defineProps<{ source: string; pageCount: number }>()
const selected = defineModel<number[]>({ required: true })
const text = ref('')
const problem = ref('')

// the grid and the text box describe the same selection
watch(selected, (v) => {
  if (parseRanges(text.value, props.pageCount).pages.join() !== [...v].join()) text.value = formatRanges(v)
  problem.value = ''
}, { immediate: true })

function onText() {
  const r = parseRanges(text.value, props.pageCount)
  problem.value = r.error
  if (!r.error) selected.value = r.pages
}
const all = () => (selected.value = Array.from({ length: props.pageCount }, (_, i) => i + 1))
const none = () => (selected.value = [])
const invert = () => (selected.value = Array.from({ length: props.pageCount }, (_, i) => i + 1).filter((n) => !selected.value.includes(n)))
</script>

<template>
  <div class="page-select">
    <div class="grid-toolbar">
      <Button type="button" label="Pilih semua" size="small" severity="secondary" variant="outlined" @click="all" />
      <Button type="button" label="Kosongkan" size="small" severity="secondary" variant="outlined" @click="none" />
      <Button type="button" label="Balikkan" size="small" severity="secondary" variant="outlined" @click="invert" />
      <span class="grid-count">{{ selected.length }} dari {{ pageCount }} dipilih</span>
    </div>
    <label class="field">
      <span class="field-label">Nomor halaman</span>
      <InputText v-model="text" name="pages" placeholder="mis. 1, 3-5, 8" :invalid="!!problem" fluid @input="onText" />
      <small v-if="problem" class="field-error" role="alert">{{ problem }}</small>
      <small v-else class="hint">Klik halaman di bawah atau ketik nomornya. Shift+klik memilih satu rentang.</small>
    </label>
    <PageGrid v-model:selected="selected" :source="source" :page-count="pageCount" mode="select" />
  </div>
</template>

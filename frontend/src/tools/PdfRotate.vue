<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { computed, ref } from 'vue'
import PageGrid from '../components/PageGrid.vue'
import PdfSourceInput from '../components/PdfSourceInput.vue'
import ResultPanel from '../components/ResultPanel.vue'
import ToolPage from '../components/ToolPage.vue'
import type { PdfSource } from '../composables/usePdfSource'
import { useToolRun } from '../composables/useToolRun'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

const source = ref<PdfSource | null>(null)
const rotations = ref<Record<number, number>>({})
const filename = ref('')
const { state, error, result, run, reset } = useToolRun<{ files: StoredFile[] }>()

const turned = computed(() => Object.values(rotations.value).filter(Boolean).length)
const canRun = computed(() => !!source.value && turned.value > 0 && state.value !== 'running')

function onLoaded(s: PdfSource | null) {
  source.value = s
  rotations.value = {}
  reset()
}

function turnAll(by: number) {
  if (!source.value) return
  const next: Record<number, number> = {}
  for (let n = 1; n <= source.value.pages; n++) next[n] = (((rotations.value[n] ?? 0) + by) % 360 + 360) % 360
  rotations.value = next
}

function submit() {
  const form = new FormData()
  form.set('source', source.value!.source)
  form.set('rotations', JSON.stringify(rotations.value))
  form.set('filename', filename.value)
  run((p) => postForm('/api/pdf/rotate', form, p))
}
</script>

<template>
  <ToolPage tool-key="pdf-rotate">
    <form class="tool-form wide" @submit.prevent="submit">
      <PdfSourceInput @loaded="onLoaded" />
      <template v-if="source">
        <div class="grid-toolbar">
          <Button type="button" label="Putar semua ke kanan" size="small" severity="secondary" variant="outlined" @click="turnAll(90)" />
          <Button type="button" label="Putar semua ke kiri" size="small" severity="secondary" variant="outlined" @click="turnAll(-90)" />
          <Button type="button" label="Atur ulang" size="small" severity="secondary" variant="outlined" :disabled="!turned" @click="rotations = {}" />
          <span class="grid-count">{{ turned }} halaman diputar</span>
        </div>
        <p class="hint">Klik sebuah halaman untuk memutarnya 90° ke kanan.</p>
        <PageGrid v-model:rotations="rotations" :source="source.source" :page-count="source.pages" mode="rotate" />
        <label class="field narrow">
          <span class="field-label">Nama file hasil (opsional)</span>
          <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
        </label>
        <div class="form-actions">
          <Button type="submit" label="Simpan PDF" :disabled="!canRun" :loading="state === 'running'" />
        </div>
      </template>
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" />
  </ToolPage>
</template>

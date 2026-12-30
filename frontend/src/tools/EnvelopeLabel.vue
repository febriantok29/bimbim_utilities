<script setup lang="ts">
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { computed, onMounted, ref } from 'vue'
import ResultPanel from '../components/ResultPanel.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

interface Preset { label: string; width: number; height: number }

const CUSTOM: Preset = { label: 'Ukuran sendiri', width: 0, height: 0 }
const presets = ref<Preset[]>([CUSTOM])
const labels = ref('')
const width = ref<number | null>(92)
const height = ref<number | null>(165)
const filename = ref('')
const { state, error, result, run } = useToolRun<{ files: StoredFile[]; pages: number }>()
const canRun = computed(() => labels.value.trim() !== '' && !!width.value && !!height.value && state.value !== 'running')

// derived from the numbers, so typing a size by hand switches the list to "Ukuran sendiri"
const preset = computed({
  get: () => presets.value.find((p) => p.width === width.value && p.height === height.value) ?? CUSTOM,
  set: (p) => {
    if (p.width) [width.value, height.value] = [p.width, p.height]
  },
})

onMounted(async () => {
  try {
    const res = await fetch('/api/pdf/envelope-presets')
    if (res.ok) presets.value = [...(await res.json()), CUSTOM]
  } catch {
    /* the size fields still work without the list */
  }
})

function submit() {
  const form = new FormData()
  form.set('labels', labels.value)
  form.set('width_mm', String(width.value))
  form.set('height_mm', String(height.value))
  form.set('filename', filename.value)
  run((p) => postForm('/api/pdf/envelope-label', form, p))
}
</script>

<template>
  <ToolPage tool-key="label">
    <form class="tool-form" @submit.prevent="submit">
      <label class="field">
        <span class="field-label">Daftar label, satu baris satu amplop</span>
        <Textarea v-model="labels" name="labels" rows="6" auto-resize placeholder="Khatib&#10;Muazin&#10;Bilal" fluid />
        <span class="hint">Teks ditulis vertikal, satu label per halaman PDF.</span>
      </label>
      <label class="field narrow">
        <span class="field-label">Ukuran amplop</span>
        <Select v-model="preset" :options="presets" option-label="label" aria-label="Ukuran amplop" />
      </label>
      <div class="inline-fields">
        <label class="field">
          <span class="field-label">Lebar (mm)</span>
          <InputNumber v-model="width" :min="10" :max="500" :max-fraction-digits="1" aria-label="Lebar dalam mm" />
        </label>
        <label class="field">
          <span class="field-label">Tinggi (mm)</span>
          <InputNumber v-model="height" :min="10" :max="500" :max-fraction-digits="1" aria-label="Tinggi dalam mm" />
        </label>
      </div>
      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Buat PDF" :disabled="!canRun" :loading="state === 'running'" /></div>
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files">{{ result.pages }} label, satu per halaman.</ResultPanel>
  </ToolPage>
</template>

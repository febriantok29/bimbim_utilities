<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import Select from 'primevue/select'
import { computed, ref } from 'vue'
import FileDrop from '../components/FileDrop.vue'
import ResultPanel from '../components/ResultPanel.vue'
import SizeField, { type SizeValue } from '../components/SizeField.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

interface Out {
  files: StoredFile[]
  beforeLabel: string
  afterLabel: string
  saved: number
  unchanged: boolean
  warning: string | null
}

const modes = [
  { value: 'max', label: 'Sampai ukuran maksimal tertentu' },
  { value: 'ringan', label: 'Ringan (kualitas gambar tetap bagus)' },
  { value: 'sedang', label: 'Sedang' },
  { value: 'kuat', label: 'Kuat (gambar lebih buram, file paling kecil)' },
]

const files = ref<File[]>([])
const mode = ref('max')
const size = ref<SizeValue>({ value: 2, unit: 'MB' })
const filename = ref('')
const notice = ref('')
const { state, progress, error, result, run } = useToolRun<Out>()

const needsSize = computed(() => mode.value === 'max')
const canRun = computed(() => files.value.length === 1 && state.value !== 'running' && (!needsSize.value || (size.value.value ?? 0) > 0))

function submit() {
  const form = new FormData()
  form.set('pdf', files.value[0])
  form.set('mode', mode.value)
  if (needsSize.value) {
    form.set('max_value', String(size.value.value ?? ''))
    form.set('max_unit', size.value.unit)
  }
  form.set('filename', filename.value)
  run((onProgress) => postForm<Out>('/api/pdf/compress', form, onProgress))
}
</script>

<template>
  <ToolPage tool-key="pdf-compress">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">File PDF</span>
        <FileDrop v-model="files" accept=".pdf,application/pdf" label="File PDF" hint="Satu file PDF" @rejected="notice = 'Hanya file PDF yang bisa dikompres.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>

      <label class="field">
        <span class="field-label">Cara mengecilkan</span>
        <Select v-model="mode" :options="modes" option-label="label" option-value="value" fluid aria-label="Cara mengecilkan" />
      </label>

      <div v-if="needsSize" class="field">
        <span class="field-label">Ukuran maksimal</span>
        <SizeField v-model="size" label="Ukuran maksimal" />
      </div>
      <p class="hint">Yang dikompres hanya gambar di dalam PDF, jadi hasil scan paling terbantu. Teks dan tampilan halaman tidak diubah.</p>

      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>

      <div class="form-actions">
        <Button type="submit" label="Kompres PDF" :disabled="!canRun" :loading="state === 'running'" />
      </div>
      <ProgressBar v-if="state === 'running'" :value="progress" :show-value="progress > 0 && progress < 100" class="run-progress" />
    </form>

    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" :warning="result.warning">
      <strong>{{ result.beforeLabel }}</strong> → <strong>{{ result.afterLabel }}</strong>
      <template v-if="result.unchanged"> (tidak ada yang bisa dikecilkan)</template>
      <template v-else> (hemat {{ result.saved }}%)</template>
    </ResultPanel>
  </ToolPage>
</template>

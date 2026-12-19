<script setup lang="ts">
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import Select from 'primevue/select'
import { computed, ref } from 'vue'
import FileDrop from '../components/FileDrop.vue'
import ResultPanel from '../components/ResultPanel.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

const outputs = [
  { value: 'pdf', label: 'Satu file PDF' },
  { value: 'image_pages', label: 'Gambar per halaman (ZIP)' },
  { value: 'image_long', label: 'Satu gambar panjang' },
]
const formats = [{ value: 'PNG', label: 'PNG' }, { value: 'JPEG', label: 'JPEG' }]

const files = ref<File[]>([])
const output = ref('pdf')
const fmt = ref('PNG')
const dpi = ref<number | null>(150)
const filename = ref('')
const notice = ref('')
const { state, progress, error, result, run } = useToolRun<{ files: StoredFile[]; zip?: StoredFile }>()

const asImages = computed(() => output.value !== 'pdf')
const canRun = computed(() => files.value.length >= 2 && state.value !== 'running' && (!asImages.value || (dpi.value ?? 0) >= 72))

function submit() {
  const form = new FormData()
  files.value.forEach((f) => form.append('files', f))
  form.set('output', output.value)
  if (asImages.value) {
    form.set('fmt', fmt.value)
    form.set('dpi', String(dpi.value))
  }
  form.set('filename', filename.value)
  run((p) => postForm('/api/pdf/merge', form, p))
}
</script>

<template>
  <ToolPage tool-key="pdf-merge">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">File PDF atau gambar</span>
        <FileDrop v-model="files" multiple reorderable accept=".pdf,application/pdf,image/*" label="File PDF atau gambar" hint="Minimal 2 file. Urutan daftar = urutan di hasil." @rejected="notice = 'Hanya PDF dan gambar yang bisa digabung.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <label class="field">
        <span class="field-label">Hasil</span>
        <Select v-model="output" :options="outputs" option-label="label" option-value="value" fluid aria-label="Hasil" />
      </label>
      <div v-if="asImages" class="inline-fields">
        <label class="field">
          <span class="field-label">Format gambar</span>
          <Select v-model="fmt" :options="formats" option-label="label" option-value="value" aria-label="Format gambar" />
        </label>
        <label class="field">
          <span class="field-label">Ketajaman (DPI)</span>
          <InputNumber v-model="dpi" :min="72" :max="300" :use-grouping="false" aria-label="DPI" />
        </label>
      </div>
      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Gabungkan" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" :value="progress" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" :zip="result.zip" />
  </ToolPage>
</template>

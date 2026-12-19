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

const formats = ['PNG', 'JPEG', 'TIFF']
const files = ref<File[]>([])
const fmt = ref('PNG')
const dpi = ref<number | null>(150)
const filename = ref('')
const notice = ref('')
const { state, progress, error, result, run } = useToolRun<{ files: StoredFile[]; zip: StoredFile }>()
const canRun = computed(() => files.value.length >= 1 && state.value !== 'running' && (dpi.value ?? 0) >= 50 && (dpi.value ?? 0) <= 600)

function submit() {
  const form = new FormData()
  files.value.forEach((f) => form.append('pdfs', f))
  form.set('fmt', fmt.value)
  form.set('dpi', String(dpi.value))
  form.set('filename', filename.value)
  run((p) => postForm('/api/pdf/to-images', form, p))
}
</script>

<template>
  <ToolPage tool-key="pdf-to-images">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">File PDF</span>
        <FileDrop v-model="files" multiple accept=".pdf,application/pdf" label="File PDF" hint="Boleh lebih dari satu PDF." @rejected="notice = 'Hanya file PDF yang bisa dipakai.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <div class="inline-fields">
        <label class="field">
          <span class="field-label">Format</span>
          <Select v-model="fmt" :options="formats" aria-label="Format gambar" />
        </label>
        <label class="field">
          <span class="field-label">Ketajaman (DPI)</span>
          <InputNumber v-model="dpi" :min="50" :max="600" :use-grouping="false" aria-label="DPI" />
        </label>
      </div>
      <label class="field">
        <span class="field-label">Nama file ZIP (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file ZIP" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Ubah jadi gambar" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" :value="progress" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" :zip="result.zip" />
  </ToolPage>
</template>

<script setup lang="ts">
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import { computed, ref } from 'vue'
import FileDrop from '../components/FileDrop.vue'
import ResultPanel from '../components/ResultPanel.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

const files = ref<File[]>([])
const perFile = ref<number | null>(1)
const filename = ref('')
const notice = ref('')
const { state, progress, error, result, run } = useToolRun<{ files: StoredFile[]; zip: StoredFile; pages: number }>()
const canRun = computed(() => files.value.length === 1 && (perFile.value ?? 0) >= 1 && state.value !== 'running')

function submit() {
  const form = new FormData()
  form.set('pdf', files.value[0])
  form.set('pages_per_file', String(perFile.value))
  form.set('filename', filename.value)
  run((p) => postForm('/api/pdf/split', form, p))
}
</script>

<template>
  <ToolPage tool-key="pdf-split">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">File PDF</span>
        <FileDrop v-model="files" accept=".pdf,application/pdf" label="File PDF" hint="Satu file PDF" @rejected="notice = 'Hanya file PDF yang bisa dipecah.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <label class="field narrow">
        <span class="field-label">Halaman per file</span>
        <InputNumber v-model="perFile" :min="1" :max="100000" :use-grouping="false" show-buttons fluid aria-label="Halaman per file" />
      </label>
      <label class="field">
        <span class="field-label">Nama file ZIP (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file ZIP" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Pecah PDF" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" :value="progress" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" :zip="result.zip">{{ result.pages }} halaman dipecah jadi {{ result.files.length }} file.</ResultPanel>
  </ToolPage>
</template>

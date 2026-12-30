<script setup lang="ts">
import { Copy } from '@lucide/vue'
import Button from 'primevue/button'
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
const filename = ref('')
const notice = ref('')
const copied = ref(false)
const { state, progress, error, result, run } = useToolRun<{ files: StoredFile[]; text: string; truncated: boolean; empty: boolean }>()
const canRun = computed(() => files.value.length === 1 && state.value !== 'running')

function submit() {
  const form = new FormData()
  form.set('pdf', files.value[0])
  form.set('filename', filename.value)
  copied.value = false
  run((p) => postForm('/api/pdf/text', form, p))
}

async function copy() {
  if (!result.value) return
  await navigator.clipboard.writeText(result.value.text)
  copied.value = true
}
</script>

<template>
  <ToolPage tool-key="pdf-text">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">File PDF</span>
        <FileDrop v-model="files" accept=".pdf,application/pdf" label="File PDF" hint="Satu file PDF" @rejected="notice = 'Hanya file PDF yang bisa dipakai.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <label class="field">
        <span class="field-label">Nama file .txt (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file txt" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Ambil semua teks" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" :value="progress" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <template v-if="result">
      <Message v-if="result.empty" severity="warn" :closable="false" class="result-gap">PDF ini tidak punya teks yang bisa diambil. Kalau ini hasil scan, pakai OCR ke PDF Searchable dulu.</Message>
      <ResultPanel v-else :files="result.files">
        <Button type="button" size="small" severity="secondary" variant="outlined" :label="copied ? 'Tersalin' : 'Salin teks'" @click="copy"><template #icon><Copy :size="14" /></template></Button>
        <span v-if="result.truncated" class="hint"> Pratinjau dipotong, file .txt berisi semuanya.</span>
        <template #after><pre class="text-preview">{{ result.text }}</pre></template>
      </ResultPanel>
    </template>
  </ToolPage>
</template>

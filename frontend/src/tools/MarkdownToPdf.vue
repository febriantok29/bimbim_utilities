<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import Textarea from 'primevue/textarea'
import { computed, ref } from 'vue'
import FileDrop from '../components/FileDrop.vue'
import ResultPanel from '../components/ResultPanel.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

const text = ref('')
const files = ref<File[]>([])
const filename = ref('')
const notice = ref('')
const { state, progress, error, result, run } = useToolRun<{ files: StoredFile[]; zip?: StoredFile }>()
const canRun = computed(() => (text.value.trim() !== '' || files.value.length > 0) && state.value !== 'running')

function submit() {
  const form = new FormData()
  form.set('text', text.value)
  files.value.forEach((f) => form.append('files', f))
  form.set('filename', filename.value)
  run((p) => postForm('/api/pdf/markdown', form, p))
}
</script>

<template>
  <ToolPage tool-key="markdown-to-pdf">
    <form class="tool-form" @submit.prevent="submit">
      <label class="field">
        <span class="field-label">Tempel teks Markdown</span>
        <Textarea v-model="text" name="text" rows="12" auto-resize placeholder="# Judul&#10;&#10;Tulis Markdown di sini..." fluid class="mono-input" />
      </label>
      <div class="field">
        <span class="field-label">Atau pilih file .md (tiap file jadi satu PDF)</span>
        <FileDrop v-model="files" multiple accept=".md,.markdown,.txt,text/markdown,text/plain" label="File Markdown" hint=".md, .markdown, atau .txt" @rejected="notice = 'Hanya file .md, .markdown, atau .txt.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Jadikan PDF" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" :value="progress" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" :zip="result.zip" />
  </ToolPage>
</template>

<script setup lang="ts">
// Shared page for "several files in, each one converted". Extra options go in the `options` slot and `fields`.
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import Select from 'primevue/select'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useToolRun } from '../composables/useToolRun'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'
import FileDrop from './FileDrop.vue'
import ResultPanel from './ResultPanel.vue'
import ToolPage from './ToolPage.vue'

interface Result {
  files: StoredFile[]
  zip: StoredFile | null
  failed: { name: string; error: string }[]
  warning?: string | null
  beforeLabel?: string
  afterLabel?: string
}

const props = withDefaults(
  defineProps<{
    toolKey: string
    endpoint: string
    action: string
    accept: string
    fileLabel: string
    busy: string
    hint?: string
    languageLabel?: string
    /** Sent with the files; null and '' are left out. */
    fields?: Record<string, string | number | null>
    /** False while the options are incomplete. */
    ready?: boolean
    /** Delete the results on the server when the page is left or run again (ID photos). */
    ephemeral?: boolean
  }>(),
  { hint: 'Boleh lebih dari satu file.', ready: true },
)

const languages = [
  { label: 'Indonesia + Inggris', value: 'ind+eng' },
  { label: 'Indonesia', value: 'ind' },
  { label: 'Inggris', value: 'eng' },
]
const files = ref<File[]>([])
const language = ref('ind+eng')
const filename = ref('')
const notice = ref('')
const { state, progress, error, result, run } = useToolRun<Result>()
const canRun = computed(() => files.value.length > 0 && props.ready && state.value !== 'running')

function discard() {
  if (!props.ephemeral || !result.value) return
  for (const f of [...result.value.files, result.value.zip]) if (f) fetch(`/api/results/${f.id}`, { method: 'DELETE', keepalive: true }).catch(() => {})
}
onMounted(() => window.addEventListener('pagehide', discard))
onBeforeUnmount(() => {
  window.removeEventListener('pagehide', discard)
  discard()
})

function submit() {
  discard()
  const form = new FormData()
  files.value.forEach((f) => form.append('files', f))
  if (props.languageLabel) form.set('language', language.value)
  for (const [key, value] of Object.entries(props.fields ?? {})) if (value !== null && value !== '') form.set(key, String(value))
  form.set('filename', filename.value)
  run((p) => postForm(props.endpoint, form, p))
}
</script>

<template>
  <ToolPage :tool-key="toolKey">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">{{ fileLabel }}</span>
        <FileDrop v-model="files" multiple :accept="accept" :label="fileLabel" :hint="hint" @rejected="notice = `Ada file yang dilewati. Yang bisa dipakai: ${fileLabel}.`" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <slot name="options" />
      <label v-if="languageLabel" class="field narrow">
        <span class="field-label">{{ languageLabel }}</span>
        <Select v-model="language" :options="languages" option-label="label" option-value="value" :aria-label="languageLabel" />
      </label>
      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" :label="action" :disabled="!canRun" :loading="state === 'running'" /></div>
      <template v-if="state === 'running'">
        <!-- the server cannot report progress, so after the upload the bar only shows that work goes on -->
        <ProgressBar :mode="progress < 100 ? 'determinate' : 'indeterminate'" :value="progress" :show-value="false" class="run-progress" />
        <p class="hint" role="status">{{ progress < 100 ? 'Mengunggah…' : busy }}</p>
      </template>
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <template v-if="result">
      <Message v-if="result.failed.length" severity="warn" :closable="false" class="result-gap">
        <div v-for="f in result.failed" :key="f.name">{{ f.name }}: {{ f.error }}</div>
      </Message>
      <ResultPanel :files="result.files" :zip="result.zip" :warning="result.warning">
        <template v-if="$slots.summary" #default><slot name="summary" :result="result" /></template>
      </ResultPanel>
    </template>
  </ToolPage>
</template>

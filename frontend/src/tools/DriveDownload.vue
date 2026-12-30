<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import Textarea from 'primevue/textarea'
import { computed, ref } from 'vue'
import ResultPanel from '../components/ResultPanel.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import { findDriveLinks } from '../lib/drive'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

const text = ref('')
const labels = new Map<string, string>() // link -> text of the cell it was copied from
const filename = ref('')
const { state, error, result, run } = useToolRun<{ files: StoredFile[]; zip: StoredFile | null; failed: { name: string; error: string }[] }>()
const links = computed(() => findDriveLinks('', text.value))
const canRun = computed(() => links.value.length > 0 && state.value !== 'running')

// copied cells carry their links only in the html version; put those links in the box, where they can be checked and edited
function onPaste(e: ClipboardEvent) {
  const found = findDriveLinks(e.clipboardData?.getData('text/html') ?? '', '')
  if (!found.length) return
  e.preventDefault()
  found.forEach((l) => labels.set(l.url, l.label))
  text.value = [text.value.trimEnd(), ...found.map((l) => l.url)].filter(Boolean).join('\n')
}

function submit() {
  const form = new FormData()
  form.set('links', JSON.stringify(links.value.map((l) => ({ url: l.url, label: labels.get(l.url) ?? '' }))))
  form.set('filename', filename.value)
  run((p) => postForm('/api/data/drive', form, p))
}
</script>

<template>
  <ToolPage tool-key="drive">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <label class="field-label" for="drive-text">Link Google Drive</label>
        <Textarea id="drive-text" v-model="text" name="links" rows="6" placeholder="Tempel sel dari Google Sheets atau link Drive di sini" fluid @paste="onPaste" />
        <span class="hint" role="status">{{ links.length ? `${links.length} link Drive ditemukan.` : 'Belum ada link Drive.' }} File harus dibagikan ke "siapa saja yang punya link".</span>
      </div>
      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Unduh dari Drive" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" mode="indeterminate" :show-value="false" class="run-progress" />
      <p v-if="state === 'running'" class="hint" role="status">Mengunduh dari Google Drive satu per satu.</p>
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <template v-if="result">
      <Message v-if="result.failed.length" severity="warn" :closable="false" class="result-gap">
        <div v-for="(f, i) in result.failed" :key="i">{{ f.name }}: {{ f.error }}</div>
      </Message>
      <ResultPanel :files="result.files" :zip="result.zip" />
    </template>
  </ToolPage>
</template>

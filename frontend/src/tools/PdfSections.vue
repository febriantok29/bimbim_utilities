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

const files = ref<File[]>([])
const sections = ref('')
const filename = ref('')
const notice = ref('')
const { state, progress, error, result, run } = useToolRun<{ files: StoredFile[]; zip: StoredFile }>()
const canRun = computed(() => files.value.length === 1 && sections.value.trim() !== '' && state.value !== 'running')

function submit() {
  const form = new FormData()
  form.set('pdf', files.value[0])
  form.set('sections', sections.value)
  form.set('filename', filename.value)
  run((p) => postForm('/api/pdf/sections', form, p))
}
</script>

<template>
  <ToolPage tool-key="pdf-sections">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">File PDF</span>
        <FileDrop v-model="files" accept=".pdf,application/pdf" label="File PDF" hint="Satu file PDF" @rejected="notice = 'Hanya file PDF yang bisa dipakai.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <label class="field">
        <span class="field-label">Daftar bagian, satu baris satu file</span>
        <Textarea v-model="sections" name="sections" rows="7" auto-resize placeholder="Abstrak: 1&#10;Bab 1: 5-20&#10;Bab 2: 21-45" fluid class="mono-input" />
        <span class="hint">Tulis "Nama: awal-akhir". Satu halaman cukup angkanya. Tanpa nama jadi "Bagian 1", "Bagian 2", dan seterusnya.</span>
      </label>
      <label class="field">
        <span class="field-label">Nama file ZIP (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file ZIP" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Pisah PDF" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" :value="progress" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" :zip="result.zip" />
  </ToolPage>
</template>

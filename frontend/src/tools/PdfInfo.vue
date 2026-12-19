<script setup lang="ts">
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import { ref, watch } from 'vue'
import FileDrop from '../components/FileDrop.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import { postForm } from '../lib/http'

interface Info {
  name: string
  sizeLabel: string
  pages: number
  title: string
  author: string
  subject: string
  creator: string
  producer: string
  created: string
  modified: string
  pageSizes: { widthMm: number; heightMm: number; count: number }[]
}

const files = ref<File[]>([])
const notice = ref('')
const { state, progress, error, result, run, reset } = useToolRun<Info>()

// nothing to configure, so the info appears as soon as a file is chosen
watch(files, (list) => {
  notice.value = ''
  if (!list[0]) return reset()
  const form = new FormData()
  form.set('pdf', list[0])
  run((p) => postForm<Info>('/api/pdf/info', form, p))
})

const rows = (i: Info): [string, string][] => [
  ['File', `${i.name} (${i.sizeLabel})`],
  ['Halaman', String(i.pages)],
  ['Ukuran halaman', i.pageSizes.map((s) => `${s.widthMm} × ${s.heightMm} mm${i.pageSizes.length > 1 ? ` (${s.count} halaman)` : ''}`).join(', ')],
  ['Judul', i.title],
  ['Penulis', i.author],
  ['Subjek', i.subject],
  ['Dibuat dengan', i.creator],
  ['Diproses oleh', i.producer],
  ['Dibuat', i.created],
  ['Diubah', i.modified],
]
</script>

<template>
  <ToolPage tool-key="pdf-info">
    <div class="tool-form">
      <div class="field">
        <span class="field-label">File PDF</span>
        <FileDrop v-model="files" accept=".pdf,application/pdf" label="File PDF" hint="Satu file PDF" @rejected="notice = 'Hanya file PDF yang bisa dibaca.'" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <ProgressBar v-if="state === 'running'" :value="progress" :show-value="false" class="run-progress" />
      <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    </div>
    <dl v-if="result" class="info-list">
      <template v-for="[label, value] in rows(result)" :key="label">
        <dt>{{ label }}</dt>
        <dd :class="{ empty: !value }">{{ value || 'Tidak ada' }}</dd>
      </template>
    </dl>
  </ToolPage>
</template>

<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import { computed, ref } from 'vue'
import DataTable from '../components/DataTable.vue'
import FileDrop from '../components/FileDrop.vue'
import ResultPanel from '../components/ResultPanel.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

interface Result { files: StoredFile[]; failed: { name: string; error: string }[]; columns: string[]; rows: string[][]; total: number }

const files = ref<File[]>([])
const filename = ref('')
const notice = ref('')
const { state, error, result, run } = useToolRun<Result>(true)
const canRun = computed(() => files.value.length > 0 && state.value !== 'running')

function submit() {
  const form = new FormData()
  files.value.forEach((f) => form.append('files', f))
  form.set('filename', filename.value)
  run((p) => postForm('/api/data/csv-merge', form, p))
}
</script>

<template>
  <ToolPage tool-key="csv-merge">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">File CSV mutasi</span>
        <FileDrop v-model="files" multiple accept=".csv,text/csv" label="File CSV mutasi" hint="Format blu by BCA Digital. Boleh lebih dari satu file." @rejected="notice = 'Hanya file CSV yang bisa dipakai.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <p class="hint">Diproses di komputer ini, tidak dikirim ke internet. Hasilnya dihapus saat halaman ditutup, paling lama 30 menit.</p>
      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Gabungkan" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" mode="indeterminate" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <template v-if="result">
      <Message v-if="result.failed.length" severity="warn" :closable="false" class="result-gap">
        <div v-for="f in result.failed" :key="f.name">{{ f.name }}: {{ f.error }}</div>
      </Message>
      <ResultPanel :files="result.files">
        {{ result.total }} transaksi, urut dari yang paling lama.<template v-if="result.total > result.rows.length"> Pratinjau: {{ result.rows.length }} baris pertama.</template>
        <template #after><DataTable :columns="result.columns" :rows="result.rows" label="Pratinjau mutasi" /></template>
      </ResultPanel>
    </template>
  </ToolPage>
</template>

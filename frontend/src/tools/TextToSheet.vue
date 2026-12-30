<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import Textarea from 'primevue/textarea'
import { computed, ref } from 'vue'
import DataTable from '../components/DataTable.vue'
import ResultPanel from '../components/ResultPanel.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

interface Result { files: StoredFile[]; problems: string[]; columns: string[]; rows: string[][]; total: number }

const example = 'RI\nToko Contoh\n14 Jun 2026\n-Rp169.000'
const text = ref('')
const filename = ref('')
const { state, error, result, run } = useToolRun<Result>(true)
const canRun = computed(() => text.value.trim() !== '' && state.value !== 'running')

function submit() {
  const form = new FormData()
  form.set('text', text.value)
  form.set('filename', filename.value)
  run((p) => postForm('/api/data/text-to-sheet', form, p))
}
</script>

<template>
  <ToolPage tool-key="text-to-sheet">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <label class="field-label" for="sheet-text">Teks transaksi</label>
        <Textarea id="sheet-text" v-model="text" name="text" rows="10" :placeholder="example" fluid />
        <span class="hint">Salin daftar mutasi dari aplikasi bank. Tiap transaksi: inisial, keterangan, tanggal, nominal, masing-masing satu baris.</span>
      </div>
      <p class="hint">Diproses di komputer ini, tidak dikirim ke internet. Hasilnya dihapus saat halaman ditutup, paling lama 30 menit.</p>
      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Ubah ke spreadsheet" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" mode="indeterminate" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <template v-if="result">
      <Message v-if="result.problems.length" severity="warn" :closable="false" class="result-gap">
        <div>Perlu dicek:</div>
        <div v-for="(p, i) in result.problems" :key="i">{{ p }}</div>
      </Message>
      <ResultPanel :files="result.files">
        {{ result.total }} transaksi.
        <template #after><DataTable :columns="result.columns" :rows="result.rows" label="Daftar transaksi" /></template>
      </ResultPanel>
    </template>
  </ToolPage>
</template>

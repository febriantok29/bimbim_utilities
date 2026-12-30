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
const maxKb = ref<number | null>(null)
const filename = ref('')
const notice = ref('')
const { state, progress, error, result, run } = useToolRun<{ files: StoredFile[]; pages: number; warning?: string | null }>()
const canRun = computed(() => files.value.length >= 1 && state.value !== 'running' && (maxKb.value === null || maxKb.value >= 10))

function submit() {
  const form = new FormData()
  files.value.forEach((f) => form.append('images', f))
  if (maxKb.value) form.set('max_kb', String(maxKb.value))
  form.set('filename', filename.value)
  run((p) => postForm('/api/pdf/images-to-pdf', form, p))
}
</script>

<template>
  <ToolPage tool-key="images-to-pdf">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">Gambar</span>
        <FileDrop v-model="files" multiple reorderable accept="image/*" label="Gambar" hint="Satu gambar satu halaman, sesuai urutan daftar." @rejected="notice = 'Hanya file gambar yang bisa dipakai.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <label class="field narrow">
        <span class="field-label">Ukuran maksimal PDF, KB (opsional)</span>
        <InputNumber v-model="maxKb" :min="10" :max="10485760" :use-grouping="false" placeholder="mis. 200" fluid aria-label="Ukuran maksimal PDF dalam KB" />
      </label>
      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Jadikan PDF" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" :value="progress" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" :warning="result.warning">{{ result.pages }} gambar menjadi {{ result.pages }} halaman.</ResultPanel>
  </ToolPage>
</template>

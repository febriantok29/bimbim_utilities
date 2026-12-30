<script setup lang="ts">
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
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
const logo = ref<File[]>([])
const color = ref(true)
const filename = ref('')
const notice = ref('')
const { state, error, result, run } = useToolRun<{ files: StoredFile[]; zip: StoredFile | null }>()
const canRun = computed(() => text.value.trim() !== '' && state.value !== 'running')

function submit() {
  const form = new FormData()
  form.set('text', text.value)
  if (logo.value[0]) form.set('logo', logo.value[0])
  form.set('color', color.value ? '1' : '0')
  form.set('filename', filename.value)
  run((p) => postForm('/api/data/qr', form, p))
}
</script>

<template>
  <ToolPage tool-key="qr">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <label class="field-label" for="qr-text">Teks atau link</label>
        <Textarea id="qr-text" v-model="text" name="text" rows="4" placeholder="https://example.com" fluid />
        <span class="hint">Satu baris jadi satu QR, maksimal 100 baris.</span>
      </div>
      <div class="field">
        <span class="field-label">Logo di tengah (opsional)</span>
        <FileDrop v-model="logo" accept="image/*,.svg" label="Logo" hint="PNG, JPG, atau SVG" @rejected="notice = 'Logo harus berupa gambar.'" @update:model-value="notice = ''" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
      <label v-if="logo.length" class="check-field"><Checkbox v-model="color" binary name="color" /> Logo berwarna</label>
      <label class="field">
        <span class="field-label">Nama file hasil (opsional)</span>
        <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
      </label>
      <div class="form-actions"><Button type="submit" label="Buat QR" :disabled="!canRun" :loading="state === 'running'" /></div>
      <ProgressBar v-if="state === 'running'" mode="indeterminate" :show-value="false" class="run-progress" />
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" :zip="result.zip" />
  </ToolPage>
</template>

<script setup lang="ts">
// Shared page for "choose pages, then act": Ambil Halaman and Hapus Halaman.
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { computed, ref } from 'vue'
import { useToolRun } from '../composables/useToolRun'
import type { PdfSource } from '../composables/usePdfSource'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'
import PageSelect from './PageSelect.vue'
import PdfSourceInput from './PdfSourceInput.vue'
import ResultPanel from './ResultPanel.vue'
import ToolPage from './ToolPage.vue'

const props = defineProps<{ toolKey: string; endpoint: string; action: string; keepOne?: boolean }>()

const source = ref<PdfSource | null>(null)
const selected = ref<number[]>([])
const filename = ref('')
const { state, progress, error, result, run, reset } = useToolRun<{ files: StoredFile[] }>()

const tooMany = computed(() => !!props.keepOne && !!source.value && selected.value.length >= source.value.pages)
const canRun = computed(() => !!source.value && selected.value.length > 0 && !tooMany.value && state.value !== 'running')

function onLoaded(s: PdfSource | null) {
  source.value = s
  selected.value = []
  reset()
}

function submit() {
  const form = new FormData()
  form.set('source', source.value!.source)
  form.set('pages', JSON.stringify(selected.value))
  form.set('filename', filename.value)
  run((p) => postForm(props.endpoint, form, p))
}
</script>

<template>
  <ToolPage :tool-key="toolKey">
    <form class="tool-form wide" @submit.prevent="submit">
      <PdfSourceInput @loaded="onLoaded" />
      <template v-if="source">
        <PageSelect v-model="selected" :source="source.source" :page-count="source.pages" />
        <Message v-if="tooMany" severity="warn" :closable="false">Tidak bisa menghapus semua halaman. Sisakan minimal satu.</Message>
        <label class="field narrow">
          <span class="field-label">Nama file hasil (opsional)</span>
          <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
        </label>
        <div class="form-actions">
          <Button type="submit" :label="action" :disabled="!canRun" :loading="state === 'running'" />
        </div>
      </template>
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" />
    <span v-show="false">{{ progress }}</span>
  </ToolPage>
</template>

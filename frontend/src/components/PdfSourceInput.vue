<script setup lang="ts">
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import { ref, watch } from 'vue'
import { usePdfSource, type PdfSource } from '../composables/usePdfSource'
import FileDrop from './FileDrop.vue'

const emit = defineEmits<{ loaded: [PdfSource | null] }>()
const files = ref<File[]>([])
const notice = ref('')
const { info, loading, progress, error, open, clear } = usePdfSource()

watch(files, async (list) => {
  notice.value = ''
  if (!list[0]) {
    clear()
    emit('loaded', null)
    return
  }
  emit('loaded', null)
  await open(list[0])
  emit('loaded', info.value)
})
</script>

<template>
  <div class="field">
    <span class="field-label">File PDF</span>
    <FileDrop v-model="files" accept=".pdf,application/pdf" label="File PDF" hint="Satu file PDF" @rejected="notice = 'Hanya file PDF yang bisa dipakai.'" />
    <ProgressBar v-if="loading" :value="progress" :show-value="false" class="run-progress" />
    <p v-if="info" class="hint">{{ info.pages }} halaman · {{ info.sizeLabel }}</p>
    <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
    <Message v-if="error" severity="error" :closable="false" role="alert">{{ error }}</Message>
  </div>
</template>

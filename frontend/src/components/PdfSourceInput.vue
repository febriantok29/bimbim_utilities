<script setup lang="ts">
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import { ref, watch } from 'vue'
import { usePdfSource, type PdfSource } from '../composables/usePdfSource'
import FileDrop from './FileDrop.vue'

const props = defineProps<{ images?: boolean }>()
const emit = defineEmits<{ loaded: [PdfSource | null, File?] }>()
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
  await open(list[0], props.images)
  emit('loaded', info.value, list[0])
})
</script>

<template>
  <div class="field">
    <span class="field-label">{{ images ? 'File PDF atau gambar' : 'File PDF' }}</span>
    <FileDrop v-model="files" :accept="images ? '.pdf,application/pdf,image/*' : '.pdf,application/pdf'" label="File PDF" hint="Satu file" @rejected="notice = `Hanya file PDF${images ? ' atau gambar' : ''} yang bisa dipakai.`" />
    <ProgressBar v-if="loading" :value="progress" :show-value="false" class="run-progress" />
    <p v-if="info" class="hint">{{ info.pages }} halaman · {{ info.sizeLabel }}</p>
    <Message v-if="notice" severity="warn" :closable="false">{{ notice }}</Message>
    <Message v-if="error" severity="error" :closable="false" role="alert">{{ error }}</Message>
  </div>
</template>

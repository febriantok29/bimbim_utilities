<script setup lang="ts">
import { Download, ExternalLink } from '@lucide/vue'
import Message from 'primevue/message'
import type { StoredFile } from '../lib/files'

defineProps<{ files: StoredFile[]; warning?: string | null }>()
const isImage = (f: StoredFile) => f.mime.startsWith('image/')
</script>

<template>
  <section class="result" aria-live="polite">
    <h3 class="result-title">Hasil</h3>
    <p v-if="$slots.default" class="result-summary"><slot /></p>
    <Message v-if="warning" severity="warn" :closable="false" class="result-warning">{{ warning }}</Message>
    <div v-for="f in files" :key="f.id" class="result-file">
      <iframe v-if="f.mime === 'application/pdf'" class="preview-frame" :src="f.url" :title="`Pratinjau ${f.name}`" />
      <img v-else-if="isImage(f)" class="preview-img" :src="f.url" :alt="`Pratinjau ${f.name}`" />
      <div class="result-actions">
        <span class="file-name">{{ f.name }} <span class="file-size">{{ f.sizeLabel }}</span></span>
        <a class="btn" :href="f.url" target="_blank" rel="noopener"><ExternalLink :size="15" /> Buka di tab baru</a>
        <a class="btn primary" :href="f.downloadUrl" :download="f.name"><Download :size="15" /> Unduh</a>
      </div>
    </div>
  </section>
</template>

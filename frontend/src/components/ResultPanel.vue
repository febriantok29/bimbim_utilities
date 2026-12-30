<script setup lang="ts">
import { Download, ExternalLink } from '@lucide/vue'
import Message from 'primevue/message'
import type { StoredFile } from '../lib/files'

defineProps<{ files: StoredFile[]; zip?: StoredFile | null; warning?: string | null }>()
const isImage = (f: StoredFile) => /^image\/(png|jpeg|webp|gif|bmp)$/.test(f.mime) // what a browser can show; not TIFF
const isVideo = (f: StoredFile) => /^video\/(mp4|webm|quicktime)$/.test(f.mime)
const gallery = (files: StoredFile[]) => files.length > 1 && files.every(isImage)
</script>

<template>
  <section class="result" aria-live="polite">
    <h3 class="result-title">Hasil</h3>
    <p v-if="$slots.default" class="result-summary"><slot /></p>
    <slot name="after" />
    <Message v-if="warning" severity="warn" :closable="false" class="result-warning">{{ warning }}</Message>
    <div v-if="zip" class="result-actions">
      <a class="btn primary" :href="zip.downloadUrl" :download="zip.name"><Download :size="15" /> Unduh semua (ZIP, {{ zip.sizeLabel }})</a>
      <span class="file-size">{{ files.length }} file</span>
    </div>
    <div v-if="gallery(files)" class="gallery">
      <figure v-for="f in files" :key="f.id">
        <a :href="f.url" target="_blank" rel="noopener"><img :src="f.url" :alt="f.name" loading="lazy" /></a>
        <figcaption><span class="file-name">{{ f.name }}</span><a class="icon-btn" :href="f.downloadUrl" :download="f.name" :aria-label="`Unduh ${f.name}`"><Download :size="15" /></a></figcaption>
      </figure>
    </div>
    <template v-else>
    <div v-for="f in files" :key="f.id" class="result-file" :class="{ compact: files.length > 1 }">
      <iframe v-if="files.length === 1 && f.mime === 'application/pdf'" class="preview-frame" :src="f.url" :title="`Pratinjau ${f.name}`" />
      <video v-else-if="isVideo(f)" class="preview-img" controls preload="metadata" :src="f.url" :aria-label="`Pratinjau ${f.name}`" />
      <img v-else-if="files.length === 1 && isImage(f)" class="preview-img" :src="f.url" :alt="`Pratinjau ${f.name}`" />
      <div class="result-actions">
        <span class="file-name">{{ f.name }} <span class="file-size">{{ f.sizeLabel }}</span></span>
        <a class="btn" :href="f.url" target="_blank" rel="noopener"><ExternalLink :size="15" /> Buka di tab baru</a>
        <a class="btn primary" :href="f.downloadUrl" :download="f.name"><Download :size="15" /> Unduh</a>
      </div>
    </div>
    </template>
  </section>
</template>

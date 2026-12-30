<script setup lang="ts">
import BatchConvertTool from '../components/BatchConvertTool.vue'
</script>

<template>
  <BatchConvertTool tool-key="ocr" endpoint="/api/pdf/ocr" action="Baca teksnya" accept=".pdf,application/pdf,image/*" file-label="File PDF atau gambar" language-label="Bahasa dokumen" busy="Membaca teks. Proses OCR bisa beberapa menit." />
</template>

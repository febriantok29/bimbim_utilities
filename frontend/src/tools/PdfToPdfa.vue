<script setup lang="ts">
import BatchConvertTool from '../components/BatchConvertTool.vue'
</script>

<template>
  <BatchConvertTool tool-key="pdf-to-pdfa" endpoint="/api/pdf/to-pdfa" action="Ubah ke PDF/A" accept=".pdf,application/pdf" file-label="File PDF" language-label="Bahasa (untuk halaman hasil scan)" busy="Mengubah ke PDF/A. Halaman hasil scan bisa beberapa menit." />
</template>

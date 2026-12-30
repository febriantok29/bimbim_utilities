<script setup lang="ts">
import BatchConvertTool from '../components/BatchConvertTool.vue'
</script>

<template>
  <BatchConvertTool tool-key="pdf-to-word" endpoint="/api/pdf/to-word" action="Ubah ke Word" accept=".pdf,application/pdf" file-label="File PDF" busy="Mengubah ke Word. PDF panjang bisa beberapa menit." />
</template>

<script setup lang="ts">
import PdfPickTool from '../components/PdfPickTool.vue'
</script>

<template>
  <PdfPickTool tool-key="pdf-delete" endpoint="/api/pdf/delete" action="Hapus halaman terpilih" keep-one />
</template>

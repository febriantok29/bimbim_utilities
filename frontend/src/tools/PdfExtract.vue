<script setup lang="ts">
import PdfPickTool from '../components/PdfPickTool.vue'
</script>

<template>
  <PdfPickTool tool-key="pdf-extract" endpoint="/api/pdf/extract" action="Ambil halaman terpilih" />
</template>

<script setup lang="ts">
defineProps<{ columns: string[]; rows: string[][]; label: string }>()
</script>

<template>
  <div class="table-scroll" tabindex="0" role="region" :aria-label="label">
    <table>
      <thead><tr><th v-for="c in columns" :key="c" scope="col">{{ c }}</th></tr></thead>
      <tbody><tr v-for="(row, i) in rows" :key="i"><td v-for="(cell, j) in row" :key="j">{{ cell }}</td></tr></tbody>
    </table>
  </div>
</template>

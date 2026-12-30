<script setup lang="ts">
import Select from 'primevue/select'
import { computed, ref } from 'vue'
import BatchConvertTool from '../components/BatchConvertTool.vue'

const formats = ['mp4', 'mov', 'mkv', 'webm', 'avi', 'flv', 'wmv'].map((f) => ({ value: f, label: f.toUpperCase() }))
const target = ref('mp4')
const fields = computed(() => ({ target: target.value }))
</script>

<template>
  <BatchConvertTool
    tool-key="video-convert" endpoint="/api/data/video" action="Ubah format" accept="video/*,.mkv,.flv,.avi,.wmv,.mov,.webm,.mp4"
    file-label="Video" busy="Mengonversi video. Video panjang bisa makan waktu beberapa menit, biarkan halaman ini terbuka." :fields="fields"
  >
    <template #options>
      <label class="field narrow">
        <span class="field-label">Format tujuan</span>
        <Select v-model="target" :options="formats" option-label="label" option-value="value" aria-label="Format tujuan" />
        <span v-if="target === 'webm'" class="hint">WEBM paling lama diproses.</span>
      </label>
    </template>
  </BatchConvertTool>
</template>

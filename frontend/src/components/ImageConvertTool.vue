<script setup lang="ts">
// Shared page for Image Converter and Compress Image: the same engine, compress adds quality and longest side.
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import Slider from 'primevue/slider'
import { computed, ref } from 'vue'
import BatchConvertTool from './BatchConvertTool.vue'

const props = defineProps<{ toolKey: string; compress?: boolean }>()

const formats = [
  ...(props.compress ? [{ value: 'keep', label: 'Format asli (tidak diubah)' }] : []),
  ...['jpg', 'png', 'webp', 'tiff', 'bmp', 'gif'].map((f) => ({ value: f, label: f.toUpperCase() })),
]
const target = ref(props.compress ? 'keep' : 'jpg')
const maxKb = ref<number | null>(null)
const quality = ref(80)
const maxSide = ref<number | null>(null)
const fields = computed(() => ({
  target: target.value,
  max_kb: maxKb.value,
  ...(props.compress ? { quality: quality.value, max_side: maxSide.value } : {}),
}))
</script>

<template>
  <BatchConvertTool :tool-key="toolKey" endpoint="/api/image/convert" :action="compress ? 'Kecilkan' : 'Ubah format'" accept="image/*" file-label="Gambar" busy="Memproses gambar." :fields="fields">
    <template #options>
      <label class="field narrow">
        <span class="field-label">Format tujuan</span>
        <Select v-model="target" :options="formats" option-label="label" option-value="value" aria-label="Format tujuan" />
      </label>
      <label class="field narrow">
        <span class="field-label">Ukuran maksimal per gambar, KB (opsional)</span>
        <InputNumber v-model="maxKb" :min="10" :max="1000000" :use-grouping="false" placeholder="mis. 200" fluid aria-label="Ukuran maksimal per gambar dalam KB" />
        <span class="hint">Berlaku untuk JPG, WEBP, dan PNG. PNG mengecil dengan mengurangi dimensinya.</span>
      </label>
      <template v-if="compress">
        <div class="field narrow">
          <span class="field-label">Kualitas: {{ quality }}</span>
          <Slider v-model="quality" :min="30" :max="95" :step="5" aria-label="Kualitas" class="slider" />
          <span class="hint">Untuk JPG dan WEBP. Kalau ada batas KB, kualitas diturunkan dari sini sampai muat.</span>
        </div>
        <label class="field narrow">
          <span class="field-label">Sisi terpanjang maksimal, px (opsional)</span>
          <InputNumber v-model="maxSide" :min="50" :max="20000" :use-grouping="false" placeholder="mis. 1600" fluid aria-label="Sisi terpanjang maksimal dalam piksel" />
        </label>
      </template>
    </template>
    <template v-if="compress" #summary="{ result }">Dari {{ result.beforeLabel }} menjadi {{ result.afterLabel }}.</template>
  </BatchConvertTool>
</template>

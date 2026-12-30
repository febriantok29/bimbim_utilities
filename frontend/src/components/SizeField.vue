<script setup lang="ts">
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'

export interface SizeValue {
  value: number | null
  unit: 'KB' | 'MB'
}
const model = defineModel<SizeValue>({ required: true })
defineProps<{ label?: string }>()
</script>

<template>
  <div class="size-field" role="group" :aria-label="label ?? 'Ukuran'">
    <InputNumber v-model="model.value" :min="0" :max="1048576" :max-fraction-digits="2" :use-grouping="false" fluid input-id="size-value" :aria-label="label ?? 'Ukuran'" />
    <Select v-model="model.unit" :options="['KB', 'MB']" aria-label="Satuan ukuran" class="size-unit" />
  </div>
</template>

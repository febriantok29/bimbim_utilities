<script setup lang="ts">
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Slider from 'primevue/slider'
import { computed, nextTick, ref, shallowRef, watch } from 'vue'
import FileDrop from '../components/FileDrop.vue'
import ResultPanel from '../components/ResultPanel.vue'
import ToolPage from '../components/ToolPage.vue'
import { useToolRun } from '../composables/useToolRun'
import { hexToRgb, loadPixels, pixelHex, replaceColor } from '../lib/background'
import type { StoredFile } from '../lib/files'
import { postForm } from '../lib/http'

const formats = ['png', 'jpg', 'webp', 'tiff', 'bmp', 'gif'].map((f) => ({ value: f, label: f.toUpperCase() }))
const files = ref<File[]>([])
const original = shallowRef<ImageData | null>(null)
const canvas = ref<HTMLCanvasElement | null>(null)
const source = ref('#ffffff')
const target = ref('#ffffff')
const clear = ref(false)
const tolerance = ref(30)
const format = ref('png')
const filename = ref('')
const notice = ref('')
const { state, error, result, run, reset } = useToolRun<{ files: StoredFile[] }>()
const canRun = computed(() => !!original.value && state.value !== 'running')

watch(files, async ([file]) => {
  original.value = null
  notice.value = ''
  reset()
  if (!file) return
  try {
    const pixels = await loadPixels(file)
    if (files.value[0] !== file) return // another file was chosen meanwhile
    source.value = pixelHex(pixels, 0, 0)
    original.value = pixels
  } catch {
    notice.value = 'Gambar ini tidak bisa dibuka di browser.'
  }
})

let queued = false
watch([original, source, target, clear, tolerance], async () => {
  if (!original.value || queued) return
  queued = true // a dragged slider fires many times per frame; draw once with the latest values
  await nextTick()
  requestAnimationFrame(draw)
})
function draw() {
  queued = false
  const image = original.value
  const ctx = canvas.value?.getContext('2d')
  if (!image || !ctx) return
  canvas.value!.width = image.width
  canvas.value!.height = image.height
  ctx.putImageData(new ImageData(replaceColor(image.data, hexToRgb(source.value), clear.value ? null : hexToRgb(target.value), tolerance.value), image.width), 0, 0)
}

function pick(e: MouseEvent) {
  const image = original.value!
  const box = canvas.value!.getBoundingClientRect()
  const at = (offset: number, shown: number, real: number) => Math.min(real - 1, Math.max(0, Math.floor((offset * real) / shown)))
  source.value = pixelHex(image, at(e.clientX - box.left, box.width, image.width), at(e.clientY - box.top, box.height, image.height))
}

function submit() {
  const form = new FormData()
  form.set('image', files.value[0])
  form.set('source', source.value)
  form.set('target', clear.value ? '' : target.value)
  form.set('tolerance', String(tolerance.value))
  form.set('format', format.value)
  form.set('filename', filename.value)
  run((p) => postForm('/api/image/replace-background', form, p))
}
</script>

<template>
  <ToolPage tool-key="remove-bg">
    <form class="tool-form" @submit.prevent="submit">
      <div class="field">
        <span class="field-label">Gambar</span>
        <FileDrop v-model="files" accept="image/*" label="Gambar" hint="Cocok untuk latar satu warna, mis. pas foto atau logo." @rejected="notice = 'Hanya file gambar yang bisa dipakai.'" />
      </div>
      <Message v-if="notice" severity="warn" :closable="false" role="alert">{{ notice }}</Message>
      <template v-if="original">
        <div class="field">
          <canvas ref="canvas" class="bg-canvas" :class="{ checker: clear }" role="img" aria-label="Pratinjau hasil" @click="pick" />
          <span class="hint">Klik gambar untuk memilih warna latar yang mau diganti.</span>
        </div>
        <div class="inline-fields">
          <label class="field">
            <span class="field-label">Warna latar sekarang</span>
            <input v-model="source" type="color" name="source" class="color-input" />
          </label>
          <label class="field">
            <span class="field-label">Warna baru</span>
            <input v-model="target" type="color" name="target" class="color-input" :disabled="clear" />
          </label>
          <label class="check-field"><Checkbox v-model="clear" binary name="clear" /> Transparan (hasil PNG)</label>
        </div>
        <div class="field narrow">
          <span class="field-label">Toleransi: {{ tolerance }}</span>
          <Slider v-model="tolerance" :min="0" :max="100" aria-label="Toleransi" class="slider" />
          <span class="hint">Naikkan kalau masih ada sisa latar, turunkan kalau objeknya ikut berubah.</span>
        </div>
        <label v-if="!clear" class="field narrow">
          <span class="field-label">Format hasil</span>
          <Select v-model="format" :options="formats" option-label="label" option-value="value" aria-label="Format hasil" />
        </label>
        <label class="field">
          <span class="field-label">Nama file hasil (opsional)</span>
          <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
        </label>
        <div class="form-actions"><Button type="submit" label="Simpan hasil" :disabled="!canRun" :loading="state === 'running'" /></div>
      </template>
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" />
  </ToolPage>
</template>

<script setup lang="ts">
import Select from 'primevue/select'
import Slider from 'primevue/slider'
import Textarea from 'primevue/textarea'
import { computed, nextTick, onMounted, ref } from 'vue'
import BatchConvertTool from '../components/BatchConvertTool.vue'

interface Variable { token: string; label: string; example: string }

const layouts = [
  { value: 'tiled', label: 'Memenuhi halaman' },
  { value: 'bottom', label: 'Di bawah' },
  { value: 'center', label: 'Tengah' },
]
const text = ref('')
const layout = ref('tiled')
const size = ref(5)
const opacity = ref(45)
const variables = ref<Variable[]>([])
const area = ref<{ $el: HTMLTextAreaElement } | null>(null)
const fields = computed(() => ({ text: text.value, layout: layout.value, size: size.value, opacity: opacity.value }))

onMounted(async () => {
  try {
    const res = await fetch('/api/image/watermark-variables')
    if (res.ok) variables.value = await res.json()
  } catch {
    /* the variables can still be typed by hand */
  }
})

async function insert(token: string) {
  const el = area.value!.$el
  const at = el.selectionStart
  text.value = text.value.slice(0, at) + token + text.value.slice(el.selectionEnd)
  await nextTick()
  el.focus()
  el.setSelectionRange(at + token.length, at + token.length)
}
</script>

<template>
  <BatchConvertTool
    tool-key="watermark" endpoint="/api/image/watermark" action="Beri watermark" accept="image/jpeg,image/png,image/webp,application/pdf"
    file-label="Gambar atau PDF" hint="JPG, PNG, WEBP, atau PDF. Maksimal 20 file." busy="Memberi watermark." :fields="fields" :ready="text.trim() !== ''" ephemeral
  >
    <template #options>
      <p class="hint">Diproses di komputer ini, tidak dikirim ke internet. Hasilnya dihapus saat halaman ditutup, paling lama 30 menit. Data lokasi di foto ikut dihapus.</p>
      <div class="field">
        <label class="field-label" for="wm-text">Teks watermark</label>
        <Textarea id="wm-text" ref="area" v-model="text" name="text" rows="3" maxlength="120" fluid placeholder="mis. Hanya untuk daftar BANK X&#10;{date}" />
        <div v-if="variables.length" class="chips" role="group" aria-label="Sisipkan ke teks">
          <button v-for="v in variables" :key="v.token" type="button" class="chip" :title="`mis. ${v.example}`" @click="insert(v.token)"><code>{{ v.token }}</code> {{ v.label }}</button>
        </div>
        <span class="hint">Maksimal 4 baris. Sebut tujuan dan tanggalnya, supaya salinan yang bocor tidak bisa dipakai untuk keperluan lain.</span>
      </div>
      <label class="field narrow">
        <span class="field-label">Posisi</span>
        <Select v-model="layout" :options="layouts" option-label="label" option-value="value" aria-label="Posisi" />
      </label>
      <div class="field narrow">
        <span class="field-label">Ukuran teks: {{ size }}%</span>
        <Slider v-model="size" :min="2" :max="15" aria-label="Ukuran teks dalam persen" class="slider" />
      </div>
      <div class="field narrow">
        <span class="field-label">Kejelasan: {{ opacity }}%</span>
        <Slider v-model="opacity" :min="5" :max="100" :step="5" aria-label="Kejelasan dalam persen" class="slider" />
      </div>
    </template>
  </BatchConvertTool>
</template>

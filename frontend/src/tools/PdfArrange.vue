<script setup lang="ts">
import { ArrowLeft, ArrowRight, Copy, RotateCw, Scissors, X } from '@lucide/vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { computed, nextTick, ref, shallowRef } from 'vue'
import { VueDraggable } from 'vue-draggable-plus'
import PdfSourceInput from '../components/PdfSourceInput.vue'
import ResultPanel from '../components/ResultPanel.vue'
import SizeField, { type SizeValue } from '../components/SizeField.vue'
import ToolPage from '../components/ToolPage.vue'
import { usePdfSource, type PdfSource } from '../composables/usePdfSource'
import { useToolRun } from '../composables/useToolRun'
import { matchesAccept, type StoredFile } from '../lib/files'
import { ApiError, postForm } from '../lib/http'
import { turnStyle } from '../lib/pages'

/** src is null for a blank page; cut = a new file starts at this tile. */
interface Tile { id: number; src: number | null; page: number; rot: number; cut: boolean }
interface Result { files: StoredFile[]; zip: StoredFile | null; pages: number; warning: string | null }

const ACCEPT = '.pdf,application/pdf,image/*'
let nextId = 0
const sources = ref<{ id: string; file: File }[]>([])
const tiles = shallowRef<Tile[]>([])
const original = shallowRef<Tile[]>([])
const history = shallowRef<Tile[][]>([])
const selected = ref<number | null>(null)
const size = ref<SizeValue>({ value: null, unit: 'MB' })
const filename = ref('')
const notice = ref('')
const addInput = ref<HTMLInputElement | null>(null)
const adder = usePdfSource()
const { loading: adding } = adder
const { state, error, result, run, reset } = useToolRun<Result>()

const fileCount = computed(() => (tiles.value.length ? 1 + tiles.value.slice(1).filter((t) => t.cut).length : 0))
const canRun = computed(() => tiles.value.length > 0 && !adding.value && state.value !== 'running')

function addSource(info: PdfSource, file: File): Tile[] {
  const src = sources.value.push({ id: info.source, file }) - 1
  return Array.from({ length: info.pages }, (_, i) => ({ id: nextId++, src, page: i + 1, rot: 0, cut: false }))
}

function onLoaded(info: PdfSource | null, file?: File) {
  sources.value = []
  tiles.value = original.value = info && file ? addSource(info, file) : []
  history.value = []
  selected.value = null
  notice.value = ''
  reset()
}

/** Every edit goes through here, so every edit can be undone. Tiles are never changed in place. */
async function change(next: Tile[]) {
  history.value = [...history.value, tiles.value]
  tiles.value = next
  const focused = document.activeElement as HTMLElement | null
  await nextTick()
  if (focused?.isConnected && document.activeElement !== focused) focused.focus() // moving a tile in the page drops its focus
}
function undo() {
  tiles.value = history.value[history.value.length - 1]
  history.value = history.value.slice(0, -1)
}
function move(i: number, by: number) {
  const next = [...tiles.value]
  next.splice(i + by, 0, next.splice(i, 1)[0])
  change(next)
}
const update = (i: number, patch: Partial<Tile>) => change(tiles.value.map((t, k) => (k === i ? { ...t, ...patch } : t)))
const remove = (i: number) => change(tiles.value.filter((_, k) => k !== i))

/** New pages go after the selected page, or at the end. The last one becomes selected, so the next insert follows it. */
function insert(fresh: Tile[], at = tiles.value.findIndex((t) => t.id === selected.value) + 1 || tiles.value.length) {
  change([...tiles.value.slice(0, at), ...fresh, ...tiles.value.slice(at)])
  selected.value = fresh[fresh.length - 1].id
}
const addBlank = () => insert([{ id: nextId++, src: null, page: 0, rot: 0, cut: false }])

async function addFiles(e: Event) {
  const input = e.target as HTMLInputElement
  const picked = [...(input.files ?? [])]
  input.value = ''
  const problems: string[] = []
  for (const file of picked) {
    if (!matchesAccept(file, ACCEPT)) {
      problems.push(`${file.name}: bukan PDF atau gambar.`)
      continue
    }
    await adder.open(file, true)
    if (adder.info.value) insert(addSource(adder.info.value, file))
    else problems.push(`${file.name}: ${adder.error.value}`)
  }
  notice.value = problems.join(' ')
}

function send(onProgress: (p: number) => void) {
  const form = new FormData()
  form.set('sources', JSON.stringify(sources.value.map((s) => s.id)))
  form.set('layout', JSON.stringify(tiles.value.map((t) => (t.src === null ? { blank: true } : { src: t.src, page: t.page, rot: t.rot }))))
  form.set('cuts', JSON.stringify(tiles.value.flatMap((t, i) => (i > 0 && t.cut ? [i] : []))))
  if (size.value.value !== null) {
    form.set('max_value', String(size.value.value))
    form.set('max_unit', size.value.unit)
  }
  form.set('filename', filename.value)
  return postForm<Result>('/api/pdf/arrange', form, onProgress)
}

const submit = () =>
  run(async (onProgress) => {
    try {
      return await send(onProgress)
    } catch (e) {
      if (!(e instanceof ApiError) || e.status !== 410) throw e
      // the server keeps uploads for a limited time; send them again so a long session does not lose its arrangement
      for (const s of sources.value) {
        await adder.open(s.file, true)
        if (!adder.info.value) throw new ApiError(adder.error.value)
        s.id = adder.info.value.source
      }
      return send(onProgress)
    }
  })
</script>

<template>
  <ToolPage tool-key="pdf-arrange">
    <form class="tool-form wide" @submit.prevent="submit">
      <PdfSourceInput images @loaded="onLoaded" />
      <template v-if="sources.length">
        <div class="grid-toolbar">
          <Button type="button" label="Urungkan" size="small" severity="secondary" variant="outlined" :disabled="!history.length" @click="undo" />
          <Button type="button" label="Kembalikan awal" size="small" severity="secondary" variant="outlined" :disabled="tiles === original" @click="change(original)" />
          <Button type="button" label="Tambah halaman kosong" size="small" severity="secondary" variant="outlined" @click="addBlank" />
          <Button type="button" label="Tambah dari file lain" size="small" severity="secondary" variant="outlined" :loading="adding" @click="addInput?.click()" />
          <input ref="addInput" type="file" name="add" aria-label="Tambah dari file lain" hidden multiple :accept="ACCEPT" @change="addFiles" />
          <span class="grid-count" role="status">{{ tiles.length }} halaman, {{ fileCount }} file</span>
        </div>
        <p class="hint">Seret halaman untuk mengurutkan. Klik sebuah halaman untuk memilihnya: halaman baru disisipkan setelahnya, atau di akhir kalau tidak ada yang dipilih.</p>
        <Message v-if="notice" severity="warn" :closable="false" role="alert">{{ notice }}</Message>
        <VueDraggable :model-value="tiles" :animation="160" ghost-class="drag-ghost" filter=".tile-actions" :prevent-on-filter="false" force-fallback :fallback-tolerance="4" class="arrange-grid" @update:model-value="change">
          <div v-for="(t, i) in tiles" :key="t.id" class="arrange-tile" :class="{ on: t.id === selected, cut: t.cut && i > 0 }">
            <button type="button" class="tile-page" :aria-pressed="t.id === selected" :aria-label="`Pilih halaman ${i + 1}`" @click="selected = selected === t.id ? null : t.id">
              <span class="thumb">
                <span v-if="t.src === null" class="tile-blank">Kosong</span>
                <img v-else :src="`/api/pdf/thumb/${sources[t.src].id}/${t.page}`" :style="turnStyle(t.rot)" alt="" loading="lazy" />
              </span>
            </button>
            <div class="tile-caption">
              <span>{{ i + 1 }}<template v-if="t.src"> · dari file {{ t.src + 1 }}</template></span>
              <span v-if="t.cut && i > 0" class="tile-cut">file baru</span>
            </div>
            <div class="tile-actions">
              <button type="button" class="icon-btn" title="Geser ke kiri" :aria-label="`Geser halaman ${i + 1} ke kiri`" :disabled="i === 0" @click="move(i, -1)"><ArrowLeft :size="15" /></button>
              <button type="button" class="icon-btn" title="Putar 90°" :aria-label="`Putar halaman ${i + 1}`" :disabled="t.src === null" @click="update(i, { rot: (t.rot + 90) % 360 })"><RotateCw :size="15" /></button>
              <button type="button" class="icon-btn" title="Geser ke kanan" :aria-label="`Geser halaman ${i + 1} ke kanan`" :disabled="i === tiles.length - 1" @click="move(i, 1)"><ArrowRight :size="15" /></button>
              <button type="button" class="icon-btn" title="Gandakan" :aria-label="`Gandakan halaman ${i + 1}`" @click="insert([{ ...t, id: nextId++, cut: false }], i + 1)"><Copy :size="15" /></button>
              <button type="button" class="icon-btn" :class="{ active: t.cut && i > 0 }" title="Mulai file baru dari halaman ini" :aria-label="`Mulai file baru dari halaman ${i + 1}`" :aria-pressed="t.cut && i > 0" :disabled="i === 0" @click="update(i, { cut: !t.cut })"><Scissors :size="15" /></button>
              <button type="button" class="icon-btn" title="Hapus" :aria-label="`Hapus halaman ${i + 1}`" @click="remove(i)"><X :size="15" /></button>
            </div>
          </div>
        </VueDraggable>
        <div class="field narrow">
          <span class="field-label">Ukuran maksimal tiap file (opsional)</span>
          <SizeField v-model="size" label="Ukuran maksimal tiap file" />
          <span class="hint">Kalau diisi, gambar di dalam PDF dikompres seperlunya. Teks tidak diubah.</span>
        </div>
        <label class="field narrow">
          <span class="field-label">Nama file hasil (opsional)</span>
          <InputText v-model="filename" name="filename" aria-label="Nama file hasil" placeholder="Kosongkan untuk nama otomatis" fluid />
        </label>
        <div class="form-actions"><Button type="submit" label="Simpan hasil" :disabled="!canRun" :loading="state === 'running'" /></div>
      </template>
    </form>
    <Message v-if="state === 'error'" severity="error" :closable="false" role="alert">{{ error }}</Message>
    <ResultPanel v-if="result" :files="result.files" :zip="result.zip" :warning="result.warning">{{ result.pages }} halaman dalam {{ result.files.length }} file.</ResultPanel>
  </ToolPage>
</template>

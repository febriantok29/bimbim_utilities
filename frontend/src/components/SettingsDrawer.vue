<script setup lang="ts">
import { Download, GripVertical, RotateCcw, Upload } from '@lucide/vue'
import Drawer from 'primevue/drawer'
import SelectButton from 'primevue/selectbutton'
import ToggleSwitch from 'primevue/toggleswitch'
import { useToast } from 'primevue/usetoast'
import { ref } from 'vue'
import { VueDraggable } from 'vue-draggable-plus'
import { exportBackup, importBackup } from '../lib/backup'
import { useDashboard, WIDGET_TITLES } from '../stores/dashboard'
import { useMenu } from '../stores/menu'
import { useSettings } from '../stores/settings'
import { useUi } from '../stores/ui'
import { ACCENTS, isHex } from '../theme'

const ui = useUi()
const settings = useSettings()
const dashboard = useDashboard()
const menu = useMenu()
const toast = useToast()
const fileInput = ref<HTMLInputElement | null>(null)

const modes = [
  { label: 'Terang', value: 'light' },
  { label: 'Gelap', value: 'dark' },
  { label: 'Ikut sistem', value: 'system' },
]
const densities = [
  { label: 'Kompak', value: 'compact' },
  { label: 'Normal', value: 'normal' },
  { label: 'Lega', value: 'roomy' },
]

function setCustom(e: Event) {
  const v = (e.target as HTMLInputElement).value
  if (isHex(v)) settings.accent = v
}

function download() {
  const url = URL.createObjectURL(new Blob([exportBackup()], { type: 'application/json' }))
  const a = Object.assign(document.createElement('a'), { href: url, download: 'bimbim-pengaturan.json' })
  a.click()
  URL.revokeObjectURL(url)
}

async function upload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  const error = importBackup(await file.text())
  toast.add(error ? { severity: 'error', summary: 'Gagal memulihkan', detail: error, life: 5000 } : { severity: 'success', summary: 'Pengaturan dipulihkan', life: 3000 })
}

function resetAll() {
  settings.reset()
  menu.reset()
  dashboard.reset()
  toast.add({ severity: 'info', summary: 'Tampilan dikembalikan ke bawaan', life: 3000 })
}
</script>

<template>
  <Drawer v-model:visible="ui.settingsOpen" position="right" header="Pengaturan tampilan" class="settings-drawer">
    <section class="set-block">
      <h3>Tema</h3>
      <SelectButton v-model="settings.mode" :options="modes" option-label="label" option-value="value" :allow-empty="false" aria-label="Tema" />
    </section>

    <section class="set-block">
      <h3>Warna aksen</h3>
      <div class="swatches">
        <button v-for="a in ACCENTS" :key="a.id" type="button" class="swatch" :class="{ on: settings.accent.toLowerCase() === a.color.toLowerCase() }" :style="{ background: a.color }" :aria-label="a.label" :aria-pressed="settings.accent.toLowerCase() === a.color.toLowerCase()" :title="a.label" @click="settings.accent = a.color" />
        <label class="swatch custom" title="Warna sendiri">
          <input type="color" :value="settings.accent" aria-label="Warna aksen sendiri" @input="setCustom" />
        </label>
      </div>
    </section>

    <section class="set-block">
      <h3>Kepadatan</h3>
      <SelectButton v-model="settings.density" :options="densities" option-label="label" option-value="value" :allow-empty="false" aria-label="Kepadatan" />
      <p class="set-hint">Mengubah ukuran teks dan jarak di seluruh aplikasi.</p>
    </section>

    <section class="set-block">
      <h3>Beranda</h3>
      <p class="set-hint">Seret untuk mengurutkan, saklar untuk menampilkan atau menyembunyikan.</p>
      <VueDraggable v-model="dashboard.widgets" handle=".grip" :animation="160" ghost-class="drag-ghost" class="widget-list">
        <div v-for="w in dashboard.widgets" :key="w.id" class="widget-row">
          <GripVertical class="grip" :size="16" aria-hidden="true" />
          <span>{{ WIDGET_TITLES[w.id] }}</span>
          <ToggleSwitch v-model="w.visible" :aria-label="`Tampilkan ${WIDGET_TITLES[w.id]}`" />
        </div>
      </VueDraggable>
    </section>

    <section class="set-block">
      <h3>Cadangan</h3>
      <p class="set-hint">Tema, menu, beranda, dan favorit disimpan di browser ini. Ekspor untuk memindahkannya.</p>
      <div class="set-actions">
        <button type="button" @click="download"><Download :size="15" /> Ekspor</button>
        <button type="button" @click="fileInput?.click()"><Upload :size="15" /> Impor</button>
        <button type="button" class="danger" @click="resetAll"><RotateCcw :size="15" /> Atur ulang tampilan</button>
      </div>
      <input ref="fileInput" type="file" accept="application/json,.json" hidden @change="upload" />
    </section>
  </Drawer>
</template>

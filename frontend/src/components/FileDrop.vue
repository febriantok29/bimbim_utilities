<script setup lang="ts">
import { ArrowDown, ArrowUp, FileUp, X } from '@lucide/vue'
import { computed, ref } from 'vue'
import { formatBytes, matchesAccept } from '../lib/files'

const props = withDefaults(defineProps<{ modelValue: File[]; accept?: string; multiple?: boolean; label?: string; hint?: string; reorderable?: boolean }>(), { accept: '', multiple: false, label: 'File' })
const emit = defineEmits<{ 'update:modelValue': [File[]]; rejected: [string[]] }>()

const input = ref<HTMLInputElement | null>(null)
const over = ref(false)
const empty = computed(() => !props.modelValue.length)

function add(list: FileList | File[]) {
  const all = [...list]
  const good = all.filter((f) => matchesAccept(f, props.accept))
  const bad = all.filter((f) => !good.includes(f)).map((f) => f.name)
  if (bad.length) emit('rejected', bad)
  if (!good.length) return
  emit('update:modelValue', props.multiple ? [...props.modelValue, ...good] : [good[0]])
}

function onPick(e: Event) {
  const el = e.target as HTMLInputElement
  if (el.files) add(el.files)
  el.value = '' // picking the same file again must fire change again
}
function move(i: number, by: number) {
  const list = [...props.modelValue]
  const j = i + by
  if (j < 0 || j >= list.length) return
  ;[list[i], list[j]] = [list[j], list[i]]
  emit('update:modelValue', list)
}
const remove = (i: number) => emit('update:modelValue', props.modelValue.filter((_, k) => k !== i))
</script>

<template>
  <div class="filedrop">
    <div
      class="drop-zone"
      :class="{ over, filled: !empty }"
      role="button"
      tabindex="0"
      :aria-label="`${label}: pilih atau seret file ke sini`"
      @click="input?.click()"
      @keydown.enter.prevent="input?.click()"
      @keydown.space.prevent="input?.click()"
      @dragover.prevent="over = true"
      @dragleave="over = false"
      @drop.prevent="((over = false), add($event.dataTransfer?.files ?? []))"
    >
      <FileUp :size="22" aria-hidden="true" />
      <span class="drop-title">{{ multiple ? 'Pilih file atau seret ke sini' : empty ? 'Pilih file atau seret ke sini' : 'Ganti file' }}</span>
      <span v-if="hint" class="drop-hint">{{ hint }}</span>
      <input ref="input" type="file" name="file" :aria-label="label" hidden :accept="accept" :multiple="multiple" @change="onPick" />
    </div>
    <ul v-if="!empty" class="file-list">
      <li v-for="(f, i) in modelValue" :key="`${f.name}-${f.size}-${i}`">
        <span class="file-name">{{ f.name }}</span>
        <span class="file-size">{{ formatBytes(f.size) }}</span>
        <template v-if="reorderable && modelValue.length > 1">
          <button type="button" class="icon-btn" :disabled="i === 0" :aria-label="`Naikkan ${f.name}`" @click="move(i, -1)"><ArrowUp :size="15" /></button>
          <button type="button" class="icon-btn" :disabled="i === modelValue.length - 1" :aria-label="`Turunkan ${f.name}`" @click="move(i, 1)"><ArrowDown :size="15" /></button>
        </template>
        <button type="button" class="icon-btn" :aria-label="`Hapus ${f.name}`" @click="remove(i)"><X :size="15" /></button>
      </li>
    </ul>
  </div>
</template>

<script setup lang="ts">
import { ChevronDown, ChevronUp, Eye, EyeOff, GripVertical, Plus, RotateCcw, Trash2 } from '@lucide/vue'
import { VueDraggable } from 'vue-draggable-plus'
import { ref } from 'vue'
import { useMenu } from '../stores/menu'
import { useTools } from '../stores/tools'
import ToolIcon from './ToolIcon.vue'

const menu = useMenu()
const tools = useTools()
const newGroup = ref('')

function add() {
  menu.addGroup(newGroup.value)
  newGroup.value = ''
}
function move(index: number, by: number) {
  const next = [...menu.groups]
  const to = index + by
  if (to < 0 || to >= next.length) return
  ;[next[index], next[to]] = [next[to], next[index]]
  menu.groups = next
}
</script>

<template>
  <div class="menu-editor">
    <p class="editor-hint">Seret baris untuk mengurutkan atau memindah antar kelompok. Mata menyembunyikan tool dari menu.</p>

    <section v-for="(group, gi) in menu.groups" :key="group.id" class="editor-group">
      <header class="editor-group-head">
        <input
          v-if="group.custom"
          class="group-name"
          :value="group.title"
          :aria-label="`Nama kelompok ${group.title}`"
          maxlength="40"
          @change="menu.renameGroup(group.id, ($event.target as HTMLInputElement).value)"
        />
        <h3 v-else>{{ group.title }}</h3>
        <span class="head-actions">
          <button type="button" aria-label="Naikkan kelompok" :disabled="gi === 0" @click="move(gi, -1)"><ChevronUp :size="14" /></button>
          <button type="button" aria-label="Turunkan kelompok" :disabled="gi === menu.groups.length - 1" @click="move(gi, 1)"><ChevronDown :size="14" /></button>
          <button v-if="group.custom" type="button" aria-label="Hapus kelompok" @click="menu.removeGroup(group.id)"><Trash2 :size="14" /></button>
        </span>
      </header>

      <VueDraggable v-model="group.tools" group="menu" handle=".grip" :animation="160" ghost-class="drag-ghost" class="editor-list">
        <div v-for="key in group.tools" :key="key" class="editor-row" :class="{ off: menu.isHidden(key) }">
          <GripVertical class="grip" :size="16" aria-hidden="true" />
          <ToolIcon :name="tools.byKey[key]?.icon ?? ''" :size="16" />
          <span class="row-title">{{ tools.byKey[key]?.title ?? key }}</span>
          <button type="button" class="row-eye" :aria-label="menu.isHidden(key) ? 'Tampilkan di menu' : 'Sembunyikan dari menu'" @click="menu.toggleHidden(key)">
            <component :is="menu.isHidden(key) ? EyeOff : Eye" :size="16" />
          </button>
        </div>
        <p v-if="!group.tools.length" class="editor-empty">Seret tool ke sini.</p>
      </VueDraggable>
    </section>

    <form class="editor-add" @submit.prevent="add">
      <input v-model="newGroup" maxlength="40" placeholder="Nama kelompok baru" aria-label="Nama kelompok baru" />
      <button type="submit" :disabled="!newGroup.trim()"><Plus :size="14" /> Tambah</button>
    </form>
    <button type="button" class="editor-reset" @click="menu.reset()"><RotateCcw :size="14" /> Atur ulang menu</button>
  </div>
</template>

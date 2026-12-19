import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useUi = defineStore('ui', () => {
  const paletteOpen = ref(false)
  const settingsOpen = ref(false)
  const navOpen = ref(false) // the menu drawer on narrow screens
  return { paletteOpen, settingsOpen, navOpen }
})

import type { Category, Tool } from '../types'

export const categories: Category[] = [
  { key: 'pdf', title: 'PDF' },
  { key: 'gambar', title: 'Gambar' },
]

const t = (key: string, title: string, category: string, extra: Partial<Tool> = {}): Tool => ({
  key, title, desc: `${title} desc`, tag: key.toUpperCase(), icon: 'pdf', keywords: '', group: null, category, alsoIn: [], href: `/${key}`, spa: false, host: false, ...extra,
})

export const sample: Tool[] = [
  t('compress', 'Kompres PDF', 'pdf', { keywords: 'perkecil ukuran' }),
  t('merge', 'Gabung PDF', 'pdf', { keywords: 'merge' }),
  t('convert', 'Konversi Gambar', 'gambar', { icon: 'image' }),
  t('brew', 'Homebrew Update', 'pdf', { host: true }),
]

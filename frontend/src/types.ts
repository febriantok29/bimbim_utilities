export interface Tool {
  key: string
  title: string
  desc: string
  tag: string
  icon: string
  keywords: string
  group: string | null
  category: string
  alsoIn: string[]
  href: string // the existing server-rendered page
  spa: boolean // true once the tool has a page in this UI
  host: boolean // runs on the Mac through the host agent
}

export interface Category {
  key: string
  title: string
}

export type ThemeMode = 'system' | 'light' | 'dark'
export type Density = 'compact' | 'normal' | 'roomy'

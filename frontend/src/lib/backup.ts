import { useDashboard } from '../stores/dashboard'
import { useMenu } from '../stores/menu'
import { useSettings } from '../stores/settings'
import { useTools } from '../stores/tools'

const APP = 'bimbim-utilities'

export function exportBackup(): string {
  const tools = useTools()
  return JSON.stringify(
    {
      app: APP,
      version: 1,
      settings: useSettings().snapshot(),
      menu: useMenu().snapshot(),
      dashboard: useDashboard().widgets,
      favorites: tools.favorites,
      recents: tools.recents,
    },
    null,
    2,
  )
}

/** Restore a backup file. Returns an error message, or null when it worked. Nothing is changed unless the file is recognised. */
export function importBackup(text: string): string | null {
  let data: Record<string, unknown>
  try {
    data = JSON.parse(text)
  } catch {
    return 'File ini bukan JSON yang valid.'
  }
  if (!data || typeof data !== 'object' || data.app !== APP) return 'File ini bukan cadangan pengaturan bimbim utilities.'
  if (data.version !== 1) return 'Versi cadangan ini belum didukung.'
  if (data.settings !== undefined) useSettings().restore(data.settings)
  if (data.menu && typeof data.menu === 'object') useMenu().restore(data.menu as never)
  if (data.dashboard !== undefined) useDashboard().restore(data.dashboard)
  useTools().restore({ favorites: data.favorites, recents: data.recents })
  return null
}

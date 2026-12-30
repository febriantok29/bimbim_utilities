// localStorage can throw (private mode, disabled, full), so every access is wrapped.
export function load<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    return raw === null ? fallback : (JSON.parse(raw) as T)
  } catch {
    return fallback
  }
}

export function save(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* ignore */
  }
}

export const KEYS = {
  settings: 'bimbim.ui.settings',
  menu: 'bimbim.ui.menu',
  dashboard: 'bimbim.ui.dashboard',
  // shared with the existing pages, so favorites and recents carry over
  favorites: 'bimbim.fav',
  recents: 'bimbim.recent',
} as const

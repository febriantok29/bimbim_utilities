import { watch } from 'vue'
import { useSettings } from './stores/settings'
import { applyAccent, applyMode } from './theme'

/** Keep the page in step with the settings store: color scheme, accent color and density. Call once, after Pinia is installed. */
export function startAppearance(): void {
  const settings = useSettings()
  applyMode(settings.mode)
  applyAccent(settings.accent)
  document.documentElement.dataset.density = settings.density

  watch(() => settings.mode, (m) => applyMode(m, true))
  watch(() => settings.accent, applyAccent)
  watch(() => settings.density, (d) => (document.documentElement.dataset.density = d))
  // "system" follows the OS while the app is open
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
    if (settings.mode === 'system') applyMode('system')
  })
}

import { useRouter } from 'vue-router'
import { useTools } from '../stores/tools'
import { useUi } from '../stores/ui'
import type { Tool } from '../types'

/** Opening a tool: tools with a page in this UI route inside the app; the rest load their existing server page. */
export function useOpenTool() {
  const router = useRouter()
  const tools = useTools()
  const ui = useUi()

  const hrefOf = (t: Tool) => (t.spa ? router.resolve({ name: 'tool', params: { key: t.key } }).href : t.href)

  /** Click on a link: plain clicks on in-app tools stay in the app; modified clicks keep the browser's own behavior. */
  function open(e: MouseEvent, t: Tool): void {
    tools.touch(t.key)
    ui.navOpen = false
    ui.paletteOpen = false
    if (t.spa && !(e.metaKey || e.ctrlKey || e.shiftKey || e.button === 1)) {
      e.preventDefault()
      router.push({ name: 'tool', params: { key: t.key } })
    }
  }

  /** Keyboard path (command palette). */
  function go(t: Tool): void {
    tools.touch(t.key)
    ui.navOpen = false
    ui.paletteOpen = false
    if (t.spa) router.push({ name: 'tool', params: { key: t.key } })
    else window.location.assign(t.href)
  }

  return { hrefOf, open, go }
}

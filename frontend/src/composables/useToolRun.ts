import { getCurrentInstance, onBeforeUnmount, ref, type Ref } from 'vue'
import type { StoredFile } from '../lib/files'
import { ApiError } from '../lib/http'

/** The state every tool page shares: idle, running (with upload progress), done (with a result) or failed (with a message).
 *  `ephemeral`: delete the results on the server when the page is left or the tool runs again (ID photos, bank data). */
export function useToolRun<T>(ephemeral = false) {
  const state = ref<'idle' | 'running' | 'done' | 'error'>('idle')
  const progress = ref(0)
  const error = ref('')
  const result = ref<T | null>(null) as Ref<T | null>

  let left = false
  function discard() {
    const r = result.value as { files?: StoredFile[]; zip?: StoredFile | null } | null
    if (!ephemeral || !r) return
    for (const f of [...(r.files ?? []), r.zip]) if (f) fetch(`/api/results/${f.id}`, { method: 'DELETE', keepalive: true }).catch(() => {})
  }
  if (ephemeral && getCurrentInstance()) {
    window.addEventListener('pagehide', discard)
    onBeforeUnmount(() => {
      left = true
      window.removeEventListener('pagehide', discard)
      discard()
    })
  }

  async function run(job: (onProgress: (p: number) => void) => Promise<T>): Promise<void> {
    state.value = 'running'
    progress.value = 0
    error.value = ''
    discard()
    result.value = null
    try {
      result.value = await job((p) => (progress.value = p))
      state.value = 'done'
      if (left) discard() // the page was closed while the server was still working
    } catch (e) {
      error.value = e instanceof ApiError ? e.message : 'Terjadi kesalahan yang tidak terduga.'
      state.value = 'error'
    }
  }

  const reset = () => {
    state.value = 'idle'
    result.value = null
    error.value = ''
  }

  return { state, progress, error, result, run, reset }
}

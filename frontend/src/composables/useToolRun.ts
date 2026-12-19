import { ref, type Ref } from 'vue'
import { ApiError } from '../lib/http'

/** The state every tool page shares: idle, running (with upload progress), done (with a result) or failed (with a message). */
export function useToolRun<T>() {
  const state = ref<'idle' | 'running' | 'done' | 'error'>('idle')
  const progress = ref(0)
  const error = ref('')
  const result = ref<T | null>(null) as Ref<T | null>

  async function run(job: (onProgress: (p: number) => void) => Promise<T>): Promise<void> {
    state.value = 'running'
    progress.value = 0
    error.value = ''
    result.value = null
    try {
      result.value = await job((p) => (progress.value = p))
      state.value = 'done'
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

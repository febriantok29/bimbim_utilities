import { ref } from 'vue'
import { ApiError, postForm } from '../lib/http'

export interface PdfSource {
  source: string
  name: string
  sizeLabel: string
  pages: number
}

/** Upload a PDF once; the page tools then work on the returned id and show thumbnails from it. */
export function usePdfSource() {
  const info = ref<PdfSource | null>(null)
  const loading = ref(false)
  const progress = ref(0)
  const error = ref('')

  async function open(file: File, images = false): Promise<void> {
    loading.value = true
    error.value = ''
    info.value = null
    progress.value = 0
    try {
      const form = new FormData()
      form.set('pdf', file)
      if (images) form.set('images', '1') // an image is turned into a one-page PDF
      info.value = await postForm<PdfSource>('/api/pdf/open', form, (p) => (progress.value = p))
    } catch (e) {
      error.value = e instanceof ApiError ? e.message : 'Terjadi kesalahan yang tidak terduga.'
    } finally {
      loading.value = false
    }
  }

  const clear = () => {
    info.value = null
    error.value = ''
  }

  return { info, loading, progress, error, open, clear }
}

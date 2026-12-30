export class ApiError extends Error {
  status: number
  constructor(message: string, status = 0) {
    super(message)
    this.status = status
  }
}

/** POST multipart form data and read the JSON answer. Uses XHR because fetch cannot report upload progress.
 *  Failures become ApiError with a message that is safe to show: the server's `error` field, or a plain fallback. */
export function postForm<T>(url: string, form: FormData, onProgress?: (percent: number) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', url)
    xhr.responseType = 'text'
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress?.(Math.round((e.loaded / e.total) * 100))
    xhr.onerror = () => reject(new ApiError('Tidak bisa menghubungi server. Pastikan aplikasinya masih menyala.'))
    xhr.onload = () => {
      let body: unknown = null
      try {
        body = JSON.parse(xhr.responseText)
      } catch {
        /* not JSON */
      }
      if (xhr.status >= 200 && xhr.status < 300 && body) return resolve(body as T)
      const message = (body as { error?: string } | null)?.error
      reject(new ApiError(message ?? (xhr.status === 413 ? 'File terlalu besar.' : `Server menjawab ${xhr.status}. Coba lagi.`), xhr.status))
    }
    xhr.send(form)
  })
}

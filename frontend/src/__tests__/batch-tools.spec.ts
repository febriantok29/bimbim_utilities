import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as http from '../lib/http'
import EnvelopeLabel from '../tools/EnvelopeLabel.vue'
import Ocr from '../tools/Ocr.vue'
import PdfSections from '../tools/PdfSections.vue'
import PdfToWord from '../tools/PdfToWord.vue'

const mountTool = (c: object) => mount(c, { global: { plugins: [PrimeVue], stubs: { ToolPage: { template: '<div><slot /></div>' } } } })
const file = (name: string, type: string) => new File(['x'], name, { type })
const stored = (name: string) => ({ id: name, name, size: 1, sizeLabel: '1B', mime: 'application/pdf', url: `/r/${name}`, downloadUrl: `/r/${name}?download=1` })

async function pick(w: ReturnType<typeof mount>, files: File[]) {
  const input = w.find('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: files, configurable: true })
  await input.trigger('change')
  await flushPromises()
}
async function submit(w: ReturnType<typeof mount>) {
  await w.find('form').trigger('submit')
  await flushPromises()
}

beforeEach(() => {
  vi.restoreAllMocks()
  setActivePinia(createPinia())
})

describe('batch tools', () => {
  it('OCR: sends the files and language, and shows failures next to the results', async () => {
    const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('a_ocr.pdf')], zip: null, failed: [{ name: 'b.jpg', error: 'rusak' }] })
    const w = mountTool(Ocr)
    await pick(w, [file('a.pdf', 'application/pdf'), file('b.jpg', 'image/jpeg')])
    await submit(w)
    const [url, form] = post.mock.calls[0] as [string, FormData]
    expect([url, form.get('language'), form.getAll('files').length]).toEqual(['/api/pdf/ocr', 'ind+eng', 2])
    expect(w.text()).toContain('b.jpg: rusak')
    expect(w.text()).toContain('a_ocr.pdf')
  })

  it('OCR: says it is still working once the upload is complete', async () => {
    vi.spyOn(http, 'postForm').mockImplementation((_u, _f, onProgress) => {
      onProgress?.(100)
      return new Promise(() => {})
    })
    const w = mountTool(Ocr)
    await pick(w, [file('a.pdf', 'application/pdf')])
    await submit(w)
    expect(w.find('[role=status]').text()).toContain('beberapa menit')
  })

  it('Word: PDF only and no language', async () => {
    const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('a.docx')], zip: null, failed: [] })
    const w = mountTool(PdfToWord)
    await pick(w, [file('a.png', 'image/png')])
    expect(w.text()).toContain('Yang bisa dipakai: File PDF')
    await pick(w, [file('a.pdf', 'application/pdf')])
    await submit(w)
    expect((post.mock.calls[0][1] as FormData).has('language')).toBe(false)
  })

  it('Sections: needs a file and a list', async () => {
    const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('Bab 1.pdf')], zip: stored('z.zip') })
    const w = mountTool(PdfSections)
    await pick(w, [file('a.pdf', 'application/pdf')])
    expect(w.find('button[type=submit]').attributes('disabled')).toBeDefined()
    await w.find('textarea').setValue('Bab 1: 1-2')
    await submit(w)
    expect((post.mock.calls[0][1] as FormData).get('sections')).toBe('Bab 1: 1-2')
  })

  it('Envelope label: loads the presets and sends the size', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => [{ label: 'Amplop Panjang', width: 92, height: 165 }] }))
    const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('l.pdf')], pages: 2 })
    const w = mountTool(EnvelopeLabel)
    await flushPromises()
    expect(w.text()).toContain('Amplop Panjang')
    await w.find('textarea').setValue('Khatib\nBilal')
    await submit(w)
    const form = post.mock.calls[0][1] as FormData
    expect([form.get('width_mm'), form.get('height_mm')]).toEqual(['92', '165'])
    expect(w.text()).toContain('2 label')
    vi.unstubAllGlobals()
  })
})

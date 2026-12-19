import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ResultPanel from '../components/ResultPanel.vue'
import * as http from '../lib/http'
import MarkdownToPdf from '../tools/MarkdownToPdf.vue'
import PdfImagesToPdf from '../tools/PdfImagesToPdf.vue'
import PdfInfo from '../tools/PdfInfo.vue'
import PdfText from '../tools/PdfText.vue'
import PdfToImages from '../tools/PdfToImages.vue'

const stubs = { ToolPage: { template: '<div><slot /></div>' } }
const mountTool = (c: object) => mount(c, { global: { plugins: [PrimeVue], stubs } })
const file = (name: string, type: string) => new File(['x'], name, { type })
const stored = (name: string, mime: string) => ({ id: name, name, size: 1, sizeLabel: '1B', mime, url: `/r/${name}`, downloadUrl: `/r/${name}?download=1` })

async function pick(w: ReturnType<typeof mount>, files: File[]) {
  const input = w.find('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: files, configurable: true })
  await input.trigger('change')
  await flushPromises()
}

beforeEach(() => setActivePinia(createPinia()))

describe('ResultPanel', () => {
  it('shows a thumbnail gallery for several images and a list for other files', () => {
    const imgs = mount(ResultPanel, { props: { files: [stored('a.png', 'image/png'), stored('b.png', 'image/png')] } })
    expect(imgs.findAll('.gallery figure')).toHaveLength(2)
    const pdfs = mount(ResultPanel, { props: { files: [stored('a.pdf', 'application/pdf'), stored('b.pdf', 'application/pdf')] } })
    expect(pdfs.find('.gallery').exists()).toBe(false)
    expect(pdfs.findAll('.result-file')).toHaveLength(2)
  })
})

describe('convert tool pages', () => {
  it('Images to PDF: sends the images in list order and the optional size limit', async () => {
    const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('x.pdf', 'application/pdf')], pages: 2, warning: null })
    const w = mountTool(PdfImagesToPdf)
    await pick(w, [file('a.png', 'image/png'), file('b.jpg', 'image/jpeg')])
    await w.find('form').trigger('submit')
    await flushPromises()
    const [url, form] = post.mock.calls[0] as [string, FormData]
    expect(url).toBe('/api/pdf/images-to-pdf')
    expect((form.getAll('images') as File[]).map((f) => f.name)).toEqual(['a.png', 'b.jpg'])
    expect(form.has('max_kb')).toBe(false)
    expect(w.text()).toContain('2 gambar menjadi 2 halaman')
  })

  it('Images to PDF: refuses a non-image', async () => {
    const w = mountTool(PdfImagesToPdf)
    await pick(w, [file('a.pdf', 'application/pdf')])
    expect(w.text()).toContain('Hanya file gambar')
    expect(w.find('button[type=submit]').attributes('disabled')).toBeDefined()
  })

  it('PDF to images: sends format and dpi', async () => {
    const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('p1.png', 'image/png'), stored('p2.png', 'image/png')], zip: stored('z.zip', 'application/zip') })
    const w = mountTool(PdfToImages)
    await pick(w, [file('a.pdf', 'application/pdf')])
    await w.find('form').trigger('submit')
    await flushPromises()
    const form = post.mock.calls[0][1] as FormData
    expect([form.get('fmt'), form.get('dpi')]).toEqual(['PNG', '150'])
    expect(w.findAll('.gallery figure')).toHaveLength(2)
  })

  it('Text: shows the text, and a hint when the PDF has none', async () => {
    const post = vi.spyOn(http, 'postForm').mockResolvedValueOnce({ files: [stored('a.txt', 'text/plain')], text: 'Halo dunia', truncated: false, empty: false })
    const w = mountTool(PdfText)
    await pick(w, [file('a.pdf', 'application/pdf')])
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.find('.text-preview').text()).toBe('Halo dunia')
    post.mockResolvedValueOnce({ files: [], text: '', truncated: false, empty: true })
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.text()).toContain('hasil scan')
    expect(w.find('.text-preview').exists()).toBe(false)
  })

  it('Info: loads as soon as a file is chosen and shows "Tidak ada" for empty fields', async () => {
    vi.spyOn(http, 'postForm').mockResolvedValue({ name: 'a.pdf', sizeLabel: '2KB', pages: 3, title: 'Laporan', author: '', subject: '', creator: '', producer: 'MuPDF', created: '2024-01-31 09:30', modified: '', pageSizes: [{ widthMm: 210, heightMm: 297, count: 3 }] })
    const w = mountTool(PdfInfo)
    await pick(w, [file('a.pdf', 'application/pdf')])
    const text = w.find('.info-list').text()
    expect(text).toContain('Laporan')
    expect(text).toContain('210 × 297 mm')
    expect(text).toContain('Tidak ada')
    expect(w.find('button[type=submit]').exists()).toBe(false)
  })

  it('Markdown: needs text or a file, and sends both', async () => {
    const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('m.pdf', 'application/pdf')] })
    const w = mountTool(MarkdownToPdf)
    expect(w.find('button[type=submit]').attributes('disabled')).toBeDefined()
    await w.find('textarea').setValue('# Halo')
    expect(w.find('button[type=submit]').attributes('disabled')).toBeUndefined()
    await pick(w, [file('b.md', 'text/markdown')])
    await w.find('form').trigger('submit')
    await flushPromises()
    const form = post.mock.calls[0][1] as FormData
    expect([form.get('text'), (form.getAll('files') as File[])[0].name]).toEqual(['# Halo', 'b.md'])
  })
})

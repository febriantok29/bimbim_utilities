import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, expect, it, vi } from 'vitest'
import { findDriveLinks } from '../lib/drive'
import * as http from '../lib/http'
import CsvMerge from '../tools/CsvMerge.vue'
import DriveDownload from '../tools/DriveDownload.vue'
import QrCode from '../tools/QrCode.vue'
import TextToSheet from '../tools/TextToSheet.vue'
import VideoConvert from '../tools/VideoConvert.vue'

const mountTool = (c: object) => mount(c, { attachTo: document.body, global: { plugins: [PrimeVue], stubs: { ToolPage: { template: '<div><slot /></div>' } } } })
const stored = (id: string, mime = 'text/csv') => ({ id, name: `${id}.csv`, size: 1, sizeLabel: '1B', mime, url: `/r/${id}`, downloadUrl: `/r/${id}?download=1` })
const A = 'https://drive.google.com/file/d/aaaaaaaaaaa/view'

async function pick(w: ReturnType<typeof mount>, files: File[]) {
  const input = w.find('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: files, configurable: true })
  await input.trigger('change')
  await flushPromises()
}
async function send(w: ReturnType<typeof mount>, post: { mock: { calls: unknown[][] } }) {
  await w.find('form').trigger('submit')
  await flushPromises()
  const [url, form] = post.mock.calls[post.mock.calls.length - 1] as [string, FormData]
  return { url, ...Object.fromEntries([...form.entries()].filter(([, v]) => typeof v === 'string')) } as Record<string, string>
}

beforeEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
  setActivePinia(createPinia())
})

it('Video sends the format and plays the result', async () => {
  const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('v', 'video/mp4')], zip: null, failed: [] })
  const w = mountTool(VideoConvert)
  await pick(w, [new File(['x'], 'a.mkv')])
  expect(await send(w, post)).toMatchObject({ url: '/api/data/video', target: 'mp4' })
  expect(w.find('video').attributes('src')).toBe('/r/v')
})

it('CSV shows the preview and the skipped file, and deletes the result when the page is left', async () => {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true })
  vi.stubGlobal('fetch', fetchMock)
  const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('c')], failed: [{ name: 'lain.csv', error: 'Bukan format' }], columns: ['Tanggal'], rows: [['01/01/2026']], total: 60 })
  const w = mountTool(CsvMerge)
  await pick(w, [new File(['x'], 'a.csv', { type: 'text/csv' })])
  await send(w, post)
  for (const part of ['lain.csv: Bukan format', '60 transaksi', '1 baris pertama']) expect(w.text()).toContain(part)
  expect(w.find('td').text()).toBe('01/01/2026')
  w.unmount()
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(['/api/results/c'])
})

it('deletes a result that arrives after the page was left', async () => {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true })
  vi.stubGlobal('fetch', fetchMock)
  let finish = (_: unknown) => {}
  vi.spyOn(http, 'postForm').mockReturnValue(new Promise((r) => (finish = r)) as never)
  const w = mountTool(TextToSheet)
  await w.find('textarea').setValue('x')
  await w.find('form').trigger('submit')
  w.unmount()
  finish({ files: [stored('late')], problems: [], columns: [], rows: [], total: 0 })
  await flushPromises()
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(['/api/results/late'])
})

it('Text lists what needs checking', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true }))
  const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('x'), stored('y')], problems: ['5 Foo 2026: tanggal tidak dikenal.'], columns: ['Tanggal'], rows: [['2026-01-01']], total: 1 })
  const w = mountTool(TextToSheet)
  await w.find('textarea').setValue('teks')
  expect((await send(w, post)).text).toBe('teks')
  expect(w.text()).toContain('5 Foo 2026')
})

it('QR offers the colour choice only with a logo', async () => {
  const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('q', 'image/png')], zip: null })
  const w = mountTool(QrCode)
  await w.find('textarea').setValue('halo')
  expect(w.find('input[type=checkbox]').exists()).toBe(false)
  await pick(w, [new File(['x'], 'logo.svg', { type: 'image/svg+xml' })])
  await w.find('input[type=checkbox]').setValue(false)
  expect(await send(w, post)).toMatchObject({ text: 'halo', color: '0' })
})

it('finds Drive links behind cells, wrapped by Google and written out, once each', () => {
  const html = `<td><a href="${A}">Bukti 1</a></td><td><a href="https://www.google.com/url?q=${encodeURIComponent('https://drive.google.com/open?id=bbbbbbbbbbb')}&sa=D">Bukti 2</a></td><a href="https://example.com">x</a><a href="https://drive.google.com.evil.example/file/d/aaaaaaaaaaa">y</a>`
  expect(findDriveLinks(html, `lihat ${A} ya`)).toEqual([{ url: A, label: 'Bukti 1' }, { url: 'https://drive.google.com/open?id=bbbbbbbbbbb', label: 'Bukti 2' }])
})

it('Drive puts the links of pasted cells in the box and sends only those', async () => {
  const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('d')], zip: null, failed: [] })
  const w = mountTool(DriveDownload)
  await w.find('textarea').trigger('paste', { clipboardData: { getData: (t: string) => (t === 'text/html' ? `<td>rahasia</td><td><a href="${A}">Bukti 1</a></td>` : 'rahasia\tBukti 1') } })
  expect(w.text()).toContain('1 link Drive ditemukan')
  expect(JSON.parse((await send(w, post)).links)).toEqual([{ url: A, label: 'Bukti 1' }])
})

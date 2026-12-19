import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useToolRun } from '../composables/useToolRun'
import { formatBytes, matchesAccept } from '../lib/files'
import { formatRanges, parseRanges } from '../lib/pages'
import { ApiError } from '../lib/http'
import * as http from '../lib/http'
import PdfCompress from '../tools/PdfCompress.vue'
import { categories, sample } from './helpers'
import { useTools } from '../stores/tools'

describe('files', () => {
  const pdf = { name: 'Scan.PDF', type: 'application/pdf' }
  it('matches by extension, mime and wildcard', () => {
    expect(matchesAccept(pdf, '.pdf')).toBe(true)
    expect(matchesAccept({ name: 'x', type: 'application/pdf' }, 'application/pdf')).toBe(true)
    expect(matchesAccept({ name: 'a.png', type: 'image/png' }, 'image/*')).toBe(true)
    expect(matchesAccept({ name: 'a.png', type: 'image/png' }, '.pdf,application/pdf')).toBe(false)
    expect(matchesAccept(pdf, '')).toBe(true)
  })
  it('formats sizes', () => {
    expect([formatBytes(500), formatBytes(2048), formatBytes(5 * 1024 * 1024)]).toEqual(['500 B', '2.0 KB', '5.0 MB'])
  })
})

describe('useToolRun', () => {
  it('goes idle -> running -> done and keeps the result', async () => {
    const r = useToolRun<number>()
    const p = r.run(async (progress) => (progress(40), 7))
    expect(r.state.value).toBe('running')
    await p
    expect([r.state.value, r.result.value]).toEqual(['done', 7])
  })
  it('shows an ApiError message as is, and hides unexpected errors', async () => {
    const r = useToolRun<number>()
    await r.run(async () => { throw new ApiError('Pilih file PDF.') })
    expect([r.state.value, r.error.value]).toEqual(['error', 'Pilih file PDF.'])
    await r.run(async () => { throw new TypeError('x is undefined') })
    expect(r.error.value).toBe('Terjadi kesalahan yang tidak terduga.')
  })
})

describe('PdfCompress page', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    useTools().tools = sample
    useTools().categories = categories
  })

  const mountIt = () => mount(PdfCompress, { global: { plugins: [PrimeVue], stubs: { ToolPage: { template: '<div><slot /></div>' } } } })

  it('submits the chosen file and options, then shows the saving', async () => {
    const spy = vi.spyOn(http, 'postForm').mockResolvedValue({
      files: [{ id: 'abc', name: 'a.pdf', size: 10, sizeLabel: '10B', mime: 'application/pdf', url: '/api/results/abc', downloadUrl: '/api/results/abc?download=1' }],
      beforeLabel: '2MB', afterLabel: '500KB', saved: 76, unchanged: false, warning: null,
    })
    const w = mountIt()
    const file = new File(['%PDF'], 'scan.pdf', { type: 'application/pdf' })
    const input = w.find('input[type=file]')
    Object.defineProperty(input.element, 'files', { value: [file] })
    await input.trigger('change')
    await w.find('form').trigger('submit')
    await flushPromises()
    const [url, form] = spy.mock.calls[0] as [string, FormData]
    expect(url).toBe('/api/pdf/compress')
    expect([form.get('mode'), form.get('max_value'), form.get('max_unit')]).toEqual(['max', '2', 'MB'])
    expect((form.get('pdf') as File).name).toBe('scan.pdf')
    expect(w.text()).toContain('hemat 76%')
    expect(w.find('a[download]').attributes('href')).toBe('/api/results/abc?download=1')
  })

  it('rejects a non-PDF and does not enable submit', async () => {
    const w = mountIt()
    const input = w.find('input[type=file]')
    Object.defineProperty(input.element, 'files', { value: [new File(['x'], 'a.png', { type: 'image/png' })] })
    await input.trigger('change')
    expect(w.text()).toContain('Hanya file PDF')
    expect(w.find('button[type=submit]').attributes('disabled')).toBeDefined()
  })

  it('shows the server error', async () => {
    vi.spyOn(http, 'postForm').mockRejectedValue(new ApiError('File ini bukan PDF yang bisa dibaca.'))
    const w = mountIt()
    const input = w.find('input[type=file]')
    Object.defineProperty(input.element, 'files', { value: [new File(['x'], 'a.pdf', { type: 'application/pdf' })] })
    await input.trigger('change')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.find('[role=alert]').text()).toContain('bukan PDF')
  })
})


describe('pages', () => {
  it('parses ranges into sorted unique pages', () => {
    expect(parseRanges('5, 1-3 3', 9)).toEqual({ pages: [1, 2, 3, 5], error: '' })
    expect(parseRanges('', 9).pages).toEqual([])
  })
  it('explains what is wrong', () => {
    expect(parseRanges('a', 9).error).toContain('bukan nomor halaman')
    expect(parseRanges('4-2', 9).error).toContain('terbalik')
    expect(parseRanges('0', 9).error).toContain('antara 1 dan 9')
    expect(parseRanges('10', 9).error).toContain('antara 1 dan 9')
  })
  it('formats pages back into ranges', () => {
    expect(formatRanges([5, 1, 2, 3, 7, 8])).toBe('1-3, 5, 7-8')
    expect(formatRanges([])).toBe('')
  })
})

import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as background from '../lib/background'
import * as http from '../lib/http'
import ImageCompress from '../tools/ImageCompress.vue'
import ImageConvert from '../tools/ImageConvert.vue'
import RemoveBackground from '../tools/RemoveBackground.vue'
import Watermark from '../tools/Watermark.vue'

const mountTool = (c: object) => mount(c, { attachTo: document.body, global: { plugins: [PrimeVue], stubs: { ToolPage: { template: '<div><slot /></div>' } } } })
const png = (name: string) => new File(['x'], name, { type: 'image/png' })
const stored = (id: string, mime = 'image/png') => ({ id, name: `${id}.png`, size: 1, sizeLabel: '1B', mime, url: `/r/${id}`, downloadUrl: `/r/${id}?download=1` })
const batch = (extra = {}) => ({ files: [stored('a')], zip: null, failed: [], ...extra })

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
  document.body.innerHTML = ''
  setActivePinia(createPinia())
})

describe('replaceColor', () => {
  const px = (...v: number[]) => new Uint8ClampedArray(v)
  it('matches up to and including the tolerance on every channel', () => {
    const data = px(110, 90, 100, 255, 111, 100, 100, 255, 100, 100, 100, 7)
    expect([...background.replaceColor(data, [100, 100, 100], [1, 2, 3], 10)]).toEqual([1, 2, 3, 255, 111, 100, 100, 255, 1, 2, 3, 7])
    expect([...background.replaceColor(data, [100, 100, 100], null, 10)]).toEqual([110, 90, 100, 0, 111, 100, 100, 255, 100, 100, 100, 0])
    expect(data[0]).toBe(110) // the original stays, so another colour can be tried
  })
  it('reads a pixel as hex', () => {
    expect(background.pixelHex({ width: 2, height: 1, data: px(0, 0, 0, 255, 255, 10, 0, 255) } as unknown as ImageData, 1, 0)).toBe('#ff0a00')
  })
})

it('Convert sends the format and no compress options; Compress adds them and shows the saving', async () => {
  const post = vi.spyOn(http, 'postForm').mockResolvedValue(batch({ beforeLabel: '4MB', afterLabel: '900KB', warning: 'Belum sampai 200KB' }))
  let w = mountTool(ImageConvert)
  await pick(w, [png('a.png')])
  expect(await send(w, post)).toEqual({ url: '/api/image/convert', target: 'jpg', filename: '' })
  w = mountTool(ImageCompress)
  await pick(w, [png('a.png')])
  expect(await send(w, post)).toMatchObject({ target: 'keep', quality: '80' })
  expect(w.text()).toContain('Dari 4MB menjadi 900KB')
  expect(w.text()).toContain('Belum sampai 200KB')
})

it('Watermark inserts a variable at the cursor and deletes its results when the page is left', async () => {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => [{ token: '{date}', label: 'tanggal', example: '1 Jan' }] })
  vi.stubGlobal('fetch', fetchMock)
  const post = vi.spyOn(http, 'postForm').mockResolvedValue(batch({ zip: stored('z') }))
  const w = mountTool(Watermark)
  await flushPromises()
  await pick(w, [png('ktp.png')])
  expect(w.find('button[type=submit]').attributes('disabled')).toBeDefined()
  const area = w.find('textarea')
  await area.setValue('Untuk BANK')
  ;(area.element as HTMLTextAreaElement).setSelectionRange(6, 10)
  await w.find('.chip').trigger('click')
  await flushPromises()
  expect(await send(w, post)).toMatchObject({ text: 'Untuk {date}', layout: 'tiled', size: '5', opacity: '45' })
  fetchMock.mockClear()
  w.unmount()
  expect(fetchMock.mock.calls.map(([url, o]) => `${o.method} ${url}`)).toEqual(['DELETE /api/results/a', 'DELETE /api/results/z'])
  vi.unstubAllGlobals()
})

it('Remove background starts from the top-left colour and sends an empty target for transparent', async () => {
  vi.spyOn(background, 'loadPixels').mockResolvedValue({ width: 1, height: 1, data: new Uint8ClampedArray([1, 2, 3, 255]) } as unknown as ImageData)
  const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [stored('a')] })
  const w = mountTool(RemoveBackground)
  await pick(w, [png('a.png')])
  expect(await send(w, post)).toMatchObject({ source: '#010203', target: '#ffffff', tolerance: '30', format: 'png' })
  await w.find('input[type=checkbox]').setValue(true)
  expect((await send(w, post)).target).toBe('')
})

it('Remove background says when the browser cannot open the image', async () => {
  vi.spyOn(background, 'loadPixels').mockRejectedValue(new Error('x'))
  const w = mountTool(RemoveBackground)
  await pick(w, [png('a.png')])
  expect(w.text()).toContain('tidak bisa dibuka')
})

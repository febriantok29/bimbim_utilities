import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, expect, it, vi } from 'vitest'
import * as http from '../lib/http'
import PdfArrange from '../tools/PdfArrange.vue'

const file = (name: string) => new File(['x'], name, { type: 'application/pdf' })
const opened = (source: string, pages: number) => ({ source, name: 'a.pdf', sizeLabel: '1KB', pages })
const done = { files: [], zip: null, pages: 1, warning: null }

async function setup() {
  const post = vi.spyOn(http, 'postForm').mockResolvedValueOnce(opened('src1', 3))
  const w = mount(PdfArrange, { global: { plugins: [PrimeVue], stubs: { ToolPage: { template: '<div><slot /></div>' }, VueDraggable: { template: '<div><slot /></div>', props: ['modelValue'], emits: ['update:modelValue'], name: 'VueDraggable' } } } })
  const pick = async (selector: string, files: File[]) => {
    const input = w.find(selector)
    Object.defineProperty(input.element, 'files', { value: files, configurable: true })
    await input.trigger('change')
    await flushPromises()
  }
  const press = (label: string) => w.find(`[aria-label="${label}"]`).trigger('click')
  const button = (text: string) => w.findAll('button').find((b) => b.text() === text)!
  const save = async () => {
    await w.find('form').trigger('submit')
    await flushPromises()
    const form = post.mock.calls[post.mock.calls.length - 1][1] as FormData
    return { layout: JSON.parse(String(form.get('layout'))), cuts: JSON.parse(String(form.get('cuts'))), sources: JSON.parse(String(form.get('sources'))) }
  }
  await pick('input[type=file]', [file('a.pdf')])
  return { w, post, pick, press, button, save }
}
const pages = (layout: { page?: number }[]) => layout.map((t) => t.page ?? 'blank')

beforeEach(() => {
  vi.restoreAllMocks()
  setActivePinia(createPinia())
})

it('moves, rotates, duplicates, cuts and deletes pages', async () => {
  const { post, press, save } = await setup()
  await press('Geser halaman 3 ke kiri') // 1 3 2
  await press('Putar halaman 2')
  await press('Gandakan halaman 1') // 1 1 3 2
  await press('Hapus halaman 4') // 1 1 3
  await press('Mulai file baru dari halaman 3')
  post.mockResolvedValueOnce(done)
  const sent = await save()
  expect(pages(sent.layout)).toEqual([1, 1, 3])
  expect(sent.layout[2].rot).toBe(90)
  expect(sent.cuts).toEqual([2])
})

it('undoes one step at a time, including a drag, and can go back to the start', async () => {
  const { w, post, press, button, save } = await setup()
  await press('Hapus halaman 1')
  const drag = w.findComponent({ name: 'VueDraggable' })
  drag.vm.$emit('update:modelValue', [...drag.props('modelValue')].reverse()) // 3 2
  await flushPromises()
  await button('Urungkan').trigger('click') // 2 3
  post.mockResolvedValueOnce(done)
  expect(pages((await save()).layout)).toEqual([2, 3])
  await button('Kembalikan awal').trigger('click')
  post.mockResolvedValueOnce(done)
  expect(pages((await save()).layout)).toEqual([1, 2, 3])
})

it('inserts a blank page and another file after the selected page', async () => {
  const { post, pick, press, button, save } = await setup()
  await press('Pilih halaman 1')
  await button('Tambah halaman kosong').trigger('click')
  post.mockResolvedValueOnce(opened('src2', 2))
  await pick('input[name=add]', [file('b.pdf')])
  post.mockResolvedValueOnce(done)
  const sent = await save()
  expect(sent.layout.map((t: { src?: number; page?: number }) => (t.page ? `${t.src}:${t.page}` : 'blank'))).toEqual(['0:1', 'blank', '1:1', '1:2', '0:2', '0:3'])
  expect(sent.sources).toEqual(['src1', 'src2'])
})

it('uploads the file again when the server no longer has it', async () => {
  const { w, post, save } = await setup()
  post.mockRejectedValueOnce(new http.ApiError('kedaluwarsa', 410)).mockResolvedValueOnce(opened('fresh', 3)).mockResolvedValueOnce(done)
  expect((await save()).sources).toEqual(['fresh'])
  expect(w.find('[role=alert]').exists()).toBe(false)
})

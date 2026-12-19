import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import PageGrid from '../components/PageGrid.vue'
import * as http from '../lib/http'
import PdfDelete from '../tools/PdfDelete.vue'
import PdfRotate from '../tools/PdfRotate.vue'
import PdfMerge from '../tools/PdfMerge.vue'

const stubs = { ToolPage: { template: '<div><slot /></div>' } }
const file = (name: string, type = 'application/pdf') => new File(['x'], name, { type })

async function pick(w: ReturnType<typeof mount>, files: File[]) {
  const input = w.find('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: files, configurable: true })
  await input.trigger('change')
  await flushPromises()
}

beforeEach(() => setActivePinia(createPinia()))

describe('PageGrid', () => {
  const mountGrid = (props: Record<string, unknown>) => mount(PageGrid, { props: { source: 'abc', pageCount: 6, ...props } as never })

  it('toggles pages and selects a range with shift', async () => {
    const w = mountGrid({ mode: 'select', selected: [], 'onUpdate:selected': (v: number[]) => w.setProps({ selected: v }) })
    const cards = w.findAll('.page-card')
    await cards[1].trigger('click')
    await cards[4].trigger('click', { shiftKey: true })
    expect(w.props('selected')).toEqual([2, 3, 4, 5])
    await cards[2].trigger('click')
    expect(w.props('selected')).toEqual([2, 4, 5])
  })

  it('rotates by 90 on each click and wraps at 360', async () => {
    const w = mountGrid({ mode: 'rotate', rotations: {}, 'onUpdate:rotations': (v: Record<number, number>) => w.setProps({ rotations: v }) })
    const card = w.findAll('.page-card')[2]
    for (let i = 0; i < 3; i++) await card.trigger('click')
    expect(w.props('rotations')).toEqual({ 3: 270 })
    await card.trigger('click')
    expect(w.props('rotations')).toEqual({ 3: 0 })
  })
})

describe('page tool flow', () => {
  const mountTool = (c: object) => mount(c, { global: { plugins: [PrimeVue], stubs } })

  it('Delete: opens the file, sends the selected pages, and will not delete every page', async () => {
    const post = vi.spyOn(http, 'postForm')
    post.mockResolvedValueOnce({ source: 'src1', name: 'a.pdf', sizeLabel: '1KB', pages: 3 })
    const w = mountTool(PdfDelete)
    await pick(w, [file('a.pdf')])
    expect(w.findAll('.page-card')).toHaveLength(3)

    await w.findAll('.page-card')[0].trigger('click')
    await w.findAll('.page-card')[1].trigger('click')
    post.mockResolvedValueOnce({ files: [{ id: 'r1', name: 'a_dihapus.pdf', size: 1, sizeLabel: '1KB', mime: 'application/pdf', url: '/u', downloadUrl: '/d' }] })
    await w.find('form').trigger('submit')
    await flushPromises()
    const [url, form] = post.mock.calls[1] as [string, FormData]
    expect([url, form.get('source'), form.get('pages')]).toEqual(['/api/pdf/delete', 'src1', '[1,2]'])
    expect(w.text()).toContain('a_dihapus.pdf')

    await w.findAll('.page-card')[2].trigger('click')
    expect(w.text()).toContain('Tidak bisa menghapus semua halaman')
    expect(w.find('button[type=submit]').attributes('disabled')).toBeDefined()
  })

  it('Rotate: sends only the turned pages', async () => {
    const post = vi.spyOn(http, 'postForm')
    post.mockResolvedValueOnce({ source: 'src2', name: 'b.pdf', sizeLabel: '1KB', pages: 2 })
    const w = mountTool(PdfRotate)
    await pick(w, [file('b.pdf')])
    expect(w.find('button[type=submit]').attributes('disabled')).toBeDefined()
    await w.findAll('.page-card')[1].trigger('click')
    post.mockResolvedValueOnce({ files: [] })
    await w.find('form').trigger('submit')
    await flushPromises()
    const form = post.mock.calls[1][1] as FormData
    expect(form.get('rotations')).toBe('{"2":90}')
  })

  it('Merge: needs two files and keeps the list order', async () => {
    const post = vi.spyOn(http, 'postForm').mockResolvedValue({ files: [] })
    const w = mountTool(PdfMerge)
    await pick(w, [file('one.pdf')])
    expect(w.find('button[type=submit]').attributes('disabled')).toBeDefined()
    await pick(w, [file('two.png', 'image/png')])
    const names = () => w.findAll('.file-list .file-name').map((e) => e.text())
    expect(names()).toEqual(['one.pdf', 'two.png'])
    await w.find('button[aria-label="Naikkan two.png"]').trigger('click')
    expect(names()).toEqual(['two.png', 'one.pdf'])
    await w.find('form').trigger('submit')
    await flushPromises()
    const form = post.mock.calls[0][1] as FormData
    expect((form.getAll('files') as File[]).map((f) => f.name)).toEqual(['two.png', 'one.pdf'])
    expect(form.get('output')).toBe('pdf')
  })
})

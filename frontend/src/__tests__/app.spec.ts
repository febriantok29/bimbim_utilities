import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import { beforeEach, expect, it, vi } from 'vitest'
import App from '../App.vue'
import { router } from '../router'
import { categories, sample } from './helpers'

beforeEach(() => {
  localStorage.clear()
  window.scrollTo = () => {}
  vi.stubGlobal('matchMedia', (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }))
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => ({ categories, tools: sample }) })))
})

it('shows the dashboard with the tools from /api/tools', async () => {
  router.push('/')
  await router.isReady()
  const w = mount(App, { global: { plugins: [createPinia(), router, [PrimeVue, { theme: 'none' }], ToastService], directives: { tooltip: {} } }, attachTo: document.body })
  await flushPromises()
  expect(fetch).toHaveBeenCalledWith('/api/tools')
  expect(w.text()).toContain('Kompres PDF')
  expect(w.text()).toContain('4 tool dalam 2 kelompok')
  w.unmount()
})

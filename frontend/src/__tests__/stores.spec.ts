import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import { exportBackup, importBackup } from '../lib/backup'
import { reconcileWidgets, useDashboard } from '../stores/dashboard'
import { useMenu } from '../stores/menu'
import { useSettings } from '../stores/settings'
import { MAX_RECENT, useTools } from '../stores/tools'
import { categories, sample } from './helpers'

beforeEach(() => {
  localStorage.clear()
  setActivePinia(createPinia())
})

describe('settings', () => {
  it('ignores invalid saved values', () => {
    localStorage.setItem('bimbim.ui.settings', JSON.stringify({ mode: 'neon', accent: 'red', density: 'huge' }))
    setActivePinia(createPinia())
    const s = useSettings()
    expect([s.mode, s.accent, s.density]).toEqual(['system', '#C2703A', 'normal'])
  })
  it('restore keeps current values for bad fields', () => {
    const s = useSettings()
    s.restore({ mode: 'dark', accent: 'nope', density: 'compact' })
    expect([s.mode, s.accent, s.density]).toEqual(['dark', '#C2703A', 'compact'])
    expect(s.restore(null)).toBe(false)
  })
})

describe('tools store', () => {
  it('reads favorites and recents written by the old pages', () => {
    localStorage.setItem('bimbim.fav', JSON.stringify(['compress']))
    localStorage.setItem('bimbim.recent', JSON.stringify(['merge', 7]))
    setActivePinia(createPinia())
    const t = useTools()
    expect(t.favorites).toEqual(['compress'])
    expect(t.recents).toEqual(['merge'])
  })
  it('touch moves a tool to the front and caps the list', async () => {
    const t = useTools()
    await t.load(async () => ({ categories, tools: sample }))
    for (let i = 0; i < MAX_RECENT + 3; i++) t.touch(`k${i}`)
    t.touch('k5')
    expect(t.recents[0]).toBe('k5')
    expect(t.recents).toHaveLength(MAX_RECENT)
  })
  it('toggleFavorite writes straight to localStorage', () => {
    const t = useTools()
    t.toggleFavorite('merge')
    expect(JSON.parse(localStorage.getItem('bimbim.fav')!)).toEqual(['merge'])
    t.toggleFavorite('merge')
    expect(t.favorites).toEqual([])
  })
  it('reports a load failure', async () => {
    const t = useTools()
    await t.load(async () => { throw new Error('boom') })
    expect([t.status, t.error]).toEqual(['error', 'boom'])
  })
})

describe('menu', () => {
  it('builds one group per category, then drops removed tools and adds new ones', () => {
    const m = useMenu()
    m.reconcile(sample, categories)
    expect(m.groups.map((g) => g.id)).toEqual(['pdf', 'gambar'])
    expect(m.groups[0].tools).toEqual(['compress', 'merge', 'brew'])
    m.reconcile(sample.filter((t) => t.key !== 'merge').concat({ ...sample[0], key: 'fresh', category: 'gambar' }), categories)
    expect(m.groups[0].tools).toEqual(['compress', 'brew'])
    expect(m.groups[1].tools).toEqual(['convert', 'fresh'])
  })
  it('keeps a custom layout and tools moved between groups', () => {
    const m = useMenu()
    m.reconcile(sample, categories)
    m.addGroup('Favoritku')
    const mine = m.groups[m.groups.length - 1]
    m.groups[0].tools = m.groups[0].tools.filter((k) => k !== 'merge')
    mine.tools = ['merge']
    m.reconcile(sample, categories)
    expect(m.groups.find((g) => g.id === mine.id)!.tools).toEqual(['merge'])
    expect(m.groups[0].tools).not.toContain('merge')
  })
  it('hides tools and drops empty groups outside edit mode', () => {
    const m = useMenu()
    m.reconcile(sample, categories)
    m.toggleHidden('convert')
    expect(m.visibleGroups.map((g) => g.id)).toEqual(['pdf'])
    m.editing = true
    expect(m.visibleGroups.map((g) => g.id)).toEqual(['pdf', 'gambar'])
  })
  it('deleting a custom group sends its tools home; built-in groups cannot be deleted', () => {
    const m = useMenu()
    m.reconcile(sample, categories)
    m.addGroup('X')
    const g = m.groups[m.groups.length - 1]
    g.tools = ['merge']
    m.groups[0].tools = m.groups[0].tools.filter((k) => k !== 'merge')
    m.removeGroup(g.id)
    expect(m.groups[0].tools).toContain('merge')
    m.removeGroup('pdf')
    expect(m.groups.some((x) => x.id === 'pdf')).toBe(true)
  })
})

describe('dashboard', () => {
  it('adds missing widgets and drops unknown ones', () => {
    expect(reconcileWidgets([{ id: 'recent', visible: false }, { id: 'bogus', visible: true }]).map((w) => [w.id, w.visible])).toEqual([['recent', false], ['favorites', true], ['groups', true]])
    expect(reconcileWidgets('junk')).toHaveLength(3)
  })
  it('reset restores the default order', () => {
    const d = useDashboard()
    d.widgets = [d.widgets[2], d.widgets[0], d.widgets[1]]
    d.reset()
    expect(d.widgets.map((w) => w.id)).toEqual(['favorites', 'recent', 'groups'])
  })
})

describe('backup', () => {
  it('round-trips settings, menu, dashboard and favorites', () => {
    const s = useSettings(); const t = useTools(); const m = useMenu(); const d = useDashboard()
    m.reconcile(sample, categories)
    s.accent = '#3B7BE0'; s.density = 'roomy'
    t.toggleFavorite('merge'); m.toggleHidden('convert'); d.widgets[0].visible = false
    const text = exportBackup()
    s.reset(); t.favorites = []; m.reset(); d.reset()
    expect(importBackup(text)).toBeNull()
    expect([s.accent, s.density, t.favorites, m.hidden, d.widgets[0].visible]).toEqual(['#3B7BE0', 'roomy', ['merge'], ['convert'], false])
  })
  it('rejects files that are not a backup, without changing anything', () => {
    const s = useSettings()
    expect(importBackup('not json')).toMatch(/JSON/)
    expect(importBackup(JSON.stringify({ app: 'other' }))).toMatch(/bukan cadangan/)
    expect(importBackup(JSON.stringify({ app: 'bimbim-utilities', version: 99 }))).toMatch(/Versi/)
    expect(s.mode).toBe('system')
  })
})

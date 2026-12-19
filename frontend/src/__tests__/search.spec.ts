import { describe, expect, it } from 'vitest'
import { searchTools } from '../lib/search'
import { categories, sample } from './helpers'

describe('searchTools', () => {
  it('returns everything for an empty query', () => expect(searchTools(sample, '  ')).toHaveLength(sample.length))
  it('matches the title, case-insensitively', () => expect(searchTools(sample, 'KOMPRES').map((t) => t.key)).toEqual(['compress']))
  it('matches keywords and the category title', () => {
    expect(searchTools(sample, 'perkecil').map((t) => t.key)).toEqual(['compress'])
    expect(searchTools(sample, 'gambar', categories).map((t) => t.key)).toEqual(['convert'])
  })
  it('needs every word to match', () => {
    expect(searchTools(sample, 'pdf gabung').map((t) => t.key)).toEqual(['merge'])
    expect(searchTools(sample, 'gabung zzz')).toEqual([])
  })
  it('ranks a title hit above a description hit', () => {
    const tools = [{ ...sample[0], key: 'a', title: 'Zeta', desc: 'gabung' }, sample[1]]
    expect(searchTools(tools, 'gabung')[0].key).toBe('merge')
  })
})

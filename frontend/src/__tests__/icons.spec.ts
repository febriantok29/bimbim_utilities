import { describe, expect, it } from 'vitest'
import { ICONS, iconFor } from '../lib/icons'

// icon names used in registry.py on main; add new ones here when the registry gains an icon
const REGISTRY_ICONS = ['compress', 'csv', 'drive', 'extract', 'film', 'image', 'images-to-pdf', 'info', 'label', 'layers', 'merge', 'pdf', 'pdf-to-images', 'qr', 'refresh', 'rotate', 'sheet', 'split', 'stamp', 'text', 'trash', 'upload']

describe('icons', () => {
  it.each(REGISTRY_ICONS)('has a mapping for %s', (name) => expect(ICONS[name]).toBeDefined())
  it('falls back for unknown names', () => expect(iconFor('nope').component).toBeDefined())
})

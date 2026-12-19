import type { Component } from 'vue'

/** Tool key (registry.py) -> its page in this UI. A key must also be in SPA_TOOLS in api.py, so menus link to it. */
export const toolPages: Record<string, () => Promise<{ default: Component }>> = {
  'pdf-compress': () => import('./PdfCompress.vue'),
  'pdf-merge': () => import('./PdfMerge.vue'),
  'pdf-split': () => import('./PdfSplit.vue'),
  'pdf-extract': () => import('./PdfExtract.vue'),
  'pdf-rotate': () => import('./PdfRotate.vue'),
  'pdf-delete': () => import('./PdfDelete.vue'),
}

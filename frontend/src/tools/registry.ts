import type { Component } from 'vue'

/** Tool key (registry.py) -> its page in this UI. A key must also be in SPA_TOOLS in api.py, so menus link to it. */
export const toolPages: Record<string, () => Promise<{ default: Component }>> = {
  'pdf-compress': () => import('./PdfCompress.vue'),
  'pdf-merge': () => import('./PdfMerge.vue'),
  'pdf-split': () => import('./PdfSplit.vue'),
  'pdf-extract': () => import('./PdfExtract.vue'),
  'pdf-rotate': () => import('./PdfRotate.vue'),
  'pdf-delete': () => import('./PdfDelete.vue'),
  'images-to-pdf': () => import('./PdfImagesToPdf.vue'),
  'pdf-to-images': () => import('./PdfToImages.vue'),
  'pdf-text': () => import('./PdfText.vue'),
  'pdf-info': () => import('./PdfInfo.vue'),
  'markdown-to-pdf': () => import('./MarkdownToPdf.vue'),
  'pdf-sections': () => import('./PdfSections.vue'),
  'pdf-to-word': () => import('./PdfToWord.vue'),
  'pdf-to-pdfa': () => import('./PdfToPdfa.vue'),
  ocr: () => import('./Ocr.vue'),
  'pdf-arrange': () => import('./PdfArrange.vue'),
  'image-convert': () => import('./ImageConvert.vue'),
  'image-compress': () => import('./ImageCompress.vue'),
  'remove-bg': () => import('./RemoveBackground.vue'),
  watermark: () => import('./Watermark.vue'),
  label: () => import('./EnvelopeLabel.vue'),
}

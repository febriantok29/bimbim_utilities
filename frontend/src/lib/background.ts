export type Rgb = [number, number, number]

export const hexToRgb = (hex: string): Rgb => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as Rgb

/** The colour of one pixel as #rrggbb. */
export function pixelHex(image: ImageData, x: number, y: number): string {
  const i = (y * image.width + x) * 4
  return '#' + [...image.data.slice(i, i + 3)].map((v) => v.toString(16).padStart(2, '0')).join('')
}

/** Preview of the server's replace_background (tools/remove_bg_utils.py); keep the two rules the same.
 *  A pixel matches when no channel differs from `source` by more than `tolerance`. target null = transparent. */
export function replaceColor(data: Uint8ClampedArray, source: Rgb, target: Rgb | null, tolerance: number): Uint8ClampedArray<ArrayBuffer> {
  const out = new Uint8ClampedArray(data)
  for (let i = 0; i < out.length; i += 4) {
    if (Math.abs(out[i] - source[0]) > tolerance || Math.abs(out[i + 1] - source[1]) > tolerance || Math.abs(out[i + 2] - source[2]) > tolerance) continue
    if (target) {
      out[i] = target[0]
      out[i + 1] = target[1]
      out[i + 2] = target[2]
    } else out[i + 3] = 0
  }
  return out
}

/** The pixels of an image file, turned upright, with the stored colour values (the server sees the same ones). */
export async function loadPixels(file: File): Promise<ImageData> {
  const bitmap = await createImageBitmap(file, { colorSpaceConversion: 'none' })
  const canvas = document.createElement('canvas')
  canvas.width = bitmap.width
  canvas.height = bitmap.height
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!
  ctx.drawImage(bitmap, 0, 0)
  bitmap.close()
  return ctx.getImageData(0, 0, canvas.width, canvas.height)
}

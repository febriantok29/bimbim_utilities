/** Parse "1, 3-5 8" into sorted unique page numbers within 1..max. `error` is a message to show, empty when fine. */
export function parseRanges(text: string, max: number): { pages: number[]; error: string } {
  const out = new Set<number>()
  for (const part of text.split(/[\s,;]+/).filter(Boolean)) {
    const m = /^(\d+)(?:-(\d+))?$/.exec(part)
    if (!m) return { pages: [], error: `“${part}” bukan nomor halaman. Contoh: 1, 3-5, 8` }
    const a = Number(m[1])
    const b = m[2] === undefined ? a : Number(m[2])
    if (a > b) return { pages: [], error: `Rentang ${part} terbalik.` }
    if (a < 1 || b > max) return { pages: [], error: `Halaman harus antara 1 dan ${max}.` }
    for (let n = a; n <= b; n++) out.add(n)
  }
  return { pages: [...out].sort((x, y) => x - y), error: '' }
}

/** Turns a thumbnail; a sideways page is drawn smaller so it stays inside its card. */
export const turnStyle = (angle: number) => ({ transform: `rotate(${angle}deg)${angle % 180 ? ' scale(0.72)' : ''}` })

/** [1,2,3,5] -> "1-3, 5" */
export function formatRanges(pages: number[]): string {
  const sorted = [...new Set(pages)].sort((a, b) => a - b)
  const parts: string[] = []
  for (let i = 0; i < sorted.length; ) {
    let j = i
    while (j + 1 < sorted.length && sorted[j + 1] === sorted[j] + 1) j++
    parts.push(j > i ? `${sorted[i]}-${sorted[j]}` : String(sorted[i]))
    i = j + 1
  }
  return parts.join(', ')
}

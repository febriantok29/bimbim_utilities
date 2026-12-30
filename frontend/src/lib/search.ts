import type { Category, Tool } from '../types'

const norm = (s: string) => s.toLowerCase()

/** Every word of the query must appear somewhere in the tool's text; title hits rank first. */
export function searchTools(tools: Tool[], query: string, categories: Category[] = []): Tool[] {
  const words = norm(query).split(/\s+/).filter(Boolean)
  if (!words.length) return tools
  const catTitle = Object.fromEntries(categories.map((c) => [c.key, c.title]))
  const scored: { tool: Tool; score: number; index: number }[] = []
  tools.forEach((tool, index) => {
    const title = norm(tool.title)
    const rest = norm(`${tool.tag} ${tool.desc} ${tool.keywords} ${catTitle[tool.category] ?? ''} ${tool.group ?? ''}`)
    let score = 0
    for (const w of words) {
      if (title.startsWith(w)) score += 4
      else if (title.includes(w)) score += 3
      else if (rest.includes(w)) score += 1
      else return
    }
    scored.push({ tool, score, index })
  })
  return scored.sort((a, b) => b.score - a.score || a.index - b.index).map((s) => s.tool)
}

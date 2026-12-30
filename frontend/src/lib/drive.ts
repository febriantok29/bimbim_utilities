export interface DriveLink { url: string; label: string }

const HOSTS = ['drive.google.com', 'docs.google.com']

/** The Drive address behind a link, also when Google Sheets wrapped it in google.com/url?q=…; null for other links. */
function driveUrl(raw: string): string | null {
  try {
    const url = new URL(raw)
    if (/^(www\.)?google\.com$/.test(url.hostname) && url.pathname === '/url') return driveUrl(url.searchParams.get('q') ?? '')
    return HOSTS.includes(url.hostname) ? url.href : null
  } catch {
    return null
  }
}

/** Drive links in pasted content: behind the text of copied cells (html) and written out (text). */
export function findDriveLinks(html: string, text: string): DriveLink[] {
  const anchors = [...new DOMParser().parseFromString(html, 'text/html').querySelectorAll('a[href]')].map((a) => ({ raw: a.getAttribute('href')!, label: a.textContent!.trim() }))
  const written = (text.match(/https?:\/\/[^\s"'<>,;]+/g) ?? []).map((raw) => ({ raw, label: '' }))
  const found = new Map<string, DriveLink>()
  for (const { raw, label } of [...anchors, ...written]) {
    const url = driveUrl(raw)
    if (url && !found.has(url)) found.set(url, { url, label: label.startsWith('http') ? '' : label })
  }
  return [...found.values()]
}

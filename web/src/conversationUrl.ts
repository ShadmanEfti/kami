// The open conversation lives in the URL as ?c=<id>, via the History API.

const PARAM = 'c'

/** The conversation id in the URL, or null when absent or not a positive integer. */
export function readConversationId(): number | null {
  const raw = new URLSearchParams(window.location.search).get(PARAM)
  if (raw === null || !/^\d+$/.test(raw)) return null
  const id = Number(raw)
  return id > 0 ? id : null
}

/** Whether the URL carries a `c` param at all (valid or not). */
export function hasConversationParam(): boolean {
  return new URLSearchParams(window.location.search).has(PARAM)
}

/** Point the URL at a conversation (or home when null). `push` adds a history
 *  entry (skipped if the URL is already right); `replace` rewrites the current one. */
export function writeConversationUrl(id: number | null, mode: 'push' | 'replace'): void {
  const url = new URL(window.location.href)
  if (id === null) url.searchParams.delete(PARAM)
  else url.searchParams.set(PARAM, String(id))
  const next = url.pathname + url.search + url.hash
  const current = window.location.pathname + window.location.search + window.location.hash
  if (mode === 'push') {
    if (next !== current) window.history.pushState(null, '', next)
  } else {
    window.history.replaceState(null, '', next)
  }
}

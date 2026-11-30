import { useEffect, useState } from 'react'

export type LinkState = 'checking' | 'online' | 'offline'

const POLL_MS = 10_000
const TIMEOUT_MS = 3_000

// Asks the Flask backend whether it is up. Anything other than a JSON answer saying "online" counts
// as offline: Flask not running, a timeout, or the HTML 404 page GitHub Pages serves for /api/*.
async function check(): Promise<LinkState> {
  try {
    const res = await fetch('/api/status', { signal: AbortSignal.timeout(TIMEOUT_MS), cache: 'no-store' })
    if (!res.ok) return 'offline'
    const body: unknown = await res.json()
    return (body as { status?: unknown })?.status === 'online' ? 'online' : 'offline'
  } catch {
    return 'offline'
  }
}

// Current state of the link to the backend, re-checked every few seconds so it follows Flask
// going down or coming back while the page is open.
export function useBackendStatus(): LinkState {
  const [state, setState] = useState<LinkState>('checking')
  useEffect(() => {
    let alive = true
    const run = () => check().then(s => { if (alive) setState(s) })
    run()
    const id = setInterval(run, POLL_MS)
    return () => { alive = false; clearInterval(id) }
  }, [])
  return state
}

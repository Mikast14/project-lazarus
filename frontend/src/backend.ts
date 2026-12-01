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

export type User = { username: string; role: string }

const asUser = (body: unknown): User | null => {
  const u = body as Partial<User> | null
  return u && typeof u.username === 'string' && typeof u.role === 'string' ? { username: u.username, role: u.role } : null
}

// Who the backend says is logged in; null when nobody is, or when the backend cannot be reached.
export async function whoAmI(): Promise<User | null> {
  try {
    const res = await fetch('/api/me', { signal: AbortSignal.timeout(TIMEOUT_MS), cache: 'no-store' })
    return res.ok ? asUser(await res.json()) : null
  } catch {
    return null
  }
}

// The browser keeps the login cookie and sends it with every later /api request by itself.
export async function signIn(username: string, password: string): Promise<User | 'denied' | 'offline'> {
  try {
    const res = await fetch('/api/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }),
      signal: AbortSignal.timeout(10_000),   // checking a password hash is slow on purpose
    })
    if (res.status === 400 || res.status === 401) return 'denied'
    return (res.ok && asUser(await res.json())) || 'offline'
  } catch {
    return 'offline'
  }
}

export type ApiResult<T> = { ok: true; data: T } | { ok: false; status: number | 'offline'; error: string }

// GETs a JSON endpoint; the browser sends the login cookie along. A backend error keeps its status and
// message (403 'access code rejected'); no JSON answer at all counts as offline, as in check() above.
export async function apiGet<T>(path: string): Promise<ApiResult<T>> {
  try {
    const res = await fetch(path, { signal: AbortSignal.timeout(TIMEOUT_MS), cache: 'no-store' })
    const body: unknown = await res.json()
    if (res.ok) return { ok: true, data: body as T }
    const error = (body as { error?: unknown } | null)?.error
    return { ok: false, status: res.status, error: typeof error === 'string' ? error : `error ${res.status}` }
  } catch {
    return { ok: false, status: 'offline', error: 'station link offline' }
  }
}

const RETRY_MS = 5_000

// Loads a JSON endpoint for a station panel, and tries again while it fails: the automatic sign-in may
// still be running when the screen opens, or Flask may come up later. undefined while the first try runs.
export function useApi<T>(path: string): ApiResult<T> | undefined {
  const [result, setResult] = useState<ApiResult<T>>()
  useEffect(() => {
    let alive = true
    let timer: ReturnType<typeof setTimeout> | undefined
    const run = () => apiGet<T>(path).then(r => {
      if (!alive) return
      setResult(r)
      if (!r.ok) timer = setTimeout(run, RETRY_MS)
    })
    run()
    return () => { alive = false; clearTimeout(timer) }
  }, [path])
  return result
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

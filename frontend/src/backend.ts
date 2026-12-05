import { useEffect, useState, useSyncExternalStore } from 'react'
import type { PlanetId } from './data'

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

// The player's account. Its password is public: seed.py prints it and the TryHackMe room lists it.
const PLAYER = 'rookie'

/** The signed-in user. Keeps an existing session (also after a refresh), otherwise signs in as the player. */
export async function ensureUser(): Promise<User | null> {
  const result = (await whoAmI()) ?? (await signIn(PLAYER, PLAYER))
  return typeof result === 'string' ? null : result
}

/** JSON from the backend, or null when the request fails. With a body it is sent as JSON using `method`. */
export async function api(path: string, body?: unknown, method = 'POST'): Promise<unknown> {
  try {
    const res = await fetch('/api' + path, {
      signal: AbortSignal.timeout(TIMEOUT_MS), cache: 'no-store',
      ...(body !== undefined && { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
    })
    return res.ok ? await res.json() : null
  } catch {
    return null
  }
}

export type ApiResult<T> = { ok: true; data: T } | { ok: false; status: number | 'offline'; error: string }

// Like api() above for a GET, but a backend error keeps its status and message (403 'access code
// rejected'), so a screen can tell a refusal from a lost link; no JSON answer at all counts as offline.
export async function apiGet<T>(path: string): Promise<ApiResult<T>> {
  try {
    const res = await fetch('/api' + path, { signal: AbortSignal.timeout(TIMEOUT_MS), cache: 'no-store' })
    const body: unknown = await res.json()
    if (res.ok) return { ok: true, data: body as T }
    const error = (body as { error?: unknown } | null)?.error
    return { ok: false, status: res.status, error: typeof error === 'string' ? error : `error ${res.status}` }
  } catch {
    return { ok: false, status: 'offline', error: 'station link offline' }
  }
}

// Mission progress: the stations whose flag the backend has verified (GET /api/progress, POST /api/verify).
/** ?complete behind the URL previews the end screen without a backend. */
export const PREVIEW_END = location.search.includes('complete')
let recovered: PlanetId[] = PREVIEW_END ? ['miller', 'mann', 'edmunds'] : []
const watchers = new Set<() => void>()
export function setRecovered(next: unknown) {
  if (!Array.isArray(next) || PREVIEW_END) return
  recovered = next
  watchers.forEach(w => w())
}
export const loadProgress = () => api('/progress').then(body => setRecovered((body as { recovered?: unknown } | null)?.recovered))
export const useRecovered = () => useSyncExternalStore(w => { watchers.add(w); return () => watchers.delete(w) }, () => recovered)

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

import { useEffect, useState, type FormEvent } from 'react'
import { apiGet, useApi, type ApiResult } from '../backend'
import { MOCK } from '../data'
import { Dot, Log, Panel, Station, Table } from '../ui'

// What /api/miller returns (backend/miller.py).
type Reading = { time: string; wave_height_m: number; hull_stress_pct: number }
type Telemetry = { station: string; exported_at: string; readings: Reading[] }
type Message = { code: string | null; sender: string; body: string | null; internal: boolean; sent_at: string; notice?: string }
type Archive = { archive: string; store: string; content_type: string; fields: string[]; cipher: string
  key_length_bits: number; encoding: string; data: string }

const { status, wreckage } = MOCK.miller
const PERIOD = 3600
const RANGE = 1000 // sensor ceiling, metres
const clock = (s: number) => [s / 3600, (s / 60) % 60, s % 60].map(n => String(Math.floor(n)).padStart(2, '0')).join(':')
const tplus = (min: number) => `T+${String(Math.floor(min / 60)).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`
const hhmm = (iso: string) => iso.slice(11, 16)

// Without a backend (the GitHub Pages site) the wave chart keeps its placeholder samples.
const OFFLINE_READINGS: Reading[] = MOCK.miller.telemetry.map(r =>
  ({ time: tplus(3 * r.t), wave_height_m: r.wave_height_m, hull_stress_pct: r.hull_stress_pct }))

const field = 'min-w-0 flex-1 border border-white/20 bg-black/60 px-2 py-1 tracking-widest uppercase outline-none focus:border-(--accent)'
const button = 'cursor-pointer border border-(--accent)/60 px-3 py-1 text-[10px] tracking-[.25em] text-(--accent) hover:bg-(--accent)/10 disabled:cursor-wait disabled:opacity-50'

/** Offline, not signed in, or another backend error, in the station's own words. */
function Failure({ result }: { result: Extract<ApiResult<unknown>, { ok: false }> }) {
  const text = result.status === 'offline' ? 'STATION LINK OFFLINE' : result.status === 401 ? 'NOT SIGNED IN' : result.error.toUpperCase()
  return <p className="text-amber-300">{text}</p>
}

export function Miller() {
  const [tick, setTick] = useState(0)
  useEffect(() => {
    const id = setInterval(() => setTick(t => t + 1), 1000)
    return () => clearInterval(id)
  }, [])
  const left = PERIOD - ((768 + tick) % PERIOD) // seconds until the next projected crest

  const telemetry = useApi<Telemetry>('/api/miller/telemetry')
  const readings = telemetry?.ok ? telemetry.data.readings : OFFLINE_READINGS
  const max = Math.max(...readings.map(r => r.wave_height_m))
  const x = (i: number) => 22 + (i / (readings.length - 1)) * 216
  const y = (m: number) => 76 - (m / max) * 70
  const line = readings.map((r, i) => `${x(i)},${y(r.wave_height_m)}`).join(' ')

  return (
    <Station id="miller" readouts={[['SURFACE', '100 % WATER'], ['GRAVITY', '1.30 G'], ['TIME DILATION', '1 H = 7 Y'],
      ['WAVE PERIOD', `${PERIOD} S`], ['LINK DELAY', '00:04.2'], ['SIGNAL', '12 %']]}>
      <Panel title="STATION STATUS" tag={status.station_id}>
        <p className="mb-3 text-amber-300">{status.state} · LAST CONTACT {status.last_contact}</p>
        <ul className="space-y-1">
          {status.systems.map(s => (
            <li key={s.name} className="flex justify-between border-t border-white/5 pt-1">
              <span className="text-white/60"><Dot ok={s.state === 'ONLINE'} />{s.name}</span>
              <span className={s.state === 'ONLINE' ? 'text-emerald-300' : 'text-amber-300'}>{s.state}</span>
            </li>
          ))}
        </ul>
      </Panel>

      <Panel title="WAVE HEIGHT" tag={`PEAK ${max} M${telemetry?.ok ? '' : ' · CACHED'}`} className="xl:col-span-2">
        <svg viewBox="0 0 240 84" className="h-44 w-full" role="img" aria-label={`Wave height rising to ${max} metres, past the ${RANGE} metre sensor range`}>
          {[0, 0.5, 1].map(f => (
            <g key={f}>
              <line x1="22" x2="238" y1={y(max * f)} y2={y(max * f)} stroke="#ffffff14" strokeWidth=".4" />
              <text x="19" y={y(max * f) + 1.5} textAnchor="end" fontSize="4" fill="#ffffff66">{Math.round(max * f)}</text>
            </g>
          ))}
          <line x1="22" x2="238" y1={y(RANGE)} y2={y(RANGE)} stroke="#fcd34d" strokeWidth=".4" strokeDasharray="2 2" />
          <text x="24" y={y(RANGE) - 1.5} fontSize="4" fill="#fcd34d">SENSOR RANGE {RANGE} M</text>
          <polygon points={`${x(0)},76 ${line} ${x(readings.length - 1)},76`} fill="var(--accent)" opacity=".12" />
          <polyline points={line} fill="none" stroke="var(--accent)" strokeWidth=".7" />
          {readings.map((r, i) => <circle key={i} cx={x(i)} cy={y(r.wave_height_m)} r=".9" fill="var(--accent)" />)}
          <circle cx={x(readings.length - 1)} cy={y(max)} r="2.4" fill="none" stroke="#fcd34d" strokeWidth=".5" />
          <text x="22" y="83" fontSize="4" fill="#ffffff66">{readings[0].time}</text>
          <text x="238" y="83" fontSize="4" fill="#ffffff66" textAnchor="end">{readings.at(-1)!.time}</text>
        </svg>
        <p className="mt-2 mb-1 text-[10px] tracking-widest text-white/40">HULL STRESS PER SAMPLE</p>
        <div className="flex h-8 items-end gap-0.5" role="img" aria-label="Hull stress rising to 100 percent">
          {readings.map(r => (
            <div key={r.time} className={`flex-1 ${r.hull_stress_pct > 80 ? 'bg-amber-300' : 'bg-(--accent)/60'}`} style={{ height: `${Math.max(4, r.hull_stress_pct)}%` }} />
          ))}
        </div>
      </Panel>

      <Panel title="WAVE CYCLE" tag="PROJECTED">
        <div className="flex items-center gap-4">
          <svg viewBox="0 0 40 40" className="h-24 w-24 -rotate-90" aria-hidden>
            <circle cx="20" cy="20" r="17" fill="none" stroke="#ffffff14" strokeWidth="1.5" />
            <circle cx="20" cy="20" r="17" fill="none" stroke="var(--accent)" strokeWidth="1.5" pathLength="100" strokeDasharray={`${100 - (left / PERIOD) * 100} 100`} />
          </svg>
          <div>
            <p className="text-[10px] tracking-widest text-white/40">NEXT CREST IN</p>
            <p className="text-xl tracking-widest text-(--accent)" role="timer">{clock(left)}</p>
            <p className="mt-1 text-white/50">Tidal pull from Gargantua. One crest per orbit of the bulge.</p>
          </div>
        </div>
      </Panel>

      <CommunicationLog />

      <SensorArchive />

      <Panel title="WRECKAGE SURVEY" tag="NO SURVIVOR">
        <Log entries={wreckage} />
      </Panel>

      <Panel title="SENSOR DATA VIEWER" tag={`LAST 8 OF ${readings.length} SAMPLES`}>
        <Table rows={readings.slice(-8)} mark={(r, k) => k === 'hull_stress_pct' && +r[k] > 80} />
      </Panel>
    </Station>
  )
}

/** The station's message log, plus a lookup by message code. */
function CommunicationLog() {
  const log = useApi<Message[]>('/api/miller/messages')
  const [open, setOpen] = useState<number>()
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [found, setFound] = useState<ApiResult<Message>>()
  const restricted = log?.ok ? log.data.filter(m => m.internal && m.body === null).length : 0

  async function retrieve(e: FormEvent) {
    e.preventDefault()
    if (!code.trim()) return
    setBusy(true)
    setFound(await apiGet<Message>(`/api/miller/messages/${encodeURIComponent(code.trim())}`))
    setBusy(false)
  }

  return (
    <Panel title="EMERGENCY COMMUNICATION LOG" tag={log?.ok ? `${restricted} RESTRICTED` : undefined} className="xl:col-span-2">
      {!log ? <p className="text-white/40">CONNECTING…</p> : !log.ok ? <Failure result={log} /> : (
        <ul>
          {log.data.map((m, i) => (
            <li key={i}>
              <button onClick={() => setOpen(open === i ? undefined : i)} aria-expanded={open === i}
                className={`flex w-full cursor-pointer gap-3 border-t border-white/5 py-1 text-left hover:text-(--accent) ${open === i ? 'text-(--accent)' : ''}`}>
                <span>{hhmm(m.sent_at)}</span>
                <span className="w-20 shrink-0 text-white/40">{m.code ?? '████████'}</span>
                <span className="w-32 shrink-0 text-white/60">{m.sender}</span>
                <span className={`truncate ${m.body === null ? 'text-amber-300/80' : ''}`}>{m.body ?? m.notice}</span>
              </button>
              {open === i && (m.body === null
                ? <p className="mb-2 border-l border-amber-300/50 pl-3 text-amber-300">ACCESS DENIED. This entry is withheld from crew.</p>
                : <p className="mb-2 border-l border-(--accent)/50 pl-3 break-words text-white/80">{m.body}</p>)}
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={retrieve} className="mt-3 flex gap-2 border-t border-white/10 pt-3">
        <label htmlFor="miller-code" className="self-center text-[10px] tracking-widest text-white/40">RETRIEVE BY CODE</label>
        <input id="miller-code" value={code} onChange={e => setCode(e.target.value)} placeholder="MLR-0000"
          autoComplete="off" spellCheck={false} className={field} />
        <button disabled={busy} className={button}>RETRIEVE</button>
      </form>
      {found && (found.ok
        ? <div className="mt-2 border-l border-(--accent)/50 pl-3">
            <p className="text-[10px] tracking-widest text-white/40">
              {found.data.code} · {hhmm(found.data.sent_at)} · {found.data.sender}{found.data.internal ? ' · INTERNAL' : ''}
            </p>
            <p className="break-words text-white/80">{found.data.body}</p>
          </div>
        : <div className="mt-2"><Failure result={found} /></div>)}
    </Panel>
  )
}

/** The backup store of the raw sensor archive. Shows what the backend returns; decoding is up to the reader. */
function SensorArchive() {
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<ApiResult<Archive>>()
  const [copied, setCopied] = useState(false)

  async function request(e: FormEvent) {
    e.preventDefault()
    if (!code.trim()) return
    setBusy(true)
    setCopied(false)
    setResult(await apiGet<Archive>(`/api/miller/archive?code=${encodeURIComponent(code.trim())}`))
    setBusy(false)
  }

  async function copy(text: string) {
    await navigator.clipboard.writeText(text)
    setCopied(true)
  }

  return (
    <Panel title="SENSOR ARCHIVE" tag="BACKUP STORE">
      <form onSubmit={request} className="flex gap-2">
        <label htmlFor="miller-archive-code" className="self-center text-[10px] tracking-widest text-white/40">ACCESS CODE</label>
        <input id="miller-archive-code" value={code} onChange={e => setCode(e.target.value)} placeholder="XXXX-000000"
          autoComplete="off" spellCheck={false} className={field} />
        <button disabled={busy} className={button}>REQUEST</button>
      </form>
      {!result ? <p className="mt-3 text-white/40">Archive sealed. Retrieval requires an access code.</p>
        : !result.ok ? <div className="mt-3"><Failure result={result} /></div> : (
          <div className="mt-3">
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 text-[11px]">
              {([['ARCHIVE', result.data.archive], ['CONTENT', result.data.content_type], ['FIELDS', result.data.fields.join(', ')],
                ['CIPHER', `${result.data.cipher} · ${result.data.key_length_bits}-BIT KEY`], ['ENCODING', result.data.encoding]] as const).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="tracking-widest text-white/40">{k}</dt>
                  <dd className="break-words text-white/80">{v}</dd>
                </div>
              ))}
            </dl>
            <textarea readOnly value={result.data.data} aria-label="Encrypted archive data" rows={4}
              className="mt-2 w-full resize-none border border-white/10 bg-black/60 p-2 font-mono text-[10px] break-all text-white/60" />
            <button onClick={() => copy(result.data.data)} className={button}>{copied ? 'COPIED' : 'COPY DATA'}</button>
          </div>
        )}
    </Panel>
  )
}

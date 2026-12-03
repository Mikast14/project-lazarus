import { useEffect, useState, type FormEvent } from 'react'
import { api, ensureUser, type User } from '../backend'
import { MOCK } from '../data'
import { Bar, Dot, Log, Panel, Station, Table } from '../ui'

// shortcut: atmosphere, sites and the camp log are still static; only the landing advice and the
// transmission come from the backend. Move them to the API if they ever need to change.
const { atmosphere, sites, camp } = MOCK.edmunds
const MIX = [['N2', 78.6, 'bg-(--accent)/40'], ['O2', 19.8, 'bg-(--accent)'], ['OTHER', 1.6, 'bg-white/40']] as const
const SPOTS: Record<string, [number, number]> = { 'EDM-A': [84, 30], 'EDM-B': [118, 62], 'EDM-C': [70, 84] }

type Advice = { id: number; site: string; advice: string; source: string; signature: string | null; updated_at: string }
type Link = { user: User; advice: Advice[]; faults: number; flag: string | null }
const FIELD = 'mt-1 block w-full border border-white/15 bg-black px-2 py-1'

// Everything this screen shows from the backend, or null while it cannot be reached.
async function fetchLink(): Promise<Link | null> {
  const user = await ensureUser()
  if (!user) return null
  const [advice, transmission] = await Promise.all([api('/edmunds/advice'), api('/edmunds/transmission')])
  if (!Array.isArray(advice) || !transmission) return null
  const { faults, flag } = transmission as { faults: number; flag: string | null }
  return { user, advice: advice as Advice[], faults, flag }
}

// Files or changes advice and returns the station's answer as a line for the screen.
// Not api(): the reason for a refusal has to reach the player.
async function send(method: string, path: string, body: unknown): Promise<string> {
  try {
    const res = await fetch('/api/edmunds/advice' + path, {
      method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(3_000),
    })
    const answer = await res.json() as { id?: number; status?: string; error?: string }
    return res.ok ? `${answer.status} #${answer.id}`.toUpperCase() : `REJECTED: ${answer.error ?? `error ${res.status}`}`.toUpperCase()
  } catch {
    return 'REJECTED: NO LINK TO THE LANDING SYSTEM'
  }
}

const Reply = ({ text }: { text: string }) => text &&
  <p role="status" className={`mt-3 text-[10px] tracking-widest ${text.startsWith('REJECTED') ? 'text-amber-300' : 'text-emerald-300'}`}>{text}</p>

export function Edmunds() {
  const [link, setLink] = useState<Link | null>(null)
  useEffect(() => {   // re-read every few seconds, so advice changed elsewhere and the transmission show up by themselves
    let alive = true
    const load = () => fetchLink().then(l => { if (alive) setLink(l) })
    load()
    const id = setInterval(load, 10_000)
    return () => { alive = false; clearInterval(id) }
  }, [])

  const [changed, setChanged] = useState('')
  const change = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    setChanged(await send('PUT', `/${form.get('id')}`, { advice: form.get('advice') }))
    setLink(await fetchLink())
  }
  const [submitted, setSubmitted] = useState('')
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const { signature, ...fields } = Object.fromEntries(new FormData(e.currentTarget))
    setSubmitted(await send('POST', '', { ...fields, ...(signature && { signature }) }))
    setLink(await fetchLink())
  }
  const officer = link?.user.role === 'officer'
  const archive = link ? {
    text: link.flag,
    note: link.faults === 2 ? 'Both system faults demonstrated, but no transmission key is configured on this server.'
      : 'No verified transmission recovered from this station.',
  } : undefined

  return (
    <Station id="edmunds" archive={archive} clearance={link?.user.role} readouts={[['GRAVITY', '0.98 G'], ['DAY LENGTH', '26.4 H'], ['GROUND BEACON', 'ACTIVE'],
      ['STATION POWER', '96 %'], ['LINK DELAY', '00:02.1'], ['SIGNAL', '88 %']]}>
      <Panel title="ATMOSPHERIC ANALYSIS" tag="LIVE" className="xl:col-span-2">
        <div className="mb-4 flex h-2 gap-px" role="img" aria-label="Composition: nitrogen 78.6, oxygen 19.8, other 1.6 percent">
          {MIX.map(([name, pct, cls]) => <div key={name} className={cls} style={{ width: `${pct}%` }} />)}
        </div>
        <p className="mb-4 flex gap-4 text-[10px] tracking-widest text-white/50">
          {MIX.map(([name, pct, cls]) => <span key={name}><span className={`mr-1 inline-block h-1.5 w-1.5 ${cls}`} />{name} {pct} %</span>)}
        </p>
        <div className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
          {atmosphere.map(m => (
            <div key={m.metric}>
              <p className="flex justify-between"><span className="text-white/60"><Dot ok />{m.metric}</span><span>{m.value} {m.unit}</span></p>
              <div className="mt-1"><Bar pct={m.fill} /></div>
              <p className="mt-1 text-[10px] tracking-widest text-white/40">NOMINAL {m.nominal}</p>
            </div>
          ))}
        </div>
      </Panel>

      <Panel title="LANDING ADVICE" tag={link ? `${link.advice.length} ON FILE` : 'NO LINK'}>
        {link ? (
          <>
            <Log entries={link.advice.map(a => ({
              at: `#${a.id} ${a.site.toUpperCase()}`,
              source: `${a.source} · ${a.signature ? `SIGNED ${a.signature.slice(0, 8)}…` : 'UNSIGNED'} · ${a.updated_at.slice(0, 10)}`,
              text: a.advice,
            }))} />
            <p className="mt-3 text-[10px] tracking-widest text-white/40">Advice from the old simulation runs was carried over as it was.</p>
          </>
        ) : <p className="text-white/40">NO LINK TO THE LANDING SYSTEM.</p>}
      </Panel>

      <Panel title="LANDING LOCATION DATABASE" tag={`${sites.length} SITES`} className="md:col-span-2">
        <Table rows={sites} />
      </Panel>

      <Panel title="SITE MAP" tag="ORBITAL VIEW">
        <svg viewBox="0 0 200 116" className="w-full" role="img" aria-label="Map of the three candidate landing sites">
          <circle cx="100" cy="58" r="50" fill="var(--accent)" opacity=".07" stroke="var(--accent)" strokeWidth=".4" />
          {[18, 34, 50].map(rx => <ellipse key={rx} cx="100" cy="58" rx={rx} ry="50" fill="none" stroke="#ffffff14" strokeWidth=".3" />)}
          {[-30, 0, 30].map(dy => <line key={dy} x1={100 - Math.sqrt(2500 - dy * dy)} x2={100 + Math.sqrt(2500 - dy * dy)} y1={58 + dy} y2={58 + dy} stroke="#ffffff14" strokeWidth=".3" />)}
          {sites.map(s => {
            const [sx, sy] = SPOTS[s.id]
            return (
              <g key={s.id}>
                <circle cx={sx} cy={sy} r="1.6" fill="var(--accent)" />
                <text x={sx + 8} y={sy + 1.5} fontSize="5" fill="#ffffffaa">{s.id}</text>
                <text x={sx + 8} y={sy + 7} fontSize="4" fill="#ffffff66">{s.name.toUpperCase()}</text>
              </g>
            )
          })}
        </svg>
      </Panel>

      <Panel title="SURFACE CAMP LOG" tag="NO LIFE SIGNS">
        <Log entries={camp} />
      </Panel>

      <Panel title="ADMINISTRATION" tag={officer ? 'UNLOCKED' : 'RESTRICTED'}>
        {!officer && (
          <p className="text-white/50">OFFICER CLEARANCE REQUIRED.<br />Signed in as <span className="text-white/80">{(link?.user.role ?? 'nobody').toUpperCase()}</span>. Advice controls are hidden for this role.</p>
        )}
        {/* Hidden for crew, not left out: it has to stay in the page (KAN-47). */}
        <form onSubmit={change} hidden={!officer} className="space-y-2">
          <label className="block text-white/50">ADVICE
            <select name="id" className={`${FIELD} text-(--accent)`}>
              {link?.advice.map(a => <option key={a.id} value={a.id}>#{a.id} {a.site.toUpperCase()}</option>)}
            </select>
          </label>
          <label className="block text-white/50">NEW TEXT
            <input name="advice" required maxLength={500} className={FIELD} />
          </label>
          <button className="cursor-pointer border border-(--accent)/50 px-3 py-1 tracking-[.2em] text-(--accent)">UPDATE ADVICE</button>
          <Reply text={changed} />
        </form>
      </Panel>

      <Panel title="SUBMIT ADVICE" tag="RELAY">
        <p className="text-white/60">New advice must carry the signature of its source.</p>
        <form onSubmit={submit} className="mt-2 space-y-2">
          {(['site', 'advice', 'source', 'signature'] as const).map(name => (
            <label key={name} className="block text-white/50">{name.toUpperCase()}
              <input name={name} required={name !== 'signature'} maxLength={500} autoComplete="off" spellCheck={false} className={FIELD} />
            </label>
          ))}
          <button className="cursor-pointer border border-(--accent)/50 px-3 py-1 tracking-[.2em] text-(--accent)">SUBMIT ADVICE</button>
        </form>
        <Reply text={submitted} />
      </Panel>
    </Station>
  )
}

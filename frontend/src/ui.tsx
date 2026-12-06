import { motion } from 'motion/react'
import { useCallback, useEffect, useMemo, useState, type CSSProperties, type ReactNode } from 'react'
import { apiGet, useRecovered, type ApiResult } from './backend'
import { PLANETS, VOICES, type LogEntry, type PlanetId, type Row } from './data'
import { sfx } from './sound'
import { Surface } from './Surface'
import { LEAVE_S, Tars } from './Tars'

const CORNERS = ['-top-px -left-px border-t border-l', '-top-px -right-px border-t border-r',
  '-bottom-px -left-px border-b border-l', '-bottom-px -right-px border-b border-r']

export function Panel({ title, tag, className = '', children }: { title: string; tag?: string; className?: string; children: ReactNode }) {
  return (
    <section className={`relative border border-white/10 bg-black/65 ${className}`}>
      {CORNERS.map(c => <span key={c} aria-hidden className={`absolute h-2 w-2 border-(--accent) ${c}`} />)}
      <header className="flex items-center justify-between border-b border-white/10 px-3 py-2 text-[10px] tracking-[.25em]">
        <h2 className="text-(--accent)">{title}</h2>
        {tag && <span className="text-white/40">{tag}</span>}
      </header>
      <div className="p-3 text-xs leading-relaxed">{children}</div>
    </section>
  )
}

export const Dot = ({ ok }: { ok: boolean }) =>
  <span aria-hidden className={`mr-2 inline-block h-1.5 w-1.5 rounded-full ${ok ? 'bg-emerald-300' : 'bg-amber-300'}`} />

export const Bar = ({ pct, className = 'bg-(--accent)' }: { pct: number; className?: string }) =>
  <div className="h-0.5 bg-white/10"><div className={`h-full ${className}`} style={{ width: `${Math.min(100, pct)}%` }} /></div>

/** A dated log, drawn as a timeline. */
export function Log({ entries }: { entries: LogEntry[] }) {
  return (
    <ol className="border-l border-white/15 pl-3">
      {entries.map((e, i) => (
        <li key={i} className="relative pb-2 last:pb-0">
          <span aria-hidden className="absolute top-1.5 -left-[15px] h-1.5 w-1.5 rounded-full bg-(--accent)" />
          <p className="text-[10px] tracking-widest text-white/40"><span className="text-(--accent)">{e.at}</span> · {e.source}</p>
          <p className="text-white/80">{e.text}</p>
        </li>
      ))}
    </ol>
  )
}

export function Table({ rows, mark }: { rows: Row[]; mark?: (row: Row, key: string) => boolean }) {
  if (!rows.length) return <p className="text-white/40">NO DATA</p>
  const keys = Object.keys(rows[0])
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-[11px]">
        <thead>
          <tr>{keys.map(k => <th key={k} className="pr-4 pb-1 font-normal tracking-widest text-white/40 uppercase">{k.replace(/_/g, ' ')}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-t border-white/5 hover:bg-white/5">
              {keys.map(k => <td key={k} className={`py-1 pr-4 whitespace-nowrap ${mark?.(row, k) ? 'text-(--accent)' : ''}`}>{row[k]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** A recorded message that types itself out, one character at a time, `delay` ms after it appears. */
function Voice({ lines, delay = 1700 }: { lines: string[]; delay?: number }) {
  const text = lines.join('\n')
  const [shown, setShown] = useState(() => (matchMedia('(prefers-reduced-motion: reduce)').matches ? text.length : 0))
  useEffect(() => {
    if (shown >= text.length) return
    // wait for the title to settle before the first character; pause a little at the end of each line
    const wait = shown === 0 ? delay : text[shown - 1] === '\n' ? 520 : 30
    const id = setTimeout(() => { if (shown % 3 === 0) sfx.type(); setShown(shown + 1) }, wait)
    return () => clearTimeout(id)
  }, [shown, text, delay])
  const [speaker, ...rest] = text.slice(0, shown).split('\n')
  return (
    <div className="mt-4 min-h-16 max-w-md border-l border-(--accent)/50 pl-3 text-xs leading-relaxed [text-shadow:0_0_12px_#000]">
      <p className="sr-only">{text}</p>{/* screen readers get the whole message at once, not letter by letter */}
      <div aria-hidden>
        <p className="text-[10px] tracking-[.3em] text-(--accent)">{speaker}</p>
        {rest.map((line, i) => <p key={i} className="text-white/80">{line}</p>)}
        {shown < text.length && <span className="site-blink inline-block h-3 w-1.5 bg-(--accent) align-middle" />}
      </div>
    </div>
  )
}

type Hint = { planet: PlanetId | null; hint: string; number: number; total: number }
const BUTTON = 'cursor-pointer border border-(--accent)/60 px-3 py-1 text-[10px] tracking-[.25em] text-(--accent) hover:bg-(--accent)/10 disabled:cursor-default disabled:opacity-40'

/** TARS with one hint at a time from the backend, so the page never holds the hints itself.
    The backend picks the hint from how far the player is; `id` is the station screen he is asked on. */
export function Guidance({ id, onClose }: { id?: PlanetId; onClose: () => void }) {
  const [n, setN] = useState(1)
  const [answer, setAnswer] = useState<ApiResult<Hint>>()
  useEffect(() => {
    let alive = true
    apiGet<Hint>(`/hints/${n}${id ? `?planet=${id}` : ''}`).then(a => { if (alive) setAnswer(a) })
    return () => { alive = false }
  }, [id, n])
  const planet = answer?.ok ? answer.data.planet : id
  // Closing waits for him to roll away, unless motion is reduced.
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches
  const [leaving, setLeaving] = useState(false)
  const close = useCallback(() => {
    if (calm) return onClose()
    setLeaving(true)
    setTimeout(onClose, LEAVE_S * 1000)
  }, [calm, onClose])
  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') close() }
    addEventListener('keydown', key)
    return () => removeEventListener('keydown', key)
  }, [close])

  const accent = PLANETS.find(p => p.id === planet)?.color ?? '#f1c27d'
  const text = !answer ? '' : answer.ok ? answer.data.hint
    : answer.status === 404 || answer.status === 429 ? answer.error   // nothing on file, or too soon for a new hint
    : 'I have no link to the Endurance. My guidance files are out of reach.'
  const [opened] = useState(() => performance.now())
  // the first line waits until he has walked in
  const delay = useMemo(() => Math.max(300, 2600 - (performance.now() - opened)), [text, opened])
  const speaker = answer?.ok && planet ? `TARS // ${planet.toUpperCase()} // GUIDANCE ${answer.data.number} / ${answer.data.total}` : 'TARS'
  return (
    <motion.div role="dialog" aria-modal aria-label="Guidance from TARS" onClick={close} style={{ '--accent': accent } as CSSProperties}
      initial={{ opacity: 0 }} animate={{ opacity: leaving ? 0 : 1 }} transition={leaving ? { duration: 0.45, delay: LEAVE_S - 0.5 } : { duration: 0.5 }}
      className="pointer-events-auto fixed inset-0 z-50 flex flex-col items-center justify-center gap-2 overflow-hidden bg-black/75 p-4 md:flex-row">
      {/* a scan line sweeps down as the link opens */}
      {!calm && <motion.span aria-hidden className="pointer-events-none absolute inset-x-0 h-px bg-(--accent)"
        initial={{ top: '0%', opacity: 0.9 }} animate={{ top: '100%', opacity: 0 }} transition={{ duration: 1.3, ease: 'easeOut' }} />}
      {/* the bubble springs out of him once he has arrived, and folds back before he leaves */}
      <motion.div onClick={e => e.stopPropagation()} style={{ transformOrigin: '100% 50%' }}
        initial={{ opacity: 0, scale: 0.6, x: 60 }} animate={leaving ? { opacity: 0, scale: 0.6, x: 60 } : { opacity: 1, scale: 1, x: 0 }}
        transition={leaving ? { duration: 0.25 } : { type: 'spring', stiffness: 260, damping: 20, delay: calm ? 0 : 2.3 }}
        className="relative order-2 w-full max-w-md border border-(--accent)/60 bg-black/85 p-4 md:order-1">
        <span aria-hidden className="absolute top-1/2 -right-1.5 hidden h-3 w-3 rotate-45 border-t border-r border-(--accent)/60 bg-black md:block" />
        {text ? <Voice key={text} lines={[speaker, text]} delay={delay} /> : <p className="min-h-20 text-white/40">…</p>}
        <div className="mt-4 flex gap-2">
          <button disabled={!answer?.ok || n >= answer.data.total} onClick={() => setN(n + 1)} className={BUTTON}>NEXT HINT</button>
          <button autoFocus onClick={close} className={BUTTON}>DISMISS</button>
        </div>
      </motion.div>
      <div className="order-1 h-[42vh] w-full md:order-2 md:h-[85vh] md:w-1/2"><Tars line={text} accent={accent} leaving={leaving} /></div>
    </motion.div>
  )
}

/** `archive` and `clearance` come from the backend once a station is wired to it; without them the placeholders show. */
export function Station({ id, readouts, children, archive, clearance = 'crew' }: {
  id: PlanetId; readouts: [label: string, value: string][]; children: ReactNode
  archive?: { text: string | null; note: string }; clearance?: string
}) {
  const index = PLANETS.findIndex(x => x.id === id)
  const p = PLANETS[index]
  const verified = useRecovered().includes(id)   // its flag was accepted on the navigation screen
  const transmission = archive?.text ?? (verified ? 'Transmission verified by NAV-COM.' : null)
  const [site, setSite] = useState(false)   // false = station data, true = the landing-site camera
  const [tars, setTars] = useState(false)
  const tab = (on: boolean) => `cursor-pointer border px-3 py-2 text-[10px] tracking-[.3em] ${on ? 'border-(--accent) bg-(--accent)/15 text-(--accent)' : 'border-white/20 bg-black/40 hover:border-(--accent) hover:text-(--accent)'}`
  return (
    <main style={{ '--accent': p.color } as CSSProperties} className={`station absolute inset-0 overflow-y-auto ${id === 'mann' ? 'damaged' : ''}`}>
      {/* darkened edges, so the planet reads as a backdrop */}
      <div aria-hidden className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_at_65%_25%,transparent_25%,#000c_100%)]" />

      {/* hero: the planet shows through here */}
      <header className="relative flex min-h-[40vh] flex-col justify-between p-4 md:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="text-[10px] tracking-[.4em] text-white/50">
            <p>ENDURANCE NAV-COM // REMOTE LINK</p>
            <p className="mt-1 text-emerald-300/90"><span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-emerald-300 motion-safe:animate-pulse" />LINK ESTABLISHED</p>
          </div>
          <div className="flex flex-wrap justify-end gap-2">
            <button onClick={() => setSite(false)} aria-pressed={!site} className={tab(!site)}>STATION DATA</button>
            <button onClick={() => setSite(true)} aria-pressed={site} className={tab(site)}>LANDING SITE</button>
            <button onClick={() => setTars(true)} className={tab(false)}>ASK TARS</button>
            <button onClick={() => { location.hash = '' }}
              className="cursor-pointer border border-white/20 bg-black/40 px-4 py-2 text-[10px] tracking-[.3em] hover:border-(--accent) hover:text-(--accent)">
              ← RETURN TO GARGANTUA
            </button>
          </div>
        </div>
        <div className="hero-title">
          <p className="text-[10px] tracking-[.5em] text-white/50">STATION 0{index + 1} / 0{PLANETS.length}</p>
          <h1 className="mt-2 text-5xl font-extralight tracking-[.35em] text-(--accent) [text-shadow:0_0_40px_#000] md:text-7xl">{p.name}</h1>
          <p className="mt-3 flex items-center gap-3 text-xs tracking-[.35em] text-white/70 uppercase">
            <span className="h-px w-10 bg-(--accent)" />{p.station}
          </p>
          <Voice lines={VOICES[id]} />
        </div>
      </header>

      <div className="relative bg-linear-to-b from-transparent via-black/55 to-black/80 px-4 pb-8 md:px-8">
        {site ? <Surface id={id} /> : (
          <>
          <dl className="reveal mb-4 grid grid-cols-2 gap-px border border-white/10 bg-white/10 sm:grid-cols-3 xl:grid-cols-6">
            {readouts.map(([label, value]) => (
              <div key={label} className="bg-black/75 px-3 py-2">
                <dt className="text-[9px] tracking-[.25em] text-white/40">{label}</dt>
                <dd className="mt-0.5 text-sm tracking-wider text-(--accent)">{value}</dd>
              </div>
            ))}
          </dl>

          <div className="reveal grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {children}
            <Panel title="ARCHIVED TRANSMISSION" tag={transmission ? 'RECOVERED' : 'MISSING'}>
              {transmission
                ? <span className="break-all text-(--accent)">{transmission}</span>
                : <span className="text-white/40">{archive?.note ?? 'No verified transmission recovered from this station.'}</span>}
            </Panel>
          </div>
          </>
        )}
        <p className="mt-6 flex flex-wrap justify-between gap-2 text-[9px] tracking-[.3em] text-white/30">
          <span>REMOTE LINK · READ ONLY</span><span>CLEARANCE: {clearance.toUpperCase()}</span><span>LAZARUS MISSION ARCHIVE</span>
        </p>
      </div>
      {tars && <Guidance id={id} onClose={() => setTars(false)} />}
    </main>
  )
}

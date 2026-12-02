import { useEffect, useState } from 'react'
import { api, ensureUser, useApi } from '../backend'
import { Log, Panel, Station, Table } from '../ui'

type Summary = { id: number; title: string; author: string; dataset: string | null; filed_at: string; verdict: string }
type Report = Summary & { body: string; figures: Record<string, number>; revision: number; updated_at: string }
type Entry = { at: string; actor: string; action: string }
type Measurement = { dataset: string; probe: string; metric: string; value: number; source: string; recorded_at: string }
type Plan = { site: string; plan: string; issued_at: string; status: string }
type Run = { run: string; model: string; date: string; recorded_as: string }

const MODELS = [['baseline', 'Baseline climate'], ['seasonal-maximum', 'Seasonal maximum'], ['terraforming-400y', 'Terraforming, +400 years']] as const
const day = (iso: string) => iso.slice(0, 10)
const stamp = (iso: string) => iso.slice(0, 16).replace('T', ' ')
const label = (key: string) => key.replace(/_/g, ' ')
const NO_LINK = <p className="text-white/40">NO LINK TO THE STATION ARCHIVE.</p>
const FIELD = 'border border-white/15 bg-black px-1 py-0.5 text-(--accent)'

export function Mann() {
  const [round, setRound] = useState(0)   // bumped after signing in and after a run, so every panel reads again
  // Like Edmunds: sign in here too, for a player who opens #mann directly.
  useEffect(() => { ensureUser().then(() => setRound(n => n + 1)) }, [])
  const reports = useApi<Summary[]>(`/mann/reports?r=${round}`)
  const log = useApi<Measurement[]>(`/mann/measurements?r=${round}`)
  const plans = useApi<Plan[]>(`/mann/landing-plan?r=${round}`)
  // Signed out, for instance because Flask restarted with a new session key: sign in again, then reload.
  const signedOut = reports?.ok === false && reports.status === 401
  useEffect(() => { if (signedOut) ensureUser().then(() => setRound(n => n + 1)) }, [signedOut])

  const list = reports?.ok ? reports.data : []
  const [picked, setPicked] = useState<number>()
  const id = picked ?? list.at(-1)?.id ?? 0
  const report = useApi<Report>(`/mann/reports/${id}?r=${round}`)
  const audit = useApi<Entry[]>(`/mann/reports/${id}/history?r=${round}`)
  const shown = report?.ok && report.data.id === id ? report.data : undefined

  // Scenarios may only model the past: up to the last ground reading in the log.
  const lastReading = log?.ok ? log.data.filter(m => m.source === 'sensor').map(m => day(m.recorded_at)).sort().at(-1) : undefined
  const [model, setModel] = useState<string>(MODELS[0][0])
  const [date, setDate] = useState('')
  const scenario = date || lastReading || ''
  const [run, setRun] = useState<Run | null>()
  const simulate = async () => {
    if (!scenario || (lastReading && scenario > lastReading)) return
    setRun(await api('/mann/simulations', { model, date: scenario }) as Run | null)
    setRound(n => n + 1)
  }

  return (
    <Station id="mann" readouts={[['STATION POWER', '11 %'], ['UPTIME', '35 Y 114 D'], ['DAY LENGTH', '67 H'],
      ['ACTIVE PROBES', '2'], ['LINK DELAY', '00:09.7'], ['SIGNAL', '31 %']]}>
      <Panel title="RESEARCH REPORT ARCHIVE" tag={reports?.ok ? `${list.length} RECORDS` : 'NO LINK'} className="md:col-span-2">
        {reports?.ok ? (
          <>
            <Table rows={list.map(r => ({ id: r.id, title: r.title, author: r.author, filed: day(r.filed_at), dataset: r.dataset ?? '—', verdict: r.verdict }))}
              mark={(row, key) => key === 'id' && row.id === id} />
            <label className="mt-3 flex items-center gap-2 text-white/50">
              OPEN REPORT
              <select value={id} onChange={e => setPicked(+e.target.value)} className={FIELD}>
                {list.map(r => <option key={r.id} value={r.id}>#{r.id} {r.title}</option>)}
              </select>
            </label>
          </>
        ) : NO_LINK}
      </Panel>

      <Panel title="LANDING RECOMMENDATIONS" tag="ARCHIVED">
        {plans?.ok
          ? <Log entries={plans.data.map(p => ({ at: day(p.issued_at), source: `${p.site.toUpperCase()} · ${p.status.toUpperCase()}`, text: p.plan }))} />
          : NO_LINK}
      </Panel>

      <Panel title="REPORT" tag={shown ? `#${shown.id} · REV ${shown.revision}` : 'NO LINK'} className="md:col-span-2">
        {shown ? (
          <>
            <p className="text-[10px] tracking-widest text-white/40">{shown.title.toUpperCase()} · {shown.author.toUpperCase()} · FILED {day(shown.filed_at)}</p>
            <p className="mt-2 border-l border-(--accent)/50 pl-3 text-white/80">{shown.body}</p>
            <p className="mt-3 mb-1 text-[10px] tracking-widest text-white/40">FIGURES · DATASET {shown.dataset ?? '—'}</p>
            <Table rows={Object.entries(shown.figures).map(([metric, value]) => ({ metric: label(metric), value }))} />
            <p className="mt-3 text-[10px] tracking-widest text-white/40">VERDICT: <span className="text-(--accent)">{shown.verdict.toUpperCase()}</span> · LAST CHANGE {stamp(shown.updated_at)}</p>
            {shown.revision > 1 && <p className="mt-1 text-[10px] tracking-widest text-white/40">Earlier revisions are archived.</p>}
          </>
        ) : NO_LINK}
      </Panel>

      <Panel title="REPORT HISTORY" tag={`AUDIT LOG · #${id}`}>
        {audit?.ok ? (
          <>
            <Log entries={audit.data.map(e => ({ at: stamp(e.at), source: e.actor.toUpperCase(), text: e.action }))} />
            <p className="mt-3 text-[10px] tracking-widest text-white/40">{audit.data.length} AUDIT {audit.data.length === 1 ? 'ENTRY' : 'ENTRIES'}</p>
          </>
        ) : NO_LINK}
      </Panel>

      <Panel title="MEASUREMENT LOG" tag={log?.ok ? `${log.data.length} ENTRIES` : 'NO LINK'} className="md:col-span-2">
        {log?.ok
          ? <Table rows={log.data.map(m => ({ dataset: m.dataset, probe: m.probe, metric: label(m.metric), value: m.value, source: m.source, recorded: day(m.recorded_at) }))} />
          : NO_LINK}
      </Panel>

      <Panel title="SIMULATION BAY" tag="CLIMATE MODELS">
        <p className="text-white/60">Run a climate model for Mann's surface. Results are filed in the measurement log.
          Scenarios can model any date up to the last ground reading.
          The station rewrites the habitability report whenever newer data arrives.</p>
        <label className="mt-3 flex items-center gap-2 text-white/50">
          MODEL
          <select value={model} onChange={e => setModel(e.target.value)} className={FIELD}>
            {MODELS.map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </label>
        <label className="mt-2 flex items-center gap-2 text-white/50">
          SCENARIO DATE
          <input type="date" value={scenario} min="2066-01-01" max={lastReading} required
            onChange={e => setDate(e.target.value)} className={`${FIELD} [color-scheme:dark]`} />
        </label>
        <button onClick={simulate} className="mt-3 cursor-pointer border border-(--accent)/50 px-3 py-1 text-[10px] tracking-[.2em] text-(--accent)">RUN SIMULATION</button>
        {run !== undefined && (
          <p className="mt-3 text-[10px] tracking-widest text-white/60">
            {run ? `RUN ${run.run} · ${run.date} · FILED AS ${run.recorded_as.toUpperCase()}` : 'SIMULATION BAY NOT RESPONDING'}
          </p>
        )}
      </Panel>
    </Station>
  )
}

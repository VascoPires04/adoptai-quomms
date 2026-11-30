import { useState } from 'react'
import { useApi, useJob, type ToolsInfo } from '../api'
import { Chart, Cmd, Field, fT, Kpis, Num, Range, RunPanel, Seg, Src, Table } from '../ui'

interface P { n: number; m: number | null; q: number; eta: number; seed: number; threads: number; max_minutes: number; extra_dim4free: 0 | 12 }
interface Step { tour: string; beta: number; r00: number; target: number; walltime_s: number }
interface Result {
  label: 'measured'; steps: Step[]; success: boolean; measured_beta: number | null; time_s: number | null
  secret_recovered: boolean; instance: { n: number; m: number; d: number; q: number; eta: number; seed: number } | null
  note: string | null; caveat: string
}

// Our measured runs, 16 threads, q = 3329, eta = 3 (results/g6k_kyberlike_summary.csv, mean of 3 seeds).
const MEASURED: [number, number][] = [[50, 0.2], [120, 351.7], [130, 1278.7], [140, 2844.1], [150, 10566.9]]
function expected(p: P): number | null {
  if (p.q !== 3329 || p.eta !== 3 || p.extra_dim4free !== 12 || p.n > 150) return null
  if (p.n <= 50) return 0.2 * 16 / p.threads
  for (let i = 1; i < MEASURED.length; i++) if (p.n <= MEASURED[i][0]) {
    const [a, ta] = MEASURED[i - 1], [b, tb] = MEASURED[i]
    return Math.exp(Math.log(ta) + (p.n - a) / (b - a) * (Math.log(tb) - Math.log(ta))) * 16 / p.threads
  }
  return null
}

export function G6K() {
  const tools = useApi<ToolsInfo>('/api/tools')
  const cpus = tools.data?.cpus ?? 4
  const [p, setP] = useState<P>({ n: 80, m: null, q: 3329, eta: 3, seed: 1, threads: 4, max_minutes: 20, extra_dim4free: 12 })
  const set = (q: Partial<P>) => setP({ ...p, ...q })
  const threads = Math.min(p.threads, cpus)
  const { job, log, error, submit, cancel, busy } = useJob<Result>('g6k')
  const t = expected({ ...p, threads })
  const cmd = `python kyberlike/g6k_kyberlike.py --n ${p.n}${p.m ? ' --m ' + p.m : ''} --q ${p.q} --eta ${p.eta} --seed ${p.seed} --threads ${threads}${p.extra_dim4free !== 12 ? ' --extra-dim4free 0' : ''} --max-hours ${(p.max_minutes / 60).toFixed(2)}`

  const side = <>
    <Field label="LWE dimension n" value={p.n}><Range value={p.n} min={10} max={160} step={5} onChange={(v) => set({ n: v })} /></Field>
    <Field label="Samples m" value={p.m ?? 'auto'}><Num value={p.m} min={10} max={320} placeholder="auto (as in our runs)" onChange={(v) => set({ m: v })} /></Field>
    <Field label="Modulus q" value={p.q}><Num value={p.q} min={2} max={65537} onChange={(v) => v != null && set({ q: v })} /></Field>
    <Field label="Secret and error: centered binomial η" value={p.eta}><Range value={p.eta} min={1} max={8} onChange={(v) => set({ eta: v })} /></Field>
    <Field label="Instance seed"><Num value={p.seed} min={1} max={1000000} onChange={(v) => v != null && set({ seed: v })} /></Field>
    <div className="hl"><i>·</i>Machine</div>
    <Field label="Threads" value={`${threads} of ${cpus}`}><Range value={threads} min={1} max={cpus} onChange={(v) => set({ threads: v })} /></Field>
    <Field label="Stop after" value={`${p.max_minutes} min`}><Range value={p.max_minutes} min={1} max={120} onChange={(v) => set({ max_minutes: v })} /></Field>
    <Field label="Extra dim4free"><Seg value={p.extra_dim4free} onChange={(v) => set({ extra_dim4free: v })} options={[[12, '12 (default)'], [0, '0 (control)']]} /></Field>
  </>

  let warn = null
  if (t == null) warn = <div className="warn">No measured run to compare with for these parameters, so the time is unknown. The run stops after {p.max_minutes} min.</div>
  else if (t > p.max_minutes * 60) warn = <div className="warn hot">Expect about {fT(t)} on {threads} threads (interpolated from our measured runs), longer than your limit of {p.max_minutes} min: the run will probably stop before it finds the secret.</div>
  else if (t > 120) warn = <div className="warn">Expect about {fT(t)} on {threads} threads (interpolated from our measured runs).</div>
  else warn = <div className="warn ok">Expect about {fT(t)} on {threads} threads (rough: interpolated from our measured runs).</div>

  const r = job && job.result && (job.status === 'done' || job.status === 'timeout' || job.status === 'cancelled') ? job.result : null
  const main = <>
    <Src kind="server">G6K c71e084 · primal attack, progressive BKZ · outputs measured on this server</Src>
    {!busy && warn}
    <RunPanel job={job} log={log} error={error} busy={busy} onRun={() => submit({ ...p, threads })} onCancel={cancel} />
    {r ? <G6KResult r={r} /> : !job && <p className="note">Builds an LWE instance b = A s + e mod q with your n, q and η, then runs BKZ with growing block size until the planted short vector appears. The block size at success is the quantity the lattice-estimator predicts (β): run the Estimator card with the same n, q, η and m to compare.</p>}
    <div className="h4">Run it yourself</div>
    <Cmd text={cmd} />
  </>
  return { side, main }
}

function G6KResult({ r }: { r: Result }) {
  const st = r.steps
  return <>
    <Kpis items={[
      { cap: 'Block size at success', value: r.measured_beta ?? '—', unit: r.measured_beta ? 'β' : '', label: 'measured', sub: r.success ? 'BKZ tour that found the secret' : (r.note ?? 'not found') },
      { cap: 'Time', value: fT(r.time_s), label: 'measured', sub: 'wall clock on this server' },
      { cap: 'Secret recovered', value: r.secret_recovered ? 'yes' : 'no', label: 'measured', sub: r.instance ? `n = ${r.instance.n}, m = ${r.instance.m}, d = ${r.instance.d}` : '' },
    ]} />
    {st.length > 1 && <>
      <div className="h4">Length of the shortest basis vector after each tour</div>
      <Chart logY xLabel="BKZ block size β" yLabel="‖b₀‖² (log)" series={[
        { name: 'r00', color: '#9BB27C', points: st.map((s) => [s.beta, s.r00]) },
        { name: 'target', color: '#C9A15B', dashed: true, dots: false, points: [[st[0].beta, st[0].target], [st[st.length - 1].beta, st[0].target]] },
      ]} />
      <p className="note"><span style={{ color: '#9BB27C' }}>●</span> squared length of the first basis vector · <span style={{ color: '#C9A15B' }}>- -</span> squared length of the planted vector (e, s, 1): the attack succeeds when the green line reaches it.</p>
    </>}
    {st.length > 0 && <><div className="h4">Tours</div>
      <Table head={['Tour', 'β', '‖b₀‖²', 'Wall time']} rows={st.slice(-12).map((s) => [s.tour, s.beta, s.r00.toFixed(0), fT(s.walltime_s)])} /></>}
    <p className="note">{r.caveat}</p>
  </>
}

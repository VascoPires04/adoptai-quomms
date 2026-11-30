import { useState } from 'react'
import { useApi, useJob, type ToolsInfo } from '../api'
import { Chart, Field, fT, Kpis, Legend, Num, Range, RunPanel, Table } from '../ui'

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
  const [p, setP] = useState<P>({ n: 80, m: null, q: 3329, eta: 3, seed: 1, threads: 64, max_minutes: 20, extra_dim4free: 12 })
  const set = (q: Partial<P>) => setP({ ...p, ...q })
  const threads = Math.min(p.threads, cpus)
  const { job, log, error, submit, cancel, busy } = useJob<Result>('g6k')
  const t = expected({ ...p, threads })

  const side = <>
    <Field label="LWE dimension n" value={p.n}><Range value={p.n} min={10} max={160} step={5} onChange={(v) => set({ n: v })} /></Field>
    <Field label="Samples m" value={p.m ?? 'auto'}><Num value={p.m} min={10} max={320} placeholder="auto" onChange={(v) => set({ m: v })} /></Field>
    <Field label="Modulus q" value={p.q}><Num value={p.q} min={2} max={65537} onChange={(v) => v != null && set({ q: v })} /></Field>
    <Field label="Secret and error: centered binomial η" value={p.eta}><Range value={p.eta} min={1} max={8} onChange={(v) => set({ eta: v })} /></Field>
    <Field label="Instance seed"><Num value={p.seed} min={1} max={1000000} onChange={(v) => v != null && set({ seed: v })} /></Field>
    <Field label="Stop after" value={`${p.max_minutes} min`}><Range value={p.max_minutes} min={1} max={120} onChange={(v) => set({ max_minutes: v })} /></Field>
  </>

  let warn = null
  if (t == null) warn = <div className="warn">No measured run to compare with for these parameters, so the time is unknown. The run stops after {p.max_minutes} min.</div>
  else if (t > p.max_minutes * 60) warn = <div className="warn hot">Expect about {fT(t)} (interpolated from our measured runs), longer than your limit of {p.max_minutes} min: the run will probably stop before it finds the secret.</div>
  else if (t > 120) warn = <div className="warn">Expect about {fT(t)} (interpolated from our measured runs).</div>
  else warn = <div className="warn ok">Expect about {fT(t)} (rough: interpolated from our measured runs).</div>

  const r = job && job.result && (job.status === 'done' || job.status === 'timeout' || job.status === 'cancelled') ? job.result : null
  const main = <>
    {!busy && warn}
    <RunPanel job={job} log={log} error={error} busy={busy} onRun={() => submit({ ...p, threads })} onCancel={cancel} />
    {r && <G6KResult r={r} />}
    <Reference mine={r && r.success && r.instance && r.measured_beta ? [r.instance.n, r.measured_beta] : null} />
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
      <Legend items={[['#9BB27C', 'shortest basis vector'], ['#C9A15B', 'planted vector (e, s, 1)']]} />
    </>}
    {st.length > 0 && <><div className="h4">Tours</div>
      <Table head={['Tour', 'Block size β', '‖b₀‖²', 'Wall time']} rows={st.slice(-12).map((s) => [s.tour, s.beta, s.r00.toFixed(0), fT(s.walltime_s)])} /></>}
  </>
}

// Block size the lattice-estimator predicts for the same instances (q = 3329, eta = 3; m from
// the prediction), from results/predict_kyberlike.txt (estimated). n = 90 to 110 sit at the
// lowest block size the prediction reports (40), so the line starts at 120.
const PREDICTED: [number, number][] = [[120, 42], [130, 53], [140, 63], [150, 72], [160, 81]]

/** Our measured runs (3 seeds per n) next to the prediction; the visitor's run is added when it succeeds. */
function Reference({ mine }: { mine: [number, number] | null }) {
  const res = useApi<{ files: { rows: { n: number; measured_beta: number; secret_recovered: boolean }[] }[] }>('/api/results/g6k')
  const runs = (res.data?.files?.[0]?.rows ?? []).filter((x) => x.secret_recovered && x.n >= 120)
  if (!runs.length) return null
  const series = [
    { name: 'predicted', color: '#C9A15B', dashed: true, dots: false, points: PREDICTED },
    { name: 'measured', color: '#9BB27C', line: false, points: runs.map((x) => [x.n, x.measured_beta] as [number, number]) },
    ...(mine ? [{ name: 'yours', color: '#7FA7B0', line: false, points: [mine] }] : []),
  ]
  return <>
    <div className="h4">Block size at success: our runs against the estimator</div>
    <Chart xLabel="LWE dimension n" yLabel="block size β" xTicks={[120, 130, 140, 150, 160]} series={series} />
    <Legend items={[['#9BB27C', 'measured, 3 seeds per n (G6K, 16 threads)'], ['#C9A15B', 'predicted by the lattice-estimator'], ...(mine ? [['#7FA7B0', 'your run'] as [string, string]] : [])]} />
  </>
}

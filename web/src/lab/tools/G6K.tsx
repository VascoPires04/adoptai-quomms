import { useState } from 'react'
import { useApi, useJob, type ToolsInfo } from '../api'
import { Chart, Field, fT, Kpis, Legend, Num, Range, RunPanel, Table } from '../ui'
import savedJson from '../data/estimator_saved.json'

interface P { n: number; m: number | null; q: number; eta: number; seed: number; threads: number; max_minutes: number; extra_dim4free: 0 | 12 }
interface Step { tour: string; beta: number; r00: number; target: number; walltime_s: number }
interface Result {
  label: 'measured'; steps: Step[]; success: boolean; measured_beta: number | null; time_s: number | null
  secret_recovered: boolean; instance: { n: number; m: number; d: number; q: number; eta: number; seed: number } | null
  note: string | null; caveat: string
}

// Estimator's predicted beta and our measured runs on the same instances (api/build_estimator_data.py).
interface G6KData {
  source_predicted: string; source_measured: string; q: number; eta: number
  predicted: { n: number; beta: number }[]
  measured: { n: number; seed: number; threads: number; beta: number; time_s: number; recovered: boolean }[]
}
const D = (savedJson as unknown as { g6k: G6KData }).g6k
// The estimator searches block sizes from 40 up (lattice-estimator lwe_primal.py), so a prediction of 40 means "40 or less".
const BETA_FLOOR = 40
const N_MAX = 150   // largest measured n; beyond it there is no time or prediction check

/** Measured times per n (min and max over seeds), with the thread count they ran on. */
const TIMES = (() => {
  const by = new Map<number, { lo: number; hi: number; threads: number }>()
  for (const r of D.measured) {
    const t = by.get(r.n)
    by.set(r.n, t ? { lo: Math.min(t.lo, r.time_s), hi: Math.max(t.hi, r.time_s), threads: r.threads } : { lo: r.time_s, hi: r.time_s, threads: r.threads })
  }
  return [...by.entries()].sort((a, b) => a[0] - b[0])
})()

const onMeasuredSetting = (p: P) => p.q === D.q && p.eta === D.eta && p.extra_dim4free === 12 && p.m == null

/** Time range [fastest, slowest seed], log-interpolated between measured n, scaled by threads (optimistic: assumes linear speed-up). */
function expected(p: P): [number, number] | null {
  if (!onMeasuredSetting(p) || p.n > TIMES[TIMES.length - 1][0]) return null
  if (p.n <= TIMES[0][0]) return [TIMES[0][1].lo, TIMES[0][1].hi]   // under a second: threads do not matter
  for (let i = 1; i < TIMES.length; i++) if (p.n <= TIMES[i][0]) {
    const [a, A] = TIMES[i - 1], [b, B] = TIMES[i], f = (p.n - a) / (b - a)
    const at = (x: number, y: number, tx: number, ty: number) => Math.exp(Math.log(x * tx) + f * (Math.log(y * ty) - Math.log(x * tx))) / p.threads
    return [at(A.lo, B.lo, A.threads, B.threads), at(A.hi, B.hi, A.threads, B.threads)]
  }
  return null
}

/** Estimator's predicted beta at n (linear between the saved n, which are multiples of 10). */
function predicted(n: number): { beta: number; exact: boolean; floor: boolean } | null {
  const pts = D.predicted
  for (let i = 0; i < pts.length; i++) {
    if (pts[i].n === n) return { beta: pts[i].beta, exact: true, floor: pts[i].beta <= BETA_FLOOR }
    if (i > 0 && pts[i - 1].n < n && n < pts[i].n) {
      const beta = Math.round(pts[i - 1].beta + (n - pts[i - 1].n) / (pts[i].n - pts[i - 1].n) * (pts[i].beta - pts[i - 1].beta))
      return { beta, exact: false, floor: pts[i - 1].beta <= BETA_FLOOR }
    }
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
    <Field label="LWE dimension n" value={p.n}><Range value={p.n} min={10} max={N_MAX} step={5} onChange={(v) => set({ n: v })} /></Field>
    <Field label="Samples m" value={p.m ?? 'auto'}><Num value={p.m} min={10} max={320} placeholder="auto" onChange={(v) => set({ m: v })} /></Field>
    <Field label="Modulus q" value={p.q}><Num value={p.q} min={2} max={65537} onChange={(v) => v != null && set({ q: v })} /></Field>
    <Field label="Secret and error: centered binomial η" value={p.eta}><Range value={p.eta} min={1} max={8} onChange={(v) => set({ eta: v })} /></Field>
    <Field label="Instance seed"><Num value={p.seed} min={1} max={1000000} onChange={(v) => v != null && set({ seed: v })} /></Field>
    <Field label="Stop after" value={`${p.max_minutes} min`}><Range value={p.max_minutes} min={1} max={120} onChange={(v) => set({ max_minutes: v })} /></Field>
  </>

  const span = t && (t[1] / t[0] > 1.15 ? `${fT(t[0])} to ${fT(t[1])}` : `about ${fT(t[1])}`)
  const from = `from our measured runs, scaled to ${threads} threads; real speed-up is less than linear, so expect the upper end`
  let warn = null
  if (t == null) warn = <div className="warn">No measured run to compare with for these parameters, so the time is unknown. The run stops after {p.max_minutes} min.</div>
  else if (t[0] > p.max_minutes * 60) warn = <div className="warn hot">Expect {span} ({from}), longer than your limit of {p.max_minutes} min: the run will probably stop before it finds the secret.</div>
  else if (t[1] > p.max_minutes * 60) warn = <div className="warn hot">Expect {span} ({from}). Your limit of {p.max_minutes} min may stop it first.</div>
  else if (t[1] > 120) warn = <div className="warn">Expect {span} ({from}).</div>
  else warn = <div className="warn ok">Expect {span} (rough, {from}).</div>

  const r = job && job.result && (job.status === 'done' || job.status === 'timeout' || job.status === 'cancelled') ? job.result : null
  const main = <>
    {!busy && warn}
    <RunPanel job={job} log={log} error={error} busy={busy} onRun={() => submit({ ...p, threads })} onCancel={cancel} />
    {r && <G6KResult r={r} />}
    <EstimatorCheck run={r?.success && r.measured_beta && r.instance && r.instance.q === D.q && r.instance.eta === D.eta ? [r.instance.n, r.measured_beta] : null} />
  </>
  return { side, main }
}

function G6KResult({ r }: { r: Result }) {
  const st = r.steps
  const pr = r.instance && r.instance.q === D.q && r.instance.eta === D.eta ? predicted(r.instance.n) : null
  return <>
    <Kpis items={[
      { cap: 'Block size at success', value: r.measured_beta ?? '—', unit: r.measured_beta ? 'β' : '', label: 'measured', sub: r.success ? 'BKZ tour that found the secret' : (r.note ?? 'not found') },
      { cap: 'Estimator predicted', value: pr ? (pr.floor ? `≤ ${BETA_FLOOR}` : (pr.exact ? '' : '≈ ') + pr.beta) : '—', unit: pr ? 'β' : '', label: 'estimated',
        sub: pr ? (pr.floor ? 'the estimator searches from β = 40 up' : 'primal uSVP, lattice-estimator') : 'only for q = 3329, η = 3, n ≤ 220' },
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

/** The estimator's predicted block size against the block size at which G6K found the secret, on the same instances. */
function EstimatorCheck({ run }: { run: [number, number] | null }) {
  const ns = [...new Set(D.measured.filter((x) => x.threads === 16).map((x) => x.n))]
  const pred = D.predicted.filter((x) => x.n >= ns[0] && x.n <= N_MAX)
  const meas = D.measured.filter((x) => x.threads === 16)
  return <>
    <div className="h4">Does the estimator predict the real attack?</div>
    <p className="note" style={{ marginTop: 0 }}>The block size β the lattice-estimator predicts for the primal attack, against the β at which G6K actually found the secret,
      on the same instances (q = {D.q}, η = {D.eta}, 3 seeds each). They differ by at most 7 here: the estimator models the real attack to within a few block sizes, which is what lets us use it at full size.</p>
    <Chart xLabel="LWE dimension n" yLabel="block size β" xTicks={pred.map((x) => x.n)} series={[
      { name: 'predicted', color: '#C9A15B', dashed: true, points: pred.map((x) => [x.n, x.beta]) },
      { name: 'measured', color: '#9BB27C', line: false, points: meas.map((x) => [x.n, x.beta]) },
      ...(run ? [{ name: 'run', color: '#E07A5F', line: false, points: [run] as [number, number][] }] : []),
    ]} />
    <Legend items={[['#C9A15B', 'estimator (primal uSVP)'], ['#9BB27C', 'G6K, our runs'], ...(run ? [['#E07A5F', 'your run'] as [string, string]] : [])]} />
    <Table head={['n', 'Predicted β', 'Measured β (seeds)', 'Difference']} rows={ns.map((n) => {
      const pb = D.predicted.find((x) => x.n === n)?.beta
      const mb = meas.filter((x) => x.n === n).map((x) => x.beta)
      const mean = mb.reduce((a, b) => a + b, 0) / mb.length
      return [n, pb ?? '—', mb.join(', '), pb == null ? '—' : `${mean - pb > 0 ? '+' : ''}${(mean - pb).toFixed(1)}`]
    })} />
    <p className="note">Below n = 120 the prediction stays at β = {BETA_FLOOR}, the smallest block size the estimator tries, so smaller instances are not compared.
      At n = 140 and 150 the attack succeeded earlier than predicted: there the estimator is cautious. Sources: {D.source_predicted}; {D.source_measured}.</p>
  </>
}

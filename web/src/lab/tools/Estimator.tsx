import { useState } from 'react'
import { useJob } from '../api'
import { Cmd, Field, Kpis, Num, RunPanel, Seg, Select, Src, Table, type Kpi } from '../ui'

type Dist = { kind: 'cbd'; eta: number } | { kind: 'gaussian'; sigma: number } | { kind: 'uniform'; a: number; b: number }
interface P { n: number; q: number; m: number | null; secret: Dist; error: Dist; models: string[]; mode: 'rough' | 'full'; include_slow: boolean }

interface Row { model: string; model_kind: 'classical' | 'quantum'; attack: string; log2_rop: number | null; beta: number | null; d: number | null }
interface Result {
  label: 'estimated'; mode: string; results: Row[]; seconds: number; estimator_commit: string; caveat: string
  cheapest: Record<string, { attack: string; log2_rop: number; beta: number; model_kind: string }>
  parameters: { estimator_repr: string }
}

const CLASSICAL = ['MATZOV', 'ADPS16', 'BDGL16', 'Kyber', 'GJ21']
const QUANTUM = ['ADPS16-quantum', 'LaaMosPol14', 'ChaLoy21']

// ML-KEM as the lattice-estimator models it (estimator/schemes.py: Kyber512/768/1024). Sourced: FIPS 203.
const PRESETS: Record<string, Partial<P>> = {
  'ML-KEM-512': { n: 512, q: 3329, m: null, secret: { kind: 'cbd', eta: 3 }, error: { kind: 'cbd', eta: 3 } },
  'ML-KEM-768': { n: 768, q: 3329, m: null, secret: { kind: 'cbd', eta: 2 }, error: { kind: 'cbd', eta: 2 } },
  'ML-KEM-1024': { n: 1024, q: 3329, m: null, secret: { kind: 'cbd', eta: 2 }, error: { kind: 'cbd', eta: 2 } },
}

function DistEditor({ label, value, onChange }: { label: string; value: Dist; onChange: (d: Dist) => void }) {
  return <Field label={label}>
    <Select value={value.kind} onChange={(k) => onChange(k === 'cbd' ? { kind: 'cbd', eta: 2 } : k === 'gaussian' ? { kind: 'gaussian', sigma: 3.2 } : { kind: 'uniform', a: -1, b: 1 })}
      options={[['cbd', 'Centered binomial'], ['gaussian', 'Discrete Gaussian'], ['uniform', 'Uniform [a, b]']]} />
    <div style={{ marginTop: 8 }}>
      {value.kind === 'cbd' && <div className="pair"><span className="note" style={{ margin: 0, alignSelf: 'center' }}>η</span>
        <Num value={value.eta} min={1} max={64} onChange={(v) => v != null && onChange({ kind: 'cbd', eta: v })} /></div>}
      {value.kind === 'gaussian' && <div className="pair"><span className="note" style={{ margin: 0, alignSelf: 'center' }}>σ (std. dev.)</span>
        <Num value={value.sigma} min={0.1} max={2 ** 40} step={0.01} onChange={(v) => v != null && onChange({ kind: 'gaussian', sigma: v })} /></div>}
      {value.kind === 'uniform' && <div className="pair">
        <Num value={value.a} min={-(2 ** 20)} max={2 ** 20} onChange={(v) => v != null && onChange({ ...value, a: v })} />
        <Num value={value.b} min={-(2 ** 20)} max={2 ** 20} onChange={(v) => v != null && onChange({ ...value, b: v })} /></div>}
    </div>
  </Field>
}

export function Estimator() {
  const [p, setP] = useState<P>({ ...(PRESETS['ML-KEM-512'] as P), models: ['MATZOV', 'ADPS16'], mode: 'full', include_slow: false })
  const [preset, setPreset] = useState('ML-KEM-512')
  const { job, log, error, submit, cancel, busy } = useJob<Result>('estimator')
  const set = (q: Partial<P>) => { setP({ ...p, ...q }); setPreset('custom') }
  const toggle = (m: string) => setP({ ...p, models: p.models.includes(m) ? p.models.filter((x) => x !== m) : [...p.models, m] })
  const bad = p.mode === 'full' && !p.models.length ? 'Choose at least one cost model.' :
    p.secret.kind === 'uniform' && p.secret.a >= p.secret.b || p.error.kind === 'uniform' && p.error.a >= p.error.b ? 'Uniform needs a < b.' : null

  const side = <>
    <Field label="Start from"><Select value={preset} onChange={(v) => { if (PRESETS[v]) setP({ ...p, ...PRESETS[v] }); setPreset(v) }}
      options={[...Object.keys(PRESETS).map((k) => [k, k] as [string, string]), ['custom', 'Your parameters']]} /></Field>
    <Field label="Dimension n" value={p.n}><Num value={p.n} min={2} max={8192} onChange={(v) => v != null && set({ n: v })} /></Field>
    <p className="note" style={{ margin: '-8px 0 12px' }}>Module-LWE of rank k over a degree-N ring: n = k · N.</p>
    <Field label="Modulus q" value={p.q}><Num value={p.q} min={2} max={2 ** 62} onChange={(v) => v != null && set({ q: v })} /></Field>
    <Field label="Samples m" value={p.m ?? 'n'}><Num value={p.m} min={1} max={2 ** 20} placeholder="n" onChange={(v) => set({ m: v })} /></Field>
    <DistEditor label="Secret distribution" value={p.secret} onChange={(d) => set({ secret: d })} />
    <DistEditor label="Error distribution" value={p.error} onChange={(d) => set({ error: d })} />
    <div className="hl"><i>·</i>Evaluation</div>
    <Field label="Mode"><Seg value={p.mode} onChange={(v) => setP({ ...p, mode: v })} options={[['rough', 'Quick (Core-SVP)'], ['full', 'Every attack']]} /></Field>
    {p.mode === 'full' && <>
      <Field label="Classical cost models">{CLASSICAL.map((m) =>
        <label className="chk" key={m}><input type="checkbox" checked={p.models.includes(m)} onChange={() => toggle(m)} />{m}</label>)}</Field>
      <Field label="Quantum cost models (idealised)">{QUANTUM.map((m) =>
        <label className="chk" key={m}><input type="checkbox" checked={p.models.includes(m)} onChange={() => toggle(m)} />{m}</label>)}</Field>
      <label className="chk"><input type="checkbox" checked={p.include_slow} onChange={() => setP({ ...p, include_slow: !p.include_slow })} />Also arora-gb, bkw, bdd_mitm_hybrid (slow)</label>
    </>}
  </>

  const r = job?.status === 'done' ? job.result : null
  const main = <>
    <Src kind="server">lattice-estimator 7d59f86 in Sage · outputs estimated (log2 operations)</Src>
    <RunPanel job={job} log={log} error={error} busy={busy} disabled={bad}
      onRun={() => submit(p.mode === 'rough' ? { ...p, models: ['ADPS16'] } : (p as any))} onCancel={cancel} />
    {r ? <EstimatorResult r={r} /> : !job && <p className="note">Set your scheme on the left and run. The quick mode takes a few seconds; every attack takes about ten seconds per cost model at ML-KEM sizes, more for larger n.</p>}
    <div className="h4">Run it yourself</div>
    <Cmd text="conda run -n sage python estimator/run_custom.py params.json out.json" />
  </>
  return { side, main }
}

function EstimatorResult({ r }: { r: Result }) {
  const models = [...new Set(r.results.map((x) => x.model))]
  const attacks = [...new Set(r.results.map((x) => x.attack))]
  const get = (m: string, a: string) => r.results.find((x) => x.model === m && x.attack === a)
  const kpis: Kpi[] = models.slice(0, 4).map((m) => {
    const c = r.cheapest[m]
    return { cap: m, value: c ? c.log2_rop.toFixed(1) : '—', unit: 'bits', label: 'estimated',
      sub: c ? `${c.attack}, β = ${c.beta}${c.model_kind === 'quantum' ? ' · quantum model' : ''}` : 'no finite estimate' }
  })
  return <>
    <div className="h4">Cheapest attack per cost model</div>
    <Kpis items={kpis} />
    <Table head={['Attack', ...models.map((m) => QUANTUM.includes(m) ? `${m} (q)` : m)]}
      rows={attacks.map((a) => [a, ...models.map((m) => {
        const x = get(m, a)
        if (!x || x.log2_rop == null) return '—'
        const min = r.cheapest[m]?.attack === a
        return <span style={min ? { color: 'var(--ac)' } : undefined}>{x.log2_rop.toFixed(1)}<span style={{ color: 'var(--mu)' }}> · β {x.beta}</span></span>
      })])} />
    <p className="note">Green is the cheapest attack for that cost model. (q) marks an idealised quantum cost model; read it on its own, not as a difference from a classical one. {r.caveat}</p>
    <p className="note mono" style={{ fontSize: 10.5 }}>{r.parameters.estimator_repr} · estimator {r.estimator_commit.slice(0, 7)} · {r.seconds} s</p>
  </>
}

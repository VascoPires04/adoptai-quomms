import { useState } from 'react'
import { useJob } from '../api'
import { Field, Kpis, Num, RunPanel, Seg, Select, Table, Tag, type Kpi } from '../ui'
import savedJson from '../data/estimator_saved.json'

type Dist = { kind: 'cbd'; eta: number } | { kind: 'gaussian'; sigma: number } | { kind: 'uniform'; a: number; b: number }
interface P { n: number; q: number; m: number | null; secret: Dist; error: Dist; models: string[]; mode: 'rough' | 'full'; include_slow: boolean }

interface Row { model: string; model_kind?: 'classical' | 'quantum'; attack: string; log2_rop: number | null; beta: number | null; d?: number | null; extra?: Record<string, unknown> }
interface Result {
  label: 'estimated'; mode: string; results: Row[]; seconds: number; estimator_commit: string; caveat: string
  cheapest: Record<string, { attack: string; log2_rop: number; beta: number; model_kind: string }>
  parameters: { n: number; q: number; m: number; secret: Dist; error: Dist; estimator_repr: string }
}

// Saved lattice-estimator runs and the Calculator's figures per preset (api/build_estimator_data.py).
interface Ref { core_svp: number; core_svp_primal: number; core_svp_dual: number; adps16_min: number }
interface Saved { source: string; estimator_commit: string; rows: Row[]; reference: Ref }
const SAVED = (savedJson as unknown as { presets: Record<string, Saved> }).presets

const CLASSICAL = ['MATZOV', 'ADPS16', 'BDGL16', 'Kyber', 'GJ21']
const QUANTUM = ['ADPS16-quantum', 'LaaMosPol14', 'ChaLoy21']

type Preset = Pick<P, 'n' | 'q' | 'm' | 'secret' | 'error'> & { note?: string }
const FRODO_NOTE = 'm = n + 8, as in the FrodoKEM paper (p. 23) and the authors’ scripts. The estimator’s own Frodo640 uses n + 16; the result barely moves. The noise table is approximated by a Gaussian of the same σ.'
const AFS_NOTE = 'Key recovery as Module-LWE with B_η1 noise (AFS-KEM, eprint 2026/1581, Fig. 9, Thm 7.2). Compression (du, dv) and η2 are not modelled. Our noise choice reproduces the paper’s printed Core-SVP.'
const MAUL_NOTE = 'Hint-MLWE treated as MLWE with σ = σ₁/√2 = 1 (DAKE, eprint 2025/1755, Sec 5.4). A heuristic, not a tight reduction. m = n + 256 samples, as in Maul.py.'
// ML-KEM as the lattice-estimator models it (estimator/schemes.py: Kyber512/768/1024). Sourced: FIPS 203.
// FrodoKEM (Glabush et al., 2025-10-07), Tables 1 and 3, pp. 19-20. AFS-MLKEM: AFS-KEM Table 2, p. 25.
// Maul: DAKE Table 5 and Maul.py. The non-ML-KEM instances are those of results/*_security.csv.
const PRESETS: Record<string, Preset> = {
  'ML-KEM-512': { n: 512, q: 3329, m: null, secret: { kind: 'cbd', eta: 3 }, error: { kind: 'cbd', eta: 3 } },
  'ML-KEM-768': { n: 768, q: 3329, m: null, secret: { kind: 'cbd', eta: 2 }, error: { kind: 'cbd', eta: 2 } },
  'ML-KEM-1024': { n: 1024, q: 3329, m: null, secret: { kind: 'cbd', eta: 2 }, error: { kind: 'cbd', eta: 2 } },
  'FrodoKEM-640': { n: 640, q: 32768, m: 648, secret: { kind: 'gaussian', sigma: 2.8 }, error: { kind: 'gaussian', sigma: 2.8 }, note: FRODO_NOTE },
  'FrodoKEM-976': { n: 976, q: 65536, m: 984, secret: { kind: 'gaussian', sigma: 2.3 }, error: { kind: 'gaussian', sigma: 2.3 }, note: FRODO_NOTE },
  'FrodoKEM-1344': { n: 1344, q: 65536, m: 1352, secret: { kind: 'gaussian', sigma: 1.4 }, error: { kind: 'gaussian', sigma: 1.4 }, note: FRODO_NOTE },
  'AFS-MLKEM-1': { n: 512, q: 7681, m: null, secret: { kind: 'cbd', eta: 5 }, error: { kind: 'cbd', eta: 5 }, note: AFS_NOTE },
  'AFS-MLKEM-3': { n: 768, q: 7681, m: null, secret: { kind: 'cbd', eta: 4 }, error: { kind: 'cbd', eta: 4 }, note: AFS_NOTE },
  'AFS-MLKEM-5': { n: 1024, q: 7681, m: null, secret: { kind: 'cbd', eta: 3 }, error: { kind: 'cbd', eta: 3 }, note: AFS_NOTE },
  'Maul512': { n: 512, q: 7681, m: 768, secret: { kind: 'gaussian', sigma: 1 }, error: { kind: 'gaussian', sigma: 1 }, note: MAUL_NOTE },
  'Maul768': { n: 768, q: 7681, m: 1024, secret: { kind: 'gaussian', sigma: 1 }, error: { kind: 'gaussian', sigma: 1 }, note: MAUL_NOTE },
  'Maul1024': { n: 1024, q: 9473, m: 1280, secret: { kind: 'gaussian', sigma: 1 }, error: { kind: 'gaussian', sigma: 1 }, note: MAUL_NOTE },
}
const instance = (x: Preset) => ({ n: x.n, q: x.q, m: x.m, secret: x.secret, error: x.error })

const same = (a: Dist, b: Dist) => JSON.stringify(a) === JSON.stringify(b)
/** The preset whose instance a run used, from the parameters the estimator echoes back. */
function presetOf(x: { n: number; q: number; m: number; secret: Dist; error: Dist }): string | null {
  for (const [k, v] of Object.entries(PRESETS))
    if (v.n === x.n && v.q === x.q && (v.m ?? v.n) === x.m && same(v.secret, x.secret) && same(v.error, x.error)) return k
  return null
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
  const [p, setP] = useState<P>({ ...instance(PRESETS['ML-KEM-512']), models: ['MATZOV', 'ADPS16'], mode: 'full', include_slow: false })
  const [preset, setPreset] = useState('ML-KEM-512')
  const { job, log, error, submit, cancel, busy } = useJob<Result>('estimator')
  const set = (q: Partial<P>) => { setP({ ...p, ...q }); setPreset('custom') }
  const toggle = (m: string) => setP({ ...p, models: p.models.includes(m) ? p.models.filter((x) => x !== m) : [...p.models, m] })
  const bad = p.mode === 'full' && !p.models.length ? 'Choose at least one cost model.' :
    p.secret.kind === 'uniform' && p.secret.a >= p.secret.b || p.error.kind === 'uniform' && p.error.a >= p.error.b ? 'Uniform needs a < b.' : null

  const side = <>
    <Field label="Start from"><Select value={preset} onChange={(v) => { if (PRESETS[v]) setP({ ...p, ...instance(PRESETS[v]) }); setPreset(v) }}
      options={[...Object.keys(PRESETS).map((k) => [k, k] as [string, string]), ['custom', 'Your parameters']]} />
      {PRESETS[preset]?.note && <p className="note" style={{ marginTop: 8 }}>{PRESETS[preset].note}</p>}</Field>
    <Field label="Dimension n" value={p.n}><Num value={p.n} min={2} max={8192} onChange={(v) => v != null && set({ n: v })} /></Field>
    <Field label="Modulus q" value={p.q}><Num value={p.q} min={2} max={2 ** 62} onChange={(v) => v != null && set({ q: v })} /></Field>
    <Field label="Samples m" value={p.m ?? 'n'}><Num value={p.m} min={1} max={2 ** 20} placeholder="n" onChange={(v) => set({ m: v })} /></Field>
    <DistEditor label="Secret distribution" value={p.secret} onChange={(d) => set({ secret: d })} />
    <DistEditor label="Error distribution" value={p.error} onChange={(d) => set({ error: d })} />
    <div className="hl"><i>·</i>Evaluation</div>
    <Field label="Mode"><Seg value={p.mode} onChange={(v) => setP({ ...p, mode: v })} options={[['rough', 'Quick (ADPS16)'], ['full', 'Every attack']]} /></Field>
    {p.mode === 'full' && <>
      <Field label="Classical cost models">{CLASSICAL.map((m) =>
        <label className="chk" key={m}><input type="checkbox" checked={p.models.includes(m)} onChange={() => toggle(m)} />{m}</label>)}</Field>
      <Field label="Quantum cost models (idealised)">{QUANTUM.map((m) =>
        <label className="chk" key={m}><input type="checkbox" checked={p.models.includes(m)} onChange={() => toggle(m)} />{m}</label>)}
        <p className="note" style={{ marginTop: 6 }}>Logical operations only: quantum memory (QRAM) is free and there is no error correction. The Quantum tool prices that memory on a real machine.</p></Field>
      <label className="chk"><input type="checkbox" checked={p.include_slow} onChange={() => setP({ ...p, include_slow: !p.include_slow })} />Also arora-gb, bkw, bdd_mitm_hybrid (slow)</label>
    </>}
  </>

  const r = job?.status === 'done' ? job.result : null
  const main = <>
    <RunPanel job={job} log={log} error={error} busy={busy} disabled={bad}
      onRun={() => submit(p.mode === 'rough' ? { ...p, models: ['ADPS16'] } : (p as any))} onCancel={cancel} />
    {r ? <EstimatorResult r={r} /> : SAVED[preset] && <SavedResult name={preset} s={SAVED[preset]} />}
  </>
  return { side, main }
}

/** What the Calculator shows for this preset, so the two pages can be read together. */
function RefNote({ name }: { name: string | null }) {
  const ref = name ? SAVED[name]?.reference : null
  if (!name || !ref) return <p className="note" style={{ marginTop: 0 }}>Full attack costs from the lattice-estimator, in log2 of operations. They are higher than a Core-SVP figure, which counts one shortest-vector search only.</p>
  return <p className="note" style={{ marginTop: 0 }}>Full attack costs from the lattice-estimator, in log2 of operations. For {name} the Calculator&rsquo;s Core-SVP is {ref.core_svp} bits
    (dual {ref.core_svp_dual}, primal {ref.core_svp_primal}): one shortest-vector search at the block size the attack needs, not a full attack.
    Its ADPS16 figure, {ref.adps16_min} bits, is the cheapest attack under the ADPS16 model here.</p>
}

const fmtBits = (x: number) => (Number.isInteger(x) ? x.toFixed(1) : String(+x.toFixed(2)))

function cheapestOf(rows: Row[]) {
  const c: Record<string, Row> = {}
  for (const x of rows) if (x.log2_rop != null && (!c[x.model] || x.log2_rop < c[x.model].log2_rop!)) c[x.model] = x
  return c
}

/** Saved estimator extras (red, guess, mem: log2) as a hover text. */
function extraText(x: Row) {
  const e = x.extra ?? {}
  const part = (k: string, l: string) => typeof e[k] === 'number' ? `${l} 2^${e[k]}` : null
  return [part('red', 'reduction'), part('guess', 'guessing'), part('svp', 'final SVP'), part('mem', 'memory')].filter(Boolean).join(' · ')
}

function AttackTable({ rows }: { rows: Row[] }) {
  const models = [...new Set(rows.map((x) => x.model))]
  const attacks = [...new Set(rows.map((x) => x.attack))]
  const cheap = cheapestOf(rows)
  const get = (m: string, a: string) => rows.find((x) => x.model === m && x.attack === a)
  return <Table head={['Attack', ...models.map((m) => QUANTUM.includes(m) ? `${m} (q)` : m)]}
    rows={attacks.map((a) => [a, ...models.map((m) => {
      const x = get(m, a)
      if (!x || x.log2_rop == null) return '—'
      return <span title={extraText(x) || undefined} style={cheap[m] === x ? { color: 'var(--ac)' } : undefined}>{fmtBits(x.log2_rop)}
        {x.beta != null && <span style={{ color: 'var(--mu)' }}> · β {x.beta}</span>}</span>
    })])} />
}

/** Memory: the sieve list at the cheapest attack's block size, and what the estimator itself reports. */
function MemoryNote({ rows }: { rows: Row[] }) {
  const best = Object.values(cheapestOf(rows)).filter((x) => x.beta != null && !QUANTUM.includes(x.model)).sort((a, b) => a.log2_rop! - b.log2_rop!)[0]
  const mem = rows.filter((x) => typeof x.extra?.mem === 'number').sort((a, b) => (a.extra!.mem as number) - (b.extra!.mem as number))[0]
  if (!best && !mem) return null
  return <p className="note">Memory.{best && <> A sieve at block size β keeps about (4/3)^(β/2) = 2^(0.2075·β) vectors. At β = {best.beta} ({best.attack} under {best.model}),
    that is 2^{Math.round(0.2075 * best.beta!)} vectors (standard sieve-list size, not an estimator output).</>}
    {mem && <> The estimator reports memory only for some attacks: 2^{mem.extra!.mem as number} for {mem.attack} under {mem.model}.</>} Hover a cell for the cost parts.</p>
}

function SavedResult({ name, s }: { name: string; s: Saved }) {
  const cheap = cheapestOf(s.rows)
  const kpis: Kpi[] = Object.entries(cheap).map(([m, c]) => ({
    cap: m, value: fmtBits(c.log2_rop!), unit: 'bits', label: 'estimated',
    sub: `${c.attack}${c.beta != null ? `, β = ${c.beta}` : ''}${QUANTUM.includes(m) ? ' · quantum model' : ''}`,
  }))
  return <>
    <div className="h4">Saved run for {name} <Tag label="estimated" /></div>
    <p className="note" style={{ marginTop: 0 }}>From {s.source}, lattice-estimator {s.estimator_commit.slice(0, 7)}, shown without running anything.
      {s.rows.every((x) => x.beta == null) && ' Block sizes were not saved for this scheme.'} Run to recompute with the models you chose.</p>
    <RefNote name={name} />
    <Kpis items={kpis} />
    <AttackTable rows={s.rows} />
    <MemoryNote rows={s.rows} />
  </>
}

function EstimatorResult({ r }: { r: Result }) {
  const kpis: Kpi[] = [...new Set(r.results.map((x) => x.model))].map((m) => {
    const c = r.cheapest[m]
    return { cap: m, value: c ? fmtBits(c.log2_rop) : '—', unit: 'bits', label: 'estimated',
      sub: c ? `${c.attack}, β = ${c.beta}${c.model_kind === 'quantum' ? ' · quantum model' : ''}` : 'no finite estimate' }
  })
  return <>
    <div className="h4">Cheapest attack per cost model</div>
    <RefNote name={presetOf(r.parameters)} />
    <Kpis items={kpis} />
    <AttackTable rows={r.results} />
    <MemoryNote rows={r.results} />
  </>
}

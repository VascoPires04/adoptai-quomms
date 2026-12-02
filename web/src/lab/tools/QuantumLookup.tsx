// Lab Quantum, lookup mode: precomputed rows only (M11 quantum sieving, M10 quantum enumeration).
// Spec and amendments: docs/context/briefs-2026-12-02.md. Two cards, never one axis, column or chart for both.
// These numbers never sit next to Core-SVP bits, net bits or the toy circuit numbers.
import { useEffect, useState, type ReactNode } from 'react'
import type { Label } from '../api'
import {
  CX_VARIANTS, cxView, HASHINGS, hashingBars, loadM11, log10YearsFromLog2Seconds, M10_FITS,
  M10_VARIANTS, pickM10, pickM11, SCHEMES, sci, sciFromLog10, text, betaInput,
  type CxVariant, type Hashing, type M10Data, type M11Data, type M11Sel, type Qram, type Sieve,
} from '../data/quantumLookup'
import m10json from '../data/quantum_m10.json'
import { Field, fB, Kpis, Select, Seg, Tag } from '../ui'

const m10 = m10json as unknown as M10Data

/** 4.63 × 10^7, or the plain number below a million. */
function Num({ x }: { x: number | null | undefined }) {
  if (x == null) return <>—</>
  if (Math.abs(x) < 1e6) return <>{Number.isInteger(x) ? fB(x) : x.toPrecision(3)}</>
  const { m, e } = sci(x)
  return <>{m} × 10<sup>{e}</sup></>
}
function Pow10({ l10 }: { l10: number }) {
  const { m, e } = sciFromLog10(l10)
  return <>{m} × 10<sup>{e}</sup></>
}
const lab = (t: string): Label => (t.split(/[ ,(]/)[0] as Label)

/** Runtime per search: log2 seconds first, years beside it (Amendment 3). */
function PerSearch({ l2 }: { l2: number }) {
  return <>2<sup>{l2.toFixed(1)}</sup> s <span className="q-yr">≈ <Pow10 l10={log10YearsFromLog2Seconds(l2)} /> years</span></>
}

export function useLookup() {
  const [d, setD] = useState<M11Data | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { let on = true; loadM11().then((x) => on && setD(x), (e) => on && setErr(String(e))); return () => { on = false } }, [])
  const [s, setS] = useState<M11Sel>({ scheme: 'ML-KEM', level: 1, sieve: 'NV', hashing: 'plain', qram: 'unit' })
  const [cx, setCx] = useState<CxVariant>('base')
  const [v10, setV10] = useState<string>('ML-KEM-512')
  const [fit, setFit] = useState<string>('ABLR21')
  const set = (q: Partial<M11Sel>) => setS({ ...s, ...q })
  const paramSet = d ? pickM11(d, s).param_set : ''

  const side = <>
    <div className="hl"><i>·</i>Sieving card (M11)</div>
    <Field label="Scheme"><Select value={s.scheme} onChange={(v) => set({ scheme: v })} options={SCHEMES} /></Field>
    <Field label="Level" value={paramSet}><Seg value={s.level} onChange={(v) => set({ level: v })} options={[[1, '1'], [3, '3'], [5, '5']]} /></Field>
    <Field label="Sieve"><Seg<Sieve> value={s.sieve} onChange={(v) => set({ sieve: v })} options={[['NV', 'NV'], ['Gauss', 'Gauss']]} /></Field>
    <Field label="Hashing"><Select<Hashing> value={s.hashing} onChange={(v) => set({ hashing: v })} options={HASHINGS} /></Field>
    <Field label="QRAM"><Seg<Qram> value={s.qram} onChange={(v) => set({ qram: v })} options={[['unit', 'Unit cost (free)'], ['priced', 'Priced']]} /></Field>
    <Field label="CX variant"><Select<CxVariant> value={cx} onChange={setCx} options={CX_VARIANTS} /></Field>
    <div className="hl"><i>·</i>Enumeration card (M10)</div>
    <Field label="M10 level"><Seg value={v10} onChange={setV10} options={M10_VARIANTS.map((v) => [v, v.replace('ML-KEM-', '')] as [string, string])} /></Field>
    <Field label="Enumeration fit"><Seg value={fit} onChange={setFit} options={M10_FITS.map((f) => [f, f] as [string, string])} /></Field>
  </>

  const main = <>
    <div className="note q-lead">Precomputed rows. Attacker cost for one quantum step, on Alice &amp; Bob's cat-qubit estimator. Two models on two cards: never compare them on one scale.</div>
    {err && <div className="warn hot">The M11 rows did not load: {err}</div>}
    {!d && !err && <div className="note">Loading the M11 rows…</div>}
    {d && <M11Card d={d} s={s} cx={cx} />}
    <M10Card variant={v10} fit={fit} />
  </>
  return { side, main }
}

function CardHead({ title, sub, tags }: { title: string; sub: string; tags: ReactNode }) {
  return <div className="q-hd"><div><h3>{title}</h3><p>{sub}</p></div><div className="q-tags">{tags}</div></div>
}

export function M11Card({ d, s, cx }: { d: M11Data; s: M11Sel; cx: CxVariant }) {
  const r = pickM11(d, s)
  const v = cxView(r, cx)
  const b = betaInput(d, r.param_set)
  const unit = r.qram_mode === 'unit'
  const unknown = (why: string | null) => <span className="q-unk">Unknown: {why}</span>
  const physLabel = v.phys.label
  const notBase = cx !== 'base' ? 'Computed for base CX only.' : ''
  return <section className="q-card" id="q-m11">
    <CardHead title={`Quantum sieving · ${r.param_set}`} sub={`${r.sieve === 'NV' ? 'NVSieve' : 'GaussSieve'}, one Grover search in one sieve call (2024/1692 Sec 8.1)`}
      tags={<>
        <span className={`q-qram ${unit ? '' : 'pr'}`}>{unit ? d.notes.qram_unit_header : 'QRAM: priced'}</span>
        <span className="q-pill">Error budget 10<sup>−3</sup> per iteration (assumed)</span>
        <Tag label="estimated" />
      </>} />
    {unit
      ? <div className="note q-sm">QRAM queries cost nothing and the QRAM memory is not counted, in every physical number on this card.</div>
      : <div className="note q-sm">{text(d, r, 'qram_model')}. Physical numbers are unknown where the counts pass the estimator's limits. Logical counts are shown.</div>}
    {r.derived.scheme_display_note && <div className="note q-sm">FrodoKEM {r.derived.scheme_display_note}.</div>}
    <Kpis items={[
      { cap: 'Logical qubits (pre-layout)', value: <Num x={r.logical_qubits_prelayout} />, label: 'estimated' },
      { cap: 'Toffoli per Grover iteration', value: <Num x={r.logical_toffoli_per_iteration} />, label: 'estimated' },
      { cap: 'CX per Grover iteration', value: v.logicalCx == null ? '—' : <Num x={v.logicalCx} />, label: v.logicalCx == null ? 'unknown' : v.logicalCxLabel,
        tag: v.logicalCx == null ? 'Not computed' : undefined,
        sub: cx === 'base' ? undefined : cx === 'no_mult_adders' ? 'multiplier inner adders set to 0' : `${cx === 'x0.5' ? '× 0.5' : '× 2'} applies to the physical estimate only` },
      { cap: 'Grover iterations per search', value: <Num x={r.grover_iterations_per_search} />, label: 'estimated', sub: <>list searched |C| = <Num x={r.candidate_list_size} /></> },
    ]} />
    <Kpis items={[
      { cap: 'Physical qubits', value: v.phys.physical_qubits == null ? '—' : <Num x={v.phys.physical_qubits} />, label: physLabel,
        sub: v.phys.unknown_reason ? unknown(v.phys.unknown_reason) : cx === 'base' ? 'as published design, not a minimum' : v.phys.label_text },
      { cap: 'Serial runtime per iteration (anb)', value: v.phys.serial_runtime_s_per_iteration == null ? '—' : <><Num x={v.phys.serial_runtime_s_per_iteration} /> s</>, label: physLabel,
        sub: v.phys.unknown_reason ? unknown(v.phys.unknown_reason) : 'gates one after another' },
      { cap: 'Runtime per search', value: v.perSearch == null ? '—' : <PerSearch l2={v.perSearch} />,
        label: v.perSearch == null ? 'unknown' : 'estimated', tag: v.perSearch == null ? (notBase ? 'Not computed' : undefined) : 'Estimated, lower bound',
        sub: v.perSearch == null ? (notBase || unknown(v.phys.unknown_reason)) : 'estimated, lower bound, attacker cost' },
      { cap: 'Code distance', value: v.codeDistance ?? '—', label: v.codeDistance == null ? 'unknown' : 'estimated',
        tag: v.codeDistance == null && notBase ? 'Not computed' : undefined, sub: v.codeDistance == null ? (notBase || unknown(v.phys.unknown_reason)) : 'repetition code' },
    ]} />
    <div className="note q-sm">{d.notes.primal_dual} Here: primal β = {r.beta}, sieve dimension D = {r.D}{b ? `, dual β = ${b.beta_dual} (information only)` : ''}.</div>
    <Caveats />
    <HashBars d={d} s={s} />
    <details className="q-src"><summary>Sources and inputs for this row</summary>
      <dl>
        <dt>Source</dt><dd>{text(d, r, 'source')}</dd>
        <dt>Cost model</dt><dd>{text(d, r, 'cost_model')}</dd>
        <dt>Citation note</dt><dd>{d.notes.cat_citation}</dd>
        <dt>Physical label</dt><dd>{text(d, r, 'physical_label')}</dd>
        <dt>Runtime label</dt><dd>{text(d, r, 'physical_scaled_label')}</dd>
        <dt>Runtime note</dt><dd>{text(d, r, 'physical_serial_runtime_note')}</dd>
        <dt>List size</dt><dd>{text(d, r, 'list_label')}; {text(d, r, 'list_source')}; {text(d, r, 'fit_range_text')}</dd>
        <dt>Dimension D</dt><dd>{text(d, r, 'D_label')}</dd>
        <dt>Inputs</dt><dd>{text(d, r, 'inputs')}</dd>
        <dt>Row</dt><dd>m11_sieve_rows.csv row_id {r.row_id}, headline {r.headline}</dd>
      </dl></details>
  </section>
}

function Caveats() {
  return <ul className="q-cav">
    <li>Runtime is anb's serial runtime and a lower bound. Attacker cost, not a date.</li>
    <li>About 65 % of the CX (unit QRAM rows) is the multipliers' inner adders: assumed, counted from Gidney's adder, which 2024/1692 cites.</li>
    <li>Scope: one Grover search of one sieve call. Not the whole sieve, not BKZ.</li>
    <li>anb-estimator 0.4.0, cat qubits and repetition code. Default hardware: assumed, unchecked (no source states its values).</li>
    <li>Physical qubits are anb's output for Doriguello's parallel design, as published. A narrower machine is possible but slower. Not a minimum.</li>
  </ul>
}

function HashBars({ d, s }: { d: M11Data; s: M11Sel }) {
  const bars = hashingBars(d, s)
  const max = Math.max(...bars.map((b) => b.log2))
  return <div className="q-hash">
    <div className="h4">Hashing changes the number of iterations, not the cost of one</div>
    <div className="note q-sm">Hashing is classical. It shrinks the list Grover searches, so iterations fall by about √|C|. Cost per iteration: {d.notes.hashing.text}, unit QRAM. With priced QRAM it grows with |C|.</div>
    <div className="q-bars" role="list">{bars.map((b) => <div role="listitem" key={b.hashing} className={`q-bar ${b.hashing === s.hashing ? 'on' : ''}`}>
      <span className="q-bn">{b.name}</span>
      <span className="q-bt"><i style={{ width: `${(b.log2 / max) * 100}%` }} className={b.sensitivityOnly ? 'lsf' : ''} /></span>
      <span className="q-bv">2<sup>{b.log2.toFixed(1)}</sup></span></div>)}</div>
    <div className="q-axis">Bar length: log<sub>2</sub> of Grover iterations per search. <Tag label="estimated" /></div>
  </div>
}

export function M10Card({ variant, fit }: { variant: string; fit: string }) {
  const r = pickM10(m10, variant, fit)
  const n = m10.notes
  const ps = r.derived['log2_runtime_s_per_search_no_depth']
  const psDepth = r.derived['log2_runtime_s_per_search_maxdepth_2^96']
  return <section className="q-card" id="q-m10">
    <CardHead title={`Quantum enumeration · ${r.variant}`} sub={`Grover tag search, enumeration fit ${r.enumeration_fit}. ML-KEM only.`}
      tags={<>
        <span className="tg t-b">Provenance incomplete</span>
        <span className="q-pill">Error budget 1/3 (anb error_total)</span>
        <span className="q-pill">QRAM: not stated</span>
        <Tag label="estimated" />
      </>} />
    <div className="warn">Estimated, extrapolated from d ≤ 56, not evidence. Not for the pitch. A separate model from the sieving card: {n.beta_note}.</div>
    <Kpis items={[
      { cap: 'Logical qubits', value: <Num x={r.logical_qubits} />, label: 'estimated' },
      { cap: 'Toffoli per Grover iteration', value: <Num x={r.ccx_per_iteration} />, label: 'estimated' },
      { cap: 'CX per Grover iteration', value: <Num x={r.cx_per_iteration} />, label: 'estimated' },
      { cap: 'Grover iterations per search', value: <>2<sup>{r.log2_iterations_no_depth.toFixed(1)}</sup></>, label: 'estimated',
        sub: <>2<sup>{r['log2_iterations_maxdepth_2^96'].toFixed(1)}</sup> with depth limit 2<sup>96</sup></> },
    ]} />
    <Kpis items={[
      { cap: 'Physical qubits', value: <Num x={r.physical_qubits} />, label: lab(r.derived.physical_label), tag: 'Estimated, lower bound' },
      { cap: 'Serial runtime per iteration (anb)', value: <><Num x={r.derived.runtime_s_per_iteration} /> s</>, label: 'estimated' },
      { cap: 'Runtime per search', value: <PerSearch l2={ps} />, label: 'estimated', tag: 'Estimated, lower bound',
        sub: <>estimated, lower bound, attacker cost · with depth limit: 2<sup>{psDepth.toFixed(1)}</sup> s</> },
      { cap: 'Code distance', value: r.code_distance, label: 'estimated', sub: 'repetition code' },
    ]} />
    <details className="q-src"><summary>Sources and inputs</summary>
      <dl>
        <dt>Provenance</dt><dd>Incomplete: {m10.provenance.reason}.</dd>
        <dt>Label</dt><dd>{r.label}; {n.label}. {n.label_source}.</dd>
        <dt>Estimator</dt><dd>anb-estimator {n.anb_version}, error_total {n.anb_error_total.toFixed(3)}. {n.anb_assumption}.</dd>
        <dt>Hardware</dt><dd>{n.anb_hardware}.</dd>
        <dt>Citation note</dt><dd>{n.cat_citation}</dd>
        <dt>Runtime</dt><dd>{r.derived.log2_runtime_label}. {r.derived.runtime_s_per_iteration_label}.</dd>
        <dt>Scope</dt><dd>{n.scope}</dd>
      </dl></details>
  </section>
}

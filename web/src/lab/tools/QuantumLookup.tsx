// Lab Quantum lookup: precomputed rows only (M11 quantum sieving, M10 quantum enumeration).
// Layout and wording: docs/context/briefs-2026-12-02.md, amendments 9 to 14 (override the earlier spec).
// Audience: the public, military and stakeholders; readable in 30 seconds, complete in the fold.
// These numbers never sit next to Core-SVP bits or net bits. Never "secure for N years".
import { useEffect, useState } from 'react'
import type { Label } from '../api'
import {
  betaInput, cxView, HASHINGS, hashingBars, LEVELS, loadM11, log10YearsFromLog2Seconds, M10_FITS, pickM10, pickM11,
  plainCount, plainReason, plainYears, SCHEMES, sci, text, yearsGrid,
  type Hashing, type M10Data, type M10Row, type M11Data, type M11Sel, type Qram, type Sieve,
} from '../data/quantumLookup'
import m10json from '../data/quantum_m10.json'
import { Field, fB, Kpis, Select, Seg, Tag, Table, type Kpi } from '../ui'

const m10 = m10json as unknown as M10Data
const M10_BY_LEVEL: Record<number, string> = { 1: 'ML-KEM-512', 3: 'ML-KEM-768', 5: 'ML-KEM-1024' }
const ATTACKER = 'Attacker time, estimated lower bound'

// ---------------------------------------------------------------- small formats
function Num({ x }: { x: number | null | undefined }) {
  if (x == null) return <>—</>
  if (Math.abs(x) < 1e6) return <>{Number.isInteger(x) ? fB(x) : x.toLocaleString('en-US', { maximumSignificantDigits: 3 })}</>
  const { m, e } = sci(x)
  return <>{m} × 10<sup>{e}</sup></>
}
function Big({ v }: { v: { m: string; e: number } | string }) {
  return typeof v === 'string' ? <>{v}</> : <>{v.m} × 10<sup>{v.e}</sup></>
}
const pow2 = (l2: number) => <>2<sup>{l2.toFixed(1)}</sup></>
const fmtYears = (l10: number) => { const y = plainYears(l10); return typeof y.big === 'string' ? y.big : `${y.big.m} × 10^${y.big.e}` }

// ---------------------------------------------------------------- the hook the tool uses
export function useLookup() {
  const [d, setD] = useState<M11Data | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { let on = true; loadM11().then((x) => on && setD(x), (e) => on && setErr(String(e))); return () => { on = false } }, [])
  const [s, setS] = useState<M11Sel>({ scheme: 'ML-KEM', level: 1, sieve: 'NV', hashing: 'plain', qram: 'unit' })
  const [fit, setFit] = useState<string>('ABLR21')
  const set = (q: Partial<M11Sel>) => setS({ ...s, ...q })

  const side = <div className="q-side">
    <p>What one quantum search inside the best known attack would cost an attacker, on a cat-qubit machine as modelled by Alice &amp; Bob's estimator.</p>
    <p>Choose the scheme and level in the card.</p>
    <p>The years are a lower bound on attacker time for one search. They are not a security level and not a date.</p>
  </div>

  const main = <>
    {err && <div className="warn hot">The data did not load: {err}</div>}
    {!d && !err && <div className="note">Loading…</div>}
    {d && <>
      <Summary d={d} s={s} />
      <M11Card d={d} s={s} set={set} />
      <M10Card s={s} fit={fit} setFit={setFit} />
      <Assumptions d={d} s={s} fit={fit} />
    </>}
  </>
  return { side, main }
}

// ---------------------------------------------------------------- (a) one plain sentence
export function Summary({ d, s }: { d: M11Data; s: M11Sel }) {
  const r = pickM11(d, s)
  const v = cxView(r, 'base')
  const lsf = s.hashing === 'spherical_lsf' ? ' (LSF hashing is a sensitivity case only)' : ''
  if (v.perSearch == null || v.phys.physical_qubits == null)
    return <p className="q-sum">For <b>{r.param_set}</b>, with priced quantum memory the estimator gives no number: {plainReason(v.phys.unknown_reason)}.</p>
  const y = plainYears(log10YearsFromLog2Seconds(v.perSearch))
  return <p className="q-sum">For <b>{r.param_set}</b>, one quantum search inside the sieving attack would take an attacker at least{' '}
    <b><Big v={y.big} /> years</b>{y.words ? ` (${y.words})` : ''} on about <b>{plainCount(v.phys.physical_qubits)} physical cat qubits</b>
    {r.qram_mode === 'unit' ? ', with free quantum memory' : ''}{lsf}. A full attack needs very many such searches.</p>
}

// ---------------------------------------------------------------- (b) to (d) the sieving card
export function M11Card({ d, s, set }: { d: M11Data; s: M11Sel; set: (q: Partial<M11Sel>) => void }) {
  const r = pickM11(d, s)
  const v = cxView(r, 'base')
  const unit = r.qram_mode === 'unit'
  return <section className="q-card" id="q-m11">
    <div className="q-hd"><div><h3>Quantum sieving · {r.param_set}</h3><p>Estimated lower bound. One search of one sieve step.</p></div>
      <span className={`q-qram ${unit ? '' : 'pr'}`}>{unit ? d.notes.qram_unit_header : 'QRAM: priced'}</span></div>
    <div className="q-ctl">
      <Field label="Scheme"><Select value={s.scheme} onChange={(x) => set({ scheme: x })} options={SCHEMES} /></Field>
      <Field label="Level"><Seg value={s.level} onChange={(x) => set({ level: x })} options={LEVELS.map((l) => [l, String(l)] as [number, string])} /></Field>
      <Field label="Sieve"><Seg<Sieve> value={s.sieve} onChange={(x) => set({ sieve: x })} options={[['NV', 'NV'], ['Gauss', 'Gauss']]} /></Field>
      <Field label="Hashing"><Select<Hashing> value={s.hashing} onChange={(x) => set({ hashing: x })} options={HASHINGS} /></Field>
      <Field label="Quantum memory"><Seg<Qram> value={s.qram} onChange={(x) => set({ qram: x })} options={[['unit', 'Free'], ['priced', 'Priced']]} /></Field>
    </div>
    {r.derived.scheme_display_note && <div className="note q-sm">FrodoKEM {r.derived.scheme_display_note}.</div>}
    <KeyNumbers years={v.perSearch} reason={v.phys.unknown_reason} items={[
      { cap: 'Physical qubits', value: v.phys.physical_qubits == null ? 'Unknown' : <Num x={v.phys.physical_qubits} />, label: v.phys.label,
        sub: v.phys.unknown_reason ? plainReason(v.phys.unknown_reason) : `about ${plainCount(v.phys.physical_qubits!)} cat qubits` },
      { cap: 'Logical qubits', value: <Num x={r.logical_qubits_prelayout} />, label: 'estimated', sub: 'before layout' },
      { cap: 'Time per Grover step', value: v.phys.serial_runtime_s_per_iteration == null ? 'Unknown' : <><Num x={v.phys.serial_runtime_s_per_iteration} /> s</>,
        label: v.phys.label, sub: v.phys.unknown_reason ? plainReason(v.phys.unknown_reason) : 'gates one after another' },
      { cap: 'Grover steps per search', value: <Num x={r.grover_iterations_per_search} />, label: 'estimated' },
    ]} />
    <YearsChart d={d} s={s} />
    <HashBars d={d} s={s} />
  </section>
}

function KeyNumbers({ years, reason, items, small }: { years: number | null; reason: string | null; items: Kpi[]; small?: boolean }) {
  const y = years == null ? null : plainYears(log10YearsFromLog2Seconds(years))
  return <div className={`q-keys ${small ? 'sm' : ''}`}>
    <div className="q-big">
      <div className="cap"><span>Attacker years, one search</span>{y ? <span className="tg t-e">{ATTACKER}</span> : <Tag label="unknown" />}</div>
      {y ? <><div className="q-yv"><Big v={y.big} /> <small>years</small></div>
        <div className="q-ys">{y.words && <>{y.words} · </>}{pow2(years!)} s</div></>
        : <><div className="q-yv">Unknown</div><div className="q-ys">{plainReason(reason)}</div></>}
    </div>
    <Kpis items={items} />
  </div>
}

// ---------------------------------------------------------------- (c) the one chart: attacker years per scheme and level
// Focus and context: the chosen scheme in the accent, the others in one muted grey (validated pair,
// dataviz validate_palette.js: normal ΔE 17.8, deutan 17.7). Identity by marker shape and direct label.
const FOCUS = '#9BB27C', CONTEXT = '#6E7A75', TXT = '#DDE2DE', MU = '#98A39E', GRID = '#26303A'
const SHAPES = ['circle', 'square', 'triangle', 'diamond'] as const
function Marker({ shape, x, y, r, fill }: { shape: typeof SHAPES[number]; x: number; y: number; r: number; fill: string }) {
  if (shape === 'circle') return <circle cx={x} cy={y} r={r} fill={fill} />
  if (shape === 'square') return <rect x={x - r * 0.9} y={y - r * 0.9} width={r * 1.8} height={r * 1.8} rx={1.5} fill={fill} />
  if (shape === 'triangle') return <path d={`M${x},${y - r * 1.15} L${x + r * 1.1},${y + r * 0.8} L${x - r * 1.1},${y + r * 0.8} Z`} fill={fill} />
  return <path d={`M${x},${y - r * 1.2} L${x + r * 1.1},${y} L${x},${y + r * 1.2} L${x - r * 1.1},${y} Z`} fill={fill} />
}

export function YearsChart({ d, s }: { d: M11Data; s: M11Sel }) {
  const grid = yearsGrid(d, s.sieve, s.hashing, s.qram)
  const vals = grid.flatMap((g) => g.points.map((p) => p.log10Years)).filter((v): v is number => v != null)
  const title = <div className="h4">Attacker years for one search, per scheme and level <span className="q-h4s">({s.sieve} sieve, {HASHINGS.find((h) => h[0] === s.hashing)![1]}{s.qram === 'priced' ? ', priced memory' : ''})</span></div>
  if (!vals.length) return <div className="q-chart">{title}<div className="note q-sm">With priced quantum memory the estimator gives no number for any scheme here: the counts are beyond what it can handle.</div></div>
  const W = 600, H = 250, pl = 54, pr = 112, pt = 12, pb = 34
  const lo = Math.floor(Math.min(...vals)), hi = Math.ceil(Math.max(...vals))
  const span = Math.max(hi - lo, 1), step = span > 20 ? 5 : span > 8 ? 2 : 1
  const y0 = Math.floor(lo / step) * step, y1 = Math.ceil(hi / step) * step
  const X = (i: number) => pl + 20 + (i * (W - pl - pr - 40)) / (LEVELS.length - 1)
  const Y = (v: number) => pt + (1 - (v - y0) / (y1 - y0 || 1)) * (H - pt - pb)
  const ticks: number[] = []; for (let v = y0; v <= y1; v += step) ticks.push(v)
  // direct labels at the right end, pushed apart so they never overlap
  const ends = grid.map((g, k) => { const p = [...g.points].reverse().find((q) => q.log10Years != null); return { k, y: p ? Y(p.log10Years!) : null } })
    .filter((e): e is { k: number; y: number } => e.y != null).sort((a, b) => a.y - b.y)
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13
  // draw the chosen scheme last, on top
  const order = grid.map((_, k) => k).sort((a, b) => (grid[a].scheme === s.scheme ? 1 : 0) - (grid[b].scheme === s.scheme ? 1 : 0))
  return <div className="q-chart">
    {title}
    <div className="q-leg">{grid.map((g, k) => <span key={g.scheme} className={g.scheme === s.scheme ? 'on' : ''}>
      <svg width="12" height="12" aria-hidden="true"><Marker shape={SHAPES[k]} x={6} y={6} r={4} fill={g.scheme === s.scheme ? FOCUS : CONTEXT} /></svg>{g.name}</span>)}
      <span className="tg t-e">{ATTACKER}</span></div>
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Attacker years for one search, log scale, per scheme at levels 1, 3 and 5. The values are in the table under Assumptions and sources.">
      {ticks.map((v) => <g key={v}><line x1={pl} x2={W - pr + 8} y1={Y(v)} y2={Y(v)} stroke={GRID} />
        <text x={pl - 8} y={Y(v) + 4} textAnchor="end" fill={MU} fontSize="10.5">10<tspan dy="-5" fontSize="8">{v}</tspan></text></g>)}
      {LEVELS.map((l, i) => <text key={l} x={X(i)} y={H - pb + 18} textAnchor="middle" fill={MU} fontSize="10.5">Level {l}</text>)}
      <text transform={`translate(12 ${(pt + H - pb) / 2}) rotate(-90)`} textAnchor="middle" fill={MU} fontSize="10">years (log scale)</text>
      {order.map((k) => {
        const g = grid[k], on = g.scheme === s.scheme, c = on ? FOCUS : CONTEXT
        const pts = g.points.map((p, i) => (p.log10Years == null ? null : [X(i), Y(p.log10Years)] as [number, number]))
        const segs: string[] = []
        for (let i = 1; i < pts.length; i++) { const a = pts[i - 1], b = pts[i]; if (a && b) segs.push(`M${a[0]},${a[1]} L${b[0]},${b[1]}`) }
        return <g key={g.scheme}>
          {segs.length > 0 && <path d={segs.join(' ')} fill="none" stroke={c} strokeWidth={on ? 2.4 : 1.6} />}
          {g.points.map((p, i) => { const pt0 = pts[i]; return pt0 && <g key={p.level}>
            {on && p.level === s.level && <circle cx={pt0[0]} cy={pt0[1]} r={9} fill="none" stroke={FOCUS} strokeWidth="1.5" />}
            <Marker shape={SHAPES[k]} x={pt0[0]} y={pt0[1]} r={on ? 5 : 4.2} fill={c} />
            <circle cx={pt0[0]} cy={pt0[1]} r={12} fill="transparent"><title>{`${p.paramSet}: ${fmtYears(p.log10Years!)} years (2^${p.log2s!.toFixed(1)} s), attacker time, estimated lower bound`}</title></circle>
          </g> })}
        </g>
      })}
      {ends.map((e) => { const on = grid[e.k].scheme === s.scheme; return <text key={e.k} x={W - pr + 14} y={e.y + 4} fill={on ? TXT : MU} fontSize="11" fontWeight={on ? 600 : 400}>{grid[e.k].name}</text> })}
    </svg>
  </div>
}

// ---------------------------------------------------------------- (d) hashing bars
function HashBars({ d, s }: { d: M11Data; s: M11Sel }) {
  const bars = hashingBars(d, s)
  const max = Math.max(...bars.map((b) => b.log2))
  return <div className="q-hash">
    <div className="h4">Hashing: fewer Grover steps, same cost per step</div>
    <div className="note q-sm">Hashing is a classical trick that shortens the list each search looks through. The cost of one step stays almost unchanged (under 0.02 %).</div>
    <div className="q-bars" role="list">{bars.map((b) => <div role="listitem" key={b.hashing} className={`q-bar ${b.hashing === s.hashing ? 'on' : ''}`}>
      <span className="q-bn">{b.name}</span>
      <span className="q-bt"><i style={{ width: `${(b.log2 / max) * 100}%` }} className={b.sensitivityOnly ? 'lsf' : ''} /></span>
      <span className="q-bv">{pow2(b.log2)}</span></div>)}</div>
    <div className="q-axis">Grover steps per search, bar length on a log scale. <Tag label="estimated" /></div>
  </div>
}

// ---------------------------------------------------------------- (e) the enumeration card: below, smaller
export function M10Card({ s, fit, setFit }: { s: M11Sel; fit: string; setFit: (f: string) => void }) {
  const ml = s.scheme === 'ML-KEM'
  const head = <div className="q-hd"><div><h3>Quantum enumeration{ml ? ` · ${M10_BY_LEVEL[s.level]}` : ''}</h3>
    <p>A second attack method and a separate model. Never compare it on one scale with the sieving card.</p></div>
    {ml && <span className="tg t-b">Provenance incomplete</span>}</div>
  if (!ml) return <section className="q-card sm" id="q-m10">{head}
    <div className="q-nc">Not computed (enumeration was run for ML-KEM only)</div></section>
  const r = pickM10(m10, M10_BY_LEVEL[s.level], fit)
  return <section className="q-card sm" id="q-m10">{head}
    <div className="note q-sm">Estimated, extrapolated from small runs (d ≤ 56). Not evidence.</div>
    <div className="q-ctl"><Field label="Enumeration fit"><Seg value={fit} onChange={setFit} options={M10_FITS.map((f) => [f, f] as [string, string])} /></Field></div>
    <KeyNumbers small years={r.derived['log2_runtime_s_per_search_no_depth']} reason={null} items={[
      { cap: 'Physical qubits', value: <Num x={r.physical_qubits} />, label: 'estimated', tag: 'Estimated, lower bound', sub: `about ${plainCount(r.physical_qubits)} cat qubits` },
      { cap: 'Logical qubits', value: <Num x={r.logical_qubits} />, label: 'estimated' },
      { cap: 'Time per Grover step', value: <><Num x={r.derived.runtime_s_per_iteration} /> s</>, label: 'estimated' },
      { cap: 'Grover steps per search', value: pow2(r.log2_iterations_no_depth), label: 'estimated', sub: 'no depth limit' },
    ]} />
  </section>
}

// ---------------------------------------------------------------- (f) everything else, folded
export function Assumptions({ d, s, fit }: { d: M11Data; s: M11Sel; fit: string }) {
  const r = pickM11(d, s)
  const b = betaInput(d, r.param_set)
  const base = cxView(r, 'base'), h = cxView(r, 'x0.5'), x2 = cxView(r, 'x2'), nm = cxView(r, 'no_mult_adders')
  const q = (v: typeof base) => v.phys.physical_qubits == null ? 'unknown' : plainCount(v.phys.physical_qubits)
  const t = (v: typeof base) => v.phys.serial_runtime_s_per_iteration == null ? 'unknown' : `${v.phys.serial_runtime_s_per_iteration.toPrecision(3)} s`
  const m = s.scheme === 'ML-KEM' ? pickM10(m10, M10_BY_LEVEL[s.level], fit) : null
  const grid = yearsGrid(d, s.sieve, s.hashing, s.qram)
  const lab = (x: string): Label => (x.split(/[ ,(]/)[0] as Label)
  return <details className="q-src" id="q-fold"><summary>Assumptions and sources</summary>
    <h4>Read with care</h4>
    <ul className="q-cav">
      <li>The years are anb's serial runtime times the number of Grover steps: a lower bound on attacker time, not a date and not a security level.</li>
      <li>Scope: one Grover search inside one sieve step. Not the whole sieve, not the whole attack (BKZ).</li>
      <li>"QRAM: free" means quantum memory queries cost nothing and the memory itself is not counted, in every physical number on the card. With priced memory the estimator gives no number for the main rows.</li>
      <li>Physical qubits are anb's output for Doriguello's parallel design, as published. A narrower machine is possible but slower. Not a minimum.</li>
      <li>anb-estimator 0.4.0, cat qubits and repetition code. Default hardware: assumed, unchecked (no source states its values).</li>
      <li>About 65 % of the CX gates (free-memory rows) are the multipliers' inner adders: assumed, counted from Gidney's adder, which 2024/1692 cites.</li>
    </ul>
    <h4>Where the numbers come from</h4>
    <p>The circuits for one Grover search are the published designs of Doriguello et al. (2024/1692, Sec 8.1); their logical qubit and gate counts go into Alice &amp; Bob's estimator (anb-estimator 0.4.0), which returns physical cat qubits, code distance and a serial time per Grover step.</p>
    <p>Years are that time per step times the number of Grover steps, divided by 3.156 × 10<sup>7</sup> seconds; every row was computed beforehand, so nothing runs when you change a control.</p>
    <h4>Gate count</h4>
    <p>One CX count is used: the base count, with Gidney's adder rule. Sensitivity (assumed): all CX × 0.5 to × 2 gives {q(h)} to {q(x2)} physical qubits and {t(h)} to {t(x2)} per Grover step; without the multipliers' inner adders, {q(nm)} qubits and {t(nm)} per step. Years are given for the base count only.</p>
    <h4>Other outputs for this row</h4>
    <p>Toffoli gates per Grover step: <Num x={r.logical_toffoli_per_iteration} />. CX gates per Grover step: <Num x={r.logical_cx_per_iteration} />. Code distance: {base.codeDistance ?? 'unknown'}. List searched |C| = <Num x={r.candidate_list_size} />. Labels: <Tag label="estimated" />{base.phys.unknown_reason ? <> Physical numbers <Tag label={lab(base.phys.label)} />: {base.phys.unknown_reason}.</> : null}</p>
    <h4>Block size</h4>
    <p>{d.notes.primal_dual} Here: primal β = {r.beta}, sieve dimension D = {r.D}{b ? `, dual β = ${b.beta_dual} (information only)` : ''}.</p>
    <h4>Error budgets</h4>
    <p>Sieving card: 10<sup>−3</sup> per Grover step (assumed). Enumeration card: 1/3 in total (anb error_total, from the M10 run).</p>
    <h4>Quantum memory model</h4>
    <p>{text(d, r, 'qram_model')}.</p>
    <h4>Values in the chart</h4>
    <Table head={['Scheme', ...LEVELS.map((l) => `Level ${l}`)]} rows={grid.map((g) => [g.name, ...g.points.map((p) => p.log10Years == null ? 'unknown' : `${fmtYears(p.log10Years)} years`)])} />
    <h4>Sources for this row</h4>
    <dl>
      <dt>Source</dt><dd>{text(d, r, 'source')}</dd>
      <dt>Cost model</dt><dd>{text(d, r, 'cost_model')}</dd>
      <dt>Citation note</dt><dd>{d.notes.cat_citation}</dd>
      <dt>Labels</dt><dd>physical: {text(d, r, 'physical_label')}; runtime: {text(d, r, 'physical_scaled_label')}; list size: {text(d, r, 'list_label')}; D: {text(d, r, 'D_label')}</dd>
      <dt>Runtime note</dt><dd>{text(d, r, 'physical_serial_runtime_note')}</dd>
      <dt>List size</dt><dd>{text(d, r, 'list_source')}; {text(d, r, 'fit_range_text')}</dd>
      <dt>Inputs</dt><dd>{text(d, r, 'inputs')}</dd>
      <dt>Row</dt><dd>results/quantum/m11_sieve_rows.csv, row_id {r.row_id}, headline {r.headline}</dd>
    </dl>
    {m && <M10Sources r={m} />}
  </details>
}

function M10Sources({ r }: { r: M10Row }) {
  const n = m10.notes
  return <>
    <h4>Enumeration card ({r.variant}, {r.enumeration_fit})</h4>
    <dl>
      <dt>Provenance</dt><dd>Incomplete: {m10.provenance.reason}.</dd>
      <dt>Label</dt><dd>{r.label}; {n.label}. {n.label_source}.</dd>
      <dt>Depth limit</dt><dd>With a depth limit of 2<sup>96</sup>: 2<sup>{r['log2_iterations_maxdepth_2^96'].toFixed(1)}</sup> Grover steps, 2<sup>{r.derived['log2_runtime_s_per_search_maxdepth_2^96'].toFixed(1)}</sup> s per search.</dd>
      <dt>Other outputs</dt><dd>Toffoli per step <Num x={r.ccx_per_iteration} />; CX per step <Num x={r.cx_per_iteration} />; code distance {r.code_distance}; block size β = {r.beta} ({n.beta_note}).</dd>
      <dt>Estimator</dt><dd>anb-estimator {n.anb_version}, error_total {n.anb_error_total.toFixed(3)}. {n.anb_assumption}.</dd>
      <dt>Runtime</dt><dd>{r.derived.log2_runtime_label}. {r.derived.runtime_s_per_iteration_label}.</dd>
      <dt>Scope</dt><dd>{n.scope}</dd>
    </dl>
  </>
}

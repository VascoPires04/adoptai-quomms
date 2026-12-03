// Lab Quantum, toy run: build and simulate the Grover search circuit on a toy sieve setting (server job `quantum`),
// then show its Alice & Bob estimate (precomputed M12 row, same circuit) and where it sits on the Alice & Bob roadmap.
// The lookup cards (sieve and enumeration search) stay as they are, under the toy block; the roadmap with both sits last.
import { useEffect, useState, type ReactNode } from 'react'
import { useJob } from '../api'
import { loadToy, pickToy, type ToyData, type ToyRow } from '../data/quantumLookup'
import { Field, fB, fT, Kpis, Legend, Num, Range, Seg, Tag } from '../ui'

interface P { d: number; q: number; b: number; N: 4 | 8 | 16 | 32; seed: number; simulate: boolean; extra_iterations: number }
interface Result {
  label: 'measured'
  instance: { d: number; q: number; b: number; N: number; M: number }
  resources: { qubits: number; oracle_toffoli: number; oracle_cx: number }
  grover: { k_optimal: number; curve: { k: number; p_success: number }[] }
}
export interface RoadLine { value: number; name: string; sub?: string; color: string }

const PRESETS: Record<string, Partial<P>> = {
  'Setting A (d 8, N 8)': { d: 8, q: 31, b: 5, N: 8 },
  'Setting B (d 12, N 16)': { d: 12, q: 61, b: 5, N: 16 },
}
const ROAD = '#7FA7B0', TOY = '#9BB27C', SIEVE = '#C4705F', MU = '#98A39E', GRID = '#26303A'

export function useToyData(): ToyData | null {
  const [t, setT] = useState<ToyData | null>(null)
  useEffect(() => { let on = true; loadToy().then((x) => on && setT(x)); return () => { on = false } }, [])
  return t
}

export function useToy() {
  const [p, setP] = useState<P>({ d: 8, q: 31, b: 5, N: 8, seed: 0, simulate: true, extra_iterations: 2 })
  const set = (q: Partial<P>) => setP({ ...p, ...q })
  const { job, error, submit, cancel, busy } = useJob<Result>('quantum')
  const toy = useToyData()

  const side = <>
    <Field label="Start from"><Seg value={Object.keys(PRESETS).find((k) => Object.entries(PRESETS[k]).every(([a, v]) => (p as any)[a] === v)) ?? ''}
      onChange={(k) => set(PRESETS[k])} options={Object.keys(PRESETS).map((k) => [k, k.split(' (')[0]] as [string, string])} /></Field>
    <Field label="Lattice dimension d" value={p.d}><Range value={p.d} min={4} max={16} onChange={(v) => set({ d: v })} /></Field>
    <Field label="Modulus q" value={p.q}><Num value={p.q} min={7} max={1021} onChange={(v) => v != null && set({ q: v })} /></Field>
    <Field label="Bits per coordinate b" value={p.b}><Range value={p.b} min={3} max={8} onChange={(v) => set({ b: v })} /></Field>
    <Field label="Bucket size N (searched by Grover)"><Seg value={p.N} onChange={(v) => set({ N: v })} options={[[4, '4'], [8, '8'], [16, '16'], [32, '32']]} /></Field>
    <Field label="Sieve seed"><Num value={p.seed} min={0} max={1000000} onChange={(v) => v != null && set({ seed: v })} /></Field>
    <Field label="What to run"><Seg value={p.simulate ? 'sim' : 'res'} onChange={(v) => set({ simulate: v === 'sim' })} options={[['sim', 'Simulate'], ['res', 'Count resources only']]} /></Field>
    {p.simulate && <Field label="Iterations past the optimum" value={p.extra_iterations}><Range value={p.extra_iterations} min={0} max={6} onChange={(v) => set({ extra_iterations: v })} /></Field>}
  </>

  const r = job?.status === 'done' ? job.result ?? null : null
  const row: ToyRow | null = r && toy ? pickToy(toy, r.instance.d, r.instance.b, r.instance.N, r.resources.qubits) : null
  const failed = error || (job && ['failed', 'timeout', 'cancelled'].includes(job.status))
  const line: RoadLine | null = row ? { value: row.physical_qubits, name: 'Our toy run', color: TOY } : null

  const top = <section className="q-card" id="q-toy">
    <div className="q-hd"><div><h3>Toy run · Grover search for a sieve partner</h3>
      <p>Builds and simulates the circuit on a small sieve setting, then costs it on Alice &amp; Bob's cat-qubit machine.</p></div>
      <div className="row" style={{ gap: 10 }}>
        {busy && <span className="spn" role="status" aria-label="Running" />}
        <button className="btn" disabled={busy} onClick={() => submit(p as any)}>{busy ? 'Running…' : 'Run'}</button>
        {busy && <button className="btn o" onClick={cancel}>Cancel</button>}
      </div></div>
    {p.simulate && (p.N >= 16 || p.d >= 12) && !busy && !r && <div className="note q-sm">Larger settings take longer to simulate: d = 12 with N = 16 took about 90 s on our machine.</div>}
    {failed && !busy && <div className="warn hot">The run did not finish. Try smaller parameters, or run it again in a moment.</div>}
    {r && (row ? <>
      <ToyFlow
        ins={[['Logical qubits', fB(r.resources.qubits)], ['Toffolis per oracle call', fB(r.resources.oracle_toffoli)],
          ['CX per oracle call', fB(r.resources.oracle_cx)], ['Grover iterations', String(r.grover.k_optimal)]]}
        outs={[['Physical qubits', fB(row.physical_qubits), `code distance ${row.code_distance}`], ['Time for the search', fT(row.runtime_hours * 3600)],
          ['First roadmap machine that fits', row.first_generation ? `${row.first_generation} · ${toy?.generations.find((g) => g.generation === row.first_generation)?.year ?? ''}` : 'None up to 2034']]} />
      {toy && <RoadmapChart toy={toy} lines={line ? [line] : []} height={230} />}
    </> : <>
      <Kpis items={[
        { cap: 'Logical qubits', value: fB(r.resources.qubits), label: 'measured' },
        { cap: 'Toffolis per oracle call', value: fB(r.resources.oracle_toffoli), label: 'measured' },
        { cap: 'CX per oracle call', value: fB(r.resources.oracle_cx), label: 'measured' },
        { cap: 'Grover iterations', value: r.grover.k_optimal, label: 'measured', sub: 'at the optimum' },
      ]} />
      <div className="note q-sm">There is no Alice &amp; Bob estimate for this setting yet. Setting A has one.</div>
    </>)}
  </section>
  return { side, top, line }
}

/** Counts go in on the left, through the Alice & Bob estimator, and the machine comes out on the right. */
function ToyFlow({ ins, outs }: { ins: [string, string][]; outs: [string, string, string?][] }) {
  const edges = (rows: number, side: 'in' | 'out') => <svg className={`fl-e ${side}`} viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
    {Array.from({ length: rows }, (_, i) => {
      const y = ((i + 0.5) / rows) * 100
      return <path key={i} d={side === 'in' ? `M0,${y} C55,${y} 45,50 100,50` : `M0,50 C55,50 45,${y} 100,${y}`}
        fill="none" stroke={side === 'in' ? TOY : ROAD} strokeOpacity=".6" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
    })}</svg>
  return <div className="fl">
    <div className="fl-h in"><Tag label="measured" /></div><div className="fl-h out"><Tag label="estimated" /></div>
    <div className="fl-c in">{ins.map(([c, v]) => <div className="fl-n in" key={c}><span>{c}</span><b>{v}</b></div>)}</div>
    {edges(ins.length, 'in')}
    <div className="fl-ab"><img src="/logos/alice-bob.png" alt="Alice &amp; Bob" width="48" height="48" /><b>Alice &amp; Bob</b><span>estimator</span></div>
    {edges(outs.length, 'out')}
    <div className="fl-c out">{outs.map(([c, v, sub]) => <div className="fl-n out" key={c}><span>{c}</span><b>{v}</b>{sub && <em>{sub}</em>}</div>)}</div>
  </div>
}

/** Physical qubits needed against the Alice & Bob roadmap, log scale. Horizontal lines run across from the left. */
export function RoadmapChart({ toy, lines, height = 280 }: { toy: ToyData; lines: RoadLine[]; height?: number }) {
  const W = 640, pl = 54, pr = 150, pt = 12, pb = 30, H = height
  const gens = toy.generations
  const hiV = Math.max(...gens.map((g) => g.physical_qubits), ...lines.map((l) => l.value))
  const hi = Math.max(5, Math.ceil(Math.log10(hiV))), lo = 1
  const X = (y: number) => pl + 14 + ((y - 2026) / 8) * (W - pl - pr - 28)
  const Y = (v: number) => pt + (1 - (Math.log10(v) - lo) / (hi - lo)) * (H - pt - pb)
  const ticks: number[] = []; for (let e = lo; e <= hi; e++) ticks.push(e)
  return <div className="q-chart" style={{ marginTop: 14 }}>
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Physical qubits on a log scale for each Alice and Bob machine from 2026 to 2034, with the estimate for the toy run as a horizontal line">
      {ticks.map((e) => <g key={e}><line x1={pl} x2={W - pr + 8} y1={Y(10 ** e)} y2={Y(10 ** e)} stroke={GRID} />
        <text x={pl - 8} y={Y(10 ** e) + 4} textAnchor="end" fill={MU} fontSize="10.5">10<tspan dy="-5" fontSize="8">{e}</tspan></text></g>)}
      {[2026, 2028, 2030, 2032, 2034].map((y) => <text key={y} x={X(y)} y={H - pb + 18} textAnchor="middle" fill={MU} fontSize="10.5">{y}</text>)}
      <text transform={`translate(12 ${(pt + H - pb) / 2}) rotate(-90)`} textAnchor="middle" fill={MU} fontSize="10">physical qubits (log scale)</text>
      {lines.map((l) => <g key={l.name}>
        <line x1={pl} x2={W - pr + 8} y1={Y(l.value)} y2={Y(l.value)} stroke={l.color} strokeWidth="2" strokeDasharray="6 4" />
        <text x={W - pr + 14} y={Y(l.value) + (l.sub ? -1 : 4)} fill={l.color} fontSize="11" fontWeight="600">{l.name}</text>
        {l.sub && <text x={W - pr + 14} y={Y(l.value) + 12} fill={l.color} fontSize="10.5">{l.sub}</text>}
      </g>)}
      <polyline fill="none" stroke={ROAD} strokeWidth="2.2" points={gens.map((g) => `${X(g.year)},${Y(g.physical_qubits)}`).join(' ')} />
      {gens.map((g) => <g key={g.generation}>
        <circle cx={X(g.year)} cy={Y(g.physical_qubits)} r="4" fill={ROAD}>
          <title>{`${g.generation} ${g.year}: ${fB(g.physical_qubits)} physical qubits (Alice & Bob roadmap)`}</title></circle>
        <text x={X(g.year) + 6} y={Y(g.physical_qubits) + 15} fill={ROAD} fontSize="10">{g.generation}</text></g>)}
    </svg>
    <Legend items={[[ROAD, 'Alice & Bob roadmap'], ...lines.map((l) => [l.color, l.name + (l.sub ? ', ' + l.sub : '')] as [string, string])]} />
    <div className="q-axis"><Tag label="sourced" text="Roadmap: sourced" />{lines.length > 0 && <Tag label="estimated" text="Lines: estimated" />}</div>
  </div>
}

export function RoadmapCard({ lines }: { lines: RoadLine[] }): ReactNode {
  const toy = useToyData()
  if (!toy) return null
  return <section className="q-card" id="q-road">
    <div className="q-hd"><div><h3>Physical qubits needed vs available</h3>
      <p>The Alice &amp; Bob roadmap against our toy run and one sieve search on ML-KEM, on one log scale.</p></div></div>
    <RoadmapChart toy={toy} lines={lines} height={290} />
  </section>
}

export { SIEVE, TOY }

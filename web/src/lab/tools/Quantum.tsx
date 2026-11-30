import { useState } from 'react'
import { useJob } from '../api'
import { Chart, Cmd, Field, fB, Kpis, Legend, Num, Range, RunPanel, Seg, Src } from '../ui'

interface P { d: number; q: number; b: number; N: 4 | 8 | 16 | 32; seed: number; simulate: boolean; extra_iterations: number }
interface Result {
  label: 'measured'; caveat: string; seconds: number
  instance: { d: number; q: number; b: number; N: number; sieve_seed: number; M: number; M_exact: number }
  resources: { qubits: number; oracle_toffoli: number; oracle_cx: number; oracle_depth: number; oracle_toffoli_depth: number; diffusion_toffoli: number; iteration_toffoli: number; formula_oracle_toffoli_worst_case: number; accumulator_bits: number }
  grover: { k_optimal: number; curve: { k: number; p_success: number; p_true: number; p_theory: number }[]; best: { k: number; p_success: number } | null; classical_checks_expected: number | null; grover_calls_expected: number | null; sim_seconds: number | null; max_deviation_from_ideal: number | null }
}

const PRESETS: Record<string, Partial<P>> = {
  'Setting A (d 8, N 8)': { d: 8, q: 31, b: 5, N: 8 },
  'Setting B (d 12, N 16)': { d: 12, q: 61, b: 5, N: 16 },
}

export function Quantum() {
  const [p, setP] = useState<P>({ d: 8, q: 31, b: 5, N: 8, seed: 0, simulate: true, extra_iterations: 2 })
  const set = (q: Partial<P>) => setP({ ...p, ...q })
  const { job, log, error, submit, cancel, busy } = useJob<Result>('quantum')

  const side = <>
    <Field label="Start from"><Seg value={Object.keys(PRESETS).find((k) => Object.entries(PRESETS[k]).every(([a, v]) => (p as any)[a] === v)) ?? ''}
      onChange={(k) => set(PRESETS[k])} options={Object.keys(PRESETS).map((k) => [k, k.split(' (')[0]] as [string, string])} /></Field>
    <Field label="Lattice dimension d" value={p.d}><Range value={p.d} min={4} max={16} onChange={(v) => set({ d: v })} /></Field>
    <Field label="Modulus q" value={p.q}><Num value={p.q} min={7} max={1021} onChange={(v) => v != null && set({ q: v })} /></Field>
    <Field label="Bits per coordinate b" value={p.b}><Range value={p.b} min={3} max={8} onChange={(v) => set({ b: v })} /></Field>
    <Field label="Bucket size N (searched by Grover)"><Seg value={p.N} onChange={(v) => set({ N: v })} options={[[4, '4'], [8, '8'], [16, '16'], [32, '32']]} /></Field>
    <Field label="Sieve seed"><Num value={p.seed} min={0} max={1000000} onChange={(v) => v != null && set({ seed: v })} /></Field>
    <div className="hl"><i>·</i>Run</div>
    <Field label="What to run"><Seg value={p.simulate ? 'sim' : 'res'} onChange={(v) => set({ simulate: v === 'sim' })} options={[['sim', 'Simulate'], ['res', 'Count resources only']]} /></Field>
    {p.simulate && <Field label="Iterations past the optimum" value={p.extra_iterations}><Range value={p.extra_iterations} min={0} max={6} onChange={(v) => set({ extra_iterations: v })} /></Field>}
  </>

  const r = job?.status === 'done' ? job.result : null
  const main = <>
    <Src kind="server">Qiskit 2.6.2 · Aer matrix-product-state simulation · outputs measured on toy sizes</Src>
    {p.simulate && (p.N >= 16 || p.d >= 12) && !busy && <div className="warn">Larger settings take longer to simulate: d = 12 with N = 16 took about 90 s on our machine, larger ones more.</div>}
    <RunPanel job={job} log={log} error={error} busy={busy} onRun={() => submit(p as any)} onCancel={cancel} />
    {r ? <QuantumResult r={r} /> : !job && <p className="note">Runs a Gauss sieve on a random q-ary lattice of dimension d, takes one real search for a reducing partner in a bucket of N vectors, and builds the Grover circuit that does that search. It counts the qubits and gates of the circuit and simulates it exactly. A toy: it shows what one step of a quantum sieve costs, it is not an attack.</p>}
    <div className="h4">Run it yourself</div>
    <Cmd text="qpython -m quantum.run_custom params.json out.json" />
  </>
  return { side, main }
}

// ideal Grover, sin^2((2k+1) theta) with sin theta = sqrt(M/N), drawn as a continuous curve
function idealCurve(M: number, N: number, kMax: number): [number, number][] {
  const th = Math.asin(Math.sqrt(M / N)), o: [number, number][] = []
  for (let k = 0; k <= kMax + 1e-9; k += kMax / 120) o.push([k, Math.sin((2 * k + 1) * th) ** 2])
  return o
}

function QuantumResult({ r }: { r: Result }) {
  const g = r.grover, res = r.resources, i = r.instance
  return <>
    <Kpis items={[
      { cap: 'Logical qubits', value: res.qubits, label: 'measured', sub: `index ${Math.log2(i.N)}, data ${i.d}×${i.b}, accumulator ${res.accumulator_bits}` },
      { cap: 'Toffolis per oracle call', value: fB(res.oracle_toffoli), label: 'measured', sub: `${fB(res.iteration_toffoli)} per Grover iteration` },
      { cap: 'Partners in the bucket', value: `${i.M} / ${i.N}`, label: 'measured', sub: i.M === i.M_exact ? 'same as on the exact data' : `${i.M_exact} on the exact data (rounding to ${i.b} bits)` },
      { cap: 'Best P(partner)', value: g.best ? g.best.p_success.toFixed(3) : '—', label: 'measured', sub: g.best ? `after k = ${g.best.k} iterations` : 'resources only' },
    ]} />
    {g.curve.length > 0 && <>
      <div className="h4">Probability of measuring a partner after k Grover iterations</div>
      <Chart xLabel="Grover iterations k" yLabel="P(partner)" yDomain={[0, 1]} xTicks={g.curve.map((c) => c.k)} series={[
        { name: 'ideal', color: '#C9A15B', dashed: true, dots: false, points: idealCurve(i.M, i.N, g.curve[g.curve.length - 1].k) },
        { name: 'simulated', color: '#9BB27C', line: false, points: g.curve.map((c) => [c.k, c.p_success]) },
      ]} />
      <Legend items={[['#9BB27C', 'simulated circuit (measured)'], ['#C9A15B', 'ideal Grover, sin²((2k+1)θ)']]} />
      <p className="note">Largest gap between the simulated circuit and ideal Grover: {g.max_deviation_from_ideal?.toExponential(1)} · simulation {g.sim_seconds} s.
        {g.classical_checks_expected && <> A classical search checks about {g.classical_checks_expected.toFixed(1)} entries on average to find a partner; Grover needs about {g.grover_calls_expected?.toFixed(1)} oracle calls, each costing {fB(res.oracle_toffoli)} Toffolis here.</>}</p>
    </>}
    <p className="note">Worst-case Toffolis per oracle call from the closed form in quantum/oracle.py: {fB(res.formula_oracle_toffoli_worst_case)}. {r.caveat}</p>
  </>
}

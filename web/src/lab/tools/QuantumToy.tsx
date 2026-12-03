// Lab Quantum, toy run: build and simulate the Grover search circuit on a toy sieve setting (server job `quantum`),
// then show its Alice & Bob estimate (precomputed M12 row, same circuit) and where it sits on the Alice & Bob roadmap.
// It sits on top, above the lookup, with its own inputs: one default setting, the bucket size N and Run in view (every N
// shown has a saved Alice & Bob estimate), the rest under Custom settings.
// Before a run the flow shows empty, so the Alice & Bob estimator step is visible from the start.
import { useEffect, useRef, useState } from 'react'
import { useJob } from '../api'
import { loadToy, pickToy, type ToyData, type ToyRow } from '../data/quantumLookup'
import { Field, fB, fT, Kpis, Legend, Num, Range, Seg, Tag, useBoxWidth } from '../ui'

interface P { d: number; q: number; b: number; N: 4 | 8 | 16 | 32; seed: number; simulate: boolean; extra_iterations: number }
interface Result {
  label: 'measured'
  instance: { d: number; q: number; b: number; N: number; M: number }
  resources: { qubits: number; oracle_toffoli: number; oracle_cx: number }
  grover: { k_optimal: number; curve: { k: number; p_success: number }[] }
}
type Phase = 'idle' | 'preview' | 'play' | 'done'
export interface RoadLine { value: number; name: string; sub?: string; color: string; anim?: boolean } // anim: drawn in when `reveal` turns on

// The default setting; the saved Alice & Bob estimates (M12) cover d = 8, b = 5 with N = 8, 16 and 32
const DEFAULT: P = { d: 8, q: 31, b: 5, N: 8, seed: 0, simulate: true, extra_iterations: 2 }
const ROAD = '#7FA7B0', TOY = '#9BB27C', SIEVE = '#C4705F', MU = '#98A39E', GRID = '#26303A'

export function useToyData(): ToyData | null {
  const [t, setT] = useState<ToyData | null>(null)
  useEffect(() => { let on = true; loadToy().then((x) => on && setT(x)); return () => { on = false } }, [])
  return t
}

export function useToy() {
  const [p, setP] = useState<P>(DEFAULT)
  const set = (q: Partial<P>) => setP({ ...p, ...q })
  const { job, error, submit, cancel, busy } = useJob<Result>('quantum')
  const toy = useToyData()

  const custom = (Object.keys(DEFAULT) as (keyof P)[]).some((k) => k !== 'N' && p[k] !== DEFAULT[k])
  const estimated = !!toy?.rows.some((x) => x.d === p.d && x.b === p.b && x.N === p.N)
  const inputs = <>
    <Field label="Bucket size N (searched by Grover)"><Seg value={p.N} onChange={(v) => set({ N: v })} options={[[8, '8'], [16, '16'], [32, '32']]} /></Field>
    <p className="note q-sm q-toyset">{custom ? <>Custom setting. <a onClick={() => setP({ ...DEFAULT, N: p.N })}>Reset to default</a>.</> : <>Default setting: d = 8, q = 31, b = 5.</>}
      {!estimated && ' No Alice & Bob estimate is saved for this setting: a run shows the measured counts only.'}</p>
  </>
  const advanced = <>
    <p className="note q-sm" style={{ gridColumn: '1 / -1', margin: 0 }}>Alice &amp; Bob estimates are saved for d = 8 and b = 5 only. Other settings show the measured counts.</p>
    <Field label="Lattice dimension d" value={p.d}><Range value={p.d} min={4} max={16} onChange={(v) => set({ d: v })} /></Field>
    <Field label="Modulus q" value={p.q}><Num value={p.q} min={7} max={1021} onChange={(v) => v != null && set({ q: v })} /></Field>
    <Field label="Bits per coordinate b" value={p.b}><Range value={p.b} min={3} max={8} onChange={(v) => set({ b: v })} /></Field>
    <Field label="Sieve seed"><Num value={p.seed} min={0} max={1000000} onChange={(v) => v != null && set({ seed: v })} /></Field>
    <Field label="What to run"><Seg value={p.simulate ? 'sim' : 'res'} onChange={(v) => set({ simulate: v === 'sim' })} options={[['sim', 'Simulate'], ['res', 'Count resources only']]} /></Field>
    {p.simulate && <Field label="Iterations past the optimum" value={p.extra_iterations}><Range value={p.extra_iterations} min={0} max={6} onChange={(v) => set({ extra_iterations: v })} /></Field>}
  </>

  const r = job?.status === 'done' ? job.result ?? null : null
  const row: ToyRow | null = r && toy ? pickToy(toy, r.instance.d, r.instance.b, r.instance.N, r.resources.qubits) : null
  const failed = error || (job && ['failed', 'timeout', 'cancelled'].includes(job.status))

  // preview while the run is going; a run that finishes in front of the reader plays the flow once; a saved result shows at once
  const [phase, setPhase] = useState<Phase>('idle')
  const wasBusy = useRef(false)
  useEffect(() => {
    if (busy) { setPhase('preview'); wasBusy.current = true; return }
    if (r) {
      const still = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      setPhase(wasBusy.current && !still ? 'play' : 'done')
      wasBusy.current = false
    } else if (failed || !wasBusy.current) { setPhase('idle'); wasBusy.current = false }
  }, [busy, r, failed])
  const showFlow = !(phase === 'done' && r && toy && !row)

  const top = (extra: RoadLine[]) => <section className="q-card" id="q-toy">
    <div className="q-hd"><div><h3>Try it: a toy run</h3>
      <p>Builds and simulates the sieve search circuit on a small setting, then costs it on Alice &amp; Bob's cat-qubit machine and places it on their roadmap.</p></div>
      <div className="row" style={{ gap: 10 }}>
        {busy && <span className="spn" role="status" aria-label="Running" />}
        <button className="btn" disabled={busy} onClick={() => submit(p as any)}>{busy ? 'Running…' : 'Run'}</button>
        {busy && <button className="btn o" onClick={cancel}>Cancel</button>}
      </div></div>
    <div className="q-toyin">{inputs}</div>
    <details className="q-dt q-toyadv"><summary>Custom settings</summary><div className="q-toyin">{advanced}</div></details>
    {p.simulate && (p.N >= 16 || p.d >= 12) && phase === 'idle' && <div className="note q-sm">Larger settings take longer to simulate: d = 12 with N = 16 took about 90 s on our machine.</div>}
    {failed && !busy && phase === 'idle' && <div className="warn hot">The run did not finish. Try smaller parameters, or run it again in a moment.</div>}
    {showFlow && <>
      <ToyFlow phase={phase === 'idle' ? 'preview' : phase} onDone={() => setPhase('done')}
        ins={r ? [fB(r.resources.qubits), fB(r.resources.oracle_toffoli), fB(r.resources.oracle_cx), String(r.grover.k_optimal)] : null}
        outs={row ? [fB(row.physical_qubits), fT(row.runtime_hours * 3600),
          row.first_generation ? `${row.first_generation} · ${toy?.generations.find((g) => g.generation === row.first_generation)?.year ?? ''}` : 'None up to 2034'] : null}
        sub={row ? `code distance ${row.code_distance}` : undefined} />
    </>}
    {toy && <div id="q-road"><div className="h4">Physical qubits needed vs available</div>
      <RoadmapChart toy={toy} lines={[...(row ? [{ value: row.physical_qubits, name: 'Our toy run', color: TOY, anim: true }] : []), ...extra]} reveal={phase === 'done'} height={260} /></div>}
    {phase === 'done' && r && toy && !row && <>
      <Kpis items={[
        { cap: 'Logical qubits', value: fB(r.resources.qubits), label: 'measured' },
        { cap: 'Toffolis per oracle call', value: fB(r.resources.oracle_toffoli), label: 'measured' },
        { cap: 'CX per oracle call', value: fB(r.resources.oracle_cx), label: 'measured' },
        { cap: 'Grover iterations', value: r.grover.k_optimal, label: 'measured', sub: 'at the optimum' },
      ]} />
      <div className="note q-sm">There is no Alice &amp; Bob estimate for this setting. The default setting has one, for N = 8, 16 and 32.</div>
    </>}
  </section>
  return { top }
}

const IN_CAPS = ['Logical qubits', 'Toffolis per oracle call', 'CX per oracle call', 'Grover iterations']
const OUT_CAPS = ['Physical qubits', 'Time for the search', 'First roadmap machine that fits']
const easeIO = (t: number) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2)
const edgeD = (i: number, n: number, side: 'in' | 'out') => {
  const y = ((i + 0.5) / n) * 100
  return side === 'in' ? `M0,${y} C55,${y} 45,50 100,50` : `M0,50 C55,50 45,${y} 100,${y}`
}

/** Counts go in on the left, through the Alice & Bob estimator, and the machine comes out on the right.
 *  preview: empty nodes; play: values fill top to bottom, a photon runs each wire in, they meet in the middle,
 *  three leave together and the right side fills; done: everything shown. */
function ToyFlow({ phase, ins, outs, sub, onDone }: { phase: Phase; ins: string[] | null; outs: string[] | null; sub?: string; onDone: () => void }) {
  const [nIn, setNIn] = useState(phase === 'done' ? 4 : 0)
  const [outOn, setOutOn] = useState(phase === 'done')
  const [pulse, setPulse] = useState(false)
  const P = useRef<Record<string, SVGPathElement | null>>({}), L = useRef<Record<string, SVGPathElement | null>>({}), D = useRef<Record<string, HTMLElement | null>>({})
  const done = useRef(onDone); done.current = onDone

  useEffect(() => {
    if (phase === 'preview') { setNIn(0); setOutOn(false); return }
    if (phase === 'done') { setNIn(4); setOutOn(true); return }
    if (phase !== 'play') return
    setNIn(0); setOutOn(false)
    let dead = false
    const timers: number[] = []
    const later = (f: () => void, ms: number) => { timers.push(window.setTimeout(() => { if (!dead) f() }, ms)) }
    const fly = (key: string, dur: number, cb: () => void) => {
      const path = P.current[key], lit = L.current[key], dot = D.current[key]
      if (!path || !lit || !dot) { cb(); return }
      const len = path.getTotalLength()
      lit.style.transition = 'none'; lit.style.opacity = '1'; lit.style.strokeDashoffset = '1'; dot.style.opacity = '1'
      let t0: number | null = null
      const step = (ts: number) => {
        if (dead) return
        t0 ??= ts
        const k = Math.min(1, (ts - t0) / dur), e = easeIO(k), pt = path.getPointAtLength(e * len)
        dot.style.left = `${pt.x}%`; dot.style.top = `${pt.y}%`; lit.style.strokeDashoffset = String(1 - e)
        if (k < 1) requestAnimationFrame(step)
        else { dot.style.opacity = '0'; lit.style.transition = 'opacity .6s'; lit.style.opacity = '0'; cb() }
      }
      requestAnimationFrame(step)
    }
    let arrived = 0
    const fire = () => { setPulse(true); later(() => setPulse(false), 350) }
    IN_CAPS.forEach((_, i) => later(() => {
      setNIn(i + 1)
      fly(`in${i}`, 700, () => { fire(); if (++arrived === IN_CAPS.length) later(leave, 150) })
    }, i * 450))
    const leave = () => {
      let out = 0
      OUT_CAPS.forEach((_, i) => fly(`out${i}`, 700, () => {
        if (i === 0) setOutOn(true)
        if (++out === OUT_CAPS.length) later(() => done.current(), 300)
      }))
    }
    return () => { dead = true; timers.forEach(clearTimeout) }
  }, [phase])

  const edges = (n: number, side: 'in' | 'out') => <div className={`fl-ew ${side}`}>
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
      {Array.from({ length: n }, (_, i) => <g key={i}>
        <path ref={(e) => { P.current[`${side}${i}`] = e }} d={edgeD(i, n, side)} fill="none" stroke={side === 'in' ? TOY : ROAD} strokeOpacity=".4" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
        <path ref={(e) => { L.current[`${side}${i}`] = e }} d={edgeD(i, n, side)} pathLength={1} fill="none" stroke={side === 'in' ? '#C8E0A8' : '#A9D2DC'} strokeWidth="2.4" strokeLinecap="round"
          strokeDasharray="1" strokeDashoffset="1" opacity="0" vectorEffect="non-scaling-stroke" />
      </g>)}
    </svg>
    {Array.from({ length: n }, (_, i) => <i key={i} className={`fl-ph ${side}`} ref={(e) => { D.current[`${side}${i}`] = e }} />)}
  </div>
  const val = (v: string | undefined, on: boolean) => on && v != null ? <b className="fl-v">{v}</b> : <span className="fl-sk" />
  return <div className="fl">
    <div className="fl-h in"><Tag label="measured" /></div><div className="fl-h out"><Tag label="estimated" /></div>
    <div className="fl-c in">{IN_CAPS.map((c, i) => <div className="fl-n in" key={c}><span>{c}</span>{val(ins?.[i], i < nIn)}</div>)}</div>
    {edges(IN_CAPS.length, 'in')}
    <div className={`fl-ab ${pulse ? 'pulse' : ''}`}><img src="/logos/alice-bob.png" alt="Alice &amp; Bob" width="48" height="48" /><b>Alice &amp; Bob</b><span>estimator</span></div>
    {edges(OUT_CAPS.length, 'out')}
    <div className="fl-c out">{OUT_CAPS.map((c, i) => <div className="fl-n out" key={c}><span>{c}</span>{val(outs?.[i], outOn)}{i === 0 && outOn && sub && <em>{sub}</em>}</div>)}</div>
  </div>
}

/** Physical qubits needed against the Alice & Bob roadmap, log scale. Horizontal lines run across from the left. */
export function RoadmapChart({ toy, lines, height = 280, reveal = true }: { toy: ToyData; lines: RoadLine[]; height?: number; reveal?: boolean }) {
  // on a phone the drawing is made at the width it is shown, so the axis text stays at its real size,
  // and the line names (already in the legend underneath) leave the right margin
  const [box, cw] = useBoxWidth()
  const narrow = cw > 0 && cw < 520
  const W = narrow ? Math.max(300, cw) : 640, pl = 54, pr = narrow ? 16 : 150, pt = 12, pb = 30, H = height
  const gens = toy.generations
  const hiV = Math.max(...gens.map((g) => g.physical_qubits), ...lines.map((l) => l.value))
  const hi = Math.max(5, Math.ceil(Math.log10(hiV))), lo = 1
  const X = (y: number) => pl + 14 + ((y - 2026) / 8) * (W - pl - pr - 28)
  const Y = (v: number) => pt + (1 - (Math.log10(v) - lo) / (hi - lo)) * (H - pt - pb)
  const ticks: number[] = []; for (let e = lo; e <= hi; e++) ticks.push(e)
  return <div className="q-chart" style={{ marginTop: 14 }} ref={box}>
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Physical qubits on a log scale for each Alice and Bob machine from 2026 to 2034, with the estimates for the sieve search and the toy run as horizontal lines">
      {ticks.map((e) => <g key={e}><line x1={pl} x2={W - pr + 8} y1={Y(10 ** e)} y2={Y(10 ** e)} stroke={GRID} />
        <text x={pl - 8} y={Y(10 ** e) + 4} textAnchor="end" fill={MU} fontSize="10.5">10<tspan dy="-5" fontSize="8">{e}</tspan></text></g>)}
      {[2026, 2028, 2030, 2032, 2034].map((y) => <text key={y} x={X(y)} y={H - pb + 18} textAnchor="middle" fill={MU} fontSize="10.5">{y}</text>)}
      <text transform={`translate(12 ${(pt + H - pb) / 2}) rotate(-90)`} textAnchor="middle" fill={MU} fontSize="10">physical qubits (log scale)</text>
      <clipPath id={`rm-${height}`}><rect x={pl} y={0} height={H} style={{ width: reveal ? W : 0, transition: 'width .7s ease' }} /></clipPath>
      {lines.map((l) => <g key={l.name} clipPath={l.anim ? `url(#rm-${height})` : undefined}>
        <line x1={pl} x2={W - pr + 8} y1={Y(l.value)} y2={Y(l.value)} stroke={l.color} strokeWidth="2" strokeDasharray="6 4" />
        {!narrow && <text x={W - pr + 14} y={Y(l.value) + (l.sub ? -1 : 4)} fill={l.color} fontSize="11" fontWeight="600">{l.name}</text>}
        {!narrow && l.sub && <text x={W - pr + 14} y={Y(l.value) + 12} fill={l.color} fontSize="10.5">{l.sub}</text>}
      </g>)}
      <polyline fill="none" stroke={ROAD} strokeWidth="2.2" points={gens.map((g) => `${X(g.year)},${Y(g.physical_qubits)}`).join(' ')} />
      {gens.map((g) => <g key={g.generation}>
        <circle cx={X(g.year)} cy={Y(g.physical_qubits)} r="4" fill={ROAD}>
          <title>{`${g.generation} ${g.year}: ${fB(g.physical_qubits)} physical qubits (Alice & Bob roadmap)`}</title></circle>
        <text x={X(g.year) + 6} y={Y(g.physical_qubits) + 15} fill={ROAD} fontSize="10">{g.generation}</text></g>)}
    </svg>
    <Legend items={[[ROAD, 'Alice & Bob roadmap'], ...lines.filter((l) => reveal || !l.anim).map((l) => [l.color, l.name + (l.sub ? ', ' + l.sub : '')] as [string, string])]} />
    <div className="q-axis"><Tag label="sourced" text="Roadmap: sourced" />{lines.length > 0 && <Tag label="estimated" text="Lines: estimated" />}</div>
  </div>
}

export { SIEVE, TOY }

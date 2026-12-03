// Explainer 2. Sieving and enumeration (storyboard in docs/context/lab-explainers.md).
// Illustration only: arrow counts, lengths and tree shape carry no meaning.
// Sieve pairs and shorter vectors: 2024/1692 Sec 2.2 p.10 and Sec 7 p.24. Grover partner search:
// 2024/1692 Algorithm 2 p.27. Hashing into buckets: 2024/1692 Sec 7.1.3 p.27. Pruned tree: 2019/089 Sec 1.
import type { ReactNode } from 'react'
import { Shell, COL, phase, ease, lerp, clamp, type Step } from './Shell'

const W = 640, H = 300

// Step start times in seconds.
const S = [0, 3.5, 6.5, 10, 13.5, 17.5, 21.5, 25]
const END = 28.5

const STEPS: Step[] = [
  { at: S[0], caption: 'The attack improves the basis one block at a time.' },
  { at: S[1], caption: 'Each block needs one short vector.' },
  { at: S[2], caption: 'A sieve starts with a long list of vectors.', field: 'the sieve search card' },
  { at: S[3], caption: 'Subtracting two close vectors gives a shorter one.', field: 'the sieve search card' },
  { at: S[4], caption: 'Finding the partner is a search. Grover does it.', field: 'Grover steps per search' },
  { at: S[5], caption: 'Hashing puts close vectors in the same bucket. Grover searches less.', field: 'the hashing bars' },
  { at: S[6], caption: 'Pass after pass, the list holds shorter vectors.', field: 'the sieve search card' },
  { at: S[7], caption: 'Enumeration walks a tree instead. It has its own section.', field: 'the enumeration search section' },
]

const STILL = 'A sieve finds short vectors by subtracting close pairs, and Grover finds each partner. Hashing shrinks what Grover searches. Enumeration walks a tree and has its own section.'

// ---------------------------------------------------------------- fixed geometry
const TAU = Math.PI * 2
const GA = Math.PI * (3 - Math.sqrt(5)) // golden angle
const frac = (x: number) => x - Math.floor(x)
const wrap = (a: number) => ((a % TAU) + TAU) % TAU

// Strip of ticks (the basis), above the controls corner.
const SY = 226, SX0 = 20, SX1 = 460, BW = 44, STOP = 4
const BX = SX0 + STOP * BW // left edge of the chosen block
// Panel above the strip.
const PS = 160, PX = BX + BW / 2 - PS / 2, PY = 34
const CX = PX + PS / 2, CY = PY + PS / 2, R = 64

// Long list: golden-angle directions, lengths from a fixed formula.
const N = 28
const LONG = Array.from({ length: N }, (_, i) => {
  const r = frac(i * 0.7548776662 + 0.31) // 0..1, used to rank by length
  return { a: wrap(i * GA), L: R * (0.74 + 0.24 * r), r }
})
// Pair with close directions: indices 21 apart differ by a few degrees under the golden angle.
const PA = 3, PB = 24
const LA = { ...LONG[PA], L: R * 0.97 }, LB = { ...LONG[PB], L: R * 0.8 }
LONG[PA] = LA; LONG[PB] = LB
let D = wrap(LB.a - LA.a); if (D > Math.PI) D -= TAU // signed angle from A to B
const SG = Math.sign(D) || 1
const MID = LA.a + D / 2
// Slices: four buckets, the pair sits in the middle of slice 0.
const OFF = MID - Math.PI / 4
const sliceOf = (a: number) => Math.floor(wrap(a - OFF) / (Math.PI / 2)) % 4
const TINT = [COL.sec, COL.ok, COL.asset, COL.mu]
// Short vectors that appear over the passes.
const M = 16
const SHORT = Array.from({ length: M }, (_, j) => ({ a: wrap(j * GA + 1.1), L: R * (0.3 + 0.2 * frac(j * 0.618 + 0.2)) }))

const tip = (a: number, L: number): [number, number] => [CX + L * Math.cos(a), CY - L * Math.sin(a)]

function Arrow({ x1, y1, x2, y2, c, w = 1.2, o = 1, h = 4 }: { x1: number; y1: number; x2: number; y2: number; c: string; w?: number; o?: number; h?: number }) {
  const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy)
  if (len < 0.5 || o <= 0.01) return null
  const ux = dx / len, uy = dy / len, hh = Math.min(h, len * 0.5)
  const bx = x2 - ux * hh, by = y2 - uy * hh
  return <g opacity={o}>
    <line x1={x1} y1={y1} x2={bx} y2={by} stroke={c} strokeWidth={w} strokeLinecap="round" />
    <path d={`M${x2} ${y2} L${bx - uy * hh * 0.55} ${by + ux * hh * 0.55} L${bx + uy * hh * 0.55} ${by - ux * hh * 0.55}Z`} fill={c} />
  </g>
}

function wedge(a0: number, a1: number, r: number) {
  const [x0, y0] = tip(a0, r), [x1, y1] = tip(a1, r)
  const large = wrap(a1 - a0) > Math.PI ? 1 : 0
  // angles grow counter-clockwise on screen (y flipped), so sweep flag 0
  return `M${CX} ${CY} L${x0} ${y0} A${r} ${r} 0 ${large} 0 ${x1} ${y1}Z`
}

// Pruned tree for the enumeration search card (our drawing): binary, some branches cut short.
const TX = 548, TY0 = 78, TDY = 30
interface TNode { x: number; y: number; d: number; cut: boolean; px: number; py: number }
const TREE: TNode[] = (() => {
  const out: TNode[] = [{ x: TX, y: TY0, d: 0, cut: false, px: TX, py: TY0 }]
  const spread = [0, 30, 15, 8]
  // fixed pattern of cuts, by depth and position
  const cuts = new Set(['1-1', '2-0', '2-3', '3-1', '3-4'])
  let level = [out[0]]
  for (let d = 1; d <= 3; d++) {
    const next: TNode[] = []
    let idx = 0
    for (const p of level) {
      for (const s of [-1, 1]) {
        const n: TNode = { x: p.x + s * spread[d], y: TY0 + d * TDY, d, cut: cuts.has(`${d}-${idx}`), px: p.x, py: p.y }
        idx++
        out.push(n)
        if (!n.cut) next.push(n)
      }
    }
    level = next
  }
  return out
})()

function render(t: number): ReactNode {
  const out: ReactNode[] = []

  // ---- step 1: strip and sliding bracket
  const p1 = phase(t, S[0], S[1] - 0.4)
  const hop = p1 * STOP
  const bx = SX0 + (Math.floor(hop) + ease(frac(hop) * 1.6)) * BW
  const bracketX = p1 >= 1 ? BX : Math.min(BX, bx)
  const ticks: ReactNode[] = []
  for (let x = SX0; x <= SX1; x += 8) ticks.push(<line key={x} x1={x} y1={SY - 5} x2={x} y2={SY + 5} />)
  out.push(<g key="strip">
    <line x1={SX0} y1={SY} x2={SX1} y2={SY} stroke={COL.sec} strokeWidth={1} opacity={0.5} />
    <g stroke={COL.sec} strokeWidth={1} opacity={0.8}>{ticks}</g>
    <text x={SX1 + 8} y={SY + 4} fontSize={11} fill={COL.mu}>basis</text>
  </g>)
  const bo = Math.max(0.0, Math.min(1, t / 0.4))
  out.push(<path key="bracket" d={`M${bracketX + 2} ${SY - 12} L${bracketX} ${SY - 12} L${bracketX} ${SY + 12} L${bracketX + 2} ${SY + 12} M${bracketX + BW - 2} ${SY - 12} L${bracketX + BW} ${SY - 12} L${bracketX + BW} ${SY + 12} L${bracketX + BW - 2} ${SY + 12}`}
    fill="none" stroke={COL.ok} strokeWidth={1.5} opacity={bo} />)
  out.push(<text key="blk" x={BX + BW / 2} y={SY - 17} fontSize={11} textAnchor="middle" fill={COL.mu} opacity={phase(t, S[1] - 0.6, S[1])}>block</text>)

  // ---- step 2: block lifts into a panel
  const p2 = ease(phase(t, S[1] + 0.3, S[2] - 0.5))
  if (t >= S[1]) {
    const rx = lerp(BX, PX, p2), ry = lerp(SY - 12, PY, p2), rw = lerp(BW, PS, p2), rh = lerp(24, PS, p2)
    out.push(<g key="lift">
      <line x1={BX} y1={SY - 12} x2={rx} y2={ry + rh} stroke={COL.ok} strokeWidth={0.8} strokeDasharray="2 3" opacity={0.5 * p2} />
      <line x1={BX + BW} y1={SY - 12} x2={rx + rw} y2={ry + rh} stroke={COL.ok} strokeWidth={0.8} strokeDasharray="2 3" opacity={0.5 * p2} />
      <rect x={rx} y={ry} width={rw} height={rh} fill={COL.scene} fillOpacity={0.85} stroke={COL.ok} strokeWidth={1} />
    </g>)
  }

  // ---- step 6 onwards: coloured slices
  const p6 = phase(t, S[5], S[5] + 1)
  if (p6 > 0) {
    out.push(<g key="slices">{[0, 1, 2, 3].map(s => {
      const a0 = OFF + s * Math.PI / 2
      return <path key={s} d={wedge(a0, a0 + Math.PI / 2, R + 8)} fill={TINT[s]} fillOpacity={0.13 * p6} stroke={TINT[s]} strokeOpacity={0.35 * p6} strokeWidth={0.8} />
    })}</g>)
    const [lx, ly] = tip(MID, R + 14)
    out.push(<text key="bucket" x={lx} y={ly} fontSize={11} textAnchor={Math.cos(MID) >= 0 ? 'start' : 'end'} fill={COL.mu} opacity={p6}>bucket</text>)
  }

  // ---- step 5 and 6: the sweep
  let sweep: number | null = null
  let sweepDone = false
  if (t >= S[4] && t < S[5]) {
    const u = ease(phase(t, S[4] + 0.6, S[5] - 1.0))
    sweep = LA.a - SG * u * (TAU - Math.abs(D))
    sweepDone = u >= 1
  } else if (t >= S[5] + 0.8 && t < S[6]) {
    const u = ease(phase(t, S[5] + 1.0, S[6] - 1.0))
    const start = MID - SG * Math.PI / 4
    sweep = lerp(start, LB.a, u)
    sweepDone = u >= 1
  }
  if (sweep !== null) {
    const [x, y] = tip(sweep, R + 8)
    out.push(<line key="sweep" x1={CX} y1={CY} x2={x} y2={y} stroke={COL.ok} strokeWidth={1.2} opacity={0.8} />)
  }

  // ---- arrows of the long list
  const p3 = phase(t, S[2] + 0.2, S[3] - 0.4)
  const p4 = ease(phase(t, S[3] + 0.2, S[3] + 1.4))
  const pick = t >= S[4] && t < S[6]
  // passes in step 7: three passes, each eased
  const p7 = phase(t, S[6] + 0.2, S[7] - 0.3)
  const pq = (Math.min(2, Math.floor(p7 * 3)) + ease(p7 >= 1 ? 1 : frac(p7 * 3))) / 3
  const inHash = t >= S[5] + 0.8 && t < S[6]
  const arrows: ReactNode[] = []
  LONG.forEach((v, i) => {
    const grow = ease(clamp(p3 * 1.6 - (i / N) * 0.6))
    if (grow <= 0) return
    const isPair = i === PA || i === PB
    let o = 0.85
    if (!isPair) {
      o *= 1 - clamp((pq - (1.05 - 0.75 * v.r)) * 6) // longest fade first
      if (inHash && sliceOf(v.a) !== 0) o *= 0.4
      if (pick) o *= 0.85
    }
    let c: string = COL.asset, w = 1.1
    if (isPair && p4 > 0 && t < S[4]) { w = lerp(1.1, 2, p4); c = COL.asset; o = 1 }
    if (pick && i === PA) { c = COL.tx; w = 1.8; o = 1 }
    if (pick && i === PB && sweepDone) { c = COL.tx; w = 1.8; o = 1 }
    if (isPair) o = Math.max(o, 0.9)
    const [x, y] = tip(v.a, v.L * grow)
    arrows.push(<Arrow key={i} x1={CX} y1={CY} x2={x} y2={y} c={c} w={w} o={o} />)
  })
  out.push(<g key="long">{arrows}</g>)
  // glow behind the pair in step 4
  if (p4 > 0 && t < S[4]) {
    const g = 0.35 * (1 - 0.5 * phase(t, S[3] + 2, S[4]))
    const [ax, ay] = tip(LA.a, LA.L), [bx2, by2] = tip(LB.a, LB.L)
    out.push(<g key="glow" opacity={g * p4} stroke={COL.asset} strokeWidth={5} strokeLinecap="round">
      <line x1={CX} y1={CY} x2={ax} y2={ay} /><line x1={CX} y1={CY} x2={bx2} y2={by2} />
    </g>)
  }
  // short arrows that appear over the passes
  if (pq > 0) {
    out.push(<g key="short">{SHORT.map((v, j) => {
      const o = clamp((pq - (j / M) * 0.85) * 5)
      const [x, y] = tip(v.a, v.L)
      return <Arrow key={j} x1={CX} y1={CY} x2={x} y2={y} c={COL.asset} w={1.1} o={o * 0.9} />
    })}</g>)
    // the list's reach shrinks pass after pass
    const rr = lerp(R + 2, R * 0.58, pq)
    out.push(<circle key="reach" cx={CX} cy={CY} r={rr} fill="none" stroke={COL.mu} strokeWidth={0.8} strokeDasharray="3 4" opacity={0.6 * (1 - phase(t, S[7], S[7] + 1.2) * 0.6)} />)
  }
  // green difference arrow, tip of B to tip of A
  const pd = ease(phase(t, S[3] + 1.2, S[3] + 2.4))
  if (pd > 0) {
    const [ax, ay] = tip(LA.a, LA.L), [bx2, by2] = tip(LB.a, LB.L)
    out.push(<Arrow key="diff" x1={bx2} y1={by2} x2={lerp(bx2, ax, pd)} y2={lerp(by2, ay, pd)} c={COL.ok} w={1.8} h={4} />)
  }
  if (p3 > 0) out.push(<circle key="o" cx={CX} cy={CY} r={2} fill={COL.tx} />)

  // ---- step 8: the enumeration search card, small and muted
  const p8 = phase(t, S[7], S[7] + 0.6)
  if (p8 > 0) {
    const grow = phase(t, S[7] + 0.4, END - 0.4)
    out.push(<g key="enum" opacity={0.85 * p8}>
      <rect x={480} y={34} width={136} height={168} fill={COL.scene} fillOpacity={0.85} stroke={COL.mu} strokeWidth={1} />
      <text x={490} y={52} fontSize={11} fill={COL.mu}>Separate section</text>
      {TREE.slice(1).map((n, i) => {
        const g = ease(clamp(grow * 3.2 - (n.d - 1)))
        if (g <= 0) return null
        const x = lerp(n.px, n.x, n.cut ? g * 0.55 : g), y = lerp(n.py, n.y, n.cut ? g * 0.55 : g)
        return <g key={i}>
          <line x1={n.px} y1={n.py} x2={x} y2={y} stroke={COL.mu} strokeWidth={1} />
          {n.cut && g >= 1 && <line x1={x - 4} y1={y + 2} x2={x + 4} y2={y - 2} stroke={COL.risk} strokeWidth={1.2} opacity={0.8} />}
          {!n.cut && g >= 1 && <circle cx={x} cy={y} r={2} fill={COL.sec} />}
        </g>
      })}
      <circle cx={TX} cy={TY0} r={2.5} fill={COL.sec} />
    </g>)
  }

  return <g>{out}</g>
}

export function SieveEnumAnim() {
  return <Shell id="an-sieve" title="Sieving and enumeration" steps={STEPS} end={END} W={W} H={H}
    render={t => render(t)} still={STILL} />
}

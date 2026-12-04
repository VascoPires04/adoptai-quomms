// Explainer 3. Cat qubits, as modelled in Alice & Bob's estimator.
// Storyboard and captions: docs/context/lab-explainers.md, Explainer 3.
// Source for the physics shown: arXiv:2302.06639 (Gouzien et al.), p.1, p.3, p.4.
// Illustration only: counts of rings, checks, blocks and dots carry no meaning.
// The scene is a pure function of t. The frame at t = end is the reduced-motion still:
// the step-7 chip (stacked lines, checks, factories, one outlined line), small, inside the dense dot grid.
import type { ReactNode } from 'react'
import { COL, Shell, clamp, ease, lerp, phase, type Step } from './Shell'

// Step start times (seconds at 1x speed).
const T = [0, 3, 6, 9.5, 13, 16.5, 20, 23.5]
const END = 26.5

const STEPS: Step[] = [
  { at: T[0], caption: 'A cat qubit stores 0 and 1 as two opposite states.' },
  { at: T[1], caption: 'A constant drive holds it in these two states.' },
  { at: T[2], caption: 'Bigger cats rarely flip between 0 and 1.' },
  { at: T[3], caption: 'The other kind of error, a phase flip, still happens.' },
  { at: T[4], caption: 'Checks between neighbours catch phase flips.' },
  { at: T[5], caption: 'A longer line protects better, and grows in one direction only.' },
  { at: T[6], caption: 'One line is one logical qubit. Factories feed the Toffoli gates.', field: 'Physical qubits' },
  { at: T[7], caption: 'Every dot is one cat qubit. Their total is the Physical qubits figure on this page.', field: 'Physical qubits' },
]

const STILL = "Cat qubits rarely flip between 0 and 1, so a line of them can fix the other error. One line is one logical qubit. All the cats together are the Physical qubits figure on this page."

const W = 640, H = 300
const NS = 'non-scaling-stroke' as const

/** Small check mark centred on (x, y). */
function Check({ x, y, s = 1, c, o = 1 }: { x: number; y: number; s?: number; c: string; o?: number }) {
  return <path d={`M ${x - 3.5 * s} ${y} L ${x - 1 * s} ${y + 2.6 * s} L ${x + 3.6 * s} ${y - 3 * s}`}
    fill="none" stroke={c} strokeWidth={1.4} strokeLinecap="round" strokeLinejoin="round" opacity={o} vectorEffect={NS} />
}

/** One small cat qubit: a ring with two gold blobs on opposite sides. */
function Cat({ x, y, r, o = 1 }: { x: number; y: number; r: number; o?: number }) {
  return <g opacity={o}>
    <circle cx={x} cy={y} r={r} fill="none" stroke={COL.sec} strokeWidth={1.2} vectorEffect={NS} />
    <circle cx={x - r} cy={y} r={r * 0.36} fill={COL.asset} />
    <circle cx={x + r} cy={y} r={r * 0.36} fill={COL.asset} />
  </g>
}

/** Arrow from (x1, y1) to (x2, y2) with a small head. */
function Arrow({ x1, y1, x2, y2, c, o }: { x1: number; y1: number; x2: number; y2: number; c: string; o: number }) {
  const a = Math.atan2(y2 - y1, x2 - x1), h = 5
  const p1 = `${x2 - h * Math.cos(a - 0.5)} ${y2 - h * Math.sin(a - 0.5)}`
  const p2 = `${x2 - h * Math.cos(a + 0.5)} ${y2 - h * Math.sin(a + 0.5)}`
  return <g opacity={o} stroke={c} strokeWidth={1.5} fill="none" strokeLinecap="round" strokeLinejoin="round">
    <line x1={x1} y1={y1} x2={x2} y2={y2} /><path d={`M ${p1} L ${x2} ${y2} L ${p2}`} />
  </g>
}

// ---------------------------------------------------------------- steps 1 to 4: one resonator
function Resonator(t: number): ReactNode {
  const a = 1 - ease(phase(t, T[4], T[4] + 0.8))
  if (a <= 0) return null
  const cx = 320, cy = 132
  const g = ease(phase(t, T[2], T[2] + 2))              // step 3: the cat grows
  const R = 66 + 22 * g, br = 12 + 8 * g
  // Step 2: radial drift outward, pushed back by the drive (three pushes).
  const drift = t >= T[1] && t < T[2] ? 9 * Math.max(0, Math.sin(((t - T[1]) * Math.PI * 2) / 1)) : 0
  const lx = cx - R - drift, rx = cx + R + drift
  const push = drift / 9
  // Step 3: a faint jump arrow between the blobs, fading out.
  const jump = t >= T[2] ? 0.7 * phase(t, T[2], T[2] + 0.4) * (1 - phase(t, T[2] + 0.8, T[2] + 3)) : 0
  // Step 4: phase marker on the "1" blob wobbles, then flips.
  const mk = phase(t, T[3], T[3] + 0.4)
  const wob = t >= T[3] && t < T[3] + 1.6 ? 0.35 * Math.sin((t - T[3]) * 9) * phase(t, T[3], T[3] + 0.5) : 0
  const ang = wob + ease(phase(t, T[3] + 1.6, T[3] + 2.4)) * Math.PI
  const ml = br + 11
  const flipLab = phase(t, T[3] + 2.1, T[3] + 2.7)
  return <g opacity={a}>
    <circle cx={cx} cy={cy} r={R} fill="none" stroke={COL.sec} strokeWidth={1.5} />
    <text x={cx} y={cy + 4} textAnchor="middle" fontSize={12} fill={COL.mu} opacity={1 - phase(t, T[1], T[1] + 0.6)}>resonator</text>
    {jump > 0 && <g opacity={jump}>
      <path d={`M ${lx} ${cy - br - 6} Q ${cx} ${cy - R - 70} ${rx} ${cy - br - 6}`} fill="none" stroke={COL.mu} strokeWidth={1.2} strokeDasharray="4 4" />
      <Arrow x1={rx - 10} y1={cy - br - 18} x2={rx} y2={cy - br - 6} c={COL.mu} o={1} />
    </g>}
    <circle cx={lx} cy={cy} r={br} fill={COL.asset} opacity={0.9} />
    <circle cx={rx} cy={cy} r={br} fill={COL.asset} opacity={0.9} />
    <text x={lx} y={cy + br + 18} textAnchor="middle" fontSize={13} fill={COL.tx}>0</text>
    <text x={rx} y={cy + br + 18} textAnchor="middle" fontSize={13} fill={COL.tx}>1</text>
    {push > 0.05 && <>
      <Arrow x1={lx - br - 22} y1={cy} x2={lx - br - 5} y2={cy} c={COL.ok} o={push} />
      <Arrow x1={rx + br + 22} y1={cy} x2={rx + br + 5} y2={cy} c={COL.ok} o={push} />
    </>}
    {mk > 0 && <g opacity={mk}>
      <line x1={rx} y1={cy} x2={rx + ml * Math.sin(ang)} y2={cy - ml * Math.cos(ang)} stroke={COL.risk} strokeWidth={2} strokeLinecap="round" />
      <circle cx={rx + ml * Math.sin(ang)} cy={cy - ml * Math.cos(ang)} r={3} fill={COL.risk} />
      <circle cx={rx} cy={cy} r={br} fill="none" stroke={COL.risk} strokeWidth={1.2} opacity={flipLab} />
      <text x={rx} y={cy - br - 18} textAnchor="middle" fontSize={12} fill={COL.mu} opacity={flipLab}>phase flip</text>
    </g>}
  </g>
}

// ---------------------------------------------------------------- steps 5 and 6: one line, then a longer one
function Line(t: number): ReactNode {
  const a = ease(phase(t, T[4] + 0.4, T[4] + 1.2)) * (1 - ease(phase(t, T[6], T[6] + 0.7)))
  if (a <= 0) return null
  const m = ease(phase(t, T[5], T[5] + 1))
  const y = lerp(140, 96, m), sp = lerp(52, 42, m), x0 = lerp(164, 60, m), r = lerp(15, 12, m)
  const add = phase(t, T[5] + 0.8, T[5] + 3) * 4
  const f = phase(t, T[4] + 1.6, T[4] + 1.9) * (1 - phase(t, T[4] + 2.9, T[4] + 3.3))   // a flip in ring 3
  const ops = Array.from({ length: 11 }, (_, i) => i < 7 ? 1 : ease(clamp(add - (i - 7))))
  const rings: ReactNode[] = [], checks: ReactNode[] = []
  ops.forEach((o, i) => {
    if (o <= 0) return
    const x = x0 + i * sp
    rings.push(<Cat key={i} x={x} y={y} r={r} o={o} />)
    if (i > 0) {
      const lit = i === 3 || i === 4 ? f : 0
      checks.push(<g key={i} opacity={Math.min(o, ops[i - 1])}>
        <Check x={x - sp / 2} y={y} c={COL.sec} o={1 - lit} />
        <Check x={x - sp / 2} y={y} c={COL.ok} o={lit} s={1.2} />
      </g>)
    }
  })
  const lab5 = phase(t, T[4] + 0.8, T[4] + 1.4) * (1 - phase(t, T[5], T[5] + 0.5))
  // Step 6: the ghost of a square grid, growing both ways.
  const gO = phase(t, T[5] + 0.5, T[5] + 1.1)
  const ng = 2 + phase(t, T[5] + 0.8, T[5] + 3) * 3
  const cells: ReactNode[] = []
  if (gO > 0) for (let i = 0; i < 5; i++) for (let j = 0; j < 5; j++) {
    const o = clamp(ng - Math.max(i, j))
    if (o > 0) cells.push(<rect key={`${i}-${j}`} x={444 + i * 20} y={136 + j * 20} width={13} height={13} rx={2} fill="none" stroke={COL.mu} strokeWidth={1} opacity={o * 0.6} />)
  }
  return <g opacity={a}>
    {rings}{checks}
    <circle cx={x0 + 3 * sp} cy={y} r={r + 4} fill="none" stroke={COL.risk} strokeWidth={1.5} opacity={f} />
    <text x={x0 + sp / 2} y={y - r - 12} textAnchor="middle" fontSize={12} fill={COL.mu} opacity={lab5}>check</text>
    {gO > 0 && <g opacity={gO}>
      {cells}
      <text x={x0 - r} y={y + r + 22} fontSize={12} fill={COL.mu}>a line grows one way</text>
      <text x={444} y={256} fontSize={12} fill={COL.mu}>a square grid grows both ways</text>
    </g>}
  </g>
}

// ---------------------------------------------------------------- steps 7 and 8: the chip, then the zoom out
const ROWS = 5, COLS = 10, RX0 = 160, RSP = 26, RY0 = 62, RYSP = 34, RR = 7, OUT = 1
const FAC = [55, 107, 159]
const ZC = { x: 335, y: 128 }, ZS = 0.42, ZT = { x: 320, y: 128 }

function Chip(t: number): ReactNode {
  if (t < T[6]) return null
  const z = ease(phase(t, T[7], T[7] + 1.5))
  const s = lerp(1, ZS, z)
  const lab = 1 - phase(t, T[7], T[7] + 0.5)
  const rows: ReactNode[] = []
  for (let i = 0; i < ROWS; i++) {
    const u = ease(phase(t, T[6] + 0.3 + 0.3 * i, T[6] + 0.9 + 0.3 * i))
    if (u <= 0) continue
    const y = RY0 + RYSP * i
    const cs: ReactNode[] = []
    for (let j = 0; j < COLS; j++) {
      const x = RX0 + RSP * j
      cs.push(<Cat key={`c${j}`} x={x} y={y} r={RR} />)
      if (j > 0) cs.push(<Check key={`k${j}`} x={x - RSP / 2} y={y} s={0.8} c={COL.sec} />)
    }
    rows.push(<g key={i} opacity={u} transform={`translate(0 ${(1 - u) * -14})`}>{cs}</g>)
  }
  const fo = ease(phase(t, T[6] + 1.8, T[6] + 2.5))
  const oo = ease(phase(t, T[6] + 2.4, T[6] + 3))
  const yo = RY0 + RYSP * OUT
  const xEnd = RX0 + RSP * (COLS - 1)
  return <g transform={`translate(${lerp(ZC.x, ZT.x, z)} ${lerp(ZC.y, ZT.y, z)}) scale(${s}) translate(${-ZC.x} ${-ZC.y})`}>
    {rows}
    {fo > 0 && <g opacity={fo}>
      {FAC.map((fy, k) => <g key={k}>
        <line x1={440} y1={fy + 21} x2={xEnd + RR + 8} y2={RY0 + RYSP * Math.min(ROWS - 1, k * 2) } stroke={COL.asset} strokeWidth={1} strokeDasharray="3 3" opacity={0.6} vectorEffect={NS} />
        <rect x={440} y={fy} width={80} height={42} rx={3} fill={COL.asset} fillOpacity={0.22} stroke={COL.asset} strokeWidth={1.2} vectorEffect={NS} />
      </g>)}
      <text x={480} y={FAC[0] - 8} textAnchor="middle" fontSize={12} fill={COL.mu} opacity={lab}>factory</text>
    </g>}
    {oo > 0 && <g opacity={oo}>
      <rect x={RX0 - RR - 6} y={yo - RR - 6} width={xEnd - RX0 + 2 * RR + 12} height={2 * RR + 12} rx={6} fill="none" stroke={COL.ok} strokeWidth={1.6} vectorEffect={NS} />
      <text x={RX0 - RR - 12} y={yo + 4} textAnchor="end" fontSize={12} fill={COL.tx} opacity={lab}>one logical qubit</text>
    </g>}
  </g>
}

// Chip box after the zoom, kept free of grid dots.
const BOX = (() => {
  const x0 = RX0 - RR - 8, x1 = 522, y0 = FAC[0] - 2, y1 = RY0 + RYSP * (ROWS - 1) + RR + 4
  const m = (v: number, c: number, d: number) => d + (v - c) * ZS
  return { x0: m(x0, ZC.x, ZT.x) - 7, x1: m(x1, ZC.x, ZT.x) + 7, y0: m(y0, ZC.y, ZT.y) - 7, y1: m(y1, ZC.y, ZT.y) + 7 }
})()

// Fixed dense grid of dots; leaves the controls corner (bottom left) and the chip box empty.
const DOTS: { x: number; y: number; d: number }[] = (() => {
  const out: { x: number; y: number; d: number }[] = []
  for (let x = 7; x < W; x += 11) for (let y = 7; y < H; y += 11) {
    if (x < 270 && y > 232) continue
    if (x > BOX.x0 && x < BOX.x1 && y > BOX.y0 && y < BOX.y1) continue
    out.push({ x, y, d: Math.hypot(x - ZT.x, y - ZT.y) })
  }
  return out
})()

function DotField(t: number): ReactNode {
  if (t < T[7] + 0.4) return null
  const reach = ease(phase(t, T[7] + 0.4, END - 0.3)) * 400
  return <g fill={COL.sec}>
    {DOTS.map((p, i) => {
      const o = clamp((reach - p.d) / 40)
      return o > 0 ? <circle key={i} cx={p.x} cy={p.y} r={1.7} opacity={0.6 * o} /> : null
    })}
  </g>
}

export function CatQubitAnim() {
  return <Shell id="an-cat" title="Cat qubits, as modelled in Alice & Bob's estimator" steps={STEPS} end={END} still={STILL}
    render={(t) => <>
      {DotField(t)}
      {Resonator(t)}
      {Line(t)}
      {Chip(t)}
    </>} />
}

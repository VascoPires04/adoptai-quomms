// Explainer 1, "What Grover does" (docs/context/lab-explainers.md, storyboard and reduced-motion frame).
// Illustration only: the bar heights follow the textbook Grover curve for a small hidden list
// (2024/1692 Sec 5, p.20; Fact 6, p.21): after m steps the marked weight is sin((2m+1)θ), the others
// cos((2m+1)θ)/sqrt(N-1), with sin²θ = 1/N. One step = flag (sign flip of the marked weight) then
// move (reflection about the mean). No number from the lookup data appears here.
import type { ReactNode } from 'react'
import { COL, Shell, clamp, ease, lerp, phase, type Step } from './Shell'

const W = 640, H = 300
const NB = 12, BW = 30, GAP = 14                    // boxes on screen (count carries no meaning)
const X0 = (W - (NB * BW + (NB - 1) * GAP)) / 2
const MK = 8                                        // index of the marked box
const BASE = 120, A = 70                            // bar baseline and full bar height
const BY = 200, BH = 28                             // box row
const TY = 266, TX = 300, TS = 14                   // tick row

// Hidden list size for the curve: 16 gives three rising steps, then a clear drop on a fourth.
const NH = 16, TH = Math.asin(1 / Math.sqrt(NH))
const amp = (m: number) => ({ mk: Math.sin((2 * m + 1) * TH), ot: Math.cos((2 * m + 1) * TH) / Math.sqrt(NH - 1) })

const bx = (i: number) => X0 + i * (BW + GAP)
const bc = (i: number) => bx(i) + BW / 2

// Step start times (seconds at 1x).
const S = [0, 3, 7, 10, 13, 16.5, 21.5, 25.5]
const END = 28.5

// Grover repeats: [flag start, flag end, move start, move end].
const REP: [number, number, number, number][] = [
  [10.4, 12.2, 13.3, 15.8],     // first step, shown slowly (storyboard steps 4 and 5)
  [17.0, 17.7, 17.8, 18.9],     // storyboard step 6
  [19.2, 19.9, 20.0, 21.1],
  [21.8, 22.5, 22.6, 23.7],     // storyboard step 7: one step too many
]
const REWIND: [number, number] = [24.0, 25.2]
const TICK_AT = [16.5, 18.9, 21.1, 23.7]

/** Signed marked weight and the others' weight at time t. */
function weights(t: number) {
  let { mk, ot } = amp(0)
  REP.forEach(([f0, f1, m0, m1], m) => {
    if (t < f0) return
    const flagged = lerp(amp(m).mk, -amp(m).mk, ease(phase(t, f0, f1)))
    const u = ease(phase(t, m0, m1))
    mk = lerp(flagged, amp(m + 1).mk, u)
    ot = lerp(amp(m).ot, amp(m + 1).ot, u)
  })
  const r = ease(phase(t, REWIND[0], REWIND[1]))
  if (t >= REWIND[0]) { mk = lerp(amp(4).mk, amp(3).mk, r); ot = lerp(amp(4).ot, amp(3).ot, r) }
  return { mk, ot }
}

const steps: Step[] = [
  { at: S[0], caption: 'We look for one marked box in a long row.' },
  { at: S[1], caption: 'A classical search opens the boxes one by one.' },
  { at: S[2], caption: 'Grover looks at every box at once, all with the same weight.' },
  { at: S[3], caption: 'First, the marked box gets flagged.' },
  { at: S[4], caption: 'Then weight moves towards the flagged box.' },
  { at: S[5], caption: 'Flag and move together make one Grover step.', field: 'Grover steps per search' },
  { at: S[6], caption: 'Too many steps make it worse. The count must be right.', field: 'Grover steps per search' },
  { at: S[7], caption: 'Measure: the marked box comes out.', field: 'Grover steps per search' },
]

const STILL = 'Grover repeats one step, flag then move weight, until the marked box is likely. The lookup counts these as Grover steps per search.'

function bar(x: number, h: number, fill: string, key: string, stroke?: string, so = 0): ReactNode {
  const hh = Math.max(Math.abs(h), 0.01)
  const y = h >= 0 ? BASE - hh : BASE
  return <rect key={key} x={x - 7} y={y} width={14} height={hh} rx={Math.min(4, hh / 2)} fill={fill}
    stroke={stroke} strokeWidth={stroke ? 1.6 : undefined} strokeOpacity={so} />
}

function render(t: number): ReactNode {
  const show = ease(phase(t, 0, 1))                         // scene fades in
  // Step 2: the classical cursor hops box to box from the left.
  const cur = (t - S[1] - 0.3) / 0.38
  const curOn = t >= S[1] && t < S[2] + 0.8
  const curI = clamp(Math.floor(cur), 0, MK - 1)
  const curFade = 1 - ease(phase(t, S[2], S[2] + 0.8))
  // Step 3: bars rise.
  const rise = ease(phase(t, S[2] + 0.4, S[2] + 2.2))
  const { mk, ot } = weights(t)
  const gold = t >= REP[0][0] + 0.4
  const green = ease(phase(t, S[7] + 0.3, S[7] + 1.0))
  const risk = clamp(Math.min(phase(t, REP[3][2], REP[3][2] + 0.4), 1 - phase(t, REWIND[0] + 0.6, REWIND[1])))
  const flash = phase(t, S[7], S[7] + 1.2)
  const ticksOn = ease(phase(t, S[5], S[5] + 0.6))
  const mkCol = green > 0.5 ? COL.ok : gold ? COL.asset : COL.sec

  const boxes: ReactNode[] = [], bars: ReactNode[] = []
  for (let i = 0; i < NB; i++) {
    const opened = curOn && t >= S[1] && i < Math.min(Math.floor(cur) + 1, MK) && cur >= 0
    const isM = i === MK
    boxes.push(<rect key={`b${i}`} x={bx(i)} y={BY} width={BW} height={BH} rx={4}
      fill={isM && green > 0 ? COL.ok : opened ? COL.ln2 : COL.ln}
      fillOpacity={isM && green > 0 ? 0.15 + 0.35 * green : opened ? 0.9 * curFade : 1}
      stroke={isM ? (green > 0.5 ? COL.ok : COL.asset) : COL.ln2}
      strokeOpacity={isM ? 0.35 + 0.65 * Math.max(green, ease(phase(t, 0.6, 1.8)) * 0.6) : 1}
      strokeWidth={isM ? 1.4 : 1} />)
    if (rise > 0) {
      if (isM) bars.push(bar(bc(i), mk * A * rise, mkCol, `m${i}`, COL.risk, risk))
      else bars.push(bar(bc(i), Math.max(Math.abs(ot) * A, 4) * rise, COL.sec, `o${i}`))
    }
  }

  // Ticks: one per Grover step; the extra one is red and goes away on the rewind.
  const ticks: ReactNode[] = TICK_AT.map((at, i) => {
    const on = ease(phase(t, at, at + 0.4))
    const extra = i === 3
    const op = extra ? on * (1 - ease(phase(t, REWIND[0], REWIND[1]))) : on
    if (op <= 0) return null
    return <line key={`t${i}`} x1={TX + i * TS} y1={TY - 6} x2={TX + i * TS} y2={TY + 6}
      stroke={extra ? COL.risk : COL.tx} strokeWidth={2} strokeLinecap="round" opacity={op} />
  })

  return <g opacity={show}>
    <line x1={X0 - 12} y1={BASE} x2={W - X0 + 12} y2={BASE} stroke={COL.ln2} strokeWidth={1} opacity={rise} />
    {boxes}
    {bars}
    {/* classical cursor */}
    {curOn && cur >= 0 && <path d={`M${bc(curI) - 6} ${BY - 14} L${bc(curI) + 6} ${BY - 14} L${bc(curI)} ${BY - 5}Z`}
      fill={COL.tx} opacity={0.85 * curFade} />}
    {/* measurement flash */}
    {flash > 0 && flash < 1 && <>
      <rect x={X0 - 12} y={40} width={W - 2 * X0 + 24} height={BY + BH - 30} rx={6} fill={COL.tx} opacity={0.12 * (1 - flash)} />
      <circle cx={bc(MK)} cy={BY + BH / 2} r={lerp(16, 60, flash)} fill="none" stroke={COL.ok} strokeWidth={1.5} opacity={1 - flash} />
    </>}
    <text x={bc(MK)} y={BY + BH + 16} textAnchor="middle" fontSize={11} fill={COL.mu} opacity={ease(phase(t, 0.8, 1.8))}>marked</text>
    <g opacity={ticksOn}>
      <text x={TX + 4 * TS + 8} y={TY + 4} fontSize={11} fill={COL.mu}>Grover steps</text>
    </g>
    {ticks}
  </g>
}

export function GroverAnim() {
  return <Shell id="an-grover" title="What Grover does" steps={steps} end={END}
    render={(t) => render(t)} still={STILL} W={W} H={H} />
}

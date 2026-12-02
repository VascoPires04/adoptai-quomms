// Shared shell for the Lab quantum explainers (brief D4, docs/context/briefs-2026-12-02.md;
// storyboards in docs/context/lab-explainers.md). Same look and controls as the Link animation
// (web/src/lab/tools/LinkSim.tsx), with its own an-* CSS in lab.css.
//
// An animation gives:
//   steps   ordered list; step k runs from steps[k].at to steps[k+1].at (the last one to `end`)
//   end     total length in seconds at 1× speed
//   render  (t, k) => SVG children, drawn in a viewBox of W x H on the dark scene with the lattice grid
//   still   caption for the reduced-motion static frame (the scene is drawn at t = end)
// The shell owns the time value t (requestAnimationFrame), play, pause, reset, the clock
// ("Step k of n", never seconds), the speed button, the caption bar (aria-live) and the tag.
import { useEffect, useRef, useState, type ReactNode } from 'react'

export const COL = {
  scene: '#0B1014', ok: '#9BB27C', asset: '#C9A15B', sec: '#7FA7B0', risk: '#C4705F', tx: '#DDE2DE', mu: '#98A39E',
  ln: '#26303A', ln2: '#3A4752',
} as const

export interface Step { at: number; caption: ReactNode; field?: string }
export interface ShellProps {
  id: string
  title: string
  steps: Step[]
  end: number
  render: (t: number, k: number) => ReactNode
  still: ReactNode
  W?: number
  H?: number
}

// ---------------------------------------------------------------- small helpers for the animations
export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x))
/** Progress 0..1 of t inside [a, b]. */
export const phase = (t: number, a: number, b: number) => clamp((t - a) / (b - a || 1))
/** Smooth start and stop. */
export const ease = (x: number) => { const u = clamp(x); return u * u * (3 - 2 * u) }
export const lerp = (a: number, b: number, u: number) => a + (b - a) * u

/** The faint lattice grid of the Link animation, as JSX. */
export function Lattice({ W, H }: { W: number; H: number }) {
  const lines: ReactNode[] = [], dots: ReactNode[] = []
  for (let i = -8; i < Math.ceil(W / 56) + 8; i++) {
    lines.push(<line key={`a${i}`} x1={i * 56} y1={0} x2={i * 56 + H / 2} y2={H} />)
    lines.push(<line key={`b${i}`} x1={i * 56 + H / 2} y1={0} x2={i * 56} y2={H} />)
  }
  for (let x = 0; x < Math.ceil(W / 56) + 2; x++) for (let y = 0; y < Math.ceil(H / 50) + 1; y++)
    dots.push(<circle key={`${x}-${y}`} cx={x * 56 - (y % 2) * 28} cy={y * 50} r={1.1} />)
  return <g aria-hidden="true"><g opacity={0.16} stroke={COL.ln2} strokeWidth={0.6}>{lines}</g><g fill={COL.ln2} opacity={0.5}>{dots}</g></g>
}

function useReducedMotion() {
  const q = '(prefers-reduced-motion: reduce)'
  const [r, setR] = useState(() => typeof window !== 'undefined' && !!window.matchMedia?.(q).matches)
  useEffect(() => {
    const m = window.matchMedia?.(q)
    if (!m) return
    const on = () => setR(m.matches)
    m.addEventListener?.('change', on)
    return () => m.removeEventListener?.('change', on)
  }, [])
  return r
}

const SPEEDS = [1, 2, 0.5]

/** Index of the step that t falls in. */
export const stepAt = (steps: Step[], t: number) => { let k = 0; for (let i = 0; i < steps.length; i++) if (t >= steps[i].at) k = i; return k }

export function Shell({ id, title, steps, end, render, still, W = 640, H = 300 }: ShellProps) {
  const reduced = useReducedMotion()
  const [t, setT] = useState(0)
  const [run, setRun] = useState(false)
  const [speed, setSpeed] = useState(1)
  const tRef = useRef(0)
  useEffect(() => {
    if (!run) return
    let raf = 0, last = performance.now()
    const tick = (now: number) => {
      tRef.current = Math.min(end, tRef.current + ((now - last) / 1000) * speed)
      last = now
      setT(tRef.current)
      if (tRef.current >= end) { setRun(false); return }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [run, end, speed])
  const play = () => {
    if (run) { setRun(false); return }
    if (tRef.current >= end) { tRef.current = 0; setT(0) }
    setRun(true)
  }
  const reset = () => { setRun(false); tRef.current = 0; setT(0) }
  const nextSpeed = () => setSpeed(SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length])

  const tt = reduced ? end : t
  const k = stepAt(steps, tt)
  const step = steps[k]
  const playing = run, paused = !run && t > 0 && t < end
  // a div, not <figure>: the Lab's `.learn figure` rule would add a frame and padding
  return <div className="an" id={id} role="figure" aria-label={title}>
    <div className="an-scene">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`${title}. Illustration.`}>
        <rect width={W} height={H} fill={COL.scene} />
        <Lattice W={W} H={H} />
        {render(tt, k)}
      </svg>
      <div className="an-ov">
        {!reduced && <button type="button" className="an-play" onClick={play} aria-label={playing ? 'Pause' : paused ? 'Resume' : 'Play'}>
          {playing ? <svg viewBox="0 0 12 12"><rect x="2" y="1.5" width="3" height="9" /><rect x="7" y="1.5" width="3" height="9" /></svg>
            : <svg viewBox="0 0 12 12"><path d="M3 1.5 L10.5 6 L3 10.5Z" /></svg>}</button>}
        {!reduced && <button type="button" className="an-rs" onClick={reset} aria-label="Reset"><svg viewBox="0 0 12 12"><path d="M9.6 4.2A4 4 0 1 0 10 6" fill="none" strokeWidth="1.4" /><path d="M10.4 1.6 L10.2 4.6 L7.2 4.3Z" /></svg></button>}
        <span className="an-clk">{reduced ? 'Still frame' : `Step ${k + 1} of ${steps.length}`}</span>
        {!reduced && <button type="button" className="an-spd" onClick={nextSpeed} title="Playback speed">{speed}×</button>}
        <span className="tg t-a">Illustration</span>
      </div>
    </div>
    <div className="an-cap" aria-live="polite">
      {reduced ? still : <>{step.caption}{step.field && <span className="an-fld">In the lookup: {step.field}</span>}</>}
    </div>
  </div>
}

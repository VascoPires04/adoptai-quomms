// Small building blocks in the look of the static Lab prototype.
import { useEffect, useRef, useState, type ReactNode } from 'react'
import type { Job, Label } from './api'

export const TAG: Record<Label, [string, string]> = {
  measured: ['t-m', 'Measured'], sourced: ['t-s', 'Sourced'], estimated: ['t-e', 'Estimated'], assumed: ['t-a', 'Your input'], unknown: ['t-b', 'Unknown'],
}

export function Tag({ label, text }: { label: Label; text?: string }) {
  const [cls, short] = TAG[label]
  return <span className={`tg ${cls}`}>{text ?? short}</span>
}

export function Field({ label, value, children }: { label: string; value?: ReactNode; children: ReactNode }) {
  return <div className="f" data-f={label}><label>{label}<b>{value}</b></label>{children}</div>
}

export function Range({ value, min, max, step = 1, onChange }:
  { value: number; min: number; max: number; step?: number; onChange: (v: number) => void }) {
  return <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(+e.target.value)} />
}

/** Number box that only reports valid numbers inside [min, max]; shows red while invalid. */
export function Num({ value, min, max, step = 1, onChange, placeholder, onValid }:
  { value: number | null; min: number; max: number; step?: number; onChange: (v: number | null) => void; placeholder?: string
    onValid?: (ok: boolean) => void }) {
  const [text, setText] = useState(value == null ? '' : String(value))
  const [bad, setBad] = useState(false)
  useEffect(() => { setText(value == null ? '' : String(value)) }, [value])
  return <input type="number" min={min} max={max} step={step} value={text} placeholder={placeholder} className={bad ? 'bad' : undefined}
    aria-invalid={bad || undefined}
    onChange={(e) => {
      const t = e.target.value
      setText(t)
      if (t === '' && placeholder) { setBad(false); onValid?.(true); onChange(null); return }
      const v = Number(t)
      const ok = t !== '' && Number.isFinite(v) && v >= min && v <= max && (step !== 1 || Number.isInteger(v))
      setBad(!ok); onValid?.(ok)
      if (ok) onChange(v)
    }} />
}

export function Seg<T extends string | number>({ value, options, onChange }:
  { value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return <div className="seg">{options.map(([v, l]) =>
    <button key={String(v)} className={v === value ? 'on' : ''} onClick={() => onChange(v)}>{l}</button>)}</div>
}

export function Select<T extends string>({ value, options, onChange }:
  { value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return <select value={value} onChange={(e) => onChange(e.target.value as T)}>
    {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
}

export interface Kpi { cap: string; value: ReactNode; unit?: string; label?: Label; sub?: ReactNode; tag?: string }
export function Kpis({ items }: { items: Kpi[] }) {
  return <div className="kp">{items.map((k) =>
    <div className="k" key={k.cap}><div className="cap"><span>{k.cap}</span>{k.label && <Tag label={k.label} text={k.tag} />}</div>
      <div className="kv">{k.value}<small>{k.unit}</small></div><div className="ks">{k.sub}</div></div>)}</div>
}

/** Table; on phones each row becomes a small card with the column name next to each value. */
export function Table({ head, rows }: { head: ReactNode[]; rows: ReactNode[][] }) {
  const lab = head.map((h) => (typeof h === 'string' ? h : ''))
  return <div className="tw"><table className="rt"><thead><tr>{head.map((h, i) => <th key={i}>{h}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} data-l={lab[j]}>{c}</td>)}</tr>)}</tbody></table></div>
}

export function Cmd({ text }: { text: string }) {
  const [s, setS] = useState('COPY')
  return <pre className="cmd p">{text}<button onClick={() => {
    navigator.clipboard?.writeText(text).then(() => setS('COPIED'), () => setS('SELECT'))
    setTimeout(() => setS('COPY'), 1500)
  }}>{s}</button></pre>
}

export function Src({ kind, children }: { kind: 'server' | 'browser'; children: ReactNode }) {
  return <div className="src"><span className={`tg ${kind === 'browser' ? 't-m' : 't-s'}`}>
    {kind === 'browser' ? 'Live in your browser' : 'Live on the server'}</span>
    <span className="mono" style={{ fontSize: 11, color: 'var(--mu)' }}>{children}</span></div>
}

export const fT = (s: number | null | undefined) =>
  s == null ? '—' : s >= 3600 ? (s / 3600).toFixed(1) + ' h' : s >= 600 ? (s / 60).toFixed(1) + ' min' : s >= 100 ? s.toFixed(0) + ' s' : s.toFixed(1) + ' s'
export const fB = (b: number) => b.toLocaleString('en-US')
export const fR = (r: number) => r >= 1000 ? (r / 1000).toFixed(r >= 10000 ? 0 : 1) + ' kbps' : Math.round(r) + ' bps'

const STATUS: Record<string, string> = {
  queued: 'waiting in the queue', running: 'running', done: 'finished', failed: 'failed',
  cancelled: 'cancelled', timeout: 'stopped at the time limit',
}

/** Run button, status, progress, live log. */
export function RunPanel({ job, log, error, busy, onRun, onCancel, disabled, runLabel = 'Run' }: {
  job: Job | null; log: string; error: string | null; busy: boolean; onRun: () => void; onCancel: () => void
  disabled?: string | null; runLabel?: string
}) {
  const term = useRef<HTMLDivElement>(null)
  useEffect(() => { if (term.current) term.current.scrollTop = term.current.scrollHeight }, [log])
  const exp = job?.expected_seconds ?? null
  const el = job?.elapsed_s ?? 0
  const pct = job?.status === 'running' && exp ? Math.min(97, (el / exp) * 100) : job && job.status === 'done' ? 100 : null
  return <>
    <div className="row" style={{ marginBottom: 12 }}>
      <button className="btn" disabled={busy || !!disabled} onClick={onRun}>{busy ? 'Running…' : runLabel}</button>
      {busy && <button className="btn o" onClick={onCancel}>Cancel</button>}
      {disabled && <span className="note" style={{ margin: 0 }}>{disabled}</span>}
    </div>
    {error && <Failed text={error} />}
    {job && <>
      <div className="status">
        <span>Status <b>{STATUS[job.status]}</b>{job.status === 'queued' && job.queue_position ? ` · position ${job.queue_position}` : ''}</span>
        {job.started && <span>Elapsed <b>{fT(el)}</b></span>}
        {exp != null && <span>Expected <b>≈ {fT(exp)}</b></span>}
        <span>Limit <b>{fT(job.max_seconds)}</b></span>
      </div>
      {busy && <div className={`bar ${pct == null ? 'ind' : ''}`}><i style={pct == null ? undefined : { width: pct + '%' }} /></div>}
      {job.error && <Failed text={job.error} />}
      <div className="term" ref={term}>{log || (job.status === 'queued' ? 'Waiting for the current run to finish…' : '')}</div>
    </>}
  </>
}

/** A failed run: a plain sentence first, the server's own message folded away. */
function Failed({ text }: { text: string }) {
  const tech = /Traceback|Error|File "|\n/.test(text)
  if (!tech) return <div className="warn hot">{text}</div>
  return <div className="warn hot">The run did not finish on the server. Try smaller parameters, or run it again in a moment.
    <details className="tech"><summary>Technical details</summary><pre>{text}</pre></details></div>
}

/** Minimal line/point chart in the Lab style. */
export function Chart({ series, xLabel, yLabel, logY = false, width = 620, height = 260, xTicks, yDomain }: {
  series: { name: string; color: string; points: [number, number][]; dashed?: boolean; dots?: boolean; line?: boolean }[]
  xLabel: string; yLabel: string; logY?: boolean; width?: number; height?: number; xTicks?: number[]; yDomain?: [number, number]
}) {
  const pl = 48, pr = 14, pt = 14, pb = 34
  const all = series.flatMap((s) => s.points)
  if (!all.length) return null
  const ty = (v: number) => (logY ? Math.log10(Math.max(v, 1e-12)) : v)
  const xs = all.map((p) => p[0]), ys = all.map((p) => ty(p[1]))
  const x0 = Math.min(...xs), x1 = Math.max(...xs) === x0 ? x0 + 1 : Math.max(...xs)
  let y0 = yDomain ? ty(yDomain[0]) : Math.min(...ys), y1 = yDomain ? ty(yDomain[1]) : Math.max(...ys)
  if (y1 === y0) { y0 -= 1; y1 += 1 }
  const X = (v: number) => pl + ((v - x0) / (x1 - x0)) * (width - pl - pr)
  const Y = (v: number) => pt + (1 - (ty(v) - y0) / (y1 - y0)) * (height - pt - pb)
  const yt: number[] = []
  if (logY) { for (let e = Math.ceil(y0); e <= Math.floor(y1); e++) yt.push(10 ** e) } else {
    const step = niceStep((y1 - y0) / 5); for (let v = Math.ceil(y0 / step) * step; v <= y1 + 1e-9; v += step) yt.push(+v.toFixed(6))
  }
  const xt = xTicks ?? (() => { const s = niceStep((x1 - x0) / 7), o: number[] = []; for (let v = Math.ceil(x0 / s) * s; v <= x1 + 1e-9; v += s) o.push(+v.toFixed(6)); return o })()
  return <svg viewBox={`0 0 ${width} ${height}`} width="100%">
    {yt.map((v) => <g key={'y' + v}><line x1={pl} x2={width - pr} y1={Y(v)} y2={Y(v)} stroke="#26303A" />
      <text x={pl - 7} y={Y(v) + 3.5} textAnchor="end" fill="#87928D" fontSize="10">{logY ? `1e${Math.log10(v)}` : v}</text></g>)}
    {xt.map((v) => <text key={'x' + v} x={X(v)} y={height - pb + 16} textAnchor="middle" fill="#87928D" fontSize="10">{v}</text>)}
    <text x={(pl + width - pr) / 2} y={height - 4} textAnchor="middle" fill="#87928D" fontSize="10">{xLabel}</text>
    <text transform={`translate(11 ${height / 2}) rotate(-90)`} textAnchor="middle" fill="#87928D" fontSize="10">{yLabel}</text>
    {series.map((s) => <g key={s.name}>
      {s.line !== false && s.points.length > 1 && <path d={s.points.map((p, i) => `${i ? 'L' : 'M'}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(' ')}
        fill="none" stroke={s.color} strokeWidth="1.6" strokeDasharray={s.dashed ? '4 4' : undefined} />}
      {s.dots !== false && s.points.map((p, i) => <circle key={i} cx={X(p[0])} cy={Y(p[1])} r="3.5" fill={s.color} />)}
    </g>)}
  </svg>
}

function niceStep(raw: number) {
  if (!(raw > 0)) return 1
  const p = 10 ** Math.floor(Math.log10(raw)), f = raw / p
  return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p
}

export function Legend({ items }: { items: [string, string, boolean?][] }) {
  return <div className="row" style={{ fontSize: 11, color: 'var(--mu)', gap: 18 }}>
    {items.map(([c, l, o]) => <span key={l}><span style={{ color: c }}>{o ? '○' : '●'}</span> {l}</span>)}</div>
}

/** Width of a box in CSS pixels (0 until measured, or while it is hidden). Charts use it to draw at the size they are shown. */
export function useBoxWidth(): [React.RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement>(null)
  const [w, setW] = useState(0)
  useEffect(() => {
    const el = ref.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(([e]) => setW(Math.round(e.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return [ref, w]
}

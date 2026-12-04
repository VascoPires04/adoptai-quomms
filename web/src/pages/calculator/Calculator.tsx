// Calculator, in React. Same markup, classes and ids as the static prototype
// (claude/site/calculator.html), so calculator.css applies unchanged. Protocol rows come
// from GET /api/protocols; the link model is src/lib/linkModel.ts (parity-tested against
// link/model.py).
import { Fragment, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { confirmsOnlyInOptional, forward, withOptional, type ProtocolRow } from '../../lib/linkModel'
import { hybrid } from '../../lib/hybrid'
import { classicalRef } from '../../lib/classical'
import { Nav } from '../../shared/Nav'
import { Hint, Tour, tourSeen, type TourStep } from '../../shared/Tour'

// ---------------------------------------------------------------- types and constants
interface Row extends ProtocolRow {
  protocol: string; setting: string; auth: string; level: number; params: string
  svp: number; svp_p: number; svp_d: number; svp_q: number; adps: number; lo: number; hi: number
  fail: number; fail_label: string; fail_caveat?: string; comp: string; labels: Record<string, string>
  qband: { hi: number; qram: number; label: string; source: string }
  structure?: string; svp_paper?: number | null; split_assumed?: boolean
  viaOpt?: boolean  // the optional message is counted: it is the only key confirmation (DUAKE pre-installed)
}
type View = 'bytes' | 'time' | 'fail'
type Met = 'svp' | 'adps' | 'band'
type LimKey = 'key' | 'hs' | 'air' | 'bits' | 'fail' | 'std'
interface State {
  view: View; R: number; T: number; p: number; P: number; h: number; r: number
  unit: 'packet' | 'message'; framing: 'variable' | 'fixed'; auth: string; setting: string
  scale: 'lin' | 'log'; kx: 'pq' | 'hyb'; met: Met; shrink: number; sel: string | null; hide: Record<string, boolean>; lim: Record<LimKey, [boolean, number | null]>
}
interface Res {
  bound: 'exact' | 'lb'; packets: number; bytes: number; air: number; tkey: number | null; ths: number
  tkeyOpt: number | null  // time to key with the optional message counted, when only that message confirms the key
  per: { i: number; a: number; p: number; b: number }[] | null; day: number; duty: number
}
type Item = { d: Row; r: Res }

const PROFILES: Record<string, { R: number; T: number }> = {
  '2.4 kbps · GEO': { R: 2400, T: 0.27 }, '9.6 kbps · GEO': { R: 9600, T: 0.27 },
  '2.4 kbps · LEO': { R: 2400, T: 0.02 }, '9.6 kbps · LEO': { R: 9600, T: 0.02 },
  '22 kbps · 450 ms': { R: 22000, T: 0.45 },
}
const INITIAL: State = {
  view: 'bytes', R: 2400, T: 0.27, p: 0, P: 1000, h: 28, r: 24, unit: 'packet', framing: 'variable',
  auth: 'mutual', setting: 'post-id', scale: 'log', kx: 'pq', met: 'svp', shrink: 0, sel: null, hide: {},
  lim: { key: [false, 20], hs: [false, 30], air: [false, 600], bits: [false, 100], fail: [false, -128], std: [false, 0] },
}
const COL: Record<string, string> = {
  'MLKEM-AKE': '#3B82E0', 'MLKEM-UAKE': '#3B82E0', DAKE: '#E0592A', DUAKE: '#E0592A',
  'FRODO-AKE': '#E0B23C', 'FRODO-UAKE': '#E0B23C', 'pMAKE|ML-KEM': '#1FA67A', 'pUAKE|ML-KEM': '#1FA67A', 'pMAKE|AFS-MLKEM': '#A78BFA', 'pUAKE|AFS-MLKEM': '#A78BFA',
}
const LT: Record<string, string> = { sourced: 's', estimated: 'e', measured: 'm', assumed: 'a' }
const TAGTXT: Record<string, string> = { e: 'Estimated', m: 'Measured', s: 'Sourced', a: 'Your input' }
const TOUR_KEY = 'quomms.tour.v1'
const NOHOVER = typeof matchMedia !== 'undefined' && matchMedia('(hover: none)').matches
const TAP = NOHOVER ? 'Tap' : 'Click'

// ---------------------------------------------------------------- helpers
const isAFS = (d: Row) => d.params === 'AFS-MLKEM'
const isDK = (d: Row) => d.protocol === 'DAKE' || d.protocol === 'DUAKE'
const isStd = (d: Row) => d.protocol.startsWith('MLKEM')
const isFrodo = (d: Row) => d.protocol.startsWith('FRODO')
// the all-salted FrodoKEM variants differ by 32 to 64 B; the Calculator shows the default
// (salted static keys, eFrodoKEM ephemeral key) and states the difference
const isSalted = (d: Row) => d.protocol.endsWith('-salted')
const ckey = (d: Row) => COL[d.protocol + '|' + d.params] || COL[d.protocol]
const FAM = (d: Row) => isFrodo(d) ? (d.protocol.includes('UAKE') ? 'FrodoKEM UAKE' : 'FrodoKEM AKE') : d.protocol === 'MLKEM-AKE' ? 'ML-KEM AKE (baseline)' : d.protocol === 'MLKEM-UAKE' ? 'ML-KEM UAKE (baseline)'
  : d.protocol === 'DAKE' ? 'DAKE (Maul)' : d.protocol === 'DUAKE' ? 'DUAKE (Maul)'
  : d.params === 'AFS-MLKEM' ? (d.protocol === 'pMAKE' ? 'pMAKE · AFS' : 'pUAKE · AFS') : (d.protocol === 'pMAKE' ? 'pMAKE · ML-KEM' : 'pUAKE · ML-KEM')
const NAME = FAM
// maturity: the baseline uses only the FIPS 203 KEM, FrodoKEM AKE only the ISO/IEC 18033-2 KEM;
// every other protocol comes from a recent preprint
const MAT = (d: Row) => isStd(d) ? 'FIPS 203 KEM' : isFrodo(d) ? 'ISO 18033-2 KEM' : d.protocol.startsWith('D') ? 'Preprint 2025' : 'Preprint 2026'
const Mat = ({ d }: { d: Row }) => <span className="tg t-a mat">{MAT(d)}</span>

function fwd(d: Row, S: State): Res {
  const prof = { R: S.R, t_p: S.T, P: S.P, h: S.h, p: S.p, r: S.r, resend_unit: S.unit, framing: S.framing }
  const r = forward(d, prof)
  const tkeyOpt = confirmsOnlyInOptional(d) ? forward(withOptional(d), prof).tKey : null
  return { bound: r.bound === 'exact' ? 'exact' : 'lb', packets: r.packets, bytes: r.unpaddedBytes, air: r.airtime, tkey: r.tKey, tkeyOpt, ths: r.tHs,
    per: r.per ? r.per.map((m) => ({ i: m.i, a: m.airtime, p: m.delay, b: m.b })) : null, day: r.airtimePerDay, duty: r.duty }
}
const ybits = (d: Row, S: State) => (S.met === 'svp' ? d.svp : S.met === 'adps' ? d.adps : d.lo) - S.shrink
// the short line under each Core-SVP point is the Quantum band's idealised maximum (Chailloux–Loyer, the
// same model as the card), so the chart and the card never use two different quantum figures
const qlow = (d: Row) => d.svp - d.qband.hi
const yspan = (d: Row, S: State): [number, number] | null => S.met === 'svp' ? [qlow(d), d.svp_p] : S.met === 'band' ? [d.lo, d.hi] : null

const st = (v: number, l: number, ex: boolean, ls: boolean) => ex ? (ls && v > l ? 'fail' : ls ? 'lb' : (v <= l ? 'pass' : 'fail')) : (v > l ? 'fail' : 'unk')
// each ticked limit gives a result and, unless it passes, a short reason shown in the table
function verdict(d: Row, r: Res, S: State): { v: string; why: string[] } {
  const L = S.lim, o: string[] = [], why: string[] = [], ex = r.bound === 'exact', ls = S.p > 0
  // a limit counts only when it is ticked and has a value; an empty field is no limit
  const on = (k: LimKey): number | null => (L[k][0] && L[k][1] != null ? L[k][1] : null)
  const kL = on('key'), hL = on('hs'), aL = on('air'), bL = on('bits'), fL = on('fail')
  const add = (v: string, reason: string) => { o.push(v); if (v !== 'pass') why.push(reason) }
  const tk = r.tkey ?? r.tkeyOpt
  if (kL != null) add(tk != null ? st(tk, kL, true, ls) : (d.split ? 'fail' : 'unk'),
    tk != null ? `key ${fT(tk)} vs ${kL} s` : d.split ? 'no key confirmation' : 'split per message unknown')
  if (hL != null) add(st(r.ths, hL, ex, ls), `handshake ${fT(r.ths)} vs ${hL} s`)
  if (aL != null) add(ex ? (r.day <= aL ? 'pass' : 'fail') : (r.day > aL ? 'fail' : 'unk'), `airtime ${Math.round(r.day)} s/day vs ${aL} s`)
  if (bL != null) add(ybits(d, S) >= bL ? 'pass' : 'fail', `${ybits(d, S).toFixed(0)} bits vs ${bL}`)
  if (fL != null) add(d.fail <= fL ? 'pass' : 'fail', `failure 2^${d.fail} vs 2^${fL}`)
  if (L.std[0]) add(isStd(d) || isFrodo(d) ? 'pass' : 'fail', 'not a standard (preprint)')
  const v = !o.length ? 'no' : o.includes('fail') ? 'fail' : o.includes('unk') ? 'unk' : o.includes('lb') ? 'lb' : 'pass'
  return { v, why: v === 'lb' ? ['with loss, resend waiting is not counted'] : why }
}

const fT = (s: number | null) => s == null ? '—' : s >= 600 ? (s / 60).toFixed(1) + ' min' : s >= 100 ? s.toFixed(0) + ' s' : s.toFixed(1) + ' s'
const fB = (b: number) => b.toLocaleString('en-US')
const fR = (r: number) => r >= 1000 ? (r / 1000).toFixed(r >= 10000 ? 0 : 1) + ' kbps' : Math.round(r) + ' bps'
const rOf = (v: number) => Math.round(Math.pow(10, 2.4 + v / 1000 * 2.7) / 10) * 10
const vOf = (r: number) => (Math.log10(r) - 2.4) / 2.7 * 1000
// 1-2-5 ticks per decade for a log axis (1 and 10 only on narrow screens when the range is wide)
function logTicks(lo: number, hi: number, narrow: boolean) {
  const o: number[] = [], wide = hi / lo > 30
  for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++)
    for (const m of narrow && wide ? [1, 3] : [1, 2, 5]) { const v = m * 10 ** e; if (v >= lo && v <= hi) o.push(v) }
  return o
}
function niceTicks(lo: number, hi: number, n: number) {
  const raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p, s = (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p
  const o: number[] = []
  for (let v = Math.ceil(lo / s) * s; v <= hi + 1e-9; v += s) o.push(+v.toFixed(6))
  return o
}

const FITQ = '(min-width: 1181px) and (min-height: 640px)'
function useFit() {
  const [f, setF] = useState(() => typeof matchMedia !== 'undefined' && matchMedia(FITQ).matches)
  useEffect(() => {
    const m = matchMedia(FITQ), on = () => setF(m.matches)
    m.addEventListener('change', on)
    return () => m.removeEventListener('change', on)
  }, [])
  return f
}

function useWidth() {
  const [w, setW] = useState(() => window.innerWidth)
  useEffect(() => {
    let t: number | undefined
    const on = () => { clearTimeout(t); t = window.setTimeout(() => setW(window.innerWidth), 150) }
    window.addEventListener('resize', on)
    return () => { clearTimeout(t); window.removeEventListener('resize', on) }
  }, [])
  return w
}

// ---------------------------------------------------------------- small controls
function Seg<T extends string | number>({ id, value, options, onPick, style }:
  { id: string; value: T; options: [T, string][]; onPick: (v: T) => void; style?: React.CSSProperties }) {
  return <div className="seg" id={id} style={style}>{options.map(([v, l]) =>
    <button key={String(v)} data-v={String(v)} className={String(v) === String(value) ? 'on' : undefined} onClick={() => onPick(v)}>{l}</button>)}</div>
}
function Range({ id, min, max, value, onValue }: { id: string; min: number; max: number; value: number; onValue: (v: number) => void }) {
  return <input type="range" id={id} min={min} max={max} value={value} onChange={(e) => onValue(+e.target.value)} />
}
const Tag = ({ k }: { k: string }) => <span className={`tg t-${k}`}>{TAGTXT[k]}</span>

// ---------------------------------------------------------------- page
export function Calculator() {
  const [rows, setRows] = useState<Row[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [S, setS] = useState<State>(INITIAL)
  const [ran, setRan] = useState(false)
  const [side, setSide] = useState(true)          // desktop: the input panel can fold away
  const [info, setInfo] = useState<string | null>(null)
  const [tour, setTour] = useState(false)
  const [hint, setHint] = useState(0)            // the arrow pointing at the Tutorial button, after a tour ends          // guided tour: by itself on the first visit, then from the Tutorial button  // which info popup is pinned open
  const [inOpen, setInOpen] = useState(true)
  const [tip, setTip] = useState<{ node: ReactNode; x: number; y: number; on: boolean }>({ node: null, x: 0, y: 0, on: false })
  const width = useWidth()
  // wide screens: the right-hand side fits the window (no page scroll); the chart takes the
  // height that is left, measured from its box
  const fit = useFit()
  const chartRef = useRef<HTMLDivElement>(null)
  const [cbox, setCbox] = useState<[number, number] | null>(null)
  useEffect(() => {
    const el = chartRef.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(([e]) => setCbox([e.contentRect.width, e.contentRect.height]))
    ro.observe(el)
    return () => ro.disconnect()
  }, [rows, fit])
  const ttl = useRef<HTMLHeadingElement>(null)
  const scrollAfterPick = useRef(false)
  const [cands, setCands] = useState<{ x: number; y: number; ids: string[] } | null>(null)
  const set = (p: Partial<State>) => { setCands(null); setS((s) => ({ ...s, ...p })) }

  useEffect(() => {
    fetch('/api/protocols').then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json() })
      .then((b) => setRows(b.rows)).catch(() => setFailed(true))
  }, [])
  useEffect(() => {
    if (!rows || tourSeen(TOUR_KEY)) return
    const t = window.setTimeout(() => startTour(), 700)
    return () => clearTimeout(t)
  }, [rows])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const off = () => setTip((t) => (t.on ? { ...t, on: false } : t))
    window.addEventListener('scroll', off, { passive: true })
    return () => window.removeEventListener('scroll', off)
  }, [])

  const rowsAll: Item[] = useMemo(() => (rows ?? []).filter((d) => d.setting === S.setting && d.auth === S.auth && !isSalted(d))
    .map((d0) => (confirmsOnlyInOptional(d0) ? { ...d0, ...withOptional(d0), viaOpt: true } as Row : d0))
    .map((d) => (S.kx === 'hyb' ? hybrid(d) : d)).map((d) => ({ d, r: fwd(d, S) })), [rows, S])
  const cur = rowsAll.find((x) => x.d.id === S.sel)
  const NO = !cur

  // narrow screens: the numbers sit above the chart, so bring them into view after a pick
  useEffect(() => {
    if (!scrollAfterPick.current) return
    scrollAfterPick.current = false
    if (window.innerWidth > 1180 || !ttl.current) return
    const t = ttl.current.getBoundingClientRect()
    if (t.top < 0 || t.top > window.innerHeight * 0.5) ttl.current.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [S.sel])

  const pick = (id: string, fromChart = false) => {
    setTip((t) => ({ ...t, on: false }))
    if (fromChart) scrollAfterPick.current = true
    set({ sel: id })
  }
  function startTour() {
    setRan(false); setS((s) => ({ ...s, sel: null, view: 'bytes' })); setSide(true); setInOpen(true); setInfo(null); setTour(true)
  }
  function calculate() {
    setRan(true); setInOpen(false)
    requestAnimationFrame(() => { if (window.innerWidth <= 860) document.getElementById('main')?.scrollIntoView({ behavior: 'smooth', block: 'start' }) })
  }
  const tipOn = (e: React.MouseEvent, node: ReactNode) => {
    if (NOHOVER) return
    setTip({ node, on: true, x: Math.min(e.clientX + 14, window.innerWidth - 310), y: e.clientY + 14 })
  }
  const tipOff = () => setTip((t) => ({ ...t, on: false }))

  const profile = Object.entries(PROFILES).find(([, v]) => v.R === S.R && v.T === S.T && S.p === 0 && S.P === 1000 && S.h === 28 && S.r === 24 && S.unit === 'packet' && S.framing === 'variable')
  const ge = S.p > 0 ? '≥ ' : ''

  const MET: Record<string, string> = { svp: 'Core-SVP', adps: 'ADPS16', band: 'Estimator band' }
  const aside = <aside className={inOpen ? 'open' : undefined}>
    {/* phones: the inputs fold behind one bar, so the numbers come first */}
    <button className="intog" aria-expanded={inOpen} onClick={() => setInOpen(!inOpen)}>
      <span><b>Inputs</b>{`${profile ? profile[0] : 'Custom link'} · ${S.auth} · ${MET[S.met] ?? ''}`}</span><i>{inOpen ? '−' : '+'}</i></button>
    <div id="tz-link"><div className="hl"><i>01</i>Link profile</div>
    <div className="f"><select id="prof" value={profile ? profile[0] : 'custom'} onChange={(e) => {
      const q = PROFILES[e.target.value]
      if (q) set({ R: q.R, T: q.T, p: 0, P: 1000, h: 28, r: 24, unit: 'packet', framing: 'variable' })
    }}>{Object.keys(PROFILES).map((k) => <option key={k}>{k}</option>)}<option value="custom">Custom</option></select></div>
    <div className="f"><label>Net bit rate <b id="vR">{fR(S.R)}</b></label><Range id="R" min={0} max={1000} value={vOf(S.R)} onValue={(v) => set({ R: rOf(v) })} /></div>
    <div className="f"><label>One-way delay <b id="vT">{Math.round(S.T * 1000) + ' ms'}</b></label><Range id="T" min={0} max={600} value={Math.round(S.T * 1000)} onValue={(v) => set({ T: v / 1000 })} />
      <Seg id="sgO" style={{ marginTop: 9 }} value={S.T} options={[[0.02, 'LEO'], [0.27, 'GEO']]} onPick={(v) => set({ T: v })} /></div>
    <div className="f"><label>Packet loss <b id="vL">{Math.round(S.p * 100) + ' %'}</b></label><Range id="L" min={0} max={30} value={Math.round(S.p * 100)} onValue={(v) => set({ p: v / 100 })} /></div>
    <div className="f"><label>Payload per packet <b id="vP">{S.P + ' B'}</b></label><Range id="P" min={50} max={1472} value={S.P} onValue={(v) => set({ P: v })} /></div>
    </div><div id="tz-set"><div className="hl"><i>02</i>Protocol setting</div>
    <div className="f"><label>Authentication</label><Seg id="sgA" value={S.auth} options={[['mutual', 'Mutual'], ['unilateral', 'Unilateral']]} onPick={(v) => set({ auth: v })} /></div>
    <div className="f"><label>Static keys</label><Seg id="sgS" value={S.setting} options={[['post-id', 'Sent'], ['predistributed', 'Pre-installed']]} onPick={(v) => set({ setting: v })} /></div>
    <div className="f"><label>Key exchange</label><Seg id="sgK" value={S.kx} options={[['pq', 'Post-quantum only'], ['hyb', 'Hybrid X25519']]} onPick={(v) => set({ kx: v })} />
      <p className="small hint">{S.kx === 'hyb'
        ? 'Adds a classical X25519 key to the first message of each side (+64 B), as TLS 1.3 does. Our combination: the papers do not analyse a hybrid. Security stays the post-quantum figure.'
        : 'Only the post-quantum key exchange.'}</p></div>
    </div><div id="tz-eval"><div className="hl"><i>03</i>Evaluation</div>
    <div className="f"><label>Security measure</label><select id="met" value={S.met} onChange={(e) => set({ met: e.target.value as Met })}>
      <option value="svp">Core-SVP · classical sieve</option><option value="adps">Estimator · ADPS16, cheapest attack</option><option value="band">Estimator · cost-model band</option></select></div>
    <div className="f"><label>If the margin shrinks by <b id="vM">{S.shrink + ' bits'}</b></label><Range id="M" min={0} max={60} value={S.shrink} onValue={(v) => set({ shrink: v })} /></div>
    </div><div id="tz-req"><div className="hl"><i>04</i>Requirements</div>
    <div id="lims">{([['key', 'Time to key ≤', 's'], ['hs', 'Handshake ≤', 's'], ['air', 'Airtime / day ≤', 's'], ['bits', 'Security ≥', 'bit'], ['fail', 'Failure rate ≤ 2^', ''], ['std', 'Standards only', '']] as [LimKey, string, string][]).map(([k, l, u]) =>
      <div className="lim" key={k}><input type="checkbox" id={`c_${k}`} checked={S.lim[k][0]} onChange={(e) => set({ lim: { ...S.lim, [k]: [e.target.checked, S.lim[k][1]] } })} />
        <label htmlFor={`c_${k}`}>{l}</label>
        {k === 'std' ? <span className="small" style={{ margin: 0 }}>FIPS 203 or ISO KEMs</span>
          : <span><input type="number" id={`n_${k}`} min={k === 'fail' ? undefined : 0} max={k === 'fail' ? 0 : undefined} placeholder="—" value={S.lim[k][1] ?? ''} disabled={!S.lim[k][0]}
            onChange={(e) => { const v = e.target.value; set({ lim: { ...S.lim, [k]: [S.lim[k][0], v === '' ? null : k === 'fail' ? Math.min(0, +v) : Math.max(0, +v)] } }) }} /> {u}</span>}</div>)}</div>
    </div><details className="adv"><summary>Advanced inputs <span className="pl">＋</span></summary>
      <div className="f" style={{ marginTop: 10 }}><label>Header per packet <b id="vH">{S.h + ' B'}</b></label><Range id="H" min={0} max={60} value={S.h} onValue={(v) => set({ h: v })} /></div>
      <div className="f"><label>Rekeys per day <b id="vK">{S.r + ' /day'}</b></label><Range id="K" min={1} max={96} value={S.r} onValue={(v) => set({ r: v })} /></div>
      <div className="f"><label>Resend unit</label><Seg id="sgU" value={S.unit} options={[['packet', 'Packet'], ['message', 'Message']]} onPick={(v) => set({ unit: v })} />
        {S.unit === 'message' && <p className="small hint">Protocols whose papers give no size per message keep packet resends: the message formula on their total would overstate the time, so packet resends are their lower bound.</p>}</div>
      <div className="f"><label>Framing</label><Seg id="sgF" value={S.framing} options={[['variable', 'Variable'], ['fixed', 'Fixed']]} onPick={(v) => set({ framing: v })} /></div>
    </details>
    {!ran && <button className="btn calc" onClick={calculate}>Calculate</button>}
  </aside>

  if (failed) return <><Nav page="calculator" /><div className="app">{aside}<main id="main"><div className="err">The protocol data is not available right now. Reload the page in a moment.</div></main></div></>
  if (!rows || !rowsAll.length) return <><Nav page="calculator" /><div className="app">{aside}<main id="main" /></div></>

  const pivot = cur || rowsAll.find((x) => x.d.level === 3) || rowsAll[0]
  const D = pivot.d, R = pivot.r
  // baseline: the ML-KEM AKE at the same level, same group only
  const base = rowsAll.find((x) => x.d.level === D.level && (x.d.protocol === 'MLKEM-AKE' || x.d.protocol === 'MLKEM-UAKE'))
  const mlkem = rowsAll.find((x) => x.d.level === D.level && x.d.params === 'ML-KEM' && x.d.protocol.startsWith('MLKEM'))
  // "Level" is the category each paper targets; at the same level AFS-MLKEM and Maul sit lower than ML-KEM
  const salted = isFrodo(D) ? (rows ?? []).find((x) => x.protocol === D.protocol + '-salted' && x.level === D.level) : undefined
  const lower = mlkem && D.params !== 'ML-KEM' && ybits(D, S) < ybits(mlkem.d, S)
  const paperNote = D.svp_paper != null && S.met === 'svp' ? <span className="lvn">{`FrodoKEM's own estimate: ${D.svp_paper} bits (a different formula)`}</span> : null
  const levelNote = lower ? <span className="lvn">{`ML-KEM at the same level: ${ybits(mlkem!.d, S).toFixed(S.met === 'svp' ? 0 : 1)} bits`}</span> : null
  // one or two sentences behind the ⓘ of each number
  const INFO: Record<string, string> = {
    'Handshake': 'All the bytes the key exchange sends, before packet headers. The line below adds the headers. Classical: an ECDH exchange with ECDSA signatures on the NIST curve of the same level (P-256, P-384 or P-521), three messages, no pre-shared key, no certificates. An estimate of ours; a quantum computer large enough breaks it.',
    'Time to key': "How long until both sides share the key: every message up to the one that confirms it, at your link's rate and delay. Classical: the same exchange as in Handshake, on the same link.",
    'Security': S.met === 'svp' ? 'Core-SVP: the cost, in bits, of one shortest-vector search at the block size the cheapest attack needs. A standard figure for comparing parameter sets, not the full attack cost. Higher is harder to break.'
      : S.met === 'adps' ? 'Cost of the cheapest attack from the lattice-estimator (ADPS16 model), in bits. Higher is harder to break.'
        : "Lower end of the lattice-estimator's cost-model band, in bits. Higher is harder to break.",
    'Quantum band': 'How many bits an idealised quantum sieve could remove from the security figure (Chailloux–Loyer, ePrint 2021/570). The larger figure assumes free quantum memory access; the smaller one prices it.',
    'Failure rate': 'Chance that the two sides end up with different keys in one exchange. Smaller is better.',
  }
  const Info = ({ k }: { k: string }) => <span className={info === k ? 'inf on' : 'inf'}>
    <button type="button" aria-label={`About ${k}`} onClick={(e) => { e.stopPropagation(); setInfo(info === k ? null : k) }}>i</button>
    <span className="pop" role="tooltip">{INFO[k]}</span></span>
  const cls = classicalRef(D.level, { R: S.R, t_p: S.T, P: S.P, h: S.h, p: S.p, r: S.r, resend_unit: S.unit, framing: S.framing })
  const kv: [string, ReactNode, string, ReactNode, string][] = [
    ['Handshake', fB(D.total), 'B', `${fB(R.bytes)} B on the wire with headers`
      + (salted ? ` · all-salted variant +${fB(salted.total - ((rows ?? []).find((x) => x.id === D.id)?.total ?? D.total))} B` : '') + (D.viaOpt ? ' · includes the optional message 3' : '') + (S.kx === 'hyb' ? ' · includes 2 × 32 B X25519' : ''), LT[D.labels?.total] || 's'],
    ['Time to key', ge + fT(R.tkey ?? R.tkeyOpt ?? R.ths).replace(' s', ''), 's',
      R.tkey != null ? (D.viaOpt ? 'counts the optional message 3, the only one that confirms the key' : D.split_assumed ? 'message order assumed, as in pMAKE' : base && D.id === base.d.id ? '' : 'until the key is confirmed')
        : D.viaOpt ? 'counts the optional message 3, the only one that confirms the key'
        : (isFrodo(D) ? 'none of the papers we cite prints a FrodoKEM AKE' : 'the paper gives no split per message') + ': full handshake, lower bound' + (S.unit === 'message' && S.p > 0 ? ', packet resends' : ''), 'e'],
    ['Security', ybits(D, S).toFixed(D.lo && S.met !== 'svp' ? 1 : 0), 'bits', <><span title={S.met === 'svp' ? 'Core-SVP: the cost of one shortest-vector search at the block size the cheapest attack needs. A conservative figure used to compare parameter sets, not a full attack cost.' : 'Full attack cost from the lattice-estimator, in log2 of operations.'}>{(S.met === 'svp' ? 'Core-SVP, classical' : S.met === 'adps' ? 'ADPS16, cheapest attack' : 'lower end of the MATZOV/BDGL16/GJ21 band') + (S.shrink ? ` · −${S.shrink} margin` : '')}</span>{levelNote}{paperNote}{S.kx === 'hyb' && <span className="lvn">X25519 adds a classical fallback</span>}</>, 'e'],
    ['Quantum band', `0 – ${Math.round(D.qband.hi)}`, 'bits', <span title={D.qband.source}>{`possible reduction, idealised · with QRAM cost ≈ 0–${Math.round(D.qband.qram)}`}</span>, LT[D.qband.label] || 'e'],
    ['Failure rate', <>2<sup style={{ fontSize: 14 }}>{D.fail}</sup></>, '', D.fail_caveat ? <span style={{ color: 'var(--bad)' }} title="Failure boosting has been studied for fixed keys only at rates up to 2^-120 (ePrint 2021/193). The AFS authors argue that per-session re-randomisation blocks it (informal).">Static keys: failure-boosting risk not quantified at this rate (ePrint 2021/193)</span> : mlkem && D.fail - mlkem.d.fail >= 1 ? <>higher than ML-KEM 2<sup>{mlkem.d.fail}</sup></> : D.fail_label === 'sourced' ? 'as printed in the source' : 'from the component rates', LT[D.fail_label] || 'e'],
  ]

  // ---- chart
  // phones: a narrower drawing, so axis text stays readable once scaled to the screen
  const FIT = fit && cbox && cbox[0] > 200 && cbox[1] > 160
  const NARROW = width < 600, W = FIT ? Math.round(cbox![0]) : NARROW ? 430 : 760, H = FIT ? Math.round(cbox![1]) : NARROW ? 420 : 400, pl = NARROW ? 44 : 50, pr = NARROW ? 14 : 22, pt = 18, pb = 48
  const fams = [...new Set(rowsAll.map((x) => FAM(x.d)))]
  const vis = rowsAll.filter((x) => !S.hide[FAM(x.d)])
  const XF = ({ time: (x: Item) => x.r.ths, bytes: (x: Item) => x.r.bytes, fail: (x: Item) => x.d.fail } as Record<View, (x: Item) => number>)[S.view]
  const plot = vis.length ? vis : rowsAll  // axes stay finite when every series is hidden
  const xs = plot.map(XF), ys = plot.flatMap((x) => { const sp = yspan(x.d, S); return [ybits(x.d, S), ...(sp ? [sp[0] - S.shrink, sp[1] - S.shrink] : [])] })
  const bz = S.view === 'bytes', mn = Math.min(...xs), mxx = Math.max(...xs)
  // FrodoKEM is about ten times larger than the module-lattice protocols, so size and time
  // default to a log axis; the failure axis is already a log2
  const LOG = S.view !== 'fail' && S.scale === 'log'
  const xmin = S.view === 'fail' ? Math.floor(mn / 10) * 10 - 5 : LOG ? mn / 1.35 : bz ? Math.max(0, Math.floor(mn / 500) * 500 - 500) : 0
  const xmax = S.view === 'fail' ? Math.ceil(mxx / 10) * 10 + 5 : LOG ? mxx * 1.35 : bz ? Math.ceil(mxx / 500) * 500 + 500 : Math.max(...xs, 1) * 1.12
  const ymin = Math.floor((Math.min(...ys) - 12) / 10) * 10
  const ymax = Math.ceil((Math.max(...ys) + 14) / 10) * 10
  const X = (v: number) => pl + (LOG ? Math.log(v / xmin) / Math.log(xmax / xmin) : (v - xmin) / (xmax - xmin)) * (W - pl - pr), Y = (v: number) => pt + (1 - (v - ymin) / (ymax - ymin)) * (H - pt - pb)
  const byF: Record<string, Item[]> = {}
  vis.forEach((x) => (byF[FAM(x.d)] = byF[FAM(x.d)] || []).push(x))
  const chartTitle0 = { time: 'Time on the link against estimated security', bytes: 'Handshake size against estimated security', fail: 'Decryption failure against estimated security' }[S.view]
  const chartTitle = chartTitle0 + (S.kx === 'hyb' && S.view !== 'fail' ? ' · hybrid with X25519' : '')

  // a finger covers several neighbouring points: when more than one is under the tap, ask which one
  const chartTap = (e: React.MouseEvent<SVGGElement>, id: string) => {
    const svg = e.currentTarget.ownerSVGElement, m = svg?.getScreenCTM()
    if (!svg || !m) { pick(id, true); return }
    const pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY
    const q = pt.matrixTransform(m.inverse())
    const near = vis.map((x) => ({ d: x.d, k: Math.hypot(X(XF(x)) - q.x, Y(ybits(x.d, S)) - q.y) })).filter((c) => c.k < 24).sort((a, b) => a.k - b.k)
    if (near.length <= 1) { setCands(null); pick(near[0]?.d.id ?? id, true); return }
    setCands({ x: q.x, y: q.y, ids: near.map((c) => c.d.id) })
  }
  const chart = <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={chartTitle}>
    {niceTicks(ymin, ymax, 6).map((v) => <Fragment key={'y' + v}><line x1={pl} x2={W - pr} y1={Y(v)} y2={Y(v)} stroke="#26303A" strokeWidth="1" /><text x={pl - 9} y={Y(v) + 3.5} textAnchor="end" fill="#87928D" fontSize="10">{v}</text></Fragment>)}
    {(LOG ? logTicks(xmin, xmax, NARROW) : niceTicks(xmin, xmax, NARROW ? 5 : bz ? 16 : 7)).map((v) => <Fragment key={'x' + v}><line x1={X(v)} x2={X(v)} y1={pt} y2={H - pb} stroke="#26303A" strokeWidth="1" opacity=".45" /><text x={X(v)} y={H - pb + 16} textAnchor="middle" fill="#87928D" fontSize="10">{v < 100 ? +v.toFixed(1) : LOG && v >= 1000 ? v / 1000 + 'k' : v.toLocaleString('en-US')}</text></Fragment>)}
    <line x1={pl} x2={W - pr} y1={H - pb} y2={H - pb} stroke="#3A4752" /><line x1={pl} x2={pl} y1={pt} y2={H - pb} stroke="#3A4752" />
    <text x={(pl + W - pr) / 2} y={H - 8} textAnchor="middle" fill="#87928D" fontSize="10">{S.view === 'time' ? (S.p > 0 ? '≥ ' : '') + 'time for the full handshake, seconds' + (LOG ? ' (log scale)' : '') : S.view === 'bytes' ? 'handshake size on the wire in bytes, payload plus headers' + (LOG ? ' (log scale)' : '') : 'decryption failure probability, log2 (further left is rarer)'}</text>
    <text transform={`translate(12 ${(pt + H - pb) / 2}) rotate(-90)`} textAnchor="middle" fill="#87928D" fontSize="10">{S.met === 'svp' ? 'Core-SVP bits' : S.met === 'adps' ? 'log2 operations (ADPS16)' : 'log2 operations (band, lower end)'}</text>
    {Object.values(byF).map((a) => { a.sort((p, q) => p.d.level - q.d.level); return <path key={'p' + FAM(a[0].d)} d={a.map((x, i) => `${i ? 'L' : 'M'}${X(XF(x)).toFixed(1)},${Y(ybits(x.d, S)).toFixed(1)}`).join(' ')} fill="none" stroke={ckey(a[0].d)} strokeWidth="2" strokeDasharray={isAFS(a[0].d) ? '6 4' : undefined} opacity=".9" /> })}
    {vis.map((x) => {
      const d = x.d, c = ckey(d), px = X(XF(x)), py = Y(ybits(d, S)), sp = yspan(d, S), lb = S.view === 'time' && x.r.bound === 'lb'
      let span = null
      if (sp) { const yh = Y(sp[1] - S.shrink), yl = Y(sp[0] - S.shrink), hh = Math.max(yl - yh, 8), y0 = yh - (hh - (yl - yh)) / 2; span = <rect x={px - 9} y={y0} width="18" height={hh} rx="4" fill={c} opacity=".16" stroke={c} strokeOpacity=".5" /> }
      const f = (lb || isAFS(d)) ? '#12181D' : c
      const marker = isFrodo(d) ? <polygon points={`${px},${py - 8} ${px + 8},${py} ${px},${py + 8} ${px - 8},${py}`} fill={f} stroke={c} strokeWidth="2" strokeLinejoin="round" />
        : isDK(d) ? <rect x={px - 6} y={py - 6} width="12" height="12" fill={f} stroke={c} strokeWidth="2" />
        : isStd(d) ? <circle cx={px} cy={py} r="7" fill={f} stroke={c} strokeWidth="2" />
        : <polygon points={`${px},${py - 8} ${px - 8},${py + 6} ${px + 8},${py + 6}`} fill={f} stroke={c} strokeWidth="2" strokeLinejoin="round" />
      return <Fragment key={d.id}>
        {span}
        {S.met === 'svp' && <line x1={px - 9} x2={px + 9} y1={Y(qlow(d) - S.shrink)} y2={Y(qlow(d) - S.shrink)} stroke={c} strokeWidth="2" />}
        {d.id === cur?.d.id && <circle cx={px} cy={py} r="11" fill="none" stroke="#DDE2DE" strokeWidth="1" strokeDasharray="2 3" />}
        <g className="pt" data-id={d.id} role="button" tabIndex={0} aria-label={`${NAME(d)}, level ${d.level}`} onClick={(e) => (NARROW ? chartTap(e, d.id) : pick(d.id, true))}
          onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(d.id, true) } }} onMouseLeave={tipOff}
          onMouseMove={(e) => tipOn(e, <><b>{NAME(d)}</b> · level {d.level}<div>{ge}{fT(x.r.ths)} full handshake · {x.r.bound === 'lb' ? 'lower bound, split unknown' : 'exact split'}</div>
            <div>{fB(d.total)} B payload · {fB(x.r.bytes)} B on the wire · {x.r.packets} packets</div>
            <div>{S.met === 'svp' ? `Short line: with the Quantum band's idealised maximum, ${Math.round(qlow(d))} bits · ` : ''}{ybits(d, S).toFixed(0)} bits ({S.met === 'svp' ? 'Core-SVP' : S.met === 'adps' ? 'ADPS16' : 'band low'}){S.shrink ? ` after −${S.shrink}` : ''}</div>
            <div>Failure 2^{d.fail} ({d.fail_label})</div><div style={{ color: '#C9A15B' }}>click to select</div></>)}>
          <circle cx={px} cy={py} r={NARROW ? 22 : 14} fill="transparent" />{marker}</g>
        <text x={px + 11} y={py + 3.5} fill="#DDE2DE" fontSize="10" opacity=".85">{`L${d.level}`}</text>
      </Fragment>
    })}
    {cands && <circle cx={cands.x} cy={cands.y} r={24} fill="#DDE2DE" fillOpacity=".07" stroke="#DDE2DE" strokeWidth=".8" strokeDasharray="2 3" pointerEvents="none" />}
  </svg>

  // ---- table
  const lv = rowsAll.filter((x) => x.d.level === D.level)
  const anyL = (Object.entries(S.lim) as [LimKey, [boolean, number | null]][]).some(([k, v]) => v[0] && (k === 'std' || v[1] != null))
  const lab: Record<string, string> = { pass: 'Pass', fail: 'Fail', unk: 'Unknown', lb: 'Lower bound', no: '' }
  const cc: Record<string, string> = { pass: 't-m', fail: '', unk: 't-a', lb: 't-e' }
  // ---- guided tour (texts approved 2026-12-01)
  const baseL1 = rowsAll.find((x) => x.d.level === 1 && isStd(x.d)) ?? rowsAll.find((x) => x.d.level === 1)
  const TOUR: TourStep[] = [
    { sel: '#tz-link', title: 'Your link', text: 'How fast and how far your link is. Pick a preset or set rate, delay and loss yourself.', before: () => { setSide(true); setInOpen(true) } },
    { sel: '#tz-set', title: 'Your protocol setting', text: 'Do both sides prove who they are? Are the long-term keys sent or already installed? Hybrid adds a classical X25519 key next to the post-quantum one.' },
    { sel: '#tz-eval', title: 'How security is measured', text: 'Choose the yardstick: Core-SVP, the standard comparison, or the full attack costs from the lattice-estimator. The slider asks what happens if a new attack removes some bits.' },
    { sel: '#tz-req', title: 'Your requirements', text: 'Optional limits. Each protocol then shows Pass or Fail against them.' },
    { sel: 'aside .btn.calc', title: 'Calculate', text: 'Every protocol is computed for your link, in your browser.', before: () => { setRan(false); setInOpen(true); setS((s) => ({ ...s, sel: null })) } },
    { sel: '#tz-chart', title: 'The chart, three ways', text: 'Height is always security. Switch what runs left to right: Size in bytes, Time on your link, or Failure rate. Watch the points move.',
      before: () => {
        setRan(true); setInOpen(false)
        if (baseL1) setS((s) => ({ ...s, sel: baseL1.d.id }))
        const views: View[] = ['bytes', 'time', 'fail']; let k = 0
        setS((s) => ({ ...s, view: 'bytes' }))
        const t = window.setInterval(() => { k = (k + 1) % 3; setS((s) => ({ ...s, view: views[k] })) }, 1400)
        return () => { clearInterval(t); setS((s) => ({ ...s, view: 'bytes' })) }
      } },
    { sel: baseL1 ? `#chart .pt[data-id="${baseL1.d.id}"]` : '#chart', title: 'Each point is a protocol', text: `One protocol at one level. We picked the ML-KEM baseline, level 1. ${TAP} any point to switch.`,
      before: () => { setRan(true); if (baseL1) setS((s) => ({ ...s, sel: baseL1.d.id, view: 'bytes' })) } },
    { sel: '#kp .k:nth-child(1)', title: 'Handshake', text: 'All the bytes the key exchange sends before packet headers. The tag says where the number comes from.' },
    { sel: '#kp .k:nth-child(2)', title: 'Time to key', text: 'How long until both sides share the key on your link.' },
    { sel: '#kp .k:nth-child(3)', title: 'Security', text: 'How hard each protocol is to break, in bits: every extra bit doubles the work. The measure you choose on the left decides what is counted.' },
    { sel: '#kp .k:nth-child(4)', title: 'Quantum band', text: 'How many bits an idealised quantum attack could remove.' },
    { sel: '#kp .k:nth-child(5)', title: 'Failure rate', text: 'How often the two sides end up with different keys. Smaller is better.' },
    { sel: '#tz-where', title: 'Where the time goes', text: 'Each message of the handshake: gold is time on air, blue is the trip through the link. Shows which message is the bottleneck.'
      + (baseL1 && !baseL1.d.split ? ' The baseline paper gives only the total, so here it is one bar; pick pMAKE to see each message.' : '') },
    { sel: '#tz-tbl', title: 'Compare protocols', text: 'Every protocol at this level, side by side. With requirements set, the last column says Pass or Fail.' },
  ]

  const head = <tr><th>Protocol</th><th>Bytes</th><th>Time</th><th>Bits</th><th>{anyL ? 'Limits' : 'Bound'}</th></tr>
  const dash = { color: 'var(--ln2)' }

  return <>
    <Nav page="calculator" />
    <div className={side ? 'app' : 'app folded'} onClick={() => info && setInfo(null)}>
      <div className="side">{aside}
        <button type="button" className="fold" aria-label={side ? 'Hide the inputs' : 'Show the inputs'} aria-expanded={side} onClick={() => setSide(!side)}>
          <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M6 3l5 5-5 5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg></button></div>
      <main id="main">
        {/* the title row is always there (no jump when a point is picked); placeholder until then */}
        <div className="hd"><button type="button" className="tbtn" onClick={startTour}>Tutorial</button><h2 id="ttl" ref={ttl} style={NO ? { color: 'var(--mu)' } : undefined}>{NO ? 'No protocol selected' : `${NAME(D)}${S.kx === 'hyb' ? ' + X25519' : ''} · level ${D.level}`}</h2>{!NO && <Mat d={D} />}{!NO && D.structure === 'unstructured' && <span className="tg t-a mat">Unstructured lattice</span>}<p id="meta" /></div>
        <div className="kp" id="kp">{NO
          // nothing selected yet: the same five cards with their titles, no numbers. Handshake and
          // failure tags depend on the protocol (sourced or estimated), so they appear once a point is chosen.
          ? kv.map((k, i) => <div className="k" key={k[0]}><div className="cap"><span>{k[0]}<Info k={k[0]} /></span>{i === 0 || i === 4 ? null : <Tag k="e" />}</div>
            <div className="kv" style={{ color: 'var(--mu)', opacity: 0.45 }}>—<small>{k[2]}</small></div><div className="ks">{i === 0 && ran ? `${TAP} a point in the chart to see its numbers` : ''}</div></div>)
          : kv.map((k, i) => <div className={i === 1 ? 'k sel' : 'k'} key={k[0]}><div className="cap"><span>{k[0]}<Info k={k[0]} /></span><Tag k={k[4]} /></div>
            <div className="kv">{k[1]}<small>{k[2]}</small></div><div className="ks">{k[3]}</div>
            <div className={i < 2 && cls ? 'kf' : 'kf no'}><span>Classical</span><b>{i === 0 && cls ? <>{fB(cls.total)} B</> : i === 1 && cls ? <>{ge}{fT(cls.tkey)}</> : '—'}</b></div></div>)}</div>
        <div className="grid">
          <div className="pn" id="tz-chart"><div className="ph" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 14, flexWrap: 'wrap' }}>
            <div style={{ minWidth: 0 }}><h3 id="ctit">{chartTitle}</h3><p id="csub" hidden /></div>
            <div className="ctl">{S.view !== 'fail' && <Seg id="sgX" value={S.scale} options={[['lin', 'Linear'], ['log', 'Log']]} onPick={(v) => set({ scale: v })} />}
              <Seg id="sgV" value={S.view} options={[['bytes', 'Size'], ['time', 'Time'], ['fail', 'Failure']]} onPick={(v) => set({ view: v })} /></div></div>
            {ran && <div className="leg" id="leg">{fams.map((f) => { const d = rowsAll.find((x) => FAM(x.d) === f)!.d; return <button type="button" key={f} className={S.hide[f] ? 'off' : undefined} data-f={f} aria-pressed={!S.hide[f]} onClick={() => set({ hide: { ...S.hide, [f]: !S.hide[f] } })}><i style={{ background: ckey(d) }} />{f}</button> })}</div>}
            <div id="chart" ref={chartRef} style={{ padding: '6px 10px 10px 4px' }}>{ran && vis.length ? <>{chart}{cands && <div className="cands" role="group" aria-label="Points under your tap"><span>Which one?</span>{cands.ids.map((id) => { const x = vis.find((v) => v.d.id === id); return x && <button type="button" key={id} onClick={() => { setCands(null); pick(id, true) }}><i style={{ background: ckey(x.d) }} />{NAME(x.d)} · level {x.d.level}</button> })}</div>}</> : <div className="cph">
              <svg viewBox={`0 0 ${W} ${H}`} width="100%" aria-hidden="true">
                {[0, 1, 2, 3, 4].map((k) => <line key={k} x1={pl} x2={W - pr} y1={pt + k * (H - pt - pb) / 4} y2={pt + k * (H - pt - pb) / 4} stroke="#26303A" />)}
                <line x1={pl} x2={pl} y1={pt} y2={H - pb} stroke="#3A4752" /><line x1={pl} x2={W - pr} y1={H - pb} y2={H - pb} stroke="#3A4752" />
              </svg>
              <div className="cpt">{ran ? <p>Every protocol is hidden. {TAP} a name above to show it again.</p> : <><p>{`Choose your link and protocol ${width <= 860 ? 'above' : 'on the left'}, then calculate.`}</p><button className="btn" onClick={calculate}>Calculate</button></>}</div></div>}{ran && width <= 860 && rowsAll.length > 0 && <div className="pick"><label htmlFor="pick">Or pick a protocol</label>
              <select id="pick" value={S.sel ?? ''} onChange={(e) => e.target.value && pick(e.target.value, true)}>
                <option value="">Choose a protocol and level</option>
                {[...rowsAll].sort((a, b) => a.d.level - b.d.level || NAME(a.d).localeCompare(NAME(b.d))).map((x) => <option key={x.d.id} value={x.d.id}>{`Level ${x.d.level} · ${NAME(x.d)}`}</option>)}
              </select></div>}</div></div>
          <div className="col">
            <div className="pn" id="tz-where"><div className="ph"><h3>Where the time goes</h3><p id="wsub">{NO ? '' : <>{`${NAME(D)}${S.kx === 'hyb' ? ' + X25519' : ''} L${D.level} · airtime `}<span style={{ color: '#C9A15B' }}>■</span>{' and propagation '}<span style={{ color: '#7FA7B0' }}>■</span></>}</p></div>
              <div style={{ padding: '10px 18px 16px' }} id="where">{NO ? <p className="small" style={{ margin: 0 }}>{ran ? `${TAP} a point in the chart to see where the time goes.` : ''}</p>
                : R.per ? <>{(() => { const tot = R.ths; let t = 0; return R.per.map((m) => { const el = <div className="mr" key={m.i}><span>{`Msg ${m.i} →`}</span><div className="mb"><i className="a" style={{ left: `${t / tot * 100}%`, width: `${m.a / tot * 100}%` }} /><i className="p" style={{ left: `${(t + m.a) / tot * 100}%`, width: `${m.p / tot * 100}%` }} /></div><span style={{ textAlign: 'right', color: '#DDE2DE' }}>{`${(m.a + m.p).toFixed(1)} s`}</span></div>; t += m.a + m.p; return el }) })()}{D.viaOpt && <p className="small">Message 3 is optional in the paper. It is the only message that confirms the key, so it is counted here, in the bytes and in the time.</p>}{D.split_assumed && <p className="small">{isFrodo(D) ? 'None of the papers we cite prints a FrodoKEM AKE: this is the ML-KEM AKE flow with FrodoKEM sizes.' : 'The paper gives only the total.'} The order of the messages is our assumption, the same as pMAKE.</p>}</>
                : <><div className="mr"><span>{`All ${D.n}`}</span><div className="mb"><i className="u" style={{ left: 0, width: '100%' }} /></div><span style={{ textAlign: 'right', color: '#DDE2DE' }}>{`≥ ${R.ths.toFixed(1)} s`}</span></div><p className="small">{isFrodo(D) ? 'None of the papers we cite prints a FrodoKEM AKE: this is the ML-KEM AKE flow with FrodoKEM sizes, so only the number of messages is known, not which item goes in which one.' : 'The paper gives only the number of messages, not which item goes in which one.'} Per-message times are unknown, so only a lower bound for the whole handshake is shown.{S.unit === 'message' && S.p > 0 ? ' Resends are counted per packet here, the lower bound, even with Message selected.' : ''}</p></>}</div></div>
            <div className="pn" id="tz-tbl"><div className="ph"><h3 id="tt">{NO ? 'Compare protocols' : `Level ${D.level}, all protocols`}</h3><p>same setting only</p></div>
              <div className="pd"><table id="tbl" className="rt"><tbody>{head}{NO
                ? <>{[...new Set(rowsAll.map((x) => NAME(x.d)))].map((n) => <tr key={n} style={{ cursor: 'default' }}><td>{n}</td><td style={dash}>—</td><td style={dash}>—</td><td style={dash}>—</td><td style={dash}>—</td></tr>)}
                  <tr style={{ cursor: 'default' }}><td colSpan={5} style={{ textAlign: 'left', color: 'var(--mu)', whiteSpace: 'normal', border: 0, paddingTop: 10 }}>{ran ? `${TAP} a point in the chart to compare the protocols at that level.` : ''}</td></tr></>
                : lv.map((x) => { const vd = verdict(x.d, x.r, S), v = vd.v, lbT = x.r.bound === 'lb' || S.p > 0
                  return <tr key={x.d.id} className={x.d.id === cur?.d.id ? 'sel' : undefined} data-id={x.d.id} onClick={() => pick(x.d.id)}>
                    <td>{NAME(x.d)}{S.kx === 'hyb' ? ' + X25519' : ''}<Mat d={x.d} /></td><td data-l="Bytes">{fB(x.d.total)}</td><td data-l="Time">{`${lbT ? '≥ ' : ''}${fT(x.r.ths)}`}</td><td data-l="Bits">{ybits(x.d, S).toFixed(0)}</td>
                    <td data-l={anyL ? 'Limits' : 'Bound'}>{anyL ? <><span className={`tg ${cc[v]}`} style={v === 'fail' ? { color: 'var(--bad)' } : undefined}>{lab[v] || '—'}</span>{vd.why.length > 0 && <small className="why">{vd.why.join(' · ')}</small>}</> : <span className={`tg ${lbT ? 't-e' : 't-m'}`} title={lbT ? (x.r.bound === 'lb' ? 'The paper gives the number of messages but not which item goes in which, so only a lower bound on the time is known.' + (S.unit === 'message' && S.p > 0 ? ' Resends are counted per packet, the lower bound.' : '') : 'With packet loss, waiting for resends is not counted, so the time is a lower bound.') : x.d.split_assumed ? (isFrodo(x.d) ? 'None of the papers we cite prints a FrodoKEM AKE' : 'The paper gives only the total') + '; the message order is our assumption (as pMAKE), so the time is an estimate.' : 'Every message size is known, so the time is exact for these inputs.'}>{lbT ? 'Lower bound' : x.d.split_assumed ? 'Assumed order' : 'Exact'}</span>}</td></tr> })}</tbody></table>
                {!NO && lv.length === 1 && <p className="small lvt">Only one of the studied protocols is defined for this setting.</p>}
                {!NO && new Set(lv.map((x) => x.d.params)).size > 1 && <p className="small lvt">Level is the category each paper targets. At the same level the security figure differs between parameter sets: compare the Bits column.</p>}</div></div>
          </div>
        </div>
        <p className="foot">Handshake bytes come from the cited papers (sourced; a total is estimated where an item size is derived, see the tag); link settings are your inputs; times, Core-SVP and the quantum band are estimated (asymptotic, logical cost, not physical). Nothing here says a configuration is secure for a number of years.</p>
      </main>
    </div>
    <Tour storageKey={TOUR_KEY} steps={TOUR} open={tour} onClose={() => { setTour(false); if (!ran) setS((s) => ({ ...s, sel: null })); window.setTimeout(() => setHint((h) => h + 1), 350) }} />
    <Hint sel=".tbtn" text="The tour is here any time" run={hint} />
    <div className="tip" id="tip" style={{ opacity: tip.on ? 1 : 0, left: tip.x, top: tip.y }}>{tip.node}</div>
  </>
}

// Link animation for the Lab's Link tool. Each handshake message travels across a picture of
// the link and shows what it carries. Two modes: Compare (one small scene per protocol, one
// shared clock and time scale) and Watch one (a large scene with a caption per message).
// Times come from forward() in src/lib/linkModel.ts, the same numbers as the Link table.
// The scene is only a picture: the link itself is set by the sliders on the left.
import { useEffect, useMemo, useRef, useState } from 'react'
import type { LinkProfile, LinkResult, Part, ProtocolRow } from '../../lib/linkModel'
import { Tag, fB, fT } from '../ui'

export interface SimItem { key: string; name: string; d: ProtocolRow; r: LinkResult; assumed?: boolean; opt?: boolean }

type Base = 'geo' | 'leo' | 'air' | 'drone' | 'hf'
type Fight = 'fa' | 'fw' | 'fs'           // fighter patrol: link to the other fighter, the wingman drone, the swarm
type Scene = Base | Fight
type Kind = Part['k'] | 'msg'
const SCENES: [Base, string][] = [['geo', 'GEO satellite'], ['leo', 'LEO satellite'], ['air', 'Aircraft and satellite'], ['drone', 'Drone'], ['hf', 'HF radio']]
const FIGHT: [Fight, string, string][] = [
  ['fa', 'Fighter ↔ fighter', 'Both aircraft are crewed and come home, so capture is unlikely.'],
  ['fw', 'Fighter ↔ wingman', 'The wingman drone flies ahead into defended airspace and can be shot down.'],
  ['fs', 'Fighter ↔ swarm', 'The small drones are munitions: they do not come back.'],
]
const isFight = (k: Scene): k is Fight => k === 'fa' || k === 'fw' || k === 'fs'
const SPEEDS: [string, string][] = [['auto', 'Auto'], ['1', 'Real time'], ['10', '10×'], ['100', '100×']]
const COL: Record<Kind, string> = { pk: '#7FA7B0', ct: '#C9A15B', tag: '#9BB27C', id: '#98A39E', hash: '#6E7F8A', x: '#B9A7D9', msg: '#5E6B75' }
const WORD: Record<Kind, [string, string]> = {
  pk: ['public key', 'public keys'], ct: ['ciphertext', 'ciphertexts'], tag: ['key-confirmation tag', 'key-confirmation tags'],
  id: ['identity', 'identities'], hash: ['hash', 'hashes'], x: ['X25519 key share', 'X25519 key shares'], msg: ['message', 'messages'],
}
const LEGEND: [Kind, string, string][] = [
  ['pk', 'Public key', 'a padlock anyone may see; whoever has it can lock a secret for its owner'],
  ['ct', 'Ciphertext', 'a secret locked with the other side’s padlock'],
  ['tag', 'Tag', 'proof that both sides derived the same key'],
  ['id', 'Identity', 'who is calling'],
  ['hash', 'Hash', 'a fingerprint of the exchange, with no key in it'],
  ['x', 'X25519 key share', 'the classical half of a hybrid exchange'],
]
const NUM = ['', 'one', 'two', 'three', 'four']
const MAX_SEL = 4

interface Msg { i: number; parts: { n: string; b: number; k: Kind }[]; b: number; s: number; e: number; up: boolean; conf: string | null }
interface Plan { msgs: Msg[]; key: number; end: number }

function plan(it: SimItem): Plan | null {
  if (!it.d.split || !it.r.per || it.r.tKey == null) return null
  const counted = it.d.msgs.filter((m) => !m.opt)
  let t = 0
  const msgs = it.r.per.map((p, k) => {
    const m = counted[k], s = t
    t = s + p.delay + p.airtime
    const parts = m.parts?.length ? m.parts.map((x) => ({ ...x })) : [{ n: `Message ${p.i}`, b: m.b, k: 'msg' as Kind }]
    return { i: p.i, parts, b: m.b, s, e: t, up: k % 2 === 0, conf: m.conf }
  })
  return { msgs, key: it.r.tKey, end: t }
}

// ------------------------------------------------------------- the pictures
interface Geo { W: number; H: number; sc: number; ground: number; A: [number, number]; B: [number, number]; ctrl: [number, number] | null; pad: number
  fp?: Record<'f1' | 'f2' | 'w1' | 'w2' | 's', [number, number]> }
type Kind4 = 'big' | 'bigP' | 'mini' | 'miniP'
const GEOM = {
  big: { W: 680, H: 300, s: 1, g: 254, A: { geo: [120, 262], leo: [120, 262], air: [170, 196], drone: [110, 250], hf: [90, 252] }, B: { geo: [560, 62], leo: [540, 110], air: [560, 62], drone: [520, 112], hf: [590, 252] }, c: [340, 40] },
  bigP: { W: 340, H: 420, s: .8, g: 388, A: { geo: [170, 380], leo: [170, 380], air: [110, 290], drone: [170, 380], hf: [55, 380] }, B: { geo: [170, 70], leo: [170, 130], air: [240, 70], drone: [170, 150], hf: [285, 380] }, c: [170, 60] },
  mini: { W: 340, H: 190, s: .6, g: 162, A: { geo: [64, 170], leo: [64, 170], air: [100, 124], drone: [64, 166], hf: [50, 170] }, B: { geo: [276, 40], leo: [266, 66], air: [276, 40], drone: [260, 72], hf: [290, 170] }, c: [170, 30] },
  miniP: { W: 170, H: 220, s: .45, g: 196, A: { geo: [85, 204], leo: [85, 204], air: [52, 150], drone: [85, 200], hf: [30, 204] }, B: { geo: [85, 36], leo: [85, 66], air: [122, 36], drone: [85, 82], hf: [140, 204] }, c: [85, 30] },
} as const
// fighter patrol layout: landscape and portrait, scaled for the small cards
const FL = { f1: [180, 190], f2: [130, 120], w1: [340, 170], w2: [300, 96], s: [530, 200] } as const
const FP = { f1: [100, 340], f2: [55, 270], w1: [200, 250], w2: [150, 190], s: [240, 100] } as const
const FSCALE: Record<Kind4, [typeof FL | typeof FP, number, number, number]> = {
  big: [FL, 1, 1, 1], bigP: [FP, 1, 1, .8], mini: [FL, .5, 190 / 300, .55], miniP: [FP, .5, 220 / 420, .42] }
function geom(k: Scene, kind: Kind4): Geo {
  const T = GEOM[kind]
  if (isFight(k)) {
    const [base, sx, sy, sc] = FSCALE[kind]
    const fp = Object.fromEntries(Object.entries(base).map(([n, [x, y]]) => [n, [x * sx, y * sy]])) as Geo['fp'] & object
    return { W: T.W, H: T.H, sc, ground: T.g, A: fp.f1, B: fp[k === 'fa' ? 'f2' : k === 'fw' ? 'w1' : 's'], ctrl: null, pad: 0, fp }
  }
  return { W: T.W, H: T.H, sc: T.s, ground: T.g, A: [...T.A[k]] as [number, number], B: [...T.B[k]] as [number, number], ctrl: k === 'hf' ? [...T.c] as [number, number] : null, pad: 16 }
}
function ptOn(g: Geo, f: number): [number, number] {
  const { A, B, ctrl, sc } = g
  if (ctrl) {
    const a = [A[0], A[1] - 14 * sc], b = [B[0], B[1] - 14 * sc], u = 1 - f
    return [u * u * a[0] + 2 * u * f * ctrl[0] + f * f * b[0], u * u * a[1] + 2 * u * f * ctrl[1] + f * f * b[1]]
  }
  const a = [A[0], A[1] - g.pad * sc], b = [B[0], B[1] + g.pad * sc]
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]
}
const pathD = (g: Geo) => Array.from({ length: 21 }, (_, i) => ptOn(g, i / 20)).map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('')

function lattice(H: number) {
  let s = '<g opacity=".16" stroke="#3A4752" stroke-width=".6">'
  for (let i = -8; i < 18; i++) s += `<line x1="${i * 56}" y1="0" x2="${i * 56 + H / 2}" y2="${H}"/><line x1="${i * 56 + H / 2}" y1="0" x2="${i * 56}" y2="${H}"/>`
  s += '</g><g fill="#3A4752" opacity=".5">'
  for (let x = 0; x < 14; x++) for (let y = 0; y < 10; y++) s += `<circle cx="${x * 56 - (y % 2) * 28}" cy="${y * 50}" r="1.1"/>`
  return s + '</g>'
}
function stars(W: number, H: number) {
  let s = ''
  for (let i = 0; i < 40; i++) s += `<circle cx="${(i * 97) % W}" cy="${(i * 41) % (H * .55)}" r="${i % 5 ? .6 : 1.1}" fill="#DDE2DE" opacity="${i % 3 ? .35 : .7}"/>`
  return s
}
const dish = (x: number, y: number, r: number, s: number) => `<g transform="translate(${x},${y}) scale(${s})"><rect x="-14" y="6" width="28" height="10" rx="1" fill="#26303A"/><line x1="0" y1="6" x2="0" y2="-6" stroke="#98A39E" stroke-width="2"/><path d="M-16 -4 Q0 -24 16 -4 Z" transform="rotate(${r})" fill="#98A39E"/><circle cx="0" cy="-10" r="2" fill="#C9A15B"/></g>`
function sat(x: number, y: number, sc: number) {
  let p = ''
  for (let k = 0; k < 4; k++) p += `<line x1="${-58 + k * 11}" y1="-9" x2="${-58 + k * 11}" y2="9" stroke="#0F1418" stroke-width=".8"/><line x1="${16 + k * 11}" y1="-9" x2="${16 + k * 11}" y2="9" stroke="#0F1418" stroke-width=".8"/>`
  return `<g transform="translate(${x},${y}) scale(${sc}) rotate(-12)"><rect x="-60" y="-9" width="44" height="18" fill="#2F4F6B"/><rect x="16" y="-9" width="44" height="18" fill="#2F4F6B"/>${p}<line x1="-16" y1="0" x2="16" y2="0" stroke="#98A39E" stroke-width="2"/><rect x="-11" y="-13" width="22" height="26" rx="2" fill="#C9A15B"/><rect x="-11" y="-13" width="22" height="7" fill="#A8843F"/><path d="M-6 13 Q0 26 6 13 Z" fill="#DDE2DE"/></g>`
}
const plane = (x: number, y: number, s: number) => `<g transform="translate(${x},${y}) scale(${s}) rotate(-8)"><path d="M-34 0 Q-30 -5 -20 -5 L26 -5 Q36 -4 40 0 Q36 4 26 5 L-20 5 Q-30 5 -34 0Z" fill="#C8CFCB"/><path d="M-4 -4 L10 -4 L-8 -26 L-15 -26Z M-4 4 L10 4 L-8 24 L-15 24Z" fill="#98A39E"/><path d="M-28 -4 L-20 -4 L-30 -16 L-35 -16Z" fill="#98A39E"/><circle cx="0" cy="-7" r="2.4" fill="#C9A15B"/></g>`
function drone(x: number, y: number, s: number) {
  let r = ''
  for (const [a, b] of [[-26, -6], [26, -6]]) r += `<line x1="0" y1="0" x2="${a}" y2="${b}" stroke="#98A39E" stroke-width="3"/><ellipse cx="${a}" cy="${b - 4}" rx="15" ry="2.5" fill="#98A39E" opacity=".55"/>`
  return `<g transform="translate(${x},${y}) scale(${s})">${r}<rect x="-12" y="-6" width="24" height="12" rx="4" fill="#3A4752"/><circle cx="0" cy="9" r="4" fill="#26303A" stroke="#98A39E"/></g>`
}
// our own generic silhouettes, not drawings of any real aircraft
const fighter = (x: number, y: number, s: number) => `<g transform="translate(${x},${y}) scale(${s})"><path d="M34 0 L8 -3 L-6 -20 L-14 -20 L-8 -4 L-22 -4 L-28 -12 L-32 -12 L-30 -2 L-30 2 L-32 12 L-28 12 L-22 4 L-8 4 L-14 20 L-6 20 L8 3 Z" fill="#C8CFCB"/><path d="M14 -2 L22 -1 L22 1 L14 2Z" fill="#7FA7B0"/><path d="M2 -3 L10 -7 L11 -5 L4 -2Z M2 3 L10 7 L11 5 L4 2Z" fill="#98A39E"/></g>`
const wingman = (x: number, y: number, s: number) => `<g transform="translate(${x},${y}) scale(${s})"><path d="M22 0 L-4 -22 L-12 -22 L-8 -10 L-16 -6 L-12 0 L-16 6 L-8 10 L-12 22 L-4 22 Z" fill="#7C8A86"/></g>`
const munition = (x: number, y: number, s: number) => `<g transform="translate(${x},${y}) scale(${s})"><path d="M8 0 L-4 -6 L-2 0 L-4 6Z" fill="#98A39E"/></g>`
const SWARM = [[-24, -14], [0, 0], [22, -8], [-10, 18], [14, 16], [34, 6]]
const ends = (k: Scene): [string, string] => isFight(k) ? ['Fighter A', k === 'fa' ? 'Fighter B' : k === 'fw' ? 'Wingman' : 'Swarm']
  : [k === 'hf' ? 'Station A' : k === 'air' ? 'Aircraft' : 'Ground station', k === 'hf' ? 'Station B' : k === 'drone' ? 'Drone' : k === 'leo' ? 'LEO satellite' : 'GEO satellite']

function fightBackground(g: Geo, labels: boolean) {
  const { W, H, sc } = g, P = g.fp!
  let s = `<rect width="${W}" height="${H}" fill="#0B1014"/>${lattice(H)}`
  for (let i = 0; i < 30; i++) s += `<circle cx="${(i * 97) % W}" cy="${(i * 41) % (H * .38)}" r="${i % 5 ? .6 : 1.1}" fill="#DDE2DE" opacity="${i % 3 ? .35 : .6}"/>`
  s += `<path d="M0 ${H * .9} L${W * .12} ${H * .86} L${W * .25} ${H * .9} L${W * .38} ${H * .84} L${W * .53} ${H * .89} L${W * .66} ${H * .85} L${W * .82} ${H * .9} L${W} ${H * .86} L${W} ${H} L0 ${H}Z" fill="#162019"/>`
  s += fighter(...P.f2, sc) + fighter(...P.f1, sc) + wingman(...P.w2, sc) + wingman(...P.w1, sc) + SWARM.map(([a, b]) => munition(P.s[0] + a * sc, P.s[1] + b * sc, sc)).join('')
  if (labels) {
    const t = (x: number, y: number, l: string) => `<text x="${x}" y="${y}" text-anchor="middle" font-size="11" fill="#98A39E">${l}</text>`
    s += t(P.f1[0], P.f1[1] + 36 * sc, 'Fighter A') + t(P.f2[0], P.f2[1] - 46 * sc, 'Fighter B') + t(P.w1[0], P.w1[1] + 48 * sc, 'Wingman') + t(P.s[0] + 6 * sc, P.s[1] + 62 * sc, 'Swarm')
    s += `<text x="${W - 10}" y="${H - 8}" text-anchor="end" font-size="11" fill="#98A39E">hostile ground</text>`
  }
  return s
}

function background(k: Scene, g: Geo, labels: boolean) {
  if (isFight(k)) return fightBackground(g, labels)
  const { W, H, A, B, sc } = g
  let s = `<rect width="${W}" height="${H}" fill="#0B1014"/>${lattice(H)}${stars(W, H)}`
  if (k === 'hf' && labels) s += `<text x="${W / 2}" y="22" text-anchor="middle" font-size="11" fill="#98A39E">ionosphere</text>`
  if (k === 'drone') s += `<path d="M0 ${H * .83} L${W * .13} ${H * .71} L${W * .25} ${H * .79} L${W * .38} ${H * .65} L${W * .53} ${H * .79} L${W * .66} ${H * .69} L${W * .82} ${H * .8} L${W} ${H * .7} L${W} ${H} L0 ${H}Z" fill="#162019"/><path d="M0 ${H * .9} L${W * .18} ${H * .83} L${W * .35} ${H * .87} L${W * .56} ${H * .81} L${W * .76} ${H * .89} L${W} ${H * .83} L${W} ${H} L0 ${H}Z" fill="#1B2620"/>`
  else {
    const gy = g.ground
    s += `<circle cx="${W / 2}" cy="${gy + 1000}" r="1008" fill="#7FA7B0" opacity=".07"/><circle cx="${W / 2}" cy="${gy + 1000}" r="1000" fill="#16252C"/><path d="M${W * .09} ${gy + 14} q${W * .06} -10 ${W * .13} -3 q${W * .05} 6 ${W * .1} -2 L${W * .35} ${H} L${W * .09} ${H}Z M${W * .6} ${gy + 9} q${W * .07} -8 ${W * .16} -2 q${W * .06} 4 ${W * .12} -4 L${W * .9} ${H} L${W * .6} ${H}Z" fill="#1F3329"/>`
  }
  s += k === 'air' ? plane(A[0], A[1], sc) : dish(A[0], A[1], k === 'hf' ? 20 : 25, sc)
  s += k === 'hf' ? dish(B[0], B[1], -20, sc) : k === 'drone' ? drone(B[0], B[1], sc) : sat(B[0], B[1], sc)
  if (labels) {
    const [la, lb] = ends(k)
    s += `<text x="${A[0]}" y="${A[1] + (k === 'air' ? 40 : 30)}" text-anchor="middle" font-size="11" fill="#98A39E">${la}</text><text x="${B[0]}" y="${k === 'hf' ? B[1] + 30 : B[1] - 26}" text-anchor="middle" font-size="11" fill="#98A39E">${lb}</text>`
  }
  return s
}

let uid = 0
function SceneSvg({ k, g, labels, p, t, maxB, big, onPick }: { k: Scene; g: Geo; labels: boolean; p: Plan; t: number; maxB: number; big: boolean; onPick?: (f: Fight) => void }) {
  const id = useMemo(() => 'lsc' + ++uid, [])
  const bg = useMemo(() => background(k, g, labels), [k, g, labels])
  const fin = t >= p.key
  const m = t > 0 && t < p.end ? p.msgs.find((x) => t < x.e) : undefined
  let env = null
  if (m) {
    const f = Math.min(1, (t - m.s) / (m.e - m.s)), [x, y] = ptOn(g, m.up ? f : 1 - f)
    const mx = big ? (g.W < 400 ? 96 : 150) : (g.W < 200 ? 60 : 90)
    const W = Math.max(30, Math.min(mx, 14 + mx * Math.sqrt(m.b / maxB)))
    let xx = -W / 2
    env = <g transform={`translate(${x.toFixed(1)},${y.toFixed(1)})`}>
      <rect x={-W / 2 - 3} y={-9} width={W + 6} height={18} rx={3} fill="#0F1418" stroke="#3A4752" />
      {m.parts.map((q, j) => { const w = Math.max(3, W * q.b / m.b), r = <rect key={j} x={xx} y={-6} width={Math.max(2, w - 1.5)} height={12} rx={1.5} fill={COL[q.k]} />; xx += w; return r })}
    </g>
  }
  return <svg viewBox={`0 0 ${g.W} ${g.H}`} role="img" aria-label="Animation of the handshake messages crossing the link">
    <defs><clipPath id={id}><rect width={g.W} height={g.H} rx={4} /></clipPath></defs>
    <g clipPath={`url(#${id})`}>
      <g dangerouslySetInnerHTML={{ __html: bg }} />
      <path d={pathD(g)} fill="none" stroke={fin ? '#9BB27C' : '#3A4752'} strokeDasharray={fin ? undefined : '3 5'} opacity={fin ? .8 : 1} />
      {onPick && isFight(k) && g.fp && ([['fa', 'f2', 38], ['fw', 'w1', 32], ['fs', 's', 48]] as const).map(([f, n, r]) =>
        <circle key={f} className="ls-pick" cx={g.fp![n][0] + (n === 's' ? 6 * g.sc : 0)} cy={g.fp![n][1]} r={r * g.sc} fill="transparent"
          stroke={k === f ? '#9BB27C' : '#3A4752'} strokeDasharray={k === f ? undefined : '2 4'} onClick={() => onPick(f)}
          role="button" aria-label={FIGHT.find((x) => x[0] === f)![1]}><title>{FIGHT.find((x) => x[0] === f)![1]}</title></circle>)}
      {env}
      {fin && (() => { const z = big ? 1 : g.W < 200 ? 1.15 : 1.5; return <g transform={`translate(${g.W / 2},${g.H / 2}) scale(${z})`}>
        <rect x={-50} y={-14} width={100} height={26} rx={4} fill="#0F1418" stroke="#9BB27C" />
        <text y={4} textAnchor="middle" fontSize={12} fill="#9BB27C">Key agreed</text></g> })()}
    </g>
  </svg>
}

function Track({ p, t, scale }: { p: Plan; t: number; scale: number }) {
  return <div className="ls-trk">
    {p.msgs.flatMap((m) => {
      const air = m.e - m.s
      let x = m.s
      return m.parts.map((q, j) => { const w = air * q.b / m.b, el = <i key={m.i + '-' + j} style={{ left: x / scale * 100 + '%', width: w / scale * 100 + '%', background: COL[q.k] }} />; x += w; return el })
    })}
    <b style={{ left: Math.min(t, p.end) / scale * 100 + '%' }} />
  </div>
}

// plain sentence for one message: who sends what, and whether it confirms the key
function say(m: Msg, from: string, to: string) {
  const cnt = new Map<Kind, number>()
  for (const q of m.parts) cnt.set(q.k, (cnt.get(q.k) ?? 0) + 1)
  const items = [...cnt].map(([k, n]) => `${n === 1 ? (k === 'id' || k === 'x' ? 'its' : (/^[aeiou]/.test(WORD[k][0]) ? 'an' : 'a')) : NUM[n] ?? n} ${WORD[k][n === 1 ? 0 : 1]}`)
  const list = items.length > 1 ? items.slice(0, -1).join(', ') + ' and ' + items[items.length - 1] : items[0]
  const lc = (x: string) => /^(GEO|LEO|Station|Fighter)/.test(x) ? x : x.toLowerCase()
  const proper = (x: string) => /^(Station|Fighter)/.test(x)
  const kn = m.conf ? ` When it arrives, ${proper(to) ? '' : 'the '}${lc(to)} knows both sides hold the same key.` : ''
  const subj = proper(from) ? from : 'The ' + lc(from)
  return `${subj} sends ${list}.${kn}`
}

function useWide(ref: React.RefObject<HTMLDivElement | null>) {
  const [w, setW] = useState(800)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(() => setW(el.clientWidth))
    ro.observe(el)
    setW(el.clientWidth)
    return () => ro.disconnect()
  }, [ref])
  return w
}

const flags = (it: SimItem) => <>{it.assumed && <small className="ls-flag">Order assumed</small>}{it.opt && <small className="ls-flag">Counts optional message 3</small>}</>

// Compare mode: pick up to four protocols from a small dropdown with checkboxes
function Picker({ anim, still, sel, toggle }: { anim: SimItem[]; still: SimItem[]; sel: string[]; toggle: (k: string) => void }) {
  const ref = useRef<HTMLDetailsElement>(null)
  useEffect(() => {
    const close = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) ref.current.open = false }
    document.addEventListener('click', close)
    return () => document.removeEventListener('click', close)
  }, [])
  return <details className="ls-dd" ref={ref}>
    <summary>{sel.length} protocol{sel.length === 1 ? '' : 's'}</summary>
    <div className="ls-pop">
      {anim.map((it) => <label key={it.key} className="chk"><input type="checkbox" checked={sel.includes(it.key)}
        disabled={!sel.includes(it.key) && sel.length >= MAX_SEL} onChange={() => toggle(it.key)} />{it.name}</label>)}
      {still.map((it) => <label key={it.key} className="chk off"><input type="checkbox" disabled />{it.name}<small>not animated</small></label>)}
      <p className="ls-popn">Up to {MAX_SEL}. Protocols whose papers give no size per message can’t be animated.</p>
    </div>
  </details>
}

/** Starting link for each scene. GEO and LEO are the Calculator's presets (2.4 kbps, 270 ms and 20 ms); the others are our own
 *  starting values, not measurements: line-of-sight links 5 ms, a small HF modem 2.4 kbps, 10 ms. Every slider stays free. */
export const SCENE_LINK: Record<Scene, { R: number; t_p: number }> = {
  geo: { R: 2400, t_p: 0.27 }, leo: { R: 2400, t_p: 0.02 }, air: { R: 2400, t_p: 0.27 }, drone: { R: 9600, t_p: 0.005 }, hf: { R: 2400, t_p: 0.01 },
  fa: { R: 9600, t_p: 0.005 }, fw: { R: 9600, t_p: 0.005 }, fs: { R: 9600, t_p: 0.005 },
}

export function LinkSim({ items, prof, onScene }: { items: SimItem[]; prof: LinkProfile; onScene?: (link: { R: number; t_p: number }) => void }) {
  const box = useRef<HTMLDivElement>(null)
  const wide = useWide(box), narrow = wide < 520
  const [mode, setMode] = useState<'cmp' | 'one'>('cmp')
  const [scene, setSceneRaw] = useState<Scene>('geo')
  const setScene = (sc: Scene) => { setSceneRaw(sc); onScene?.(SCENE_LINK[sc]) }
  const [speed, setSpeed] = useState('auto')
  const plans = useMemo(() => new Map(items.map((it) => [it.key, plan(it)])), [items])
  const anim = items.filter((it) => plans.get(it.key))
  const still = items.filter((it) => !plans.get(it.key))
  const keys = items.map((it) => it.key).join('|')
  const [sel, setSel] = useState<string[]>([])
  const [focus, setFocus] = useState('')
  useEffect(() => { setSel(anim.slice(0, MAX_SEL).map((it) => it.key)); setFocus(anim[0]?.key ?? items[0]?.key ?? '') }, [keys]) // eslint-disable-line react-hooks/exhaustive-deps

  const focusIt = items.find((it) => it.key === focus)
  const shown = mode === 'one' ? anim.filter((it) => it.key === focus) : anim.filter((it) => sel.includes(it.key))
  const end = Math.max(0, ...shown.map((it) => plans.get(it.key)!.end))
  const maxB = Math.max(1, ...shown.flatMap((it) => plans.get(it.key)!.msgs.map((m) => m.b)))
  const rate = speed === 'auto' ? Math.max(1, end / 12) : +speed

  const [t, setT] = useState(0)
  const [run, setRun] = useState(false)
  const tRef = useRef(0)
  const sig = JSON.stringify([shown.map((it) => it.key), prof, mode, scene, items.map((it) => it.r.tHs)])
  useEffect(() => { setRun(false); tRef.current = 0; setT(0) }, [sig])
  useEffect(() => {
    if (!run) return
    let raf = 0, last = performance.now()
    const step = (now: number) => {
      tRef.current = Math.min(end, tRef.current + (now - last) / 1000 * rate)
      last = now
      setT(tRef.current)
      if (tRef.current >= end) { setRun(false); return }
      raf = requestAnimationFrame(step)
    }
    raf = requestAnimationFrame(step)
    return () => cancelAnimationFrame(raf)
  }, [run, end, rate])
  const play = () => {
    if (run) { setRun(false); return }
    if (tRef.current >= end) { tRef.current = 0; setT(0) }
    setRun(true)
  }
  const reset = () => { setRun(false); tRef.current = 0; setT(0) }
  const nextSpeed = () => setSpeed(SPEEDS[(SPEEDS.findIndex(([v]) => v === speed) + 1) % SPEEDS.length][0])

  const ge = prof.p > 0 ? '≥ ' : ''
  const [la, lb] = ends(scene)
  const kinds = new Set(shown.flatMap((it) => plans.get(it.key)!.msgs.flatMap((m) => m.parts.map((q) => q.k))))
  const done = shown.filter((it) => t >= plans.get(it.key)!.key).sort((a, b) => plans.get(a.key)!.key - plans.get(b.key)!.key).map((it) => it.key)
  const toggle = (k: string) => setSel((s) => s.includes(k) ? s.filter((x) => x !== k) : s.length >= MAX_SEL ? s : [...s, k])
  const label = (s: number) => ge + fT(s)
  const playing = run, paused = !run && t > 0 && t < end
  const risk = isFight(scene) ? FIGHT.find((f) => f[0] === scene)! : null
  const tap = narrow ? 'Tap' : 'Click'

  const ctl = (inScene: boolean) => <div className={inScene ? 'ls-ov' : 'ls-ctl'}>
    <button type="button" className="ls-play" onClick={play} aria-label={playing ? 'Pause' : paused ? 'Resume' : 'Start'}>
      {playing ? <svg viewBox="0 0 12 12"><rect x="2" y="1.5" width="3" height="9" /><rect x="7" y="1.5" width="3" height="9" /></svg>
        : <svg viewBox="0 0 12 12"><path d="M3 1.5 L10.5 6 L3 10.5Z" /></svg>}</button>
    <button type="button" className="ls-rs" onClick={reset} aria-label="Reset"><svg viewBox="0 0 12 12"><path d="M9.6 4.2A4 4 0 1 0 10 6" fill="none" strokeWidth="1.4" /><path d="M10.4 1.6 L10.2 4.6 L7.2 4.3Z" /></svg></button>
    <span className="ls-clk">{label(Math.min(t, end))}</span>
    <button type="button" className="ls-spd" onClick={nextSpeed} title="Playback speed">{speed === 'auto' ? `×${Math.max(1, Math.round(rate))}` : speed === '1' ? 'real time' : `×${speed}`}</button>
    <Tag label="estimated" />
  </div>

  const sceneSel = <select className="ls-scene" value={scene} onChange={(e) => setScene(e.target.value as Scene)} aria-label="Scene">
    {SCENES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    <optgroup label="Fighter, wingman and swarm">{FIGHT.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</optgroup>
  </select>

  let stage = null
  if (!items.length) stage = null
  else if (mode === 'one') {
    const p = focusIt && plans.get(focusIt.key)
    if (focusIt && !p) stage = <div className="ls-cap ls-none">{focusIt.name}: its paper gives the pieces but not which message carries each, so it can’t be animated. Its numbers are in the table below.</div>
    else if (focusIt && p) {
      const g = geom(scene, narrow ? 'bigP' : 'big')
      const m = t > 0 && t < p.end ? p.msgs.find((x) => t < x.e) : undefined
      stage = <div className="ls-one">
        {(focusIt.assumed || focusIt.opt) && <div className="ls-one-hd">{flags(focusIt)}</div>}
        <div className="ls-big">
          <SceneSvg k={scene} g={g} labels p={p} t={t} maxB={maxB} big onPick={setScene} />
          {isFight(scene) && <span className="ls-hint">{tap} an aircraft to change the link</span>}
          {ctl(true)}
        </div>
        <div className="ls-cap" aria-live="polite">
          {t <= 0 ? (risk ? <><span className="ok">{risk[1]}</span> · <span className="ls-risk">{risk[2]}</span></> : <span className="mu">Press play to watch {focusIt.name} agree a key, one message at a time.</span>)
            : t >= p.key && !m ? <><span className="ok">Key agreed after {label(p.key)}</span> · <span className="mu">{p.msgs.length} messages, {fB(p.msgs.reduce((a, x) => a + x.b, 0))} B</span>{risk && <><br /><span className="ls-risk">{risk[2]}</span></>}</>
            : m ? <><span className="ok">Message {m.i} of {p.msgs.length} · {m.up ? `${la} → ${lb}` : `${lb} → ${la}`}</span><br />
              {say(m, m.up ? la : lb, m.up ? lb : la)}<br />
              {m.parts.map((q, j) => <span key={j} className="ls-pc" style={{ background: COL[q.k] }} title={q.n}>{q.k === 'msg' ? q.n : `${WORD[q.k][0][0].toUpperCase()}${WORD[q.k][0].slice(1)}`} · {fB(q.b)} B</span>)}</> : null}
        </div>
        <Track p={p} t={t} scale={p.end} />
      </div>
    }
  } else {
    const cols = narrow ? 2 : Math.max(2, Math.min(shown.length, Math.floor(wide / 220)))
    stage = <>
      <div className="ls-grid" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, ${narrow ? '1fr' : '420px'}))` }}>{shown.map((it) => {
        const p = plans.get(it.key)!, g = geom(scene, narrow ? 'miniP' : 'mini'), fin = t >= p.key, rank = done.indexOf(it.key)
        const m = t > 0 && t < p.end ? p.msgs.find((x) => t < x.e) : undefined
        return <button type="button" className="ls-card" key={it.key} onClick={() => { setFocus(it.key); setMode('one') }} title="Watch this one alone">
          <div className="ls-hd"><span>{it.name}{rank >= 0 && <em>{['1st', '2nd', '3rd', '4th'][rank]}</em>}</span><b className={fin ? 'ok' : ''}>{label(Math.min(t, p.key))}</b></div>
          <SceneSvg k={scene} g={g} labels={false} p={p} t={t} maxB={maxB} big={false} />
          <Track p={p} t={t} scale={end} />
          <div className="ls-sub">{m ? `Message ${m.i} of ${p.msgs.length} · ${fB(m.b)} B` : `${p.msgs.length} messages · ${fB(p.msgs.reduce((a, x) => a + x.b, 0))} B payload`}{flags(it)}</div>
        </button>
      })}</div>
      {risk && <p className="ls-cap ls-riskline"><span className="ok">{risk[1]}</span> · <span className="ls-risk">{risk[2]}</span></p>}
    </>
  }

  return <section className="ls" id="sim" ref={box}>
    <div className="ls-row ls-top">
      <select className="ls-mode" value={mode} onChange={(e) => setMode(e.target.value as 'cmp' | 'one')} aria-label="Mode">
        <option value="cmp">Compare</option><option value="one">Watch one</option></select>
      {sceneSel}
      {mode === 'one'
        ? <select className="ls-proto" value={focus} onChange={(e) => setFocus(e.target.value)} aria-label="Protocol">
          {items.map((it) => <option key={it.key} value={it.key}>{it.name}{plans.get(it.key) ? '' : ' · not animated'}</option>)}</select>
        : <Picker anim={anim} still={still} sel={sel} toggle={toggle} />}
      {mode === 'cmp' && anim.length > 0 && ctl(false)}
    </div>
    {stage}
    {shown.length > 0 && <div className="ls-lg">{LEGEND.filter(([k]) => kinds.has(k)).map(([k, n, d]) =>
      <span key={k}><i style={{ background: COL[k] }} /><b>{n}</b> {d}</span>)}{kinds.has('msg') && <span><i style={{ background: COL.msg }} /><b>Message</b> your own protocol: its contents are not known</span>}</div>}
    {prof.p > 0 && shown.length > 0 && <p className="note ls-note">With packet loss, times include resends on average; lost packets are not drawn.</p>}
  </section>
}

// Tools that run in the browser: Handshake (bytes per message, including the customer's own
// protocol), Link (link model v1, src/lib/linkModel.ts) and Mosca.
import { useEffect, useState } from 'react'
import { forward, minBitrate, type LinkProfile, type ProtocolRow } from '../../lib/linkModel'
import { useApi } from '../api'
import { Cmd, Field, fB, fR, fT, Kpis, Num, Range, Seg, Select, Src, Table } from '../ui'

export interface Row extends ProtocolRow {
  protocol: string; setting: string; auth: string; level: number; params: string; fail: number; fail_label: string
  labels: Record<string, string>; msgs: { b: number; opt: boolean; conf: string | null; label?: string }[]
}

export const FAM = (d: { protocol: string; params: string }) =>
  d.protocol === 'MLKEM-AKE' || d.protocol === 'MLKEM-UAKE' ? 'Standard ML-KEM' : (d.protocol === 'DAKE' || d.protocol === 'DUAKE') ? 'DAKE (Maul)'
    : d.params === 'AFS-MLKEM' ? (d.protocol === 'pMAKE' ? 'pMAKE · AFS' : 'pUAKE · AFS') : (d.protocol === 'pMAKE' ? 'pMAKE · ML-KEM' : 'pUAKE · ML-KEM')
const GROUPS: [string, string][] = [['post-id|mutual', 'Post-ID · mutual'], ['post-id|unilateral', 'Post-ID · unilateral'], ['predistributed|mutual', 'Predist. · mutual'], ['predistributed|unilateral', 'Predist. · unilateral']]

// ---------------------------------------------------------------- the customer's protocol
export interface Custom { name: string; msgs: { b: number; conf: boolean }[] }
const CKEY = 'quomms.customProtocol'
const DEFAULT_CUSTOM: Custom = { name: 'My protocol', msgs: [{ b: 1184, conf: false }, { b: 1088, conf: false }, { b: 32, conf: true }] }
function loadCustom(): Custom {
  try { const s = localStorage.getItem(CKEY); if (s) return JSON.parse(s) } catch { /* ignore */ }
  return DEFAULT_CUSTOM
}
function useCustom(): [Custom, (c: Custom) => void] {
  const [c, setC] = useState<Custom>(loadCustom)
  useEffect(() => { try { localStorage.setItem(CKEY, JSON.stringify(c)) } catch { /* ignore */ } }, [c])
  return [c, setC]
}
export const customRow = (c: Custom): ProtocolRow & { name: string } => ({
  id: 'custom', name: c.name, split: true, n: c.msgs.length, total: c.msgs.reduce((a, m) => a + m.b, 0),
  msgs: c.msgs.map((m) => ({ b: m.b, opt: false, conf: m.conf ? 'peer' : null })),
})

function CustomEditor({ c, set }: { c: Custom; set: (c: Custom) => void }) {
  const upd = (i: number, m: Partial<{ b: number; conf: boolean }>) => set({ ...c, msgs: c.msgs.map((x, k) => k === i ? { ...x, ...m } : x) })
  return <div className="msgs">
    <Field label="Name"><input type="text" value={c.name} maxLength={40} onChange={(e) => set({ ...c, name: e.target.value })} /></Field>
    <div className="mrow" style={{ fontSize: 10.5 }}><span>#</span><span>Bytes</span><span>Confirms key</span><span /></div>
    {c.msgs.map((m, i) => <div className="mrow" key={i}><span>{i + 1}</span>
      <Num value={m.b} min={1} max={1_000_000} onChange={(v) => v != null && upd(i, { b: v })} />
      <label className="chk" style={{ margin: 0 }}><input type="checkbox" checked={m.conf} onChange={() => upd(i, { conf: !m.conf })} />yes</label>
      <button className="x" disabled={c.msgs.length <= 1} onClick={() => set({ ...c, msgs: c.msgs.filter((_, k) => k !== i) })}>×</button></div>)}
    <button className="btn o" disabled={c.msgs.length >= 12} onClick={() => set({ ...c, msgs: [...c.msgs, { b: 32, conf: false }] })}>Add a message</button>
    <p className="note">Payload bytes per message, in order. Tick the message after which both sides hold a confirmed key: the time to key stops there.</p>
  </div>
}

// ---------------------------------------------------------------- Handshake
export function Handshake() {
  const { data, error } = useApi<{ rows: Row[] }>('/api/protocols')
  const [src, setSrc] = useState<'ours' | 'yours'>('ours')
  const [grp, setGrp] = useState('post-id|mutual')
  const [level, setLevel] = useState(3)
  const [fam, setFam] = useState('pMAKE · ML-KEM')
  const [c, setC] = useCustom()
  const [setting, auth] = grp.split('|')
  const rows = (data?.rows ?? []).filter((d) => d.setting === setting && d.auth === auth && d.level === level)
  const fams = [...new Set(rows.map(FAM))]
  const d = rows.find((x) => FAM(x) === fam) ?? rows[0]

  const side = <>
    <Field label="Protocol"><Seg value={src} onChange={setSrc} options={[['ours', 'Studied protocols'], ['yours', 'Your protocol']]} /></Field>
    {src === 'ours' ? <>
      <Field label="Setting and authentication"><Select value={grp} onChange={setGrp} options={GROUPS} /></Field>
      <Field label="Level"><Seg value={level} onChange={setLevel} options={[[1, 'L1 · 512'], [3, 'L3 · 768'], [5, 'L5 · 1024']]} /></Field>
      {fams.length > 0 && <Field label="Protocol"><Select value={d ? FAM(d) : ''} onChange={setFam} options={fams.map((f) => [f, f])} /></Field>}
    </> : <CustomEditor c={c} set={setC} />}
  </>

  let main
  if (src === 'yours') {
    const tot = c.msgs.reduce((a, m) => a + m.b, 0)
    main = <>
      <Src kind="browser">your message sizes · assumed</Src>
      <Kpis items={[{ cap: 'Total payload', value: fB(tot), unit: 'B', label: 'assumed' }, { cap: 'Messages', value: c.msgs.length, label: 'assumed' },
        { cap: 'Key confirmed after', value: c.msgs.some((m) => m.conf) ? 'msg ' + (c.msgs.map((m, i) => m.conf ? i + 1 : 0).reduce((a, b) => Math.max(a, b), 0)) : '—', label: 'assumed' }]} />
      <Table head={['Message', 'Bytes', 'Share']} rows={c.msgs.map((m, i) => [`Msg ${i + 1}${m.conf ? ' · confirms key' : ''}`, fB(m.b), (m.b / tot * 100).toFixed(0) + ' %'])} />
      <p className="note">Your protocol is saved in this browser and appears in the Link card next to the studied protocols.</p>
    </>
  } else if (error) main = <div className="warn hot">Could not load the protocols: {error}</div>
  else if (!d) main = <p className="empty">Loading…</p>
  else main = <>
    <Src kind="browser">handshake/messages.py through /api/protocols · sizes from the cited papers</Src>
    <Kpis items={[{ cap: 'Total payload', value: fB(d.total), unit: 'B', label: d.labels.total as any }, { cap: 'Messages', value: d.n, label: 'sourced' },
      { cap: 'Failure rate', value: <>2<sup style={{ fontSize: 13 }}>{d.fail}</sup></>, label: d.fail_label as any }]} />
    {d.split ? <Table head={['Message', 'Bytes', 'Share']} rows={d.msgs.map((m, i) => [`Msg ${i + 1}${m.opt ? ' (optional, not counted)' : ''}${m.conf ? ' · confirms key' : ''}`, fB(m.b), m.opt ? '—' : (m.b / d.total * 100).toFixed(0) + ' %'])} />
      : <p className="note" style={{ marginTop: 0 }}>The paper gives {d.n} messages and a total of {fB(d.total)} B, but not which item goes in which message. No per-message split is shown rather than guessed.</p>}
    <p className="note">Excluded everywhere: protocol headers, certificates, transport framing. Settings are never compared with each other.</p>
  </>
  return { side, main }
}

// ---------------------------------------------------------------- Link
const rOf = (v: number) => Math.round(Math.pow(10, 2.4 + v / 1000 * 2.7) / 10) * 10, vOf = (r: number) => (Math.log10(r) - 2.4) / 2.7 * 1000

export function Link() {
  const { data, error } = useApi<{ rows: Row[] }>('/api/protocols')
  const [c] = useCustom()
  const [prof, setProf] = useState<LinkProfile>({ R: 2400, t_p: 0.27, P: 1000, h: 28, p: 0, r: 24, resend_unit: 'packet', framing: 'variable' })
  const [grp, setGrp] = useState('post-id|mutual')
  const [level, setLevel] = useState(3)
  const [tmax, setTmax] = useState(20)
  const set = (q: Partial<LinkProfile>) => setProf({ ...prof, ...q })
  const [setting, auth] = grp.split('|')
  const rows: { name: string; d: ProtocolRow; mine?: boolean }[] = [
    { name: c.name || 'My protocol', d: customRow(c), mine: true },
    ...(data?.rows ?? []).filter((d) => d.setting === setting && d.auth === auth && d.level === level).map((d) => ({ name: FAM(d), d })),
  ]
  const ge = prof.p > 0 ? '≥ ' : ''

  const side = <>
    <Field label="Setting and authentication"><Select value={grp} onChange={setGrp} options={GROUPS} /></Field>
    <Field label="Level"><Seg value={level} onChange={setLevel} options={[[1, 'L1'], [3, 'L3'], [5, 'L5']]} /></Field>
    <div className="hl"><i>·</i>Link</div>
    <Field label="Net bit rate" value={fR(prof.R)}><Range value={vOf(prof.R)} min={0} max={1000} onChange={(v) => set({ R: rOf(v) })} /></Field>
    <Field label="One-way delay" value={Math.round(prof.t_p * 1000) + ' ms'}><Range value={Math.round(prof.t_p * 1000)} min={0} max={600} onChange={(v) => set({ t_p: v / 1000 })} /></Field>
    <Field label="Packet loss" value={Math.round(prof.p * 100) + ' %'}><Range value={Math.round(prof.p * 100)} min={0} max={30} onChange={(v) => set({ p: v / 100 })} /></Field>
    <Field label="Payload per packet" value={prof.P + ' B'}><Range value={prof.P} min={50} max={1472} onChange={(v) => set({ P: v })} /></Field>
    <Field label="Header per packet" value={prof.h + ' B'}><Range value={prof.h} min={0} max={60} onChange={(v) => set({ h: v })} /></Field>
    <Field label="Rekeys per day" value={prof.r}><Range value={prof.r} min={1} max={96} onChange={(v) => set({ r: v })} /></Field>
    <Field label="Resend unit"><Seg value={prof.resend_unit} onChange={(v) => set({ resend_unit: v })} options={[['packet', 'Packet'], ['message', 'Message']]} /></Field>
    <Field label="Framing"><Seg value={prof.framing} onChange={(v) => set({ framing: v })} options={[['variable', 'Variable'], ['fixed', 'Fixed']]} /></Field>
    <div className="hl"><i>·</i>Backwards</div>
    <Field label="Time to key must be ≤" value={tmax + ' s'}><Range value={tmax} min={1} max={120} onChange={setTmax} /></Field>
  </>

  const res = rows.map((x) => ({ ...x, r: forward(x.d, prof), m: minBitrate(x.d, prof, tmax, 'key') }))
  const main = <>
    <Src kind="browser">link/model.py ported to TypeScript (parity-tested) · inputs assumed, outputs estimated</Src>
    {error && <div className="warn hot">Could not load the studied protocols: {error}</div>}
    <Table head={['Protocol', 'Bytes', 'Packets', 'Time to key', 'Handshake', 'Airtime/day', 'Duty']} rows={res.map(({ name, mine, r }) => [
      mine ? <b>{name}</b> : name, fB(r.unpaddedBytes), r.packets, r.tKey != null ? ge + fT(r.tKey) : '—',
      (r.bound === 'lower bound' || prof.p > 0 ? '≥ ' : '') + fT(r.tHs), r.airtimePerDay.toFixed(0) + ' s', (r.duty * 100).toFixed(2) + ' %'])} />
    <div className="h4">Minimum rate to reach the key in {tmax} s</div>
    <Table head={['Protocol', 'Rate needed', 'Note']} rows={res.map(({ name, mine, m }) => [mine ? <b>{name}</b> : name,
      m.rMin != null ? fR(m.rMin) : m.reason === 'delay floor' ? 'impossible' : '—',
      m.reason === 'delay floor' ? 'the one-way delays alone take longer' : m.reason === '' ? 'messages up to the key confirmation' : m.reason === 'no key confirmation' ? 'no message marked as confirming the key' : 'no key point known'])} />
    <p className="note">Your protocol comes from the Handshake card. Times are expected values with no ARQ timeout; with loss above zero they are lower bounds. Rows without a per-message split have no known key point.</p>
    <div className="h4">Run it yourself</div>
    <Cmd text="python3 link/run.py results/link_model.csv" />
  </>
  return { side, main }
}

// ---------------------------------------------------------------- Mosca
export function Mosca() {
  const [o, setO] = useState({ X: 10, Y: 5, Z: 15 })
  const tot = o.X + o.Y, gap = o.Z - tot, mx = Math.max(o.Z, tot, 1) * 1.1
  const side = <>
    <Field label="Years the data must stay secret (X)" value={o.X + ' y'}><Range value={o.X} min={0} max={50} onChange={(v) => setO({ ...o, X: v })} /></Field>
    <Field label="Years to migrate (Y)" value={o.Y + ' y'}><Range value={o.Y} min={0} max={30} onChange={(v) => setO({ ...o, Y: v })} /></Field>
    <Field label="Threat horizon you assume (Z)" value={o.Z + ' y'}><Range value={o.Z} min={0} max={60} onChange={(v) => setO({ ...o, Z: v })} /></Field>
    <p className="note">Z is yours: the number of years until you believe an attacker could break the scheme. The tool does not supply one.</p>
  </>
  const seg = (l: number, w: number, c: string) => <i style={{ position: 'absolute', top: 0, height: '100%', left: `${l / mx * 100}%`, width: `${w / mx * 100}%`, background: c }} />
  const main = <>
    <Src kind="browser">Mosca inequality: X + Y against Z</Src>
    <Kpis items={[{ cap: 'X + Y', value: tot, unit: 'years', label: 'assumed', sub: 'secrecy plus migration' },
      { cap: 'Threat horizon Z', value: o.Z, unit: 'years', label: 'assumed', sub: 'your assumption' },
      { cap: 'Z − (X + Y)', value: (gap > 0 ? '+' : '') + gap, unit: 'years', label: 'assumed', sub: gap > 0 ? 'migration ends before the horizon' : gap === 0 ? 'migration ends exactly at the horizon' : 'secrecy plus migration run past the horizon' }]} />
    <div style={{ display: 'grid', gridTemplateColumns: '130px 1fr', gap: 12, alignItems: 'center', margin: '8px 0', font: "400 11px 'IBM Plex Mono',monospace", color: 'var(--mu)' }}>
      <span>X + Y</span><div style={{ position: 'relative', height: 16, background: 'color-mix(in srgb,var(--ln) 55%,transparent)' }}>
        {seg(0, o.X, 'var(--sr)')}{seg(o.X, o.Y, 'var(--ac2)')}<i style={{ position: 'absolute', top: -4, bottom: -4, width: 2, left: `${o.Z / mx * 100}%`, background: 'var(--tx)' }} /></div></div>
    <p className="note" style={{ marginTop: 6 }}><span style={{ color: 'var(--sr)' }}>■</span> data lifetime X &nbsp; <span style={{ color: 'var(--ac2)' }}>■</span> migration Y &nbsp; <span style={{ color: 'var(--tx)' }}>|</span> threat horizon Z</p>
    <p className="note">This shows the arithmetic only. It does not say how many years any parameter set will last, and it gives no secure or insecure verdict.</p>
  </>
  return { side, main }
}

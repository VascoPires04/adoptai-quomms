// Tools that run in the browser: Handshake (bytes per message, including the customer's own
// protocol), Link (link model v1, src/lib/linkModel.ts) and Mosca.
import { useEffect, useMemo, useState } from 'react'
import { hybrid } from '../../lib/hybrid'
import { confirmsOnlyInOptional, forward, minBitrate, withOptional, type LinkProfile, type Part, type ProtocolRow } from '../../lib/linkModel'
import { useApi } from '../api'
import { Field, fB, fR, fT, Kpis, Num, Range, Seg, Select, Table } from '../ui'
import { LinkSim } from './LinkSim'

export interface Row extends ProtocolRow {
  protocol: string; setting: string; auth: string; level: number; params: string; fail: number; fail_label: string
  labels: Record<string, string>; fail_caveat?: string; split_assumed?: boolean; msgs: { b: number; opt: boolean; conf: string | null; label?: string; parts?: Part[] }[]
}

export const FAM = (d: { protocol: string; params: string }) =>
  d.protocol.startsWith('FRODO') ? `FrodoKEM ${d.protocol.includes('UAKE') ? 'UAKE' : 'AKE'}${d.protocol.endsWith('-salted') ? ' (all salted)' : ''}`
    : d.protocol === 'MLKEM-AKE' ? 'ML-KEM AKE (baseline)' : d.protocol === 'MLKEM-UAKE' ? 'ML-KEM UAKE (baseline)' : d.protocol === 'DAKE' ? 'DAKE (Maul)' : d.protocol === 'DUAKE' ? 'DUAKE (Maul)'
    : d.params === 'AFS-MLKEM' ? (d.protocol === 'pMAKE' ? 'pMAKE · AFS' : 'pUAKE · AFS') : (d.protocol === 'pMAKE' ? 'pMAKE · ML-KEM' : 'pUAKE · ML-KEM')
// maturity: the baseline uses only the FIPS 203 KEM, FrodoKEM AKE only the ISO/IEC 18033-2 KEM;
// the others come from recent preprints
export const MAT = (d: { protocol: string }) => d.protocol.startsWith('MLKEM') ? 'FIPS 203 KEM' : d.protocol.startsWith('FRODO') ? 'ISO 18033-2 KEM' : d.protocol.startsWith('D') ? 'Preprint 2025' : 'Preprint 2026'
const Mat = ({ d }: { d: { protocol: string } }) => <span className="tg t-a" style={{ marginLeft: 8 }}>{MAT(d)}</span>

// Hybrid: one ephemeral X25519 exchange next to the post-quantum one, as TLS 1.3 hybrid key
// shares do: a 32-byte public key (RFC 7748) in the first message from each side. Static keys
// stay post-quantum only. Placement is our rule (estimated), the 32 B is sourced.
type Kx = 'pq' | 'hyb'
const KX: [Kx, string][] = [['pq', 'Post-quantum only'], ['hyb', 'Hybrid with X25519']]

const GROUPS: [string, string][] = [['post-id|mutual', 'Static keys sent · mutual'], ['post-id|unilateral', 'Static keys sent · unilateral'], ['predistributed|mutual', 'Static keys pre-installed · mutual'], ['predistributed|unilateral', 'Static keys pre-installed · unilateral']]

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

function CustomEditor({ c, set, onBad }: { c: Custom; set: (c: Custom) => void; onBad: (i: number, bad: boolean) => void }) {
  const upd = (i: number, m: Partial<{ b: number; conf: boolean }>) => set({ ...c, msgs: c.msgs.map((x, k) => k === i ? { ...x, ...m } : x) })
  return <div className="msgs">
    <Field label="Name"><input type="text" value={c.name} maxLength={40} onChange={(e) => set({ ...c, name: e.target.value })} /></Field>
    <div className="mrow" style={{ fontSize: 10.5 }}><span>#</span><span>Bytes</span><span>Confirms key</span><span /></div>
    {c.msgs.map((m, i) => <div className="mrow" key={i}><span>{i + 1}</span>
      <Num value={m.b} min={1} max={1_000_000} onChange={(v) => v != null && upd(i, { b: v })} onValid={(ok) => onBad(i, !ok)} />
      <label className="chk" style={{ margin: 0 }}><input type="checkbox" checked={m.conf} onChange={() => upd(i, { conf: !m.conf })} />yes</label>
      <button className="x" disabled={c.msgs.length <= 1} onClick={() => set({ ...c, msgs: c.msgs.filter((_, k) => k !== i) })}>×</button></div>)}
    <button className="btn o" disabled={c.msgs.length >= 12} onClick={() => set({ ...c, msgs: [...c.msgs, { b: 32, conf: false }] })}>Add a message</button>
  </div>
}

// ---------------------------------------------------------------- Handshake
export function Handshake() {
  const { data, error } = useApi<{ rows: Row[] }>('/api/protocols')
  const [src, setSrc] = useState<'ours' | 'yours'>('ours')
  const [grp, setGrp] = useState('post-id|mutual')
  const [level, setLevel] = useState(1)
  const [fam, setFam] = useState('pMAKE · ML-KEM')
  const [c, setC] = useCustom()
  const [bad, setBad] = useState<number[]>([])   // message sizes the visitor typed that are not valid
  const onBad = (i: number, b: boolean) => setBad((x) => (b ? [...new Set([...x, i])] : x.filter((k) => k !== i)))
  const [kx, setKx] = useState<Kx>('pq')
  const [setting, auth] = grp.split('|')
  const rows = (data?.rows ?? []).filter((d) => d.setting === setting && d.auth === auth && d.level === level)
  const fams = [...new Set(rows.map(FAM))]
  const d0 = rows.find((x) => FAM(x) === fam) ?? rows[0]
  const d = d0 && kx === 'hyb' ? hybrid(d0) : d0

  const side = <>
    <Field label="Protocol"><Seg value={src} onChange={setSrc} options={[['ours', 'Studied protocols'], ['yours', 'Your protocol']]} /></Field>
    {src === 'ours' ? <>
      <Field label="Setting and authentication"><Select value={grp} onChange={setGrp} options={GROUPS} /></Field>
      <Field label="Level"><Seg value={level} onChange={setLevel} options={[[1, 'L1'], [3, 'L3'], [5, 'L5']]} /></Field>
      {fams.length > 0 && <Field label="Protocol"><Select value={d ? FAM(d) : ''} onChange={setFam} options={fams.map((f) => [f, f])} /></Field>}
      <Field label="Key exchange"><Seg value={kx} onChange={setKx} options={KX} /></Field>
    </> : <CustomEditor c={c} set={(x) => { if (x.msgs.length < c.msgs.length) setBad([]); setC(x) }} onBad={onBad} />}
  </>

  let main
  if (src === 'yours' && bad.length) {
    main = <div className="warn hot">{`Message ${[...bad].sort((a, b) => a - b).map((i) => i + 1).join(', ')}: enter a whole number of bytes from 1 to 1,000,000.`}</div>
  } else if (src === 'yours') {
    const tot = c.msgs.reduce((a, m) => a + m.b, 0)
    main = <>
      <Kpis items={[{ cap: 'Total payload', value: fB(tot), unit: 'B', label: 'assumed' }, { cap: 'Messages', value: c.msgs.length, label: 'assumed' },
        { cap: 'Key confirmed after', value: c.msgs.some((m) => m.conf) ? 'msg ' + (c.msgs.map((m, i) => m.conf ? i + 1 : 0).reduce((a, b) => Math.max(a, b), 0)) : '—', label: 'assumed' }]} />
      <Table head={['Message', 'Bytes', 'Share']} rows={c.msgs.map((m, i) => [`Msg ${i + 1}${m.conf ? ' · confirms key' : ''}`, fB(m.b), (m.b / tot * 100).toFixed(0) + ' %'])} />
    </>
  } else if (error) main = <div className="warn hot">The protocol data is not available right now. Try again in a moment.</div>
  else if (!d) main = <p className="empty">Loading…</p>
  else main = <>
    <div className="row" style={{ marginBottom: 14, fontSize: 14 }}><b>{FAM(d)}{kx === 'hyb' ? ' + X25519' : ''} · level {d.level}</b><Mat d={d} /></div>
    <Kpis items={[{ cap: 'Total payload', value: fB(d.total), unit: 'B', label: d.labels.total as any, sub: kx === 'hyb' ? `${fB(d0!.total)} B without X25519` : undefined }, { cap: 'Messages', value: d.n, label: 'sourced', sub: d.msgs.some((m) => m.opt) ? `${d.msgs.filter((m) => m.opt).length} optional, not in the total` : undefined },
      { cap: 'Failure rate', value: <>2<sup style={{ fontSize: 13 }}>{d.fail}</sup></>, label: d.fail_label as any,
        sub: d.fail_caveat ? <span style={{ color: 'var(--bad)' }}>Static keys: failure-boosting risk not quantified at this rate (ePrint 2021/193)</span> : undefined }]} />
    {d.split ? <Table head={['Message', 'Bytes', 'Share']} rows={d.msgs.map((m, i) => [`Msg ${i + 1}${m.opt ? ' (optional, not counted)' : ''}${kx === 'hyb' && i < 2 && !m.opt ? ' · with X25519 key' : ''}${m.conf ? ' · confirms key' : ''}`, fB(m.b), m.opt ? '—' : (m.b / d.total * 100).toFixed(0) + ' %'])} />
      : <p className="note" style={{ marginTop: 0 }}>{d.n} messages, {fB(d.total)} B in total; {d.protocol.startsWith('FRODO')
        ? 'no paper prints a FrodoKEM AKE, so this is the ML-KEM AKE flow with FrodoKEM sizes (our composition). The split per message is not given.'
        : 'the paper gives no split per message.'}</p>}
    {d.split_assumed && <p className="note">The paper gives only the total. The order of the messages is our assumption, the same as pMAKE (estimated).</p>}
    {d.protocol.startsWith('FRODO') && <p className="note">{d.protocol.endsWith('-salted') ? 'Every ciphertext uses salted FrodoKEM.' : 'Static keys use salted FrodoKEM, the ephemeral key eFrodoKEM.'} FrodoKEM rests on plain LWE, with no module structure.</p>}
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
  const [level, setLevel] = useState(1)
  const [tmax, setTmax] = useState(20)
  const [kx, setKx] = useState<Kx>('pq')
  const set = (q: Partial<LinkProfile>) => setProf({ ...prof, ...q })
  const [setting, auth] = grp.split('|')
  const rows: { name: string; d: ProtocolRow; mine?: boolean; row?: Row }[] = [
    // the customer's own protocol, once they have entered one in Handshake
    ...(JSON.stringify(c) !== JSON.stringify(DEFAULT_CUSTOM) ? [{ name: c.name || 'My protocol', d: customRow(c), mine: true }] : []),
    // the all-salted FrodoKEM variants (+32 to 64 B) are in Handshake; here only the default
    ...(data?.rows ?? []).filter((d) => d.setting === setting && d.auth === auth && d.level === level && !d.protocol.endsWith('-salted'))
      .map((d) => ({ name: FAM(d), d: kx === 'hyb' ? hybrid(d) : d, row: d })),
  ]
  const ge = prof.p > 0 ? '≥ ' : ''

  const side = <>
    <Field label="Setting and authentication"><Select value={grp} onChange={setGrp} options={GROUPS} /></Field>
    <Field label="Level"><Seg value={level} onChange={setLevel} options={[[1, 'L1'], [3, 'L3'], [5, 'L5']]} /></Field>
    <Field label="Key exchange"><Seg value={kx} onChange={setKx} options={KX} /></Field>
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

  // DUAKE with pre-installed keys confirms the key only in its optional message 3: time to key
  // and the rate needed count that message (link/model.py's "with message 3" variant)
  const res = rows.map((x) => {
    const o = confirmsOnlyInOptional(x.d), dk = o ? withOptional(x.d) : x.d
    return { ...x, o, r: forward(dk, prof), tk: forward(dk, prof).tKey, m: minBitrate(dk, prof, tmax, 'key') }
  })
  const sim = useMemo(() => res.map((x) => ({ key: x.mine ? 'mine' : x.d.id, name: x.name + (!x.mine && kx === 'hyb' ? ' + X25519' : ''),
    d: x.o ? withOptional(x.d) : x.d, r: x.r, assumed: !!x.row?.split_assumed, opt: x.o })), [JSON.stringify(res.map((x) => [x.d.id, x.r]))]) // eslint-disable-line react-hooks/exhaustive-deps
  const unsplitMsg = prof.resend_unit === 'message' && prof.p > 0 && res.some((x) => !x.d.split)
  const main = <>
    {error && <div className="warn hot">The protocol data is not available right now. Try again in a moment.</div>}
    <p className="note" style={{ marginTop: 0, color: 'var(--tx)', fontWeight: 500 }}>{`Level ${level} · ${GROUPS.find(([k]) => k === grp)?.[1] ?? ''}${kx === 'hyb' ? ' · hybrid with X25519' : ''}`}</p>
    <LinkSim prof={prof} items={sim} onScene={(link) => set(link)} />
    <div className="ls-h">The numbers</div>
    <Table head={['Protocol', 'Bytes', 'Packets', 'Time to key', 'Handshake', 'Airtime/day', 'Duty']} rows={res.map(({ name, mine, r, row, tk, o }) => [
      mine ? <b>{name}</b> : <span style={{ whiteSpace: 'nowrap' }}>{name}{row && <Mat d={row} />}</span>, fB(r.unpaddedBytes), r.packets, tk != null ? ge + fT(tk) + (o ? ' *' : '') : '—',
      (r.bound === 'lower bound' || prof.p > 0 ? '≥ ' : '') + fT(r.tHs), r.airtimePerDay.toFixed(0) + ' s', (r.duty * 100).toFixed(2) + ' %'])} />
    {res.some((x) => x.o) && <p className="note">* Counts the optional message 3, the only message in that protocol that confirms the key.</p>}
    {unsplitMsg && <p className="note">Protocols whose papers give no size per message keep packet resends even with Message selected: the message formula on their total would overstate the time, so packet resends are their lower bound.</p>}
    <div className="h4">Minimum rate to reach the key in {tmax} s</div>
    <Table head={['Protocol', 'Rate needed', 'Note']} rows={res.map(({ name, mine, m, o, d, row }) => [mine ? <b>{name}</b> : name,
      m.rMin != null ? fR(m.rMin) : m.reason === 'delay floor' ? 'impossible' : '—',
      m.reason === 'delay floor' ? 'the one-way delays alone take longer' : m.reason === '' ? (o ? 'messages up to the key confirmation, with the optional message 3' : row?.split_assumed ? 'messages up to the key confirmation (message order assumed)' : 'messages up to the key confirmation') : m.reason === 'no key confirmation' ? 'no message marked as confirming the key' : d.id.startsWith('FRODO') ? 'no paper prints a FrodoKEM AKE, so the split is unknown' : 'the paper gives no split per message'])} />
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
  </>
  const seg = (l: number, w: number, c: string) => <i style={{ position: 'absolute', top: 0, height: '100%', left: `${l / mx * 100}%`, width: `${w / mx * 100}%`, background: c }} />
  const main = <>
    <Kpis items={[{ cap: 'X + Y', value: tot, unit: 'years', label: 'assumed', sub: 'secrecy plus migration' },
      { cap: 'Threat horizon Z', value: o.Z, unit: 'years', label: 'assumed', sub: 'the horizon you set' },
      { cap: 'Z − (X + Y)', value: (gap > 0 ? '+' : '') + gap, unit: 'years', label: 'assumed', sub: gap > 0 ? 'migration ends before the horizon' : gap === 0 ? 'migration ends exactly at the horizon' : 'secrecy plus migration run past the horizon' }]} />
    <div style={{ display: 'grid', gridTemplateColumns: '130px 1fr', gap: 12, alignItems: 'center', margin: '8px 0', font: '400 12px \'IBM Plex Sans\',system-ui,sans-serif', color: 'var(--mu)' }}>
      <span>Y + X</span><div style={{ position: 'relative', height: 16, background: 'color-mix(in srgb,var(--ln) 55%,transparent)' }}>
        {seg(0, o.Y, 'var(--ac2)')}{seg(o.Y, o.X, 'var(--sr)')}<i style={{ position: 'absolute', top: -4, bottom: -4, width: 2, left: `${o.Z / mx * 100}%`, background: 'var(--tx)' }} /></div></div>
    <p className="note" style={{ marginTop: 6 }}><span style={{ color: 'var(--ac2)' }}>■</span> migration Y &nbsp; <span style={{ color: 'var(--sr)' }}>■</span> data lifetime X &nbsp; <span style={{ color: 'var(--tx)' }}>|</span> threat horizon Z</p>
  </>
  return { side, main }
}

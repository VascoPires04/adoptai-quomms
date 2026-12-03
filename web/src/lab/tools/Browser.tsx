// The Link tool, which runs in the browser (link model v1, src/lib/linkModel.ts).
import { useMemo, useState } from 'react'
import { hybrid } from '../../lib/hybrid'
import { confirmsOnlyInOptional, forward, minBitrate, withOptional, type LinkProfile, type Part, type ProtocolRow } from '../../lib/linkModel'
import { useApi } from '../api'
import { Field, fB, fR, fT, Range, Seg, Select, Table } from '../ui'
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

const rOf = (v: number) => Math.round(Math.pow(10, 2.4 + v / 1000 * 2.7) / 10) * 10, vOf = (r: number) => (Math.log10(r) - 2.4) / 2.7 * 1000

export function Link() {
  const { data, error } = useApi<{ rows: Row[] }>('/api/protocols')
  const [prof, setProf] = useState<LinkProfile>({ R: 2400, t_p: 0.27, P: 1000, h: 28, p: 0, r: 24, resend_unit: 'packet', framing: 'variable' })
  const [grp, setGrp] = useState('post-id|mutual')
  const [level, setLevel] = useState(1)
  const [tmax, setTmax] = useState(20)
  const [kx, setKx] = useState<Kx>('pq')
  const set = (q: Partial<LinkProfile>) => setProf({ ...prof, ...q })
  const [setting, auth] = grp.split('|')
  const rows: { name: string; d: ProtocolRow; mine?: boolean; row?: Row }[] = [
    // the all-salted FrodoKEM variants (+32 to 64 B) are in the Calculator; here only the default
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

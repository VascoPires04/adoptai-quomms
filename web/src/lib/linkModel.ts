// Link model v1, TypeScript port of link/model.py (forward and min_bitrate).
//
// The Calculator and the Lab run this in the browser so the sliders stay instant.
// It must give the same numbers as the Python model: linkModel.test.ts checks it
// against link-parity.json, which `python -m api.parity` writes from link/model.py.
//
// Link inputs are assumed; outputs are estimated ("link-model v1"). Times are
// expected values with no ARQ timeout, so they are lower bounds when p > 0. R is the
// net information rate (after any FEC).
//
//   n_i = ceil(B_i / P)
//   W_i = B_i + n_i h          (variable framing)    W_i = n_i (P + h)   (fixed)
//   s_i = 1/(1-p)              (packet resend)       s_i = 1/(1-p)^n_i   (message)
//   a_i = 8 W_i / R * s_i,  T_i = t_p + a_i
//   T_key = sum T_i up to the last key-confirming counted message, T_hs = sum of all
//   R_min = 8 sum W_i s_i / (T_max - n t_p)
// Rows without a per-message split (split false) use the total, the packet formula,
// packets = max(n, ceil(total / P)): a lower bound, and no known key point.

export type ResendUnit = 'packet' | 'message'
export type Framing = 'variable' | 'fixed'
export type Bound = 'exact' | 'lower bound'

// What a message carries, for the Lab's link animation (api/data.py part_kind):
// pk public key, ct ciphertext, tag key confirmation, id identity, hash unkeyed hash, x X25519 share
export interface Part { n: string; b: number; k: 'pk' | 'ct' | 'tag' | 'id' | 'hash' | 'x' }

export interface Message {
  parts?: Part[]
  b: number // bytes
  opt: boolean // optional (DAKE msg 3): not counted
  conf: string | null // confirms the key to "initiator" / "responder"
}

export interface ProtocolRow {
  id: string
  split: boolean
  n: number // number of messages as stated by the paper
  total: number // bytes, optional messages excluded
  msgs: Message[]
}

export interface LinkProfile {
  R: number // bit/s
  t_p: number // one-way delay, s
  P: number // payload bytes per packet
  h: number // header bytes per packet
  p: number // packet loss, 0 <= p < 1
  r: number // rekeys per day
  resend_unit: ResendUnit
  framing: Framing
}

export interface PerMessage {
  i: number // 1-based message index
  b: number // payload bytes
  airtime: number // a_i, s
  delay: number // t_p, s
}

export interface LinkResult {
  bound: Bound
  packets: number
  unpaddedBytes: number // B + n h
  airtime: number // A, s
  tKey: number | null // null: no key confirmation, or key point unknown
  tHs: number
  airtimePerDay: number
  duty: number
  per: PerMessage[] | null // null when the split is unknown
}

export interface MinBitrate {
  rMin: number | null
  bound: Bound
  reason: '' | 'delay floor' | 'no key confirmation' | 'key confirmation index unknown'
}

const DAY_S = 86400

export const nPackets = (bytes: number, P: number): number => Math.ceil(bytes / P)

export const sendFactor = (n: number, p: number, unit: ResendUnit): number =>
  unit === 'packet' ? 1 / (1 - p) : 1 / Math.pow(1 - p, n)

export const sendBytes = (bytes: number, n: number, prof: LinkProfile): number =>
  prof.framing === 'variable' ? bytes + n * prof.h : n * (prof.P + prof.h)

export const airtime = (bytes: number, prof: LinkProfile): number => {
  const n = nPackets(bytes, prof.P)
  return ((8 * sendBytes(bytes, n, prof)) / prof.R) * sendFactor(n, prof.p, prof.resend_unit)
}

interface Counted extends Message {
  i: number
}

function plan(d: ProtocolRow): { counted: Counted[]; c: number | null } {
  const counted = d.msgs.map((m, k) => ({ ...m, i: k + 1 })).filter((m) => !m.opt)
  const conf = counted.filter((m) => m.conf).map((m) => m.i)
  return { counted, c: conf.length ? Math.max(...conf) : null }
}

export function checkProfile(prof: LinkProfile): void {
  if (!(prof.p >= 0 && prof.p < 1)) throw new Error('p must satisfy 0 <= p < 1')
  if (prof.R <= 0 || prof.P <= 0 || prof.h < 0 || prof.t_p < 0)
    throw new Error('need R > 0, P > 0, h >= 0, t_p >= 0')
}

export function forward(d: ProtocolRow, prof: LinkProfile): LinkResult {
  checkProfile(prof)
  let res: Omit<LinkResult, 'airtimePerDay' | 'duty'>
  if (d.split) {
    const { counted, c } = plan(d)
    let a = 0, tHs = 0, packets = 0, unpadded = 0
    let tKey: number | null = c === null ? null : 0
    const per: PerMessage[] = []
    for (const m of counted) {
      const n = nPackets(m.b, prof.P)
      const t = airtime(m.b, prof)
      a += t
      tHs += prof.t_p + t
      packets += n
      unpadded += m.b + prof.h * n
      if (tKey !== null && c !== null && m.i <= c) tKey += prof.t_p + t
      per.push({ i: m.i, b: m.b, airtime: t, delay: prof.t_p })
    }
    res = { bound: 'exact', packets, unpaddedBytes: unpadded, airtime: a, tKey, tHs, per }
  } else {
    const n = Math.max(d.n, nPackets(d.total, prof.P))
    const a = ((8 * sendBytes(d.total, n, prof)) / prof.R) * sendFactor(n, prof.p, 'packet')
    res = {
      bound: 'lower bound', packets: n, unpaddedBytes: d.total + prof.h * n, airtime: a,
      tKey: null, tHs: d.n * prof.t_p + a, per: null,
    }
  }
  const airtimePerDay = res.airtime * prof.r
  return { ...res, airtimePerDay, duty: airtimePerDay / DAY_S }
}

export function minBitrate(d: ProtocolRow, prof: LinkProfile, tMax: number,
                           target: 'key' | 'hs' = 'key'): MinBitrate {
  checkProfile(prof)
  const bound: Bound = d.split ? 'exact' : 'lower bound'
  let work = 0, nMsg: number
  if (d.split) {
    const { counted, c } = plan(d)
    let sel = counted
    if (target === 'key') {
      if (c === null) return { rMin: null, bound, reason: 'no key confirmation' }
      sel = counted.filter((m) => m.i <= c)
    }
    for (const m of sel) {
      const n = nPackets(m.b, prof.P)
      work += sendBytes(m.b, n, prof) * sendFactor(n, prof.p, prof.resend_unit)
    }
    nMsg = sel.length
  } else {
    if (target === 'key') return { rMin: null, bound, reason: 'key confirmation index unknown' }
    const n = Math.max(d.n, nPackets(d.total, prof.P))
    work = sendBytes(d.total, n, prof) * sendFactor(n, prof.p, 'packet')
    nMsg = d.n
  }
  const floor = nMsg * prof.t_p
  if (!(tMax > floor)) return { rMin: null, bound, reason: 'delay floor' }
  return { rMin: (8 * work) / (tMax - floor), bound, reason: '' }
}

// ---------------------------------------------------------------- optional confirmation
// Some rows (DUAKE with pre-installed keys) confirm the key only in an optional message.
// Without it no counted message confirms the key, so forward() has no time to key.
// link/model.py adds a "with message 3" variant row for this case; these two helpers give
// the browser the same variant. forward() itself is unchanged (parity with Python).
export const confirmsOnlyInOptional = (d: ProtocolRow): boolean =>
  d.split && !d.msgs.some((m) => !m.opt && m.conf) && d.msgs.some((m) => m.opt && m.conf)

export const withOptional = (d: ProtocolRow): ProtocolRow => ({
  ...d,
  total: d.msgs.reduce((a, m) => a + m.b, 0),
  msgs: d.msgs.map((m) => ({ ...m, opt: false })),
})

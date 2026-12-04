// Hybrid key exchange: a classical X25519 key share (32 B, RFC 7748) next to the post-quantum
// one in the first message of each side, as TLS 1.3 does with X25519MLKEM768. Our combination:
// the papers do not analyse a hybrid. When the split per message is unknown the 64 B go on the
// total. Either way the total becomes estimated (where the share goes is our choice).
import type { ProtocolRow } from './linkModel'

export const X25519 = 32

export function hybrid<T extends ProtocolRow & { labels?: Record<string, string> }>(d: T): T {
  if (!d.split) return { ...d, total: d.total + 2 * X25519, labels: d.labels && { ...d.labels, total: 'estimated' } }
  const msgs = d.msgs.map((m, i) => (i < 2 && !m.opt
    ? { ...m, b: m.b + X25519, parts: m.parts && [...m.parts, { n: 'X25519 share', b: X25519, k: 'x' as const }] } : m))
  const add = d.msgs.slice(0, 2).filter((m) => !m.opt).length * X25519
  return { ...d, msgs, total: d.total + add, labels: d.labels && { ...d.labels, total: 'estimated' } }
}

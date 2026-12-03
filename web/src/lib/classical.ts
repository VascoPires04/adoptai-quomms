// Classical reference for the Calculator: an authenticated ECDH key exchange with ECDSA signatures on the NIST
// curve of the same level, no pre-shared key and no certificates. Three messages, run through the same link model.
//
//   message 1  initiator -> responder   ephemeral share
//   message 2  responder -> initiator   ephemeral share, identity (public key), signature
//   message 3  initiator -> responder   identity (public key), signature
//
// Sizes: uncompressed SEC1 point (1 + 2 x field bytes) for share and identity, raw r||s ECDSA signature.
// P-256: 65, 65, 64. P-384: 97, 97, 96. P-521: 133, 133, 132. The layout of the messages is ours (estimated);
// MAC tags and certificates are not counted, so the classical figures are a floor.
// Level to curve: NIST PQC categories 1, 3, 5 are AES-128, 192, 256 key search, and SP 800-57 puts ECC 256, 384, 512+
// at the same strengths.
import { forward, type LinkProfile, type ProtocolRow } from './linkModel'

export const CURVES: Record<number, { name: string; share: number; id: number; sig: number }> = {
  1: { name: 'P-256', share: 65, id: 65, sig: 64 },
  3: { name: 'P-384', share: 97, id: 97, sig: 96 },
  5: { name: 'P-521', share: 133, id: 133, sig: 132 },
}

export interface ClassicalRef { curve: string; msgs: number[]; total: number; wire: number; tkey: number }

export function classicalRef(level: number, prof: LinkProfile): ClassicalRef | null {
  const c = CURVES[level]
  if (!c) return null
  const msgs = [c.share, c.share + c.id + c.sig, c.id + c.sig]
  const row: ProtocolRow = {
    id: `classical-${c.name}`, split: true, n: 3, total: msgs.reduce((a, b) => a + b, 0),
    msgs: [{ b: msgs[0], opt: false, conf: null }, { b: msgs[1], opt: false, conf: 'initiator' }, { b: msgs[2], opt: false, conf: 'responder' }],
  }
  const r = forward(row, prof)
  return { curve: c.name, msgs, total: row.total, wire: r.unpaddedBytes, tkey: r.tKey ?? r.tHs }
}

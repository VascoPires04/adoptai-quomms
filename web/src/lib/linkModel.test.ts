// Parity: the TypeScript link model against link/model.py.
// The cases come from `python -m api.parity` (web/src/lib/link-parity.json).
import { describe, expect, it } from 'vitest'
import golden from './link-parity.json'
import { forward, minBitrate, type LinkProfile, type ProtocolRow } from './linkModel'

interface PyMin { t_max: number; target: 'key' | 'hs'; R_min_bps: number | null; bound: string; reason: string }
interface PyOut {
  packets: number; unpadded_bytes: number; airtime_s: number; t_key_s: number | null; t_hs_s: number
  airtime_per_day_s: number; duty_cycle: number; bound: string; min_bitrate: PyMin[]
}

const REL = 1e-12
const close = (a: number | null, b: number | null) =>
  a === null || b === null ? a === b : Math.abs(a - b) <= REL * Math.max(1, Math.abs(b))

const protos = new Map((golden.protocols as ProtocolRow[]).map((p) => [p.id, p]))
const profiles = golden.profiles as (LinkProfile & { name: string })[]
const cases = golden.cases as { profile: number; id: string; out: PyOut }[]

describe('link model v1: TypeScript matches link/model.py', () => {
  it('has the full grid', () => {
    expect(protos.size).toBe(42)
    expect(cases.length).toBe(42 * profiles.length)
  })

  it.each(profiles.map((p, i) => [p.name, i] as const))('profile %s', (_name, pi) => {
    const prof = profiles[pi]
    for (const c of cases.filter((x) => x.profile === pi)) {
      const d = protos.get(c.id)!
      const js = forward(d, prof)
      const py = c.out
      const where = `${c.id} @ ${prof.name}`
      expect(js.bound, where).toBe(py.bound)
      expect(js.packets, where).toBe(py.packets)
      expect(js.unpaddedBytes, where).toBe(py.unpadded_bytes)
      for (const [k, a, b] of [
        ['airtime', js.airtime, py.airtime_s], ['t_key', js.tKey, py.t_key_s], ['t_hs', js.tHs, py.t_hs_s],
        ['airtime/day', js.airtimePerDay, py.airtime_per_day_s], ['duty', js.duty, py.duty_cycle],
      ] as const) {
        expect(close(a, b), `${where} ${k}: js ${a} py ${b}`).toBe(true)
      }
      for (const m of py.min_bitrate) {
        const r = minBitrate(d, prof, m.t_max, m.target)
        const w = `${where} R_min ${m.target} T_max=${m.t_max}`
        expect(close(r.rMin, m.R_min_bps), `${w}: js ${r.rMin} py ${m.R_min_bps}`).toBe(true)
        expect(r.bound, w).toBe(m.bound)
        expect(r.reason, w).toBe(m.reason)
      }
    }
  })

  it('rejects impossible profiles like the Python Profile', () => {
    const d = protos.values().next().value as ProtocolRow
    const ok = profiles[0]
    expect(() => forward(d, { ...ok, p: 1 })).toThrow()
    expect(() => forward(d, { ...ok, R: 0 })).toThrow()
  })
})

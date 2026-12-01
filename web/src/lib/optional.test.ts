import { describe, expect, it } from 'vitest'
import { confirmsOnlyInOptional, forward, withOptional, type LinkProfile, type ProtocolRow } from './linkModel'

// DUAKE, pre-installed keys, level 1 (handshake/messages.py): message 3 is optional and is the
// only one that confirms the key. Reference values: link/model.py forward(..., include_optional=True).
const duake: ProtocolRow = {
  id: 'DUAKE|predistributed|unilateral|1|Maul', split: true, n: 3, total: 1786,
  msgs: [{ b: 858, opt: false, conf: null }, { b: 928, opt: false, conf: null }, { b: 32, opt: true, conf: 'responder' }],
}
const prof = (p: number): LinkProfile => ({ R: 2400, t_p: 0.27, P: 1000, h: 28, p, r: 24, resend_unit: 'message', framing: 'variable' })

describe('optional key confirmation', () => {
  it('spots a row whose only confirmation is optional', () => {
    expect(confirmsOnlyInOptional(duake)).toBe(true)
    expect(confirmsOnlyInOptional({ ...duake, msgs: duake.msgs.map((m, i) => i === 1 ? { ...m, conf: 'initiator' } : m) })).toBe(false)
    expect(forward(duake, prof(0)).tKey).toBeNull()
  })
  it('matches the Python "with msg 3" variant', () => {
    expect(withOptional(duake).total).toBe(1818)
    expect(forward(withOptional(duake), prof(0)).tKey).toBeCloseTo(7.15, 9)
    expect(forward(withOptional(duake), prof(0.1)).tKey).toBeCloseTo(7.854444444444444, 9)
  })
})

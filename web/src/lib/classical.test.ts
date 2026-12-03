import { describe, expect, it } from 'vitest'
import { classicalRef, CURVES } from './classical'
import type { LinkProfile } from './linkModel'

// the Calculator's default link: 2.4 kbps GEO
const prof: LinkProfile = { R: 2400, t_p: 0.27, P: 1000, h: 28, p: 0, r: 24, resend_unit: 'packet', framing: 'variable' }

describe('classical reference', () => {
  it('sizes follow the SEC1 point and ECDSA signature sizes', () => {
    expect(CURVES[1]).toMatchObject({ share: 65, sig: 64 })
    expect(CURVES[3]).toMatchObject({ share: 97, sig: 96 })
    expect(CURVES[5]).toMatchObject({ share: 133, sig: 132 })
  })
  it('totals and times on the default link', () => {
    const a = classicalRef(1, prof)!, b = classicalRef(3, prof)!, c = classicalRef(5, prof)!
    expect([a.total, a.wire]).toEqual([388, 472]); expect(a.tkey).toBeCloseTo(2.383, 2)
    expect([b.total, b.wire]).toEqual([580, 664]); expect(b.tkey).toBeCloseTo(3.023, 2)
    expect([c.total, c.wire]).toEqual([796, 880]); expect(c.tkey).toBeCloseTo(3.743, 2)
    expect(a.msgs).toEqual([65, 194, 129])
  })
  it('no reference for a level without a curve', () => { expect(classicalRef(2, prof)).toBeNull() })
})

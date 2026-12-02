// Render test for the lookup cards (no browser): every control combination renders,
// and the text the spec requires is on the page (briefs 2026-12-02, "Outputs per row", "Caveats").
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import m11json from '../data/quantum_m11.json'
import { CX_VARIANTS, HASHINGS, M10_FITS, M10_VARIANTS, type M11Data, type M11Sel } from '../data/quantumLookup'
import { M10Card, M11Card } from './QuantumLookup'

const d = m11json as unknown as M11Data
const html = (s: M11Sel, cx = 'base') => renderToStaticMarkup(createElement(M11Card, { d, s, cx: cx as any }))
const plain = (h: string) => h.replace(/<sup>(.*?)<\/sup>/g, '^$1').replace(/<[^>]+>/g, ' ').replace(/&#x27;/g, "'").replace(/&amp;/g, '&').replace(/\s+/g, ' ')

describe('M11 card', () => {
  it('renders every combination', () => {
    let n = 0
    for (const scheme of ['ML-KEM', 'AFS-MLKEM', 'Maul', 'FrodoKEM']) for (const level of [1, 3, 5]) for (const sieve of ['NV', 'Gauss'] as const)
      for (const [hashing] of HASHINGS) for (const qram of ['unit', 'priced'] as const) for (const [cx] of CX_VARIANTS) {
        expect(html({ scheme, level, sieve, hashing, qram }, cx)).toContain('q-m11'); n++
      }
    expect(n).toBe(768)
  })

  it('ML-KEM-512, NV, plain, unit: outputs, header and caveats', () => {
    const t = plain(html({ scheme: 'ML-KEM', level: 1, sieve: 'NV', hashing: 'plain', qram: 'unit' }))
    for (const s of ['QRAM: free', 'Error budget 10^−3 per iteration (assumed)', 'Logical qubits (pre-layout)', 'Toffoli per Grover iteration',
      'CX per Grover iteration', 'Grover iterations per search', 'Physical qubits', '4.63 × 10^7', 'Serial runtime per iteration (anb)', '84.4 s',
      'Runtime per search', '2^53.1 s', '3.0', '10^8 years', 'estimated, lower bound, attacker cost', 'Code distance', '17',
      'lower bound', '65 %', 'one Grover search of one sieve call', 'anb-estimator 0.4.0', 'assumed, unchecked', 'as published',
      'primal Core-SVP block size', 'almost unchanged (under 0.02 %)']) expect(t).toContain(s)
    expect(t).not.toMatch(/secure for/i)
    expect(t).not.toMatch(/bits of security|Core-SVP bits/i)
  })

  it('priced QRAM shows unknown with its reason', () => {
    const t = plain(html({ scheme: 'ML-KEM', level: 1, sieve: 'NV', hashing: 'plain', qram: 'priced' }))
    expect(t).toContain('QRAM: priced')
    expect(t).toMatch(/Unknown: (logical qubits|CX per iteration|anb error)/)
  })

  it('FrodoKEM-640 shows with the eFrodoKEM note', () => {
    const t = plain(html({ scheme: 'FrodoKEM', level: 1, sieve: 'NV', hashing: 'plain', qram: 'unit' }))
    expect(t).toContain('FrodoKEM-640')
    expect(t).toContain('5.57 × 10^7')
    expect(t).toContain('2^62.2 s')
    expect(t).toContain('covers eFrodoKEM (lattice parameters; byte counts differ)')
  })
})

describe('M10 card', () => {
  it('renders every combination with its own header', () => {
    for (const variant of M10_VARIANTS) for (const fit of M10_FITS) {
      const t = plain(renderToStaticMarkup(createElement(M10Card, { variant, fit })))
      for (const s of ['Provenance incomplete', 'Error budget 1/3', 'extrapolated from d ≤ 56, not evidence', 'Not for the pitch', 'Runtime per search', 'years'])
        expect(t).toContain(s)
      expect(t).not.toContain('QRAM: free')
    }
  })
})

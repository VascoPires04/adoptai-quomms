// Render test for the lookup (no browser). Checks amendments 9 to 14 of briefs 2026-12-02:
// years first, one CX count, caveats folded. Since 2026-12-03: two tiles on the sieve card (the rest under Machine
// details), the enumeration search folded below with the ABLR21 fit only.
import { createElement, Fragment } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import m11json from '../data/quantum_m11.json'
import m13json from '../data/quantum_m13.json'
import { HASHINGS, type M11Data, type M11Sel, type M13Data } from '../data/quantumLookup'
import { Assumptions, M11Card, M13Fold, Summary } from './QuantumLookup'

const d = m11json as unknown as M11Data
const d13 = m13json as unknown as M13Data
const page = (s: M11Sel) => renderToStaticMarkup(createElement(Fragment, null,
  createElement(Summary, { d, s }), createElement(M11Card, { d, s }),
  createElement(M13Fold, { d, d13, s }), createElement(Assumptions, { d, d13, s })))
const plain = (h: string) => h.replace(/<sup>(.*?)<\/sup>/g, '^$1').replace(/<tspan[^>]*>(.*?)<\/tspan>/g, '^$1').replace(/<[^>]+>/g, ' ')
  .replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, '&').replace(/&gt;/g, '>').replace(/\s+/g, ' ').replace(/ ([,.])/g, '$1')
const outsideFold = (h: string) => plain(h.slice(0, h.indexOf('<details class="q-src"')))
const fold = (h: string) => plain(h.slice(h.indexOf('<details class="q-src"')))
const S: M11Sel = { scheme: 'ML-KEM', level: 1, sieve: 'NV', hashing: 'plain', qram: 'unit' }

describe('Lab quantum lookup page', () => {
  it('renders every combination', () => {
    let n = 0
    for (const scheme of ['ML-KEM', 'AFS-MLKEM', 'Maul', 'FrodoKEM']) for (const level of [1, 3, 5]) for (const sieve of ['NV', 'Gauss'] as const)
      for (const [hashing] of HASHINGS) for (const qram of ['unit', 'priced'] as const) { expect(page({ scheme, level, sieve, hashing, qram })).toContain('q-m11'); n++ }
    expect(n).toBe(192)
  })

  it('layout order: sentence, sieve search card, chart, hashing, enumeration search fold, sources fold', () => {
    const h = page(S)
    const at = (k: string) => { const i = h.indexOf(k); expect(i, k).toBeGreaterThanOrEqual(0); return i }
    const order = ['q-sum', 'id="q-m11"', 'q-keys', 'q-chart', 'q-hash', 'id="q-m13"', 'id="q-fold"'].map(at)
    expect([...order].sort((a, b) => a - b)).toEqual(order)
    expect(h.match(/<svg[^>]*role="img"/g)?.length).toBe(1)  // one chart only
  })

  it('ML-KEM-512: years first, the published numbers, plain sentence', () => {
    const t = outsideFold(page(S))
    expect(t).toContain('For ML-KEM-512, one sieve search would take an attacker at least 3.03 × 10^8 years (about 300 million years) on about 46 million physical cat qubits, with free quantum memory.')
    const keys = t.slice(t.indexOf('Attacker years, one search'))
    expect(keys.indexOf('3.03 × 10^8 years')).toBeLessThan(keys.indexOf('2^53.1 s'))
    for (const s of ['QRAM: free', 'Estimated lower bound. One search of one sieve step.',
      'Physical qubits', '4.63 × 10^7', 'Logical qubits', '791,168', 'Time per Grover step', '84.4 s', 'Grover steps per search', '1.13 × 10^14'])
      expect(t).toContain(s)
    expect(t).not.toMatch(/secure for|security level of|Core-SVP bits/i)
  })

  it('one CX count: no CX control, the band is one line in the fold', () => {
    const h = page(S)
    expect(outsideFold(h)).not.toMatch(/CX variant|All CX|× 0\.5/)
    expect(fold(h)).toMatch(/One CX count is used: the base count, with Gidney's adder rule\. Sensitivity \(assumed\): all CX × 0\.5 to × 2 gives/)
  })

  it('sensitivity line: one sentence when the estimator gives no number, never "unknown to unknown"', () => {
    for (const scheme of ['ML-KEM', 'AFS-MLKEM', 'Maul', 'FrodoKEM']) for (const level of [1, 3, 5]) for (const sieve of ['NV', 'Gauss'] as const)
      for (const [hashing] of HASHINGS) for (const qram of ['unit', 'priced'] as const) {
        const f = fold(page({ scheme, level, sieve, hashing, qram }))
        expect(f).not.toMatch(/about unknown|unknown to unknown/)
      }
    const f = fold(page({ ...S, qram: 'priced' }))
    expect(f).toContain("Sensitivity (assumed): with all CX × 0.5 to × 2, or without the multipliers' inner adders, the estimator still gives no number for this row.")
    expect(fold(page(S))).toContain('gives about 46 million physical qubits')
  })

  it('caveats, error budgets, primal and dual line are in the fold only', () => {
    const h = page(S)
    for (const s of ['Sieve search: lower bound under its model (error correction sized per step).',
      'Enumeration search: estimate, not a bound. Error correction is sized per step, but the precision was set on small instances and can move the runtime either way (about × 30).',
      'Enumeration search: no quantum memory', 'Both searches: anb-estimator 0.4.0', 'not the whole attack', 'as published', 'assumed, unchecked', '65 %',
      'primal Core-SVP block size', 'dual β = 403', 'Both searches: 10^−3 per Grover step']) {
      expect(fold(h)).toContain(s)
    }
    expect(fold(h)).not.toContain('1/3 in total')
    for (const s of ['65 %', 'assumed, unchecked', 'primal Core-SVP block size', 'Error budget']) expect(outsideFold(h)).not.toContain(s)
  })

  it('enumeration search card: all 12 sets, years big, "not a bound", no withdrawn rows', () => {
    const sets: [string, number, string][] = [['ML-KEM', 1, 'ML-KEM-512'], ['ML-KEM', 3, 'ML-KEM-768'], ['ML-KEM', 5, 'ML-KEM-1024'],
      ['AFS-MLKEM', 1, 'AFS-MLKEM-1'], ['AFS-MLKEM', 3, 'AFS-MLKEM-3'], ['AFS-MLKEM', 5, 'AFS-MLKEM-5'],
      ['Maul', 1, 'Maul512'], ['Maul', 3, 'Maul768'], ['Maul', 5, 'Maul1024'],
      ['FrodoKEM', 1, 'FrodoKEM-640'], ['FrodoKEM', 3, 'FrodoKEM-976'], ['FrodoKEM', 5, 'FrodoKEM-1344']]
    for (const [scheme, level, name] of sets) {
      const o = outsideFold(page({ ...S, scheme, level }))
      expect(o, name).toContain(`Enumeration search · ${name}`)
      expect(o, name).toContain('Estimate, not a bound')
      expect(o, name).not.toMatch(/Not computed|Provenance incomplete|d ≤ 56|Not evidence/)
    }
    const t = outsideFold(page(S))
    const card = t.slice(t.indexOf('Enumeration search · ML-KEM-512'))
    expect(card).not.toContain('Enumeration fit')  // no fit control: ABLR21 only
    // years first, then the machine
    expect(card.indexOf('years')).toBeLessThan(card.indexOf('Physical qubits'))
    for (const x of ['QRAM: none', '9.50 × 10^25 years', '1.54 × 10^6', '2^99.7', '2^111.2 s', 'a second method', 'fit ABLR21']) expect(card).toContain(x)
  })
  it('the other enumeration fits are named in the sources', () => {
    expect(fold(page(S))).toContain('The page uses ABLR21; the other published fits in the data (ABFKSW20, CheNgu12) give other counts.')
  })
  it('fold: w_x x2 sensitivity (runtime about x30), not a bound, no M10 text', () => {
    const f = fold(page(S))
    for (const x of ['Precision sensitivity', 'Doubling the precision w x from 5 to 10', '× 31.7', 'about × 30', 'Estimate, not a bound', 'No quantum memory', 'results/quantum/m13_enum_rows.csv']) expect(f, x).toContain(x)
    expect(f).not.toMatch(/m10_anb|Provenance|1\/3 in total/)
    expect(plain(page(S))).not.toMatch(/Quantum enumeration|Quantum sieving/)
  })

  it('F1 to F4, F6 and the roadmap line', () => {
    const h = page(S)
    // F2: the side panel text is in useLookup (not rendered here); F1: no bare "lower bound" claim for both searches
    expect(fold(h)).not.toContain('a lower bound on attacker time, not a date')
    expect(fold(h)).toContain('The ratios are Estimated ; the choice of w x is assumed.')  // F3: ratios estimated, only the w_x choice assumed
    expect(fold(h)).toMatch(/Sieve search: physical qubits are anb's output/)               // F4
    expect(fold(h)).toContain('Gate count (sieve search)')
    expect(fold(h)).toContain('Enumeration search: the circuit is our own enumeration oracle')
    // M12 one-liner, on the sieve card (not the enumeration card), with its tag
    const o = outsideFold(h)
    const sieve = o.slice(o.indexOf('Sieve search · ML-KEM-512'), o.indexOf('Enumeration search · ML-KEM-512'))
    expect(sieve).toContain('No Alice & Bob roadmap machine (2026 to 2034) is large enough for any of these searches. estimated, resource comparison, not a date')
    expect(o.slice(o.indexOf('Enumeration search · ML-KEM-512'))).not.toContain('roadmap machine')
  })

  it('priced memory: unknown with a plain reason; FrodoKEM note', () => {
    const p = outsideFold(page({ ...S, qram: 'priced' }))
    expect(p).toContain('QRAM: priced')
    expect(p).toMatch(/the estimator gives no number: the counts are beyond what the estimator can handle/)
    const f = outsideFold(page({ ...S, scheme: 'FrodoKEM' }))
    expect(f).toContain('FrodoKEM covers eFrodoKEM (lattice parameters; byte counts differ).')
    expect(f).toContain('5.57 × 10^7')
  })

  it('the chart shows all four schemes with names and a table in the fold', () => {
    const h = page(S)
    const chart = plain(h.slice(h.indexOf('q-chart'), h.indexOf('q-hash')))
    for (const n of ['ML-KEM', 'AFS-MLKEM', 'Maul (DAKE)', 'FrodoKEM', 'Level 1', 'Level 3', 'Level 5', 'years (log scale)']) expect(chart).toContain(n)
    expect(fold(h)).toContain('Values in the chart')
  })
})

describe('fold: where the numbers come from', () => {
  it('two lines in the fold only', () => {
    const h = page(S)
    expect(fold(h)).toContain('Where the numbers come from')
    expect(fold(h)).toContain('published designs of Doriguello et al. (2024/1692, Sec 8.1)')
    expect(fold(h)).toContain('divided by 3.156 × 10^7 seconds')
    expect(outsideFold(h)).not.toContain('Where the numbers come from')
  })
})

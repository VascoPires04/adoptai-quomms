import { describe, expect, it } from 'vitest'
import m10json from './quantum_m10.json'
import m11json from './quantum_m11.json'
import {
  cxView, hashingBars, log10YearsFromLog2Seconds, log2SecondsFromLog10Years, M10_FITS, M10_VARIANTS, multAdderShare,
  pickM10, pickM11, plainCount, plainReason, plainYears, sci, sciFromLog10, secondsToYears, text, yearsGrid,
  type M10Data, type M11Data, type M11Sel,
} from './quantumLookup'

const m11 = m11json as unknown as M11Data
const m10 = m10json as unknown as M10Data
const base: M11Sel = { scheme: 'ML-KEM', level: 1, sieve: 'NV', hashing: 'plain', qram: 'unit' }

describe('M11 lookup', () => {
  it('one row for every choice of the controls', () => {
    let n = 0
    for (const scheme of ['ML-KEM', 'AFS-MLKEM', 'Maul', 'FrodoKEM'])
      for (const level of [1, 3, 5])
        for (const sieve of ['NV', 'Gauss'] as const)
          for (const hashing of ['plain', 'angular_lsh', 'spherical_lsh', 'spherical_lsf'] as const)
            for (const qram of ['unit', 'priced'] as const) { pickM11(m11, { scheme, level, sieve, hashing, qram }); n++ }
    expect(n).toBe(192)
  })

  it('ML-KEM-512, NV, plain, unit QRAM: published numbers (key-numbers.md)', () => {
    const r = pickM11(m11, base)
    expect(r.param_set).toBe('ML-KEM-512')
    expect(r.headline).toBe('yes')
    const v = cxView(r, 'base')
    expect(v.phys.physical_qubits).toBe(46286141)
    expect(sci(v.phys.physical_qubits!)).toEqual({ m: '4.63', e: 7 })
    expect(v.phys.serial_runtime_s_per_iteration!.toFixed(1)).toBe('84.4')
    expect(v.perSearch!.toFixed(1)).toBe('53.1')
    expect(v.codeDistance).toBe(17)
    expect(r.derived.qram_header).toBe('QRAM: free')
  })

  it('years: 2^53.1 s is about 3 × 10^8 years', () => {
    const y = 10 ** log10YearsFromLog2Seconds(53.1)
    expect(y).toBeGreaterThan(2.9e8)
    expect(y).toBeLessThan(3.1e8)
    expect(secondsToYears(2 ** 53.1)).toBeCloseTo(y, -3)
    expect(sciFromLog10(log10YearsFromLog2Seconds(53.1)).e).toBe(8)
    expect(log2SecondsFromLog10Years(log10YearsFromLog2Seconds(53.1))).toBeCloseTo(53.1, 10)
  })

  it('FrodoKEM-640 shows with its eFrodoKEM note', () => {
    const r = pickM11(m11, { ...base, scheme: 'FrodoKEM' })
    expect(r.param_set).toBe('FrodoKEM-640')
    expect(r.derived.cx_variants.base.physical_qubits).toBe(55692941)
    expect(r.log2_physical_serial_runtime_anb_s_per_search_scaled_lower_bound!.toFixed(2)).toBe('62.19')
    expect(r.derived.scheme_display_note).toBe('covers eFrodoKEM (lattice parameters; byte counts differ)')
  })

  it('priced QRAM headline rows show unknown with a reason', () => {
    for (const r of m11.rows.filter((x) => x.qram_mode === 'priced' && x.headline === 'yes')) {
      const v = cxView(r, 'base')
      expect(v.phys.label).toBe('unknown')
      expect(v.phys.unknown_reason).toBeTruthy()
      expect(v.phys.physical_qubits).toBeNull()
    }
  })

  it('CX variants: logical CX for base and no multiplier adders only, per-search for base only', () => {
    const r = pickM11(m11, base)
    expect(cxView(r, 'x0.5').logicalCx).toBeNull()
    expect(cxView(r, 'x2').perSearch).toBeNull()
    expect(cxView(r, 'no_mult_adders').logicalCx).toBe(r.logical_cx_per_iteration_no_mult_adders)
    expect(cxView(r, 'x0.5').phys.label).toBe('assumed')
  })

  it('caveat "65 % of CX is the multipliers\' inner adders" holds on every unit QRAM row', () => {
    for (const r of m11.rows.filter((x) => x.qram_mode === 'unit')) {
      const s = multAdderShare(r)!
      expect(s).toBeGreaterThan(0.64)
      expect(s).toBeLessThan(0.66)
    }
  })

  it('hashing view: iterations fall from plain to LSF', () => {
    const b = hashingBars(m11, base)
    expect(b.map((x) => x.hashing)).toEqual(['plain', 'angular_lsh', 'spherical_lsh', 'spherical_lsf'])
    for (let i = 1; i < b.length; i++) expect(b[i].iterations).toBeLessThan(b[i - 1].iterations)
    expect(b[3].sensitivityOnly).toBe(true)
  })

  it('text columns decode', () => {
    const r = pickM11(m11, base)
    expect(text(m11, r, 'cost_model')).toContain('anb-estimator 0.4.0')
    expect(text(m11, r, 'physical_label')).toBe('estimated')
    expect(text(m11, r, 'inputs')).toMatch(/^beta 406 estimated/)
    expect(text(m11, r, 'scope')).toMatch(/^one Grover search/)
  })
})

describe('M10 lookup', () => {
  it('nine rows, provenance incomplete, label text', () => {
    for (const v of M10_VARIANTS) for (const f of M10_FITS) pickM10(m10, v, f)
    expect(m10.provenance.status).toBe('incomplete')
    expect(m10.notes.label).toBe('estimated, extrapolated from d <= 56, not evidence')
    expect(m10.notes.anb_error_total).toBeCloseTo(1 / 3, 12)
  })
})

describe('plain words', () => {
  it('years in words, below one year in days', () => {
    expect(plainYears(Math.log10(3.03e8))).toEqual({ big: { m: '3.03', e: 8 }, words: 'about 300 million years' })
    expect(plainYears(Math.log10(0.32)).words).toBe('about 117 days')
    expect(plainYears(20).words).toBe('')
    expect(plainCount(46286141)).toBe('46 million')
    expect(plainReason('logical qubits per iteration >= 2^64 (anb stores u64)')).toMatch(/beyond what the estimator can handle/)
  })
  it('chart grid: four schemes by three levels, all known with free memory', () => {
    const g = yearsGrid(m11, 'NV', 'plain', 'unit')
    expect(g.map((x) => x.points.length)).toEqual([3, 3, 3, 3])
    expect(g.flatMap((x) => x.points).every((p) => p.log10Years != null)).toBe(true)
    expect(g[0].points[0].log10Years).toBeCloseTo(log10YearsFromLog2Seconds(53.0856), 6)
  })
})

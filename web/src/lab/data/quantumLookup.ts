// Pure helpers for the Lab quantum lookup. Data: quantum_m11.json and quantum_m10.json,
// built by api/build_quantum_data.py from results/quantum/m11_sieve_rows.csv and m10_anb_mlkem.csv.
// No number is computed here except unit changes (seconds to years, log scales).
import type { Label } from '../api'

export const SECONDS_PER_YEAR = 3.156e7 // brief spec "Years": years = seconds / 3.156e7

export type Sieve = 'NV' | 'Gauss'
export type Hashing = 'plain' | 'angular_lsh' | 'spherical_lsh' | 'spherical_lsf'
export type Qram = 'unit' | 'priced'
export type CxVariant = 'base' | 'x0.5' | 'x2' | 'no_mult_adders'

export interface PhysVariant {
  physical_qubits: number | null
  serial_runtime_s_per_iteration: number | null
  status: string
  unknown_reason: string | null
  label: Label
  label_text: string
}

export interface M11Row {
  row_id: number
  headline: 'yes' | 'no'
  scheme: string
  param_set: string
  level: number
  beta: number
  d_rule: string
  D: number
  sieve: Sieve
  hashing: Hashing
  qram_mode: Qram
  list_model: string
  candidate_list_size: number
  logical_qubits_prelayout: number
  logical_toffoli_per_iteration: number
  logical_cx_per_iteration: number
  logical_cx_mult_adders: number | null
  logical_cx_per_iteration_no_mult_adders: number | null
  grover_iterations_per_search: number
  physical_code_distance: number | null
  physical_serial_runtime_anb_s_per_search_scaled_lower_bound: number | null
  log2_physical_serial_runtime_anb_s_per_search_scaled_lower_bound: number | null
  inputs: number[]
  derived: {
    unknown_reason: string | null
    qram_header: string
    cx_variants: Record<CxVariant, PhysVariant>
    scheme_display_note: string | null
  }
  [col: string]: unknown
}

export interface BetaInput { param_set: string; beta: number; beta_dual: number; D_d4f: number; [col: string]: unknown }

export interface M11Data {
  row_count: number
  headline_count: number
  columns: string[]
  encoding: { interned: string[] }
  constants: Record<string, unknown>
  texts: Record<string, string[]>
  notes: {
    qram_unit_header: string; primal_dual: string; efrodo: string; cat_citation: string; anb_hardware: string; years: string
    hashing: { text: string; scope: string; tolerance: number; max_relative_spread_unit_qram: Record<string, number> }
  }
  source_meta: Record<string, unknown>
  beta_inputs: BetaInput[]
  rows: M11Row[]
}

export interface M10Row {
  variant: string
  beta: number
  enumeration_fit: string
  'log2_iterations_no_depth': number
  'log2_iterations_maxdepth_2^96': number
  logical_qubits: number
  cx_per_iteration: number
  ccx_per_iteration: number
  physical_qubits: number
  runtime_hours_per_iteration: number
  code_distance: number
  label: string
  derived: {
    'log2_runtime_s_per_search_no_depth': number
    'log2_runtime_s_per_search_maxdepth_2^96': number
    log2_runtime_label: string
    runtime_s_per_iteration: number
    runtime_s_per_iteration_label: string
    physical_label: string
  }
  [col: string]: unknown
}

export interface M10Data {
  row_count: number
  provenance: { status: string; reason: string }
  notes: { label: string; label_source: string; scope: string; anb_error_total: number; anb_version: string; anb_assumption: string; beta_note: string; cat_citation: string; anb_hardware: string; years: string }
  rows: M10Row[]
}

// ---------------------------------------------------------------- loading (M11 is 3 MB: its own chunk)
let m11Promise: Promise<M11Data> | null = null
export function loadM11(): Promise<M11Data> {
  m11Promise ??= import('./quantum_m11.json').then((m) => m.default as unknown as M11Data)
  return m11Promise
}

// ---------------------------------------------------------------- choices
export const SCHEMES: [string, string][] = [
  ['ML-KEM', 'ML-KEM'], ['AFS-MLKEM', 'AFS-MLKEM'], ['Maul', 'Maul (DAKE)'], ['FrodoKEM', 'FrodoKEM'],
]
export const HASHINGS: [Hashing, string][] = [
  ['plain', 'Plain'], ['angular_lsh', 'Angular LSH'], ['spherical_lsh', 'Spherical LSH'], ['spherical_lsf', 'LSF (sensitivity only)'],
]
export const CX_VARIANTS: [CxVariant, string][] = [
  ['base', 'Base'], ['x0.5', 'All CX × 0.5'], ['x2', 'All CX × 2'], ['no_mult_adders', 'No multiplier adders'],
]
export const M10_VARIANTS = ['ML-KEM-512', 'ML-KEM-768', 'ML-KEM-1024'] as const
export const M10_FITS = ['ABLR21', 'ABFKSW20', 'CheNgu12'] as const

export interface M11Sel { scheme: string; level: number; sieve: Sieve; hashing: Hashing; qram: Qram }

/** The one row for a choice: paper-fit list size, D = round(beta - d4f) (the headline rules). */
export function pickM11(d: M11Data, s: M11Sel): M11Row {
  const rows = d.rows.filter((r) => r.scheme === s.scheme && r.level === s.level && r.sieve === s.sieve && r.hashing === s.hashing
    && r.qram_mode === s.qram && r.list_model === 'paper_fit' && r.d_rule.startsWith('D = round'))
  if (rows.length !== 1) throw new Error(`expected one M11 row, found ${rows.length} for ${JSON.stringify(s)}`)
  return rows[0]
}

export function pickM10(d: M10Data, variant: string, fit: string): M10Row {
  const rows = d.rows.filter((r) => r.variant === variant && r.enumeration_fit === fit)
  if (rows.length !== 1) throw new Error(`expected one M10 row, found ${rows.length}`)
  return rows[0]
}

/** A text column of a row, undoing the JSON encoding (constants, interned text, split inputs). */
export function text(d: M11Data, row: M11Row, col: string): string {
  if (col in d.constants) return String(d.constants[col] ?? '')
  if (col === 'inputs') return row.inputs.map((i) => d.texts.inputs[i]).join('; ')
  const v = row[col]
  if (d.encoding.interned.includes(col)) return d.texts[col][v as number]
  return v == null ? '' : String(v)
}

export function betaInput(d: M11Data, paramSet: string): BetaInput | undefined {
  return d.beta_inputs.find((b) => b.param_set === paramSet)
}

/** What the card shows for a CX variant. Logical CX exists for base and no multiplier adders only;
 *  runtime per search and code distance exist for base only. */
export function cxView(row: M11Row, v: CxVariant) {
  const phys = row.derived.cx_variants[v]
  const logicalCx = v === 'base' ? row.logical_cx_per_iteration : v === 'no_mult_adders' ? row.logical_cx_per_iteration_no_mult_adders : null
  return {
    phys,
    logicalCx,
    logicalCxLabel: (v === 'base' ? 'estimated' : 'assumed') as Label,
    perSearch: v === 'base' ? row.log2_physical_serial_runtime_anb_s_per_search_scaled_lower_bound : null,
    codeDistance: v === 'base' ? row.physical_code_distance : null,
  }
}

/** Share of the logical CX that the multipliers' inner adders make up (caveat "65 %"). */
export function multAdderShare(row: M11Row): number | null {
  return row.logical_cx_mult_adders == null || !row.logical_cx_per_iteration ? null : row.logical_cx_mult_adders / row.logical_cx_per_iteration
}

/** Grover iterations per search for the four hashing variants of a choice (the hashing view). */
export function hashingBars(d: M11Data, s: M11Sel) {
  return HASHINGS.map(([h, name]) => {
    const r = pickM11(d, { ...s, hashing: h })
    return { hashing: h, name, iterations: r.grover_iterations_per_search, log2: Math.log2(r.grover_iterations_per_search), candidates: r.candidate_list_size, sensitivityOnly: h === 'spherical_lsf' }
  })
}

// ---------------------------------------------------------------- units and formats
export const secondsToYears = (s: number) => s / SECONDS_PER_YEAR
/** log10 of the years in 2^l2 seconds; stays exact for very large l2. */
export const log10YearsFromLog2Seconds = (l2: number) => l2 * Math.log10(2) - Math.log10(SECONDS_PER_YEAR)
/** log2 seconds from log10 years (M10 rows give years). */
export const log2SecondsFromLog10Years = (y: number) => (y + Math.log10(SECONDS_PER_YEAR)) / Math.log10(2)

/** Mantissa and exponent for "m × 10^e" with 3 significant digits. */
export function sci(x: number): { m: string; e: number } {
  if (x === 0) return { m: '0', e: 0 }
  let e = Math.floor(Math.log10(Math.abs(x)))
  let m = x / 10 ** e
  if (+m.toFixed(2) >= 10) { m /= 10; e += 1 }
  return { m: m.toFixed(2), e }
}
/** Same from a log10 value, for numbers beyond double range. */
export function sciFromLog10(l10: number): { m: string; e: number } {
  let e = Math.floor(l10)
  let m = 10 ** (l10 - e)
  if (+m.toFixed(2) >= 10) { m /= 10; e += 1 }
  return { m: m.toFixed(2), e }
}

// ---------------------------------------------------------------- plain words (Amendments 10 to 12: public audience)
export const LEVELS = [1, 3, 5] as const

/** Attacker years per scheme at levels 1, 3 and 5, for one sieve, hashing and QRAM choice (the chart). */
export function yearsGrid(d: M11Data, sieve: Sieve, hashing: Hashing, qram: Qram) {
  return SCHEMES.map(([scheme, name]) => ({
    scheme, name,
    points: LEVELS.map((level) => {
      const r = pickM11(d, { scheme, level, sieve, hashing, qram })
      const l2 = r.log2_physical_serial_runtime_anb_s_per_search_scaled_lower_bound
      return { level, paramSet: r.param_set, log2s: l2, log10Years: l2 == null ? null : log10YearsFromLog2Seconds(l2), reason: r.derived.unknown_reason }
    }),
  }))
}

const SCALES: [number, string][] = [[12, 'trillion'], [9, 'billion'], [6, 'million'], [3, 'thousand']]

/** Years as a headline: "3.03 × 10^8" plus "about 300 million years"; below one year, in days. */
export function plainYears(l10: number): { big: { m: string; e: number } | string; words: string } {
  if (l10 < 0) {
    const days = 10 ** l10 * 365.25
    return { big: (10 ** l10).toPrecision(2), words: `about ${days < 10 ? days.toFixed(1) : Math.round(days)} days` }
  }
  const big = l10 >= 6 ? sciFromLog10(l10) : Math.round(10 ** l10).toLocaleString('en-US')
  for (const [e, w] of SCALES) if (l10 >= e && l10 < 15) return { big, words: `about ${+(10 ** (l10 - e)).toPrecision(2)} ${w} years` }
  if (l10 >= 15) return { big, words: '' }
  return { big, words: `about ${+(10 ** l10).toPrecision(2)} years` }
}

/** A count in words for the summary: "46 million". */
export function plainCount(x: number): string {
  for (const [e, w] of SCALES) if (x >= 10 ** e && x < 1e15) return `${+(x / 10 ** e).toPrecision(2)} ${w}`
  if (x >= 1e15) { const { m, e } = sci(x); return `${m} × 10^${e}` }
  return x.toLocaleString('en-US')
}

/** The estimator's reason for an unknown, in plain words; the exact text stays in the fold. */
export function plainReason(reason: string | null): string {
  if (!reason) return ''
  if (/2\^64/.test(reason)) return 'the counts are beyond what the estimator can handle (more than 2^64)'
  if (/PanicException|error/i.test(reason)) return 'the estimator stops with an error at this size'
  return reason
}

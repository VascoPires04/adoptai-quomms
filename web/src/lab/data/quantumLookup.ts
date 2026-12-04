// Pure helpers for the Lab quantum lookup. Data: quantum_m11.json (sieve search) and quantum_m13.json
// (enumeration search), built by api/build_quantum_data.py from results/quantum/m11_sieve_rows.csv and
// m13_enum_rows.csv. The withdrawn M10 ML-KEM rows are not used.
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

/** The JSON encoding shared by M11 and M13: constants, interned text, split inputs. */
export interface Encoded {
  columns: string[]
  encoding: { interned: string[] }
  constants: Record<string, unknown>
  texts: Record<string, string[]>
}

export interface M11Data extends Encoded {
  row_count: number
  headline_count: number
  notes: {
    qram_unit_header: string; primal_dual: string; efrodo: string; cat_citation: string; anb_hardware: string; years: string
    roadmap: { text: string | null; tag: string; rows: number; rows_fitting: number; year_first: number; year_last: number; source: { source: string; accessed: string }; label: string }
    hashing: { text: string; scope: string; tolerance: number; max_relative_spread_unit_qram: Record<string, number> }
  }
  source_meta: Record<string, unknown>
  beta_inputs: BetaInput[]
  rows: M11Row[]
}

/** One row of M13: one Grover iteration of the enumeration search, and the search (k iterations). */
export interface M13Row {
  row_id: number
  headline: 'yes' | 'no'
  scheme: string
  param_set: string
  level: number
  beta: number
  d: number
  seed: number
  precision: 'base' | 'x2_wx' | 'x2_F' | 'x2_G'
  wx: number
  enumeration_fit: M13Fit
  log2_enum_nodes: number
  grover_iterations_per_search: number
  log2_grover_iterations_per_search: number
  logical_qubits_prelayout: number
  logical_toffoli_per_iteration: number
  logical_cx_per_iteration: number
  physical_status: string
  physical_qubits: number | null
  physical_serial_runtime_anb_s_per_iteration: number | null
  physical_code_distance: number | null
  log2_physical_serial_runtime_anb_s_per_search_scaled: number | null
  precision_x2_wx_ratio_physical_qubits: number | null
  precision_x2_wx_ratio_runtime_per_iteration: number | null
  precision_x2_wx_ratio_iteration_toffoli: number | null
  precision_x2_wx_ratio_iteration_cx: number | null
  seed_spread_rel_runtime_per_iteration: number | null
  inputs: number[]
  [col: string]: unknown
}

export interface M13Data extends Encoded {
  row_count: number
  headline_count: number
  notes: { not_a_bound: string; fit_extrapolated: string; wx_x2: string; years: string; cat_citation: string; anb_hardware: string; no_qram: string }
  source_meta: Record<string, unknown>
  rows: M13Row[]
}

// ---------------------------------------------------------------- loading (M11 is 3 MB, M13 0.5 MB: each its own chunk)
let m11Promise: Promise<M11Data> | null = null
export function loadM11(): Promise<M11Data> {
  m11Promise ??= import('./quantum_m11.json').then((m) => m.default as unknown as M11Data)
  return m11Promise
}
let m13Promise: Promise<M13Data> | null = null
export function loadM13(): Promise<M13Data> {
  m13Promise ??= import('./quantum_m13.json').then((m) => m.default as unknown as M13Data)
  return m13Promise
}

// ---------------------------------------------------------------- toy run, Alice & Bob step (M12 rows, built by api/build_toy_roadmap.py)
export interface ToyRow {
  d: number; b: number; log2_N: number; N: number; grover_iterations: number; logical_qubits_prelayout: number
  toffoli_per_iteration: number; cx_per_iteration: number; physical_qubits: number; runtime_hours: number; code_distance: number
  anb_status: string; first_generation: string | null; counts_label: string; physical_label: string; roadmap_label: string
}
export interface Generation { generation: string; year: number; physical_qubits: number; logical_qubits: number | null }
export interface ToyData {
  source: string; memory_model: string; error_budget: number; estimator: string; roadmap: { source: string; accessed: string }
  roadmap_label: string; generations: Generation[]; rows: ToyRow[]
}
let toyPromise: Promise<ToyData> | null = null
export function loadToy(): Promise<ToyData> {
  toyPromise ??= import('./quantum_toy.json').then((m) => m.default as unknown as ToyData)
  return toyPromise
}
/** The precomputed Alice & Bob row for a toy run, only when it is the same circuit (same d, b, N and logical qubits). */
export function pickToy(t: ToyData, d: number, b: number, N: number, logicalQubits: number): ToyRow | null {
  return t.rows.find((r) => r.d === d && r.b === b && r.N === N && r.logical_qubits_prelayout === logicalQubits) ?? null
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
/** Enumeration cost fits for the Grover iteration count; ABLR21 is the default (brief Q3). */
export const M13_FITS = ['ABLR21', 'ABFKSW20', 'CheNgu12'] as const
export type M13Fit = typeof M13_FITS[number]

export interface M11Sel { scheme: string; level: number; sieve: Sieve; hashing: Hashing; qram: Qram }

/** The one row for a choice: paper-fit list size, D = round(beta - d4f) (the headline rules). */
export function pickM11(d: M11Data, s: M11Sel): M11Row {
  const rows = d.rows.filter((r) => r.scheme === s.scheme && r.level === s.level && r.sieve === s.sieve && r.hashing === s.hashing
    && r.qram_mode === s.qram && r.list_model === 'paper_fit' && r.d_rule.startsWith('D = round'))
  if (rows.length !== 1) throw new Error(`expected one M11 row, found ${rows.length} for ${JSON.stringify(s)}`)
  return rows[0]
}

/** The one headline row (base precision, seed 0) for a parameter set and an enumeration fit. */
export function pickM13(d: M13Data, paramSet: string, fit: string): M13Row {
  const rows = d.rows.filter((r) => r.headline === 'yes' && r.param_set === paramSet && r.enumeration_fit === fit)
  if (rows.length !== 1) throw new Error(`expected one M13 row, found ${rows.length} for ${paramSet} ${fit}`)
  return rows[0]
}

/** Smallest and largest runtime-per-step ratio of doubling w_x, over the 12 headline rows (the "about x30"). */
export function wxRatioRange(d: M13Data): { min: number; max: number } {
  const v = d.rows.filter((r) => r.headline === 'yes' && r.precision_x2_wx_ratio_runtime_per_iteration != null)
    .map((r) => r.precision_x2_wx_ratio_runtime_per_iteration as number)
  return { min: Math.min(...v), max: Math.max(...v) }
}

/** The 12 parameter set names, in the order of the scheme and level choice. */
export function paramSetOf(d: M11Data, scheme: string, level: number): string {
  const r = d.rows.find((x) => x.scheme === scheme && x.level === level)
  if (!r) throw new Error(`no parameter set for ${scheme} level ${level}`)
  return r.param_set
}

/** Any column of a row. A column with one value in every row is stored once, under `constants`. */
export function cell(d: Encoded, row: { [col: string]: unknown }, col: string): unknown {
  return col in d.constants ? d.constants[col] : row[col]
}

/** A text column of a row, undoing the JSON encoding (constants, interned text, split inputs). */
export function text(d: Encoded, row: { inputs: number[]; [col: string]: unknown }, col: string): string {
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
/** log2 seconds from log10 years. */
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

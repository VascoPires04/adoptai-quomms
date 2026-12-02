# On Alice & Bob's roadmap: M10, M11 and M12

[Overview](../README.md) · [Sieve search](sieve-search.md) · [Enumeration search](enumeration-search.md) ·
**Hardware** · [ML-KEM](mlkem.md) · [Running](running.md) · [Corrections](corrections.md)

M1 to M9 count gates. These three experiments ask one question: could a machine on Alice & Bob's published
roadmap run the search? Each one feeds logical counts (qubits, CX, Toffoli) to Alice & Bob's
[`anb-estimator`](https://github.com/Alice-Bob-SW/anb-estimator) 0.4.0, which returns the physical qubits and
runtime of a cat-qubit machine with repetition codes and magic-state factories.

| Experiment | What it puts on the roadmap | Scale | Label |
|---|---|---|---|
| **M10** | the enumeration search, every measured non-trivial instance (M8 and M9 counts) | toy, d = 28 to 56 | estimated, from measured inputs |
| **M12** | the sieve search: one partner search under five memory models (M4's grid) | toy, N = 2^3 to 2^40 | estimated, from closed-form counts |
| **M11** | Doriguello et al.'s Grover sieves, one iteration | ML-KEM, AFS-MLKEM, Maul and FrodoKEM block sizes | estimated |

**The roadmap** (copied from [alice-bob.com/roadmap](https://alice-bob.com/roadmap/), accessed 2026-12-02):

| Generation | Year | Logical qubits | Physical qubits |
|---|---|---|---|
| Helium | 2026 | — (prototype) | 18 |
| Lithium | 2027 | 4 | 48 |
| Beryllium | 2028 | 6 | 400 |
| Carbon | 2030 | 200 | 3,600 |
| Oxygen | 2032 | 1,024 | 40,000 |
| Neon | 2034 | 2,048 | 89,600 |

**The fit rule** (all three): a search fits a generation when its logical qubits are at most the generation's,
and anb finds an estimate within the generation's physical qubits.

**Limits common to all three.**
- **A resource comparison, not a date.** The fit does not claim that a machine will exist on that date.
- **Hardware model.** anb models repetition-code cat qubits, while Carbon to Neon list LDPC codes, so the
  physical comparison is indicative; the logical one is the binding constraint for every priced model.
- **anb is tuned for Shor-like circuits.** It prices one-qubit gates at zero, does not use the roadmap's
  logical error rates or clock values as constraints, and knows nothing of a search's success probability
  beyond the error budget.
- **The logical comparison is pre-layout.** anb adds routing patches (about 1.5× the circuit qubits) before it
  computes physical qubits, so the physical estimate already includes them. If the roadmap's logical count is
  meant to include routing, the logical fit is stricter, not looser.
- **anb's own limits** (64-bit counts, panics) are reported as "anb cannot cost the search", never as a fit.

`anb-estimator` is not in the main Docker image: its wheel is CPython 3.11, so all three run from a separate
environment, `.venv-anb` ([running.md](running.md#alice--bob-estimator-m10-m11-m12)).

## M10: the enumeration search on the roadmap

M10 takes the measured M8/M9 logical counts of the 30 non-trivial BKZ-20 instances (d = 28 to 56). The
estimator takes pre-layout `(qubits, CX, Toffoli)` counts, so the mapping is direct.

**Roadmap fit, default error budget 1/3:** 0 of 30 instances fit any generation up to Oxygen; **2 of 30** fit
Neon (the two at d = 28).

- **The first machine that fits any measured instance is Neon (2034).** It fits only the two d = 28 instances
  (1,680 and 1,734 logical, 68,453 and 70,640 physical qubits). The d = 36 instance misses on both counts
  (2,228 logical, 104,023 physical), and so does every larger one.
- **At a stricter 1 % total error budget the same two instances fit Neon;** at 0.1 % one of them does
  (d28_s3_b20). The fit is therefore not an artefact of the estimator's generous default error budget.
- **The median d = 56 instance needs 158,458 physical qubits** (1.8× Neon) and 3,389 logical qubits
  (1.65× Neon); the d = 56 searches take 1.6 to 12.9 hours under the estimator's cycle model.
- **Gate set.** The tag circuit uses only `X, Z, H, CX, CCX` (plus measurements), all in the estimator's
  supported set. Pricing every one-qubit gate as a CX (`oneq_as_cx`) changes the physical-qubit count by under
  0.1 % on 29 of the 30 instances; on d40_s4_b20 it pushes the code distance from 11 to 13 (+14.7 %). The
  runtime grows by at most 21 % (median 1.9 %). `--check-gates` builds a d = 8 circuit and checks the gate set
  and the closed-form one-qubit count (13.2 % of the two-qubit count there; 1.8–5.4 % at d = 28–56).
- **No ML-KEM level.** The circuits use 5-bit coefficients and centres sized for d ≤ 56, so no fit through
  them says anything about ML-KEM block sizes ([corrections.md](corrections.md#4-extrapolations-of-the-enumeration-circuits-to-ml-kem-withdrawn)).
- The 104 M8 circuits are in `m8_tag_resources.csv`; M10 estimates only the 30 non-trivial ones, since the
  others need no search.

Review notes: [`docs/anb/m10-review-notes.md`](../../docs/anb/m10-review-notes.md).

## M12: the sieve search on the roadmap

M12 takes M4's search (one partner, M = 1, d = 8 and 64, N = 2^3 to 2^40) under M4's four memory models plus
the bucket-brigade QRAM of M11. For each, it asks anb what one Grover search needs and which generation fits
it. It also sets M11's rows against the same roadmap. The counts come from the closed forms in
`oracle_counts.py`.

How the memory models enter the estimator, which takes only (logical qubits, CX, Toffoli):
- **naive, unary and select-swap QROM** and the **bucket-brigade QRAM** are circuits. Their Toffolis, CX and
  extra qubits are added to the oracle's (select-swap: (k − 1)m qubits; bucket brigade: 2N − 1 qubits,
  Lemma 9).
- **QRAM at unit cost** is an assumption, not a circuit. Its lookup adds nothing, and the list (N·m bits,
  m = d·b + W) must then sit in a QRAM outside the machine, which no roadmap generation lists. Every fit of
  this model carries that condition (column `fit_condition`).

**Roadmap fit, error budget 1/3 for the whole search (largest N that fits; d = 8, b = 5 / d = 64, b = 8):**

| Memory model | Carbon 2030 | Oxygen 2032 | Neon 2034 | Why the next N does not fit |
|---|---|---|---|---|
| naive QROM (M3 circuits) | 2^10 / none | 2^23 / 2^23 | 2^23 / 2^23 | anb cannot cost the search |
| unary-iteration QROM | 2^12 / none | 2^27 / 2^27 | 2^27 / 2^27 | anb cannot cost the search |
| select-swap QROM | 2^6 / none | 2^14 / 2^10 | 2^16 / 2^12 | logical qubits |
| bucket-brigade QRAM, priced | 2^4 / none | 2^8 / 2^7 | 2^9 / 2^9 | logical qubits |
| QRAM at unit cost | 2^15 / none | 2^40 / 2^40 | 2^40 / 2^40 | end of the grid; **only with the list outside the machine** |

- **Only unit-cost QRAM fits at every N, and only because the list is not on the machine.** At d = 64 the
  search needs 598 logical qubits at N = 2^20 and 638 at 2^40. The list it reads is 5.6·10^8 bits (70 MB) at
  2^20 and 5.9·10^14 bits (73 TB) at 2^40. That is the assumption behind every quantum column of M5. Even
  then, one search at N = 2^40 takes 2,145 hours (89 days) under anb's cycle model.
- **Once the memory is priced, qubits or time run out.**
  - On Oxygen and Neon, the bucket brigade and select-swap stop at N = 2^7 to 2^16 on logical qubits. At
    N = 2^20 they need 2.1 million logical qubits (bucket brigade) and 17,183 (select-swap, d = 64).
  - Naive and unary QROM keep the circuit narrow (about 600 logical qubits at d = 64), but their Toffolis
    grow as N^1.5. Past N = 2^23 (naive) and 2^27 (unary) anb cannot cost the search at all.
  - Long before that the time is out of reach: at N = 2^20 and d = 64, unary QROM takes 2,394 hours, against
    1.6 hours with unit-cost QRAM.
- **anb prices the CX gates that M4 left out, and they set the runtime.** The lookup writes about N·m/2 data
  CNOTs, which outnumber the Toffolis 2^5 to 2^11 times at N = 2^20. Select-swap needs 18 (d = 64) to 100
  (d = 8) times fewer Toffolis than unary QROM there, but it halves only the CX count, and it runs only 2.0 to
  2.4 times faster (d = 64: 1,177 against 2,394 hours). This is the linear cost that M4 says a Clifford-aware
  metric would add back.
- **Stricter error budgets narrow the QROM ranges** (`m12_anb_budget.csv`): on Neon, unary QROM fits up to
  2^24 at 10^-2 and 2^21 at 10^-3. At d = 64, unit-cost QRAM still fits Neon up to 2^40 at 10^-2 and 2^35 at
  10^-3.
- **M11's rows fit no generation** (`m12_anb_m11_roadmap.csv`).
  - None of the 144 headline rows (ML-KEM, AFS-MLKEM, Maul, FrodoKEM) fits.
  - With QRAM at unit cost, one Grover iteration needs 320 to 1,796 times Neon's 2,048 logical qubits, and
    428 to 2,647 times its 89,600 physical qubits. The physical figure is per iteration, a lower bound. For
    ML-KEM-512: NVSieve 386 and 517 times, GaussSieve 767 and 1,025 times. FrodoKEM, with the largest block
    sizes, has the largest rows: 465 to 1,796 and 622 to 2,647 times.
  - Replacing the free QRAM by a unary QROM does not rescue any row, even without counting its data CNOTs: anb
    can cost none of the 72 rows (2^35.4 to 2^206.7 Toffolis per iteration).

**What M12 does not show.**
- **Scope:** one partner search, that is one step of one sieve call, at toy sizes. It is not a sieve, not BKZ
  and not an attack. M10 fits a whole toy SVP solve, so its table and M12's do not compare row by row.
- **CX counts are estimated** (`oracle_counts.cx_formula`, 0.82 to 1.05 times the M3 circuits). Toffolis and
  qubits are exact on M3.
- **Grover:** one run of k iterations with M known, as M4 and M10.
- **No classical time** to compare with: M12 adds error correction and a clock for the quantum side only.

## M11: Doriguello's quantum sieves on cat qubits

M11 takes the Grover sieves of Doriguello et al. (2024/1692): NVSieve and GaussSieve loop 1, plain and with
angular LSH and spherical LSH. It computes their logical counts (qubits, CX, Toffoli) at the sieve dimension of
each scheme and level, then asks anb for the cat-qubit physical qubits and runtime of one Grover iteration.
Code: `m11_anb_sieve.py` and `model/doriguello_hashing.py`. Decisions:
[`docs/anb/sieve-on-cat-qubits-plan.md`](../../docs/anb/sieve-on-cat-qubits-plan.md), "Decisions (2026-12-02)".
Whether the rows fit the roadmap is in M12 above: none does.

**Scope.** One sieve call in dimension D: one Grover search (maximum list, M = 1, as the paper's Tables 3 and
4) and one Grover iteration. Not the whole sieve and not the BKZ tour. Classical hashing is not costed, as in
the paper. M11 reports physical qubits and runtime per iteration and no net bits; net bits stay in Part B of
`model/` ([mlkem.md](mlkem.md#model-part-a-and-part-b)).

**Method notes.** Each choice is recorded in the CSVs and `.meta.json` files; the reasons are in the plan.
- **Block sizes.** β is the primal Core-SVP block size (security-estimates 75c2694; `dake_estimator` `Maul.py`
  883bf0f for Maul) and D = round(β − d4f(β)) (Ducas 2018), with D = β as a sensitivity. FrodoKEM rows also
  cover eFrodoKEM. The dual block size, within a few dimensions, is information only (`beta_dual`); the dual
  attack's extra steps are not costed.
- **List size.** The paper fit (Sec 8.2) and the heuristic (4/3)^(D/2). The paper states no fit range; we
  assume D ≤ 71, the range of its Appendix A runs, and flag every row above it `extrapolated = yes`.
- **CX (estimated).** The paper gives no full CX count. M11 counts the CNOTs it gives (Gauss extra CNOTs,
  multiplier copies, Lemma 9 QRAM blocks) and adds 5κ − 3 CX forward and 5κ − 3 inverse per adder and per
  comparator, counted from Gidney 2018 Fig 4(b), plus (κ − 1)(5κ − 6) CX per multiplier for its internal adders
  (all assumed: Gidney prints no CX count). Diffusion and hashing add 0 CX. The multiplier term is about 65 % of
  the CX in the headline rows, and CX drives the serial runtime, so a
  sensitivity sets it to 0 (`*_no_mult_adders`). A band of ×0.5 and ×2 on all CX is assumed.
- **QRAM.** "priced" is the bucket brigade of Lemma 9; "unit" zeroes the whole QRAM brace (Sec 8.3), and qubit
  counts then exclude the QRAM memory. With priced QRAM every headline row exceeds 2^64 or makes anb fail, so
  its physical cost is `unknown`; only a few LSF sensitivity rows at level 1 fit.
- **Qubits and time.** The paper's tables print twice the register count (layout factor 2), so anb, which adds
  its own layout, gets half; both columns are in the CSV and checked at D = 400 (`m11_d400_check.csv`). anb runs
  gates serially, unlike the paper's reaction-depth model, hence the name `serial_runtime_anb`.
- **Lower bound.** The error budget is 10^-3 per iteration (assumed), so iteration runtime × iterations is a
  lower bound on one search's serial anb runtime, not on attack time. Splitting 10^-3 over all iterations makes
  anb fail on 766 of 768 rows (it finds no code for logical error rates of about 10^-24 to 10^-31), so there is
  no whole-search estimate.
- **LSF rows** are sensitivity only. α = 0.5134 is back-solved from the paper's t at D = 400; the paper's own
  formula then gives 0.316 times its printed |C| (an inconsistency in the paper), so the D = 400 rows use the
  printed |C| and the others the formula, with α held constant (assumed).

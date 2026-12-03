# Quantum toys: the sieve search and the enumeration search

> This file covers two Grover searches for short lattice vectors. The **sieve search** (M1 to M5) reads its
> candidates from a stored list, so it needs quantum memory (QRAM). The **enumeration search** (M6 to M9)
> computes its candidates inside the circuit and needs none.

> **Enumeration search (M6 to M9, [below](#enumeration-search-m6-to-m9-grover-over-computed-candidates-no-qram)): a quantum search that needs no
> QRAM.** The algorithm is Ludwig's quantum search reduction (ISAAC 2003; PhD thesis, 2005) over Aono–Nguyen
> discrete-pruning cells, with non-uniform weights on the tags; what we add is the concrete circuit. It
> replaces the stored list with candidates the circuit computes, so its gain over the same classical search
> keeps growing (up to 9.6 bits on toy instances, estimated from measured gate counts) instead of hitting
> M4's QROM ceiling. It is verified exactly, and its full Grover run finds vectors with ‖v‖ ≤ 1.05·GH (the
> SVP-challenge bound) on non-trivial lattices up to d = 48. Against the best classical enumeration measured
> at toy scale it breaks even at best (median 0.0 bits under M4's known-P convention, 2.0 bits behind with P
> unknown), and it does not threaten ML-KEM.

# Sieve search (M1 to M5): Grover over a stored list, which needs QRAM

**In short:**
- **The oracle is exact (measured).** Every basis input of 160 circuits built from real sieve searches
  gets the right phase and leaves every work register clean. The full Grover circuit then behaves as
  ideal Grover. Rounding coordinates to b bits changes which entries count as partners, and those errors
  carry straight into the search.
- **The cost of a memory lookup decides the result (estimated).** If one lookup costs about N Toffolis,
  quantum search is cheaper only for a bounded range of N. With select-swap QROM it is cheaper by a
  constant factor, paid for with extra qubits. Only with QRAM at unit cost does the gain keep growing as √N.
- **The published quantum gains for ML-KEM assume QRAM at unit cost (sourced).** That is true of every
  quantum model in M5: ADPS16 core-SVP (through Laarhoven's quantum sieve), ChaLoy21 and the AGPS20-based
  models (Kyber, MATZOV). Their quantum figures all fall under M4's most optimistic memory model.

This is the optional toy circuit the mentors agreed to. It illustrates one step of a lattice sieve,
the partner search, which is the step that Grover-based quantum sieves speed up (Laarhoven, Mosca,
van de Pol 2015; AGPS20; Doriguello et al. 2024). Quantum-walk sieves (Chailloux–Loyer 2021, Part A
of `model/`) restructure the search differently and are not modelled here. It compares the expected
speed-up with what it costs in quantum resources. **It is not an attack and must not be extrapolated to ML-KEM:** the ML-KEM
figures come from the lattice-estimator's published cost models (M5).

Every result is labelled **measured**, **sourced** or **estimated**, as in the rest of the repository.

## Where this sits in the attack

The primal attack on ML-KEM runs BKZ with block size β ≈ 406 (ML-KEM-512). BKZ calls an SVP oracle,
a sieve, in dimension about β. The sieve keeps a list of about 2^(0.2075 β) vectors and spends its
time on one search: for a vector v, find a list vector w with ‖v − w‖ < ‖v‖ or ‖v + w‖ < ‖v‖, that is,
2 |⟨v, w⟩| > ‖w‖². Grover search does this search with about √(N/M) oracle calls instead of N/M checks,
where N is the number of candidates and M the number of partners among them. This experiment builds
that oracle as a circuit.

## The circuit (`oracle.py`)

v is classical and is written into the circuit as constants. The list of N vectors with b-bit
signed coordinates is classical data, read through a QROM. One oracle call:

1. QROM load: |i⟩ → |i⟩|wᵢ⟩|‖wᵢ‖²⟩. The norm is stored with the vector, as sieves do. The predicate's
   answer is **not** precomputed.
2. Compute acc = ‖w‖² − 2⟨v,w⟩ with controlled constant additions, one per bit of w, then Z on the sign
   bit. This flips the phase when ‖v − w‖ < ‖v‖.
3. Compute acc = ‖w‖² + 2⟨v,w⟩, then Z on the sign bit. This flips the phase when ‖v + w‖ < ‖v‖. The two
   tests cannot both be true.
4. Uncompute the arithmetic and the QROM.

Gates used: X, CX, Toffoli, H, Z. Each Toffoli count is therefore read directly off the circuit.

Simplifications compared with an optimised circuit, which make the gate counts higher than they
could be:
- a naive QROM, with two n-controlled gates per entry. Unary iteration (Babbush et al. 2018) needs
  N − 1 Toffolis per lookup, and select-swap QROM (Berry et al. 2019) about 2√(N m) for m output bits,
  paid for with extra qubits. M4 uses all three;
- Cuccaro ripple-carry adders, one W-bit adder per bit of w;
- multi-controlled gates built as Toffoli V-chains with clean ancillas.

Line this up with the circuit of Doriguello et al. (eprint 2024/1692, modelled in `model/doriguello.py`)
before quoting gate counts as representative of the state of the art. See "Relation to the literature (sieve search)"
below for how the two circuits differ.

Where the data comes from (`lattice_toy.py`, `instances.py`):
- a Gauss sieve in numpy runs on random q-ary lattices of dimension d;
- every time it searches its list for a partner, the experiment can take N random list vectors as the
  bucket (the candidates an LSF-style sieve would hand to the search);
- coordinates are rounded to b bits for the circuit.

## Experiments

Run each one from the repository root, inside the container (`docker run --rm -it -v "$PWD":/work adoptai-quomms`).

| Script | What it does | Label | Output in `results/quantum/` |
|---|---|---|---|
| `qpython -m quantum.m1_oracle_check` | Simulates the oracle exactly on every basis input; checks the phase and that every work register returns to 0. Also measures how often rounding to b bits changes the partner answer. | measured | `m1_oracle_check.csv`, `m1_quantisation.csv` |
| `qpython -m quantum.m2_grover` | Full Grover circuit on real sieve search problems with M = 0, 1, 2, …; exact Aer matrix-product-state simulation; success probability after every iteration, compared with sin²((2k+1)θ). About 10 minutes. | measured | `m2_grover.csv`, `m2_grover.png` |
| `qpython -m quantum.m3_resources` | Builds the circuits for N up to 2^10, d up to 32, b ∈ {4, 5, 8} without simulating them; reads off qubits, Toffolis, CX, depth and Toffoli depth, split into QROM, arithmetic and diffusion. Checks the closed form `oracle.formula`. | measured | `m3_resources.csv`, `m3_resources.png` |
| `qpython -m quantum.m4_compare` | Cost of one search with M = 1, classical vs quantum, in Toffoli/AND gates, under four memory models (naive QROM, unary-iteration QROM, select-swap QROM, QRAM at unit cost), for N up to 2^40. | estimated (built on M3) | `m4_compare.csv`, `m4_crossovers.csv`, `m4_compare.png` |
| `sage estimator/quantum_sieve_models.sage` | Primal uSVP on ML-KEM-512/768/1024 under classical and quantum versions of the published sieving cost models. | sourced | `m5_estimator_quantum.csv` |
| `.venv-anb/bin/python -m quantum.m12_anb_partner_search` | M4's search under five memory models on Alice & Bob's cat-qubit estimator, tested against the 2026–2034 roadmap; also sets M11's rows (ML-KEM, AFS-MLKEM, Maul, FrodoKEM) against the roadmap. Needs `anb-estimator` and its submodule, as M11 (see below). | estimated (anb, from the closed-form counts; roadmap sourced) | `m12_anb_searches.csv`, `m12_anb_roadmap.csv`, `m12_anb_budget.csv`, `m12_anb_m11_roadmap.csv` (each with a `.meta.json`), `m12_anb_roadmap.png` |

Why the simulation can go past 30 qubits: apart from the index register, every gate permutes basis
states, so the state never has more than N branches with a non-zero amplitude. Aer's
matrix-product-state method then simulates it exactly. The circuit is not transpiled, because Aer's
63-qubit limit is only checked at transpilation and Aer runs X/CX/CCX/H/Z directly.

## Results

All runs used the Docker image (Qiskit 2.6.2, Qiskit Aer 0.18.4, lattice-estimator at the pinned
commit 7d59f86).

**M1: the oracle is exact (measured).** 160 circuits built from real sieve search problems
(d = 8 to 16, N = 4 to 16, b = 3 to 6). All 1664 basis inputs were checked, with 0 phase errors and
0 work registers left dirty. Rounding to b bits changes the partner answer on 12 to 15 % of entries
at b = 3, 1 to 7 % at b = 4, 0 to 2 % at b = 5 and at most 0.1 % at b = 6 (`m1_quantisation.csv`).

**M2: the circuit behaves as ideal Grover (measured).** Setting A (d = 8, b = 5, N = 8) uses 74 qubits
and setting B (d = 12, b = 5, N = 16) uses 98. Over M = 0 to 8 and every iteration count, the
simulated success probability equals sin²((2k+1)θ) to within 10⁻⁶, which is the rounding of the CSV.
In one setting B instance, rounding marked 8 entries where the exact data has 7 partners: the
circuit then finds a true partner with probability 0.44 instead of 0.50. Rounding errors carry
straight through to the search. At these sizes Grover gains nothing: with N = 16 and M = 1, three
iterations (three oracle calls) reach 0.96, against 8.5 expected classical checks.

**M3: where the gates go (measured).** Loading the list (QROM) grows linearly with N. The arithmetic
grows with d·b·W and does not depend on N. With b = 5, QROM dominates from N ≈ 2^5 (d = 2), and from
between 2^8 and 2^9 (d = 32). Qubit count grows with d·b and barely with N: 74 qubits for setting A, about 210
for d = 32, b = 5. The closed form `oracle.formula` matches all 135 built circuits exactly.

**M4: classical vs quantum for one search, M = 1 (estimated).** Gate counts only, optimistic for the
quantum side (`m4_crossovers.csv`):

| d, b | Memory model | Quantum cheaper for | Best gain |
|---|---|---|---|
| 8, 5 | naive QROM | N = 2^5 to 2^6 | 0.0 bits |
| 8, 5 | unary-iteration QROM | N = 2^5 to 2^16 | 2.1 bits (N = 2^11) |
| 8, 5 | select-swap QROM | N ≥ 2^5 | levels off at about 5.4 bits (7·10^6 extra qubits at 2^40) |
| 8, 5 | QRAM at unit cost | N ≥ 2^5 | grows as √N (17.7 bits at 2^40) |
| 64, 8 | naive QROM | N = 2^5 to 2^14 | 1.8 bits (N = 2^9) |
| 64, 8 | unary-iteration QROM | N = 2^5 to 2^25 | 4.3 bits (N = 2^15) |
| 64, 8 | select-swap QROM | N ≥ 2^5 | levels off at about 8.2 bits, best 8.3 at 2^39 (1.8·10^7 extra qubits at 2^40) |
| 64, 8 | QRAM at unit cost | N ≥ 2^5 | grows as √N (17.8 bits at 2^40) |

The answer depends on how the lookup is costed:
- **Lookups with about N Toffolis per call** (naive and unary-iteration QROM, and the bucket-brigade
  QRAM priced by Doriguello et al.): quantum is cheaper only in a bounded window of N.
- **Select-swap QROM**: the lookup costs about 2√(N m) Toffolis. Quantum then stays cheaper for every
  N on the grid, but only by a constant factor, because lookup and classical scan both grow
  linearly over the √N iterations. It pays for this with (k − 1)m extra qubits, about √(N m), and with
  about N m data CNOTs that a Toffoli count ignores. A metric that prices Clifford gates, such as
  Doriguello's active volume, would add that linear cost back.
- **QRAM at unit cost**: only here does the advantage keep growing as √N.

So "bounded window" holds only for a Toffoli count with linear-cost lookups. It is not a general result.

**M5: what the published models give for ML-KEM (sourced).** Primal uSVP, `m5_estimator_quantum.csv`.
Bits saved by the quantum version of each model:

| | β | ADPS16 core-SVP | ChaLoy21 | Kyber/AGPS20: naive / gates / T / depth×width | MATZOV/AGPS20: naive / gates / T / depth×width |
|---|---|---|---|---|---|
| ML-KEM-512 | 406 | 11.0 | 14.2 | 18.6 / 9.7 / 10.7 / 7.6 | 16.5 / 7.8 / 8.8 / 5.8 |
| ML-KEM-768 | 624 | 16.8 | 21.8 | 25.0 / 15.7 / 16.7 / 13.6 | 23.3 / 14.0 / 15.0 / 11.9 |
| ML-KEM-1024 | 874 | 23.6 | 30.6 | 32.4 / 22.7 / 23.6 / 20.5 | 31.0 / 21.1 / 22.1 / 18.9 |

The ChaLoy21 gain is taken against ADPS16 classical. These are gains under each model's own
assumptions, not a measured speed-up. All four AGPS20 quantum metrics allow "unit cost table lookups
in the form of qRAM" (AGPS20 Sec 2.1, p.4), and the authors call a unit-cost qRAM gate "a powerful, and
potentially unrealistic, resource" (Sec 7.1, p.26). So the Kyber and MATZOV quantum columns belong to
M4's most optimistic memory model, QRAM at unit cost. ChaLoy21 also assumes QRAM at unit cost (see
`results/quantum_band_limits.md`). ADPS16's quantum exponent 2^(0.265β) is the Grover speed-up of
sieving "shown [54, 56]", that is, Laarhoven's PhD thesis and Laarhoven, Mosca, van de Pol 2015 (ADPS16,
USENIX Security 2016, Sec 6, p.8). ADPS16 do not discuss quantum memory. Chailloux and Loyer place that
result in the model "where QRAM operations can be done efficiently. Notice that Laarhoven's result is
in this model" (arXiv 2105.05608v1, Sec 1, p.3), with QRAM "constructed efficiently, typically in time
O(d + log(N))" (Sec 2.2, p.5). So every quantum column of M5 belongs to M4's most optimistic memory
model, QRAM at unit cost, ADPS16 included. M4 shows that this one assumption decides whether the gain
keeps growing with N.

### M12: the sieve search on the Alice & Bob roadmap (estimated)

M4 counts gates. Two experiments put the same question on hardware, with Alice & Bob's
cat-qubit estimator (`anb-estimator` 0.4.0, as M10 for the enumeration search), and they answer it at two scales:

- **At ML-KEM sizes: M11** ([below, in the enumeration search's results](#m11-doriguello-quantum-sieving-on-cat-qubits-estimated)).
  It prices the Grover sieves of Doriguello et al. (2024/1692) at the block sizes of ML-KEM,
  AFS-MLKEM, Maul and FrodoKEM, with QRAM priced (bucket brigade) and at unit cost. M11 does not use the
  sieve search circuit.
- **On the sieve search circuit, at toy sizes: M12.** It takes M4's search (one partner, M = 1, d = 8 and
  64, N = 2^3 to 2^40) under M4's four memory models plus the bucket-brigade QRAM of M11. For each, it asks
  anb what one Grover search needs, and which roadmap generation fits it, by M10's rule: logical
  qubits within the generation's, physical qubits within the generation's under anb. It also sets
  M11's rows against the same roadmap.

How the memory models enter the estimator, which takes only (logical qubits, CX, Toffoli):
- **naive, unary and select-swap QROM** and the **bucket-brigade QRAM** are circuits. Their
  Toffolis, CX and extra qubits are added to the oracle's (select-swap: (k − 1)m qubits; bucket
  brigade: 2N − 1 qubits, Lemma 9).
- **QRAM at unit cost** is an assumption, not a circuit. Its lookup adds nothing, and the list
  (N·m bits, m = d·b + W) must then sit in a QRAM outside the machine, which no roadmap generation
  lists. Every fit of this model carries that condition (column `fit_condition`).

**Roadmap fit, error budget 1/3 for the whole search (largest N that fits; d = 8, b = 5 / d = 64, b = 8):**

| Memory model | Carbon 2030 | Oxygen 2032 | Neon 2034 | Why the next N does not fit |
|---|---|---|---|---|
| naive QROM (M3 circuits) | 2^10 / none | 2^23 / 2^23 | 2^23 / 2^23 | anb cannot cost the search |
| unary-iteration QROM | 2^12 / none | 2^27 / 2^27 | 2^27 / 2^27 | anb cannot cost the search |
| select-swap QROM | 2^6 / none | 2^14 / 2^10 | 2^16 / 2^12 | logical qubits |
| bucket-brigade QRAM, priced | 2^4 / none | 2^8 / 2^7 | 2^9 / 2^9 | logical qubits |
| QRAM at unit cost | 2^15 / none | 2^40 / 2^40 | 2^40 / 2^40 | end of the grid; **only with the list outside the machine** |

- **Only unit-cost QRAM fits at every N, and only because the list is not on the machine.** At
  d = 64 the search needs 598 logical qubits at N = 2^20 and 638 at 2^40. The list it reads is
  5.6·10^8 bits (70 MB) at 2^20 and 5.9·10^14 bits (73 TB) at 2^40. That is the assumption behind
  every quantum column of M5. Even then, one search at N = 2^40 takes 2,145 hours (89 days) under
  anb's cycle model.
- **Once the memory is priced, qubits or time run out.**
  - On Oxygen and Neon, the bucket brigade and select-swap stop at N = 2^7 to 2^16 on logical
    qubits. At N = 2^20 they need 2.1 million logical qubits (bucket brigade) and 17,183
    (select-swap, d = 64).
  - Naive and unary QROM keep the circuit narrow (about 600 logical qubits at d = 64), but their
    Toffolis grow as N^1.5. Past N = 2^23 (naive) and 2^27 (unary) anb cannot cost the search at all.
  - Long before that the time is out of reach: at N = 2^20 and d = 64, unary QROM takes 2,394 hours,
    against 1.6 hours with unit-cost QRAM.
- **anb prices the CX gates that M4 left out, and they set the runtime.** The lookup writes about
  N·m/2 data CNOTs, which outnumber the Toffolis 2^5 to 2^11 times at N = 2^20. Select-swap
  needs 18 (d = 64) to 100 (d = 8) times fewer Toffolis than unary QROM there, but it halves only the
  CX count, and it runs only 2.0 to 2.4 times faster (d = 64: 1,177 against 2,394 hours). This is
  the linear cost that M4 says a Clifford-aware metric would add back.
- **Stricter error budgets narrow the QROM ranges** (`m12_anb_budget.csv`): on Neon, unary QROM fits
  up to 2^24 at 10^-2 and 2^21 at 10^-3. At d = 64, unit-cost QRAM still fits Neon up to 2^40 at
  10^-2 and 2^35 at 10^-3.
- **M11's rows fit no generation** (`m12_anb_m11_roadmap.csv`).
  - None of the 144 headline rows (ML-KEM, AFS-MLKEM, Maul, FrodoKEM) fits.
  - With QRAM at unit cost, one Grover iteration needs 320 to 1,796 times Neon's 2,048 logical
    qubits, and 428 to 2,647 times its 89,600 physical qubits. The physical figure is per
    iteration, a lower bound. For ML-KEM-512: NVSieve 386 and 517 times, GaussSieve 767 and 1,025
    times. FrodoKEM, with the largest block sizes, has the largest rows: 465 to 1,796 and 622 to
    2,647 times.
  - Replacing the free QRAM by a unary QROM does not rescue any row, even without counting its data
    CNOTs: anb can cost none of the 72 rows (2^35.4 to 2^206.7 Toffolis per iteration).

**What M12 does not show.**
- **Scope:** one partner search, that is one step of one sieve call, at toy sizes. It is not a
  sieve, not BKZ and not an attack. M10 fits a whole toy SVP solve, so its table and M12's do not
  compare row by row.
- **CX counts are estimated** (`oracle_counts.cx_formula`, 0.82 to 1.05 times the M3 circuits).
  Toffolis and qubits are exact on M3.
- **Grover:** one run of k iterations with M known, as M4 and M10.
- **Hardware model:** anb models repetition-code cat qubits, while Carbon to Neon list LDPC codes.
  So the physical comparison is indicative, and the logical one is the binding constraint for
  every priced model.
- **anb's own limits** (u64 counts, panics) are reported as "anb cannot cost the search", never as
  a fit. The guards are M11's.

`anb-estimator` runs from a Python 3.11 environment, as for M10 and M11:
`.venv-anb/bin/python -m quantum.m12_anb_partner_search`, with the submodule `external/anb-estimator`
initialised. The run refuses a dirty tree unless `--allow-dirty` is given, and every `.meta.json`
records the commit, the dirty flag, the wheel and the submodule versions and the input hashes. The
closed forms moved to `quantum/oracle_counts.py`, which needs no Qiskit; `oracle.py` and
`m4_compare.py` import them from there, and M4's outputs are unchanged.

## Relation to the literature (sieve search)

- **Laarhoven, Mosca, van de Pol 2015** (DCC, eprint 2014/907) put Grover search inside the partner
  search of sieves, which is the step this toy builds. Their exponents are asymptotic.
- **AGPS20** (Albrecht, Gheorghiu, Postlethwaite, Schanck, Asiacrypt 2020, eprint 2019/1161) is the
  closest prior circuit-level study, and M5's Kyber/MATZOV models come from it. Two differences from
  this toy:
  - Their Grover predicate is an XOR-and-popcount filter on short hashes (Sec 2.4 and Sec 4), because
    popcount "is significantly cheaper than an inner product" (p.8). This toy evaluates the exact
    inner-product test, like the plain sieves of Doriguello et al.
  - qRAM has unit cost in all their metrics (see M5).

  With the Gidney–Ekerå error-correction metric, they report a quantum gain of a factor 2^1.8 at
  d = 352, 2^7.1 at d = 544 and 2^14.4 at d = 824, against 2^9.5, 2^14.7 and 2^22.5 from the naive
  0.292d − 0.265d exponents (Sec 7.1, p.26).
- **Doriguello et al. 2024** (eprint 2024/1692) cost plain NVSieve and GaussSieve circuits with κ = 32-bit
  fixed-point arithmetic, a priced bucket-brigade QRAM (N − 2 Toffolis per access, Lemma 9 p.22), Grover
  with unknown M (Fact 7 p.21) and surface-code active volume. João's `model/doriguello.py` implements
  it. To line this toy up with it, the open differences are:
  - b-bit coordinates here, against κ = 32;
  - v folded into constant additions here, against general multipliers there;
  - known M = 1 here (M4), against Fact 7 there;
  - Toffoli counts here, against active volume there, which also prices the Clifford data writes of the
    lookup.
- **QROM costs.** Unary iteration is 4L − 4 T gates, L − 1 Toffolis, over L entries (Babbush et al. 2018,
  arXiv 1805.03662, Sec III). Clean select-swap ("QROAM") is ⌈N/k⌉ + m(k − 1) Toffolis to compute and
  ⌈N/k⌉ + k to uncompute, with (k − 1)m extra qubits (Berry et al. 2019, Quantum 3, 208, Sec 3.1 p.9;
  after Low, Kliuchnikov, Schaeffer 2018, arXiv 1812.00954).
- **Cho, Hhan, Kim, Lee, Shen 2024** (eprint 2024/1700) argue that, under reasonable assumptions, a
  quantum speed-up of lattice sieving requires QRAM. That agrees with M4: the gain that keeps growing
  with N appears only with QRAM at unit cost.

## What the sieve search does not show

- Any gain in time: these are gate counts, with no error correction, no clock speed, no depth limit
  (MAXDEPTH) and no parallelism. A logical Toffoli costs many orders of magnitude more than a classical
  AND, so M4 is optimistic for the quantum side. M12 adds error correction and a clock for the
  quantum side (cat qubits, anb-estimator), but no classical time to compare with.
- Searches with no partner. A Gauss sieve ends the reduction of every vector with a search that
  finds none (M = 0). Grover cannot stop early there, and Doriguello et al. pay about
  9.2√N·log₃(1/δ) queries for it (Fact 7 p.21). M4 only costs M = 1 with M known, which favours the
  quantum side.
- The cost of the rest of the sieve (sampling, bucketing, list updates) or of BKZ. Grover only
  replaces the partner search.
- That the toy settings say anything about ML-KEM directly. A toy LWE instance is not a small ML-KEM
  instance. The ML-KEM numbers are only those of M5.

---

# Enumeration search (M6 to M9): Grover over computed candidates, no QRAM

Called "tag search" in the code (`tags.py`, `tag_oracle.py`, `m6_tag_*.py` to `m9_tag_*.py`) and in the
dashboard.

**In short:**
- **Without QRAM, the gain over the same classical search keeps growing (estimated, from measured inputs).**
  - In M4, Grover inside a sieve gains at most 2.1 to 8.3 bits unless memory lookups are free, because every
    oracle call must read the list.
  - Here the candidates are *computed* instead. A register of random coins is decoded, inside the circuit, into
    a lattice vector: one cell of Aono–Nguyen discrete pruning. The only data are poly(d) constants taken from
    the reduced basis, so there is no list, no QRAM and no QROM over data.
  - **This is Ludwig's algorithm** (ISAAC 2003; PhD thesis, TU Darmstadt, 2005): Grover over an index that the
    circuit decodes, level by level, into a lattice vector near Babai's point. The changes here are
    non-uniform per-level weights on the tags (amplitude amplification with a non-uniform sampler, as in
    Göpfert, van Vredendaal and Wunderer 2017) and the SVP-challenge target. Ludwig's analysis is asymptotic;
    what the enumeration search adds is the concrete circuit, verified exactly, run in full and priced
    against measured classical runs. See "Why this avoids QRAM" and "Relation to the literature
    (enumeration search)".
  - Compared with the same sampler run classically (M4's like-for-like comparison), the gain grows by
    0.48 bits per bit of classical work, close to Grover's ideal 0.5.
  - It reaches 9.6 bits on the largest instances (1/P = 2^21.5), with at most 3,487 qubits in total. M4's best
    QROM gain is 8.3 bits and needs 1.8·10^7 extra qubits.
  - This is what any Grover search over a test computed by a circuit does, and the classical search it is
    compared with, random sampling of cells, is a weak one. On M4's axes the new points lie near M4's
    QRAM-at-unit-cost curve (a median 0.46 bits above it, within half a bit on 28 of 47 instances) because the
    cost per candidate has a similar quantum/classical ratio (about 3) in both problems, not because this is a
    QRAM-free sieve. The one point far below the curve (d44_s7_b20) is an instance where fixed-point false
    positives carry 54 times the mass of its single solution.
- **The circuit is exact and solves real instances (measured).**
  - Every checked input gets the right phase, every work qubit returns to 0, and the closed-form Toffoli count
    matches every built circuit (M6).
  - The full Grover run, simulated exactly gate by gate, finds a vector with ‖v‖ ≤ 1.05·GH with probability
    0.69 to 0.9999. This holds on six *non-trivial* q-ary lattices (q = 3329, d = 36 to 48, 1,976 to 2,617
    qubits), where no basis vector is short enough (M7).
  - **Corrected:** the first version kept coefficients in 5 bits with no range check. Coefficients beyond ±16
    wrapped, and on three instances (d = 52 and 56) the circuit marked vectors of 46 to 58·R. Guard bits now
    detect this (see "The circuit"). They add up to 19 % to the Toffolis per iteration at d = 56.
- **Against the best classical enumeration it breaks even at best (estimated, from measured inputs).**
  - The classical bar is the cheaper of re-randomised extreme pruning (fplll, run for real: 48 trees per
    instance, each re-randomisation priced at the enumeration nodes that its BKZ-20 re-reduction spends) and the
    full enumeration tree.
  - Under M4's known-P convention the median gain is 0.0 bits (−1.5 to +0.8 per dimension, d = 28 to 56); the
    quantum search is cheaper on 15 of 30 instances, by up to 1.3 bits. With P unknown it is 2.0 bits behind
    (−3.5 to −1.2 per dimension) and cheaper on none.
  - The median gain drifts down slowly (−0.05 bits per dimension from d = 36), so no crossover is in sight in
    this range.
  - **Corrected:** the first version reported 1.4 to 2.5 bits behind (known P) and 3.4 to 4.5 bits (unknown P).
    It priced each re-randomisation at 2^12 nodes, while the BKZ-20 re-reduction it ran spends 2^13.2 (d = 28)
    to 2^16.4 nodes (d = 56).
  - An earlier estimate of a crossover near d = 59 came from fplll's one-target pruning model. That model ignores
    that these instances have 1 to 12 solutions, so the estimate was withdrawn.
- **No threat to ML-KEM (sourced).** These circuits, sized for d ≤ 56, cannot be scaled to BKZ block sizes 406 to
  874, and the first version's extrapolation to them has been withdrawn. Bindel et al. (CRYPTO 2024) studied the
  stronger backtracking version of quantum enumeration under depth limits; see "ML-KEM" below.
- **Not on the Alice & Bob roadmap (estimated, M10).** On the published 2026–2034 generations only Neon (2034)
  fits any measured non-trivial instance: the two at d = 28, 2 of 30. From d = 36 up every instance needs more
  than Neon's 2,048 logical and 89,600 physical qubits under the anb model. M10 does not extrapolate to ML-KEM
  sizes, for the same reason as above.

## Why this avoids QRAM

M4 explains the bound: a Grover iteration over a stored list of N vectors must load an entry, and a
lookup costs about N Toffolis (QROM) or about √N with millions of extra qubits (select-swap). The
square-root saving is eaten by the lookup unless QRAM has unit cost. A search keeps its square-root
saving without QRAM only if each candidate is *generated* by a circuit of cost poly(d) instead of
being read from memory. Enumeration has this property: a candidate is a coefficient vector, and the
lattice vector, its norm and the test all follow from the basis. Laarhoven, Mosca and van de Pol
(PQCrypto 2013, Sec. 1.3.2) state the general rule: when the j-th element of a list "can be computed in
time polynomial in the length of j", then "look-up time is not an issue".

The search itself is Ludwig's.
- **ISAAC 2003 paper.** He runs Grover over Schnorr's random sampling (STACS 2003). His oracle decodes the
  Grover index into a lattice vector inside the circuit: his ENUM "mimics Schnorr's algorithm SA; only
  the random bits are replaced by the input index" (Sec. 4). Aono and Nguyen (EUROCRYPT 2017, Sec. 4.3)
  later showed that Schnorr's sampling is discrete pruning with tags in {0, 1} on the last u levels (with
  Babai's partition on the last coordinate, which is fixed to 1).
- **PhD thesis (TU Darmstadt, 2005, Ch. 4).** He runs the same quantum search over a wider set, V_{c,B}
  (Sec. 3.7.1).
  - Level j takes any of the c_j integers nearest its centre, with c_j chosen from the Gram–Schmidt
    profile and in practice a power of two.
  - His oracle (SamplePredicate, Alg. 11) decodes the index level by level, zig-zagging around the
    centre as ours does. It adds up ‖v‖² from the Gram–Schmidt coefficients without forming v.
  - In the language of discrete pruning, that is Grover over cells with tags 0 to c_j − 1 at each level.

This toy is therefore Ludwig's quantum search with two changes:
- the tags at each level are drawn with non-uniform, dyadic weights matched to a Gaussian (see "The
  idea"), where Ludwig's index digits are uniform;
- a different target: ‖v‖ ≤ 1.05·GH instead of his ‖v‖² ≤ γ·‖b₁‖².

Ludwig's analysis is asymptotic. He writes that "it is therefore pointless to try to compare the
O-constants" while no quantum computer exists (thesis, Sec. 4.3). What this toy adds is the concrete
circuit, verified exactly, run in full and priced against measured classical runs.

The stronger asymptotic result is Aono, Nguyen and Shen (ASIACRYPT 2018, eprint 2018/546): enumeration
with cylinder or discrete pruning gets a square-root speed-up through Montanaro's quantum backtracking
over the enumeration tree (for discrete pruning, over the tree of best cells, their Sec. 7), not through
Grover over sampled cells.

Being QRAM-free does not make it a QRAM-free quantum *sieve*. Like any Grover search over a predicate
that a circuit computes, its gain over the same classical search grows as a square root; that it lands
on M4's QRAM-at-unit-cost curve (Level 1) reflects a similar cost ratio per candidate in two different
problems (about 3 Toffolis per classical AND gate). Whether it helps depends on how it compares with the
best classical algorithm for the same task (Level 2).

## The idea (`tags.py`)

Rows b₀…b_{d−1} of the reduced basis, Gram–Schmidt norms r_i = ‖b_i*‖², coefficients μ.
- **Decoding a tag vector into a lattice vector.**
  - The centre at level i is c_i = −Σ_{j>i} μ_{j,i} x_j.
  - The decoding goes from level d−1 down to 0 and sets x_i = round(c_i) + s_i·ζ(t_i), with
    ζ(0, 1, 2, 3) = 0, +1, −1, +2 (the Schnorr–Euchner zig-zag) and s_i the side of c_i. So x_i is the
    (t_i + 1)-th integer closest to c_i.
  - Each tag vector t is one cell of Aono–Nguyen discrete pruning (EUROCRYPT 2017) and holds exactly one
    lattice vector v. Its squared norm is ‖v‖² = Σ r_i (x_i − c_i)².
  - This decoding is their Alg. 3 (cell enumeration for the natural partition), up to which side wins when
    c_i is exactly an integer. Their natural partition is also the encoding of Fukase and Kashiwabara.
- **Coins.**
  - Level i gets m_i ≤ 8 coin qubits and three thresholds, so a uniform coin register samples tags from a
    product distribution with dyadic probabilities.
  - The distribution comes from the GSO profile only, never from the solutions: each y_i = x_i − c_i is
    matched to a Gaussian of variance (0.85 R)²/(d r_i).
  - Levels where leaving Babai's choice is too expensive get no coins (t_i = 0). The number of coins grows
    from 30 at d = 8 to 162 at d = 56 (medians).
  - Grover over a uniform coin register that a circuit turns into a non-uniform sample is amplitude
    amplification with a non-uniform sampler. Göpfert, van Vredendaal and Wunderer (PQCrypto 2017,
    Sec. 4.1) build their quantum hybrid attack on LWE this way.
  - In their setting (one secret drawn from a known distribution), the best sampling distribution is not
    the secret's own: they reweight it in proportion to p^(2/3) (their Def. 2). The Gaussian matching here
    is a heuristic, and we have not tried their reweighting.
- **Search.**
  - Mark the coins whose vector is nonzero and has ‖v‖² ≤ R², with R = 1.05·GH (the SVP-challenge criterion).
  - If P is the probability that the sampler outputs such a vector, classical sampling needs 1/P decodes and
    Grover about √(1/P) oracle calls.

## The circuit (`tag_oracle.py`)

Gates used: X, CX, Toffoli, H and Z. One oracle call is forward, Z on the flag, and forward⁻¹:
1. **Tags:** compare each level's coins with constants (Toffoli carry chains).
2. **Centres, levels d−1 down to 0:**
   - Coefficients are 5-bit, x_i ∈ [−16, 15]. Each centre is a fixed-point register C_i of
     Wc = 10 + 5 + g bits: 10 fractional bits, plus 5 + g bits that end up holding x_i. The g guard bits
     (1 to 5 here, growing with d) are set per basis by `tags.guard_bits`.
   - The zig-zag offset s_i·ζ(t_i) is added into the top 5 + g bits.
   - The low 5 bits of x_i then index a lookup of the constants −x_i·round(2^10 μ_{i,j}) (unary iteration
     over 32 entries). These constants are added into every lower centre C_j with Cuccaro adders, which
     gives d(d−1)/2 additions per call.
3. **Norm:** at each level, look up (t_i, the position of c_i inside its unit interval), read from bits of C_i,
   in a table of r_i·y_i² in units of R²/2^12. Each table has at most 4·2^7 entries of constants. Add the
   result into an accumulator and compare it with 2^12.
4. **Range and flag:** x_i is in range if its top g + 1 bits are equal. The flag is (norm test) AND
   (some t_i ≥ 1) AND (every x_i in range).

**Why the range test.** The first version had no guard bits: a coefficient beyond [−16, 15] wrapped
around, and the norm test then scored a vector that the register did not hold. On d52_s0_b20,
d56_s6_b20 and d56_s7_b20 it marked coins that decode to vectors of 46 to 58·R, up to 10 % of the
marked mass, and M6 could not see it because the emulator wrapped the same way. `tags.guard_bits` takes
g from a bound on |c_i| given in-range coefficients above level i, so the first coefficient out of range
always fits in 5 + g bits and is detected. The fix is not free: the test itself is 0.3 % of the gates, but
every centre and every lookup slot gets g bits wider. At the median that adds 3 % (d = 8) to 19 % (d = 56) to
the Toffolis per iteration (0.25 bits at d = 56) and 40 to 504 qubits; per instance the range is 1.6 to 24 %
and 24 to 616 qubits.
`quantum/tests/test_tag_oracle.py` runs the circuit on every coin value of skewed bases that overflow,
and `m9_mass_check` confirms that no vector outside the list of solutions is marked.

Everything is computed in the circuit from the coins: no memory access depends on the search space.
The fixed-point norm test is not exact near the boundary. Over all instances, the listed vectors it wrongly
marks lie at most 0.77 % above R, and `m9_mass_check` finds no marked vector outside the list. It never marks
10 of the 459 listed solution pairs ±v, all at most 0.73 % below R. A final classical check rejects the false
positives, and P_true counts only the solutions the circuit marks.

## Experiments

Run each one from the repository root inside the container. `python` is the G6K/fpylll environment and
`qpython` the Qiskit one.

| Script | What it does | Label | Output in `results/quantum/` |
|---|---|---|---|
| `python -m quantum.enum_instances` | q-ary lattices (q = 3329, k = d/2), LLL or BKZ-β; lists **every** solution ‖v‖ ≤ 1.05·GH by full enumeration (fplll); full-tree node count; fplll pruner (extreme pruning, one-target model). d = 8–48 (BKZ-20), 24–40 (BKZ-10, LLL), 52–56 (BKZ-20, solutions listed up to 1.01 R; eight runs of one seed each, `--dims 52,56 --seeds 1 --seed0 k --slack 0.01 --out PART`, then `--merge`). | measured | `enum_instances.json` |
| `python -m quantum.enum_rerand` | Classical extreme pruning, run for real: 48 trees per instance on re-randomised, re-reduced bases (BKZ-β, whose enumeration nodes fplll counts), with the pruner's coefficients and again with the pruner re-optimised for the measured re-reduction price; counts trees that find any solution, and re-reduced bases that already hold one. Also the pruner model with every solution counted. | measured | `enum_rerand.json` |
| `qpython -m quantum.m6_tag_oracle_check` | Builds the oracle and simulates it on every coin value (samplers of ≤ 20 coins) or on 4096 random coin values plus every solution's coins (full sampler); checks the phase against the emulator, clean work qubits, unchanged coins, the decoded x, the flag, and the closed-form Toffoli count; true/false positives against exact norms. | measured | `m6_tag_oracle_check.csv` |
| `qpython -m quantum.m7_tag_grover` | The full Grover circuit (prepare, then k × (oracle, diffusion)) on six non-trivial instances (d = 36–48, samplers cut to 16–18 coins so that the simulation is exact); every gate on every qubit, one branch per coin value; P(success) after every iteration against sin²((2k+1)θ); Aer matrix-product-state cross-check on a small instance. | measured | `m7_tag_grover.csv`, `m7_tag_grover_runs.csv`, `m7_tag_aer_check.csv`, `m7_tag_grover.png` |
| `qpython -m quantum.m8_tag_resources` | Builds the oracle for every BKZ-20 instance (d = 8–56) without simulating it: qubits, Toffolis by component, CX; checks the closed form. | measured | `m8_tag_resources.csv`, `m8_tag_resources.png` |
| `qpython -m quantum.m9_tag_compare` | Costs per instance, in M4's unit (Toffoli vs AND gates of the same arithmetic): Level 1 against the same sampler run classically, Level 2 against the best measured classical enumeration (re-randomised extreme pruning or the full tree), and against best-first discrete pruning. | estimated (built on measured inputs) | `m9_tag_compare.csv`, `m9_tag_summary.csv`, `m9_tag_compare.png` |
| `qpython -m quantum.m9_mass_check` | Monte Carlo through the emulator (2^24 samples per BKZ-20 non-trivial instance, d ≥ 36): sampler masses against M9's exact values, and any marked vector outside the list of solutions. | measured | `m9_mass_check.csv` |
| `qpython -m pytest quantum/tests` | Unit tests, including the oracle against the emulator on every coin value of bases that overflow 5-bit coefficients (pytest is not in the Qiskit environment: `/opt/quantum-env/bin/pip install pytest` first). | measured | |
| `python -m quantum.m10_anb_estimate` | Maps the measured M8/M9 logical counts to Alice & Bob's cat-qubit estimator and tests every non-trivial instance against the 2026–2034 roadmap generations. Needs `anb-estimator` (see `quantum/requirements-anb.txt`); add `--check-gates` in `qpython` to check the gate set. | estimated (anb model, from measured inputs; roadmap sourced) | `m10_anb_instances.csv`, `m10_anb_roadmap.csv`, `m10_anb_by_dimension.csv`, `m10_anb_budget.csv`, `m10_anb_summary.json`, `m10_anb_roadmap.png` |

**Exact simulation of 2,000-qubit circuits:**
- Apart from the H gates on the coins, every gate permutes basis states. So the state is at most 2^n
  branches, one per coin value, each holding a basis state of all qubits.
- `tag_oracle.BranchSim` keeps the bits of every qubit for every branch, and one amplitude per branch.
- Every H gate on a coin checks that all work qubits are 0. That makes each branch's coin value unique, and the
  H pairs branches by that value.
- The simulator matches a dense statevector on a small test and Qiskit Aer on a 387-qubit Grover run.

**Non-trivial instances:** with BKZ-20, a basis vector is already shorter than 1.05·GH up to about d = 40.
Those instances are excluded from every cost claim, since the search there has nothing to do.

## Results

All runs used the Docker image. The instances (`enum_instances.json`) are reproducible from their seeds.

**M6: the oracle is exact (measured).** `m6_tag_oracle_check.csv` has 160 circuits and 2,426,523 inputs:
- 21 circuits were checked on every coin value. Their samplers have 12 to 20 coins: every
  instance up to d = 28 that a 14-coin sampler still solves, plus the seven non-trivial demos (d = 36 to 48,
  16 to 20 coins).
- 139 circuits (full sampler, d = 16 to 56) were checked on 4,096 random coin values plus the coins of
  every listed solution.
- Errors: none. No input got the wrong phase, left a work qubit dirty, changed a coin, decoded the wrong
  vector or set the wrong flag. The closed-form Toffoli count matches every built circuit.
- 3,044 of the inputs, in 28 circuits (d ≥ 32), decode a coefficient out of range, so the range test is
  exercised too. (`quantum/tests/test_tag_oracle.py` checks it on every coin value of bases built to overflow.)
- Against the exact norms of the decoded vectors, the fixed-point test gives 27,939 true positives,
  1,958 false positives and 112 false negatives. The coins of solutions are over-represented on
  purpose.
  - 1,680 of the false positives come from d8_s3_b20, a tiny instance checked on every coin value.
  - Every false negative decodes to a listed solution just below R that the fixed-point test misses; 84 of
    them come from one LLL-reduced instance (d32_s1_b2).

**M7: the full Grover search finds short vectors, ‖v‖ ≤ 1.05·GH (measured).** `m7_tag_grover_runs.csv`:

| Instance | d | Coins | Qubits | Toffolis / iteration | Classical samples (1/P) | Grover iterations | P(‖v‖ ≤ 1.05·GH) | Most likely outcome, ‖v‖/GH |
|---|---|---|---|---|---|---|---|---|
| d36_s1_b20 | 36 | 16 | 1,976 | 69,333 | 1,040 | 25 | 0.9999 | 1.045 |
| d36_s5_b10 | 36 | 18 | 1,981 | 70,275 | 154 | 9 | 0.9985 | 0.936 |
| d40_s4_b20 | 40 | 16 | 2,194 | 83,105 | 202 | 11 | 0.9977 | 1.046 |
| d40_s5_b10 | 40 | 16 | 2,194 | 83,477 | 135 | 9 | 0.9955 | 1.031 |
| d40_s7_b20 | 40 | 16 | 2,188 | 81,721 | 149 | 7 | 0.69 | 1.025 |
| d48_s3_b20 | 48 | 16 | 2,617 | 111,033 | 404 | 15 | 0.9992 | 1.028 |

- After every iteration, the probability of a marked outcome equals sin²((2k+1)θ) with sin²θ = P_marked, to
  the 10⁻⁶ rounding of the CSV.
- In d40_s7_b20, 189 of the 630 marked coin values are fixed-point false positives, vectors just above R, so the
  probability of a true solution peaks at 0.69. A classical check of the measured vector rejects them.
- Qiskit Aer (matrix product state) agrees with the branch simulator to 2.0·10⁻¹¹ (d = 8, 6 coins, 432 qubits,
  2 iterations).
- The 16- to 18-coin samplers were chosen knowing that a solution stays reachable, which was needed to fit an
  exact simulation. So these runs demonstrate the circuit. Cost claims use the full sampler, chosen without
  the solutions (M9).

**M8: resources (measured).** 104 circuits (every BKZ-20 instance, d = 8 to 56), and the closed form
`tag_oracle.formula` matches all of them exactly. Medians:

| d | 8 | 24 | 48 | 52 | 56 |
|---|---|---|---|---|---|
| qubits | 487 | 1,500 | 2,926 | 3,150 | 3,389 |
| coin qubits (search register) | 30 | 100 | 149 | 155 | 162 |
| Toffolis per Grover iteration | 11,453 | 51,853 | 130,174 | 146,909 | 165,364 |
| AND gates per classical decode | 1,329 | 11,168 | 45,235 | 52,956 | 61,285 |

- The d(d−1)/2 centre additions take 71 % of the Toffolis at d = 56 and the norm lookups 16 %; the range test
  takes 0.3 %.
- Width grows linearly, about 60 qubits per dimension. Nothing in the circuit grows with the search space
  2^(coins).
- The guard bits (1 to 3 at d ≤ 28, 3 or 4 at d = 32, 4 or 5 at d ≥ 36) widen every centre: compared with the first version, which had
  none, the Toffolis per iteration grow by 3 % at d = 8 and 19 % at d = 56.

**M9: costs against classical search (estimated, from measured inputs).** `m9_tag_summary.csv`,
47 non-trivial instances (30 with BKZ-20 and the measured classical baseline).

*Level 1, the like-for-like comparison of M4:* the quantum search against the same sampler run
classically, with 1/P decodes at the same arithmetic counted as AND gates.

| | Grover's ideal | Measured inputs: slope | Intercept | Range over instances | Largest 1/P |
|---|---|---|---|---|---|
| known P (M4's convention) | 0.5 | 0.481 bits per bit | −1.1 bits | 2.7 to 9.6 bits | 2^21.8 |
| unknown P (3.1/√P, Doriguello et al. Fact 7) | 0.5 | 0.482 bits per bit | −3.2 bits | 0.7 to 7.7 bits | |

- The gain keeps growing because one iteration costs poly(d) Toffolis (3.0 × one classical decode, median),
  whatever the size of the search space.
- In M4 the gain is capped: 2.1 to 4.3 bits with unary-iteration QROM, levelling off at 5.4 to 8.3 bits with
  select-swap QROM (millions of extra qubits). Only "QRAM at unit cost" kept growing, and the left panel of
  `m9_tag_compare.png` puts the new points near that line (see "In short" for why that is not a QRAM-free sieve).
- Example: d52_s5_b20 (1/P = 2^21.5) needs 1,361 Grover iterations (2^27.6 Toffolis) against 2^21.5 classical
  decodes (2^37.2 AND gates).

*Level 2, against the best classical enumeration measured here,* with the same per-node arithmetic as AND gates
(C_node = 2·Wc + 4·Wn + 2·wx = 118 to 126, which favours the classical side). The classical bar is, per
instance, the cheaper of re-randomised extreme pruning and the full enumeration tree (the full tree wins only at
d = 28). Extreme pruning is run for real (`enum_rerand`): each trial re-randomises the basis, re-reduces it with
BKZ-20 and runs one pruned enumeration, and it is priced at (mean tree nodes + mean re-reduction nodes, fplll's
own count) × trials / successes, with the pruner's coefficients or with coefficients re-optimised for that
price, whichever is cheaper.

| d (BKZ-20) | 28 | 36 | 40 | 44 | 48 | 52 | 56 |
|---|---|---|---|---|---|---|---|
| instances | 2 | 1 | 2 | 5 | 6 | 6 | 8 |
| quantum, unknown P (log2 Toffoli, median) | 23.5 | 24.1 | 23.6 | 24.1 | 25.1 | 25.9 | 27.6 |
| quantum, known P (log2 Toffoli, median) | 21.6 | 22.1 | 21.6 | 22.1 | 23.2 | 23.9 | 25.6 |
| classical, best measured (log2 AND, median) | 20.1 | 22.8 | 22.4 | 22.9 | 23.5 | 24.3 | 25.1 |
| one BKZ-20 re-reduction (log2 nodes, median) | 13.2 | 14.7 | 15.2 | 15.6 | 15.9 | 16.2 | 16.4 |
| gain, unknown P / known P (bits, median) | −3.5 / −1.5 | −1.3 / +0.6 | −1.2 / +0.8 | −1.5 / +0.5 | −1.7 / +0.2 | −1.6 / +0.4 | −2.4 / −0.4 |

- **Break-even at best.** Over the 30 instances the median gain is 0.0 bits with P known (cheaper on 15, by up
  to 1.3 bits) and −2.0 bits with P unknown (cheaper on none). The line through the medians from d = 36 on has
  slope −0.05 bits per dimension in both cases: the gap does not close in this range.
- **Why the quantum search is not further ahead.** It pays 3.1·C_iteration/C_node ≈ 2^12 per oracle call
  against one classical node, so with P unknown it wins only once √(classical nodes) exceeds that. With
  log2(1/P) ≈ log2(nodes) − 2.3 (measured median), that means about 2^21.7 nodes, or 2^17.8 with P known;
  the best classical search needs 2^18.2 at d = 56. Classical enumeration shares the work of a node among its
  whole subtree; each Grover iteration decodes a full path, O(d²) arithmetic.
- **Why the baseline is measured, and what changed.**
  - These instances have 1 to 12 solutions, and a pruned tree succeeds if it keeps *any* of them. At d = 56,
    fplll's one-target model gives each tree a 1.4 to 2.0 % chance, while the measured trees succeed far more
    often (median over all BKZ-20 instances: 44 %). At its own price of 2^12 nodes per
    re-randomisation, that model overstates the classical cost by 2.15 bits (median); against it the
    gap would seem to close near d = 59 (grey line in the right panel). That is an artefact, not a result.
  - The first version charged those same 2^12 nodes per re-randomisation. The BKZ-20 re-reduction it ran spends
    2^13.2 to 2^16.4 nodes (table), so it understated the classical cost by 0.9 to 3.0 bits. At that price the
    quantum search would be 2.3 bits (known P) and 4.3 bits (unknown P) behind at the median (dotted line in the
    right panel).
  - In 20 % of trials (median) the re-reduced basis already holds a solution. These count as classical
    successes: the re-reduction is a search too, and its nodes are paid for.
- **Other classical baselines.**
  - Against best-first discrete pruning, where every cell is decoded from scratch as in the quantum circuit,
    the gain ranges from −3.0 to +4.2 bits and is positive on 20 of 47 instances.
  - Against the full enumeration tree alone it ranges from −3.6 to +12.5 bits.

*ML-KEM (sourced, not extrapolated).* These circuits use 5-bit coefficients and 10 fractional bits, sized for
d ≤ 56, and the toy task (any vector ≤ 1.05·GH, 1 to 12 solutions) is not the unique-SVP regime of the attack.
The first version extrapolated them to β = 406–874 anyway; that extrapolation has been withdrawn. The
question has been studied for the stronger algorithm, quantum backtracking over the enumeration tree:
- Bindel, Bonnetain, Tiepelt and Virdia (CRYPTO 2024, eprint 2023/1423) lower-bound the cost of Aono et al.'s
  quantum enumeration with extreme cylinder pruning when circuit depth is limited (MaxDepth = 2^40, 2^64,
  2^96), and compare it with Grover on AES.
  - In their attack, classical enumeration runs down to some level of the tree, and quantum backtracking
    then searches the subtrees below it.
  - The unknown is the multiplicative Jensen's gap 2^z of the tree sizes: how far E[√#T] falls below
    √E[#T] (their Def. 1). The attack beats Grover on AES only if z reaches a threshold.
  - Thresholds in the setting most favourable to the attacker (their Table 5, "LB/UB" columns), for
    MaxDepth from 2^40 to 2^96:
    - **Kyber-512:** z ≥ 0, so not ruled out.
    - **Kyber-768:** z ≥ 17 to 19 with their walk circuit (Sec. 4.2), or z ≥ 1 to 2 if each walk step
      counts as one query (Sec. 4.1).
    - **Kyber-1024:** z > 64 with the walk circuit, or z ≥ 49 to 51 in the query model.
  - In the other columns, Kyber-512 needs z ≥ 7 to 40 and Kyber-768 needs z ≥ 56.
  - The same figures appear in their talk ([slides](https://iacr.org/submit/files/slides/2024/crypto/crypto2024/343/slides.pdf),
    slide 13).
  - Their conclusion (Sec. 1): quantum cylinder pruning enumeration techniques "are unlikely to affect
    larger parameters sets for lattice-based schemes when taking into consideration a MaxDepth constraint.
    While their effect on smaller parameters cannot be fully excluded, successful attacks are contingent on
    various unknown quantities being favorable to the attacker."
- **This toy claims no break and no change to M5's figures.**

### M10: on the Alice & Bob roadmap (estimated, from measured inputs)

M10 takes the measured M8/M9 logical counts and asks Alice & Bob's
[`anb-estimator`](https://github.com/Alice-Bob-SW/anb-estimator) what a cat-qubit machine with repetition
codes and magic-state factories would need. The estimator takes pre-layout
`(qubits, CX, Toffoli)` counts, so the mapping is direct. The roadmap values are
copied from [alice-bob.com/roadmap](https://alice-bob.com/roadmap/) (accessed 2026-12-02).
`anb-estimator` is not in the main Docker image: its published wheel is CPython 3.11 and
the image uses Python 3.12, so M10 runs from a separate 3.11 virtual environment
(`python3.11 -m venv .venv-anb; .venv-anb/bin/pip install -r quantum/requirements-anb.txt`).
The committed CSV/JSON/PNG are the outputs of that environment.

**The estimator's gate set is compatible with the circuit.** The tag circuit uses only
`X, Z, H, CX, CCX` (plus measurements), all listed in the estimator's supported set.
The estimator prices one-qubit gates at zero; we also price every one-qubit gate as a CX
(`oneq_as_cx`). On 29 of the 30 measured instances that changes the physical-qubit count by
under 0.1 %; on d40_s4_b20 it pushes the code distance from 11 to 13 (+14.7 %). The runtime
grows by at most 21 % (median 1.9 %). `python -m quantum.m10_anb_estimate --check-gates` builds a d = 8 circuit and
checks the gate set and the closed-form one-qubit count (13.2 % of the two-qubit count
there; 1.8–5.4 % at d = 28–56).

**Roadmap fit, default error budget 1/3 (30 non-trivial BKZ-20 instances, d = 28–56):**

| Generation | Year | Logical qubits | Physical qubits | Instances fitting |
|---|---|---|---|---|
| Helium | 2026 | — (prototype) | 18 | 0 / 30 |
| Lithium | 2027 | 4 | 48 | 0 / 30 |
| Beryllium | 2028 | 6 | 400 | 0 / 30 |
| Carbon | 2030 | 200 | 3,600 | 0 / 30 |
| Oxygen | 2032 | 1,024 | 40,000 | 0 / 30 |
| Neon | 2034 | 2,048 | 89,600 | **2 / 30** (d = 28) |

- **The first machine that fits any measured instance is Neon (2034).** It fits only the
  two d = 28 instances (1,680 and 1,734 logical, 68,453 and 70,640 physical qubits). The
  d = 36 instance misses on both counts (2,228 logical, 104,023 physical), and so does
  every larger one.
- **The oracle fix in PR #11 moved one instance off Neon.** Its guard bits widen every
  circuit by 196 to 616 logical qubits here; before them d = 36 also fit Neon (3 / 30).
- **The logical comparison is pre-layout.** The estimator adds routing patches (about
  1.5× the circuit qubits) before it computes physical qubits, so the physical estimate
  already includes them. If the roadmap's logical count is meant to include routing, the
  logical fit is stricter, not looser.
- **At a stricter 1 % total error budget the same two d = 28 instances fit Neon;** at
  0.1 % one of them does (d28_s3_b20). The fit is therefore not an artefact of the
  estimator's generous default error budget.
- **The median d = 56 instance needs 158,458 physical qubits** (1.8× Neon) and 3,389
  logical qubits (1.65× Neon); the d = 56 searches take 1.6 to 12.9 hours under the
  estimator's cycle model.
  The 104 M8 circuits are in `m8_tag_resources.csv`; M10 estimates only the 30
  non-trivial ones, since the others need no search.

**No ML-KEM level.** An earlier version of M10 fitted polynomials through the d ≤ 56 circuits
and estimated one Grover iteration at β = 406 to 874. Those circuits use 5-bit coefficients
and centres sized for d ≤ 56, so the fits say nothing about circuits at ML-KEM block sizes; the
extrapolation was withdrawn with M9's Level 3. For ML-KEM, see "ML-KEM" above (Bindel et al.,
CRYPTO 2024).

**What M10 does not model.** The estimator is tuned for Shor-like circuits; it ignores
one-qubit gates, does not use the roadmap's LER/clock values as constraints, and has no
notion of the tag search's success probability beyond the error budget. The roadmap fit
is a resource comparison, not a claim that a machine will exist on that date. The four
papers in the reading list are context for the sieve and its resource analysis; the input
to M10 is the measured gate count, not a new cryptanalytic model.

Of the reading list, **Doriguello et al. (2024/1692)** is the closest in spirit: it prices
Grover-based sieving in gates rather than asymptotics. M10 adds the cat-qubit hardware
layer to that kind of count. **Chailloux–Loyer (2021/570)** is the quantum-walk sieve,
which changes the search and is not modelled here; **G6K (2019)** is the classical
preprocessing behind the BKZ-20 instances; **Engelberts et al. (2026)** is a k-tuple
sieve, a different algorithm from the tag search.

### M11: Doriguello quantum sieving on cat qubits (estimated)

**What M11 does.** M11 takes the Grover sieves of Doriguello et al. (2024/1692): NVSieve and GaussSieve
loop 1, plain and with angular LSH and spherical LSH. It computes their logical counts (qubits, CX,
Toffoli) at the sieve dimension of each scheme and level. It then asks `anb-estimator` for the
cat-qubit physical qubits and runtime of one Grover iteration. Code: `quantum/m11_anb_sieve.py`,
`quantum/model/doriguello_hashing.py`. It imports `quantum/anb_estimate.py` and does not edit it.
Decisions: `docs/anb/sieve-on-cat-qubits-plan.md`, section "Decisions (2026-12-02)".

**Scope.** One sieve call in dimension D. One Grover search (maximum list, M = 1, as Tables 3 and 4)
and one Grover iteration. It is not the whole sieve and not the BKZ tour. Classical hashing is not
costed, as in the paper. M11 reports physical qubits and runtime per iteration. It reports no net
bits. Net bits stay in Part B (`quantum/model/doriguello_run.py`).

**Inputs.**
- β is the primal Core-SVP block size: security-estimates 75c2694 for ML-KEM, AFS-MLKEM and
  FrodoKEM, `dake_estimator` `Maul.py` 883bf0f for Maul. This was decided on 2026-12-02. D = round(β − d4f(β))
  (Ducas 2018), and D = β as a sensitivity. The FrodoKEM rows also cover eFrodoKEM, which has the
  same lattice parameters.
- Cost of one SVP-oracle call at the primal Core-SVP block size. The dual Core-SVP block size is within a few dimensions. The dual attack's extra steps are not costed.
  (`m11_beta_inputs.csv`, column `beta_dual`, information only.)
- The list size has two models. One is the paper fit (Sec 8.2). The other is the heuristic
  $(4/3)^{D/2}$. The paper states no fit range. Appendix A ran GaussSieve for $40 \le D \le 71$. The
  NV $|S|$ fit is from Nguyen and Vidick. We take $D \le 71$ as the fit range (assumed). Every row
  above it is flagged `extrapolated = yes`. The heuristic edge keeps $|L| = D|S|$ in the NV balance;
  the heuristic sets only $|S|$.

**CX rule.** The paper gives no full CX count. M11 counts the CNOTs the paper gives (Gauss extra
CNOTs, multiplier copies, Lemma 9 QRAM blocks). It adds $5\kappa-3$ CX forward and $5\kappa-3$ inverse
per adder, counted from Gidney 2018 Fig 4(b) (assumed: Gidney prints no CX count). Comparators follow
the adder rule (assumed). The internal adders of each multiplier use the same rule,
$(\kappa-1)(5\kappa-6)$ CX per multiplier (assumed). That term is about 65 % of the CX per iteration
in the headline rows, and CX drives the serial runtime. Setting it to 0 gives CX $\times 0.35$, outside
the band below. So M11 adds a sensitivity with that term at 0 (`*_no_mult_adders` columns, assumed).
Diffusion and hashing add 0 CX. The CX total is estimated. A band of $\times 0.5$ and $\times 2$ on
all CX is assumed.

**QRAM models.** "priced" is the bucket brigade of Lemma 9. "unit" zeroes the whole QRAM brace
(Sec 8.3). Qubit counts then exclude the QRAM memory itself. With priced QRAM every headline row exceeds $2^{64}$ or makes anb fail, so its physical
cost is `unknown`. The logical counts are still reported. A few LSF sensitivity rows at level 1
fit in anb with priced QRAM. They keep their physical estimate, as sensitivity only.

**Pre-layout qubits.** Tables 3 and 4 print twice the register count (the baseline layout factor 2,
p.36 and p.38). anb adds its own layout. So M11 feeds anb the paper count divided by 2. Both columns
are in the CSV: `logical_qubits_prelayout` (anb input) and `logical_qubits_incl_layout_factor_2`
(paper convention, checked against the printed D = 400 values in `m11_d400_check.csv`).

**Serial runtime.** anb runs the gates one after another. The paper assumes parallel reaction
depth. The runtime columns are therefore named `serial_runtime_anb`. They are not the paper's time
model.

**Lower bound.** The error budget is $10^{-3}$ per iteration (assumed). The scaled runtime is the
serial runtime per iteration times the number of iterations. The code distance is chosen for one
iteration, so the scaled runtime is a lower bound. It is a lower bound on the serial anb runtime of
one search, not a lower bound on attack time. A sensitivity splits $10^{-3}$ over all iterations.
It fails on 766 of 768 rows, including every headline row: anb-estimator 0.4.0 finds no code
parameter for the needed logical error rate (about $10^{-24}$ to $10^{-31}$). So there is no
whole-search estimate to set against the lower bound.

**LSF sensitivity.** $\alpha = 0.5134$ is back-solved from the printed $t$ at D = 400, so $t$ matches by
construction. But $|C| = N\,t\,\mathcal C_D(\alpha)^2$ is then 0.316 times the printed $|C|$ (an
inconsistency in the paper). The D = 400 LSF rows use the printed $|C|$. The LSF sensitivity rows
use the formula, so their $|C|$ is about 3.2 times below the paper's method. At other D, $\alpha$ is held constant (assumed). LSF rows are sensitivity
rows, never headline rows.

**anb-estimator.** The pinned reference copy is the submodule `external/anb-estimator` at tag
v0.4.0, commit 6aa0608275b90a70ab197dc13526351d06d6521b. The code runs from the pip wheel
`anb-estimator==0.4.0` in `.venv-anb`. At run time M11 checks that the wheel version equals the
submodule version and fails on a mismatch. Path, tag and commit go into every M11 `.meta.json`.

**How to run.**

```
git submodule update --init external/anb-estimator
python3.11 -m venv .venv-anb && .venv-anb/bin/pip install -r quantum/requirements-anb.txt
scripts/provenance.sh estimated "M11 ..." > <scratch>/prov.json
.venv-anb/bin/python -m quantum.m11_anb_sieve --provenance <scratch>/prov.json --replace
```

Run it from a clean commit. It refuses a provenance file with `repo_dirty = true`.
Outputs: `results/quantum/m11_beta_inputs.csv`, `m11_d400_check.csv`, `m11_sieve_rows.csv`, each
with a `.meta.json`. These results supersede the M11 results of commit 3e73852.

## What the enumeration search does and does not show

- **It shows** a concrete circuit for Ludwig's quantum search (with non-uniform tag weights) on a
  cryptographically meaningful problem (vectors with ‖v‖ ≤ 1.05·GH, the SVP-challenge bound, in q-ary lattices
  with the ML-KEM modulus), whose gain over the same classical algorithm keeps growing with no QRAM. The
  circuit is verified exactly and its full Grover run is simulated exactly. The algorithm is not new; the
  verified circuit and its measured comparison are what the enumeration search contributes.
- **It does not show** a gain over the best classical algorithm. Against the best measured classical
  enumeration it breaks even at the median under M4's known-P convention (0.0 bits; −1.5 to +0.8 per
  dimension) and is 2.0 bits behind with P unknown, with no sign of the gap opening in its favour up to
  d = 56. The classical side here is fplll's enumeration with its default pruner; better-tuned pruning would only
  strengthen it.
- **Gate counts only for M6–M9**, as in M4: no error correction, no clock speed, Clifford gates not priced. A
  logical Toffoli costs far more than a classical AND, so every quantum figure here is optimistic. M10 adds the
  cat-qubit error-correction model and shows that pricing every one-qubit gate as a CX does not change the
  roadmap conclusion; it still uses the estimator's other assumptions (Shor-tuned cost model, no LER target).
- **Known vs unknown P.** M4's convention (known P) gives the quantum side about 2 bits more than the
  unknown-P rule of Doriguello et al. Both are reported.
- **What is not measured.**
  - BKZ preprocessing of the instance is the same for both sides and is not counted.
  - Re-randomisation for extreme pruning is priced at the enumeration nodes of its BKZ-20 re-reduction (at
    least 2^12); its LLL and size-reduction work is not counted, which favours the classical side. Taking the
    cheaper of two pruning strategies (and of pruning and the full tree) also favours it slightly.
  - d = 60 was started but not finished. Listing every solution took 30 minutes to 3.4 hours of wall-clock time
    per instance at d = 56, with eight runs sharing the machine.

## Relation to the literature (enumeration search)

**Where the idea comes from.**
- **Ludwig, ISAAC 2003** ("A faster lattice reduction method using quantum search"): the first version.
  - It runs Grover over **Schnorr's random sampling** (STACS 2003), with the random bits of Schnorr's
    sampler as the Grover index. A circuit decodes the index into a lattice vector (ENUM, Sec. 4), so there
    is no stored list.
  - The predicate is ‖b‖² ≤ 0.99·‖b₁‖², the search is uniform over the index, and the analysis is
    asymptotic: no circuit is built or simulated.
  - Through Aono–Nguyen's Sec. 4.3 (below), its candidates are discrete-pruning cells with tags in {0, 1}.
- **Ludwig, PhD thesis, TU Darmstadt, 2005** ("Practical Lattice Basis Sampling Reduction", Ch. 4): the
  algorithm this toy implements.
  - QSR (Alg. 10) runs Grover over the index of the generalised search space V_{c,B} (Def. 16,
    Sec. 3.7.1). Quantum counting decides whether a solution exists.
  - Level j takes any of the c_j integers nearest its centre. The c_j are chosen from the Gram–Schmidt
    profile, larger for the shorter Gram–Schmidt vectors. In practice they are powers of two, so each
    level reads its own bits of the index.
  - The oracle (SamplePredicate, Alg. 11) decodes those bits level by level, zig-zagging around the
    centre within (−c_j/2, c_j/2], and adds up ‖v‖² = Σ ν_j²·‖b̂_j‖² without forming v. That is our
    decoding and norm, with uniform tags. (As printed, its offset formula (−1)^z·⌊z/2⌋ would repeat 0;
    the comments beside it fix the intended range.)
  - The basis data sit in extra registers that "the black box oracle uses … like global read-only
    variables": no list, no QRAM.
  - The analysis is asymptotic ("it is therefore pointless to try to compare the O-constants", Sec. 4.3).
    No circuit is built or simulated.
- **Aono and Nguyen, EUROCRYPT 2017** (discrete pruning) define the cells and tags used here.
  - Our decoding is their Alg. 3.
  - Their Sec. 4.3 shows that Schnorr's random sampling and the Fukase–Kashiwabara variant are special
    cases of discrete pruning.
  - Their classical algorithm decodes cells in order of expected norm; M9's "best-first" baseline mimics
    it. The paper has no quantum algorithm.
- **Buchmann and Ludwig, ANTS 2006** ("Practical lattice basis sampling reduction") widen Schnorr's search
  space classically.
  - Their generalised search space V_{c,B} (Sec. 5.3, Def. 4) lets level j take any of the c_j integers
    nearest its centre, with c_j "better adapted to the actual Gram–Schmidt vectors".
  - In the language of discrete pruning, that is the tags 0 to c_j − 1 at each level: our per-level
    tag ranges, but enumerated uniformly and in full rather than sampled with weights.
  - They also replace Schnorr's random sampling with a systematic walk through the same set. Random
    sampling misses at least a third of the set's points in |S| draws (Sec. 3.2). That is one reason
    the Level 1 baseline (the same sampler run classically) is a weak one.
  - The paper has no quantum algorithm. The quantum version over V_{c,B} is in Ludwig's thesis (above).
- **Göpfert, van Vredendaal and Wunderer, PQCrypto 2017** (eprint 2017/221): a quantum hybrid attack on LWE.
  - It uses amplitude amplification (Brassard–Høyer–Mosca–Tapp) with a non-uniform sampler built from
    uniform random bits (Sec. 4.1), and runs Babai's nearest plane inside the predicate.
  - This is the same mechanism as our coin register, applied to guessing part of an LWE secret.
  - Their optimal-sampling result (Def. 2, Sec. 5) may apply to our coin distribution; it was not tried.
  - The cost is estimated, with no circuit.
- **Laarhoven, Mosca and van de Pol, PQCrypto 2013** (arXiv 1301.6176) state why a computed list needs no
  QRAM (Sec. 1.3.2, quoted in "Why this avoids QRAM").
  - In App. C.1 they observe that searching a box of coefficients makes quantum search possible, but that
    "there seems to be no simple way to apply quantum search to the enumeration algorithms that are
    currently used in practice".

**The same goal by other routes.**
- **Aono, Nguyen and Shen, ASIACRYPT 2018** (eprint 2018/546) show that enumeration with cylinder or discrete
  pruning admits a quantum speed-up to about the square root of its classical cost.
  - The speed-up comes through Montanaro's quantum backtracking. For discrete pruning (Sec. 7), the best
    tags are chosen implicitly with the help of Ambainis–Kokainis tree-size estimation, and the search
    then backtracks over the tree of those tags.
  - That is a stronger algorithm than plain Grover over sampled cells. They cite Ludwig only as related
    work, and the analysis is asymptotic.
- **Cao, Wang and Gao, 2024** ("Quantum Nested Search for Lattice Enumeration", Research Square preprint; we
  found no peer-reviewed version) apply nested Grover search level by level to cylinder and discrete
  pruning, over the best cells. Their analysis is asymptotic, in the QRAM model.
- **Chen, Chung and Lai, QIC 2018** (arXiv 1709.00378) run Grover with minimum finding over 3^n candidates
  that a circuit computes from an index s ∈ Z₃ⁿ.
  - The algorithm "does not need quantum RAM model for accessing classical memories" and uses poly(n)
    qubits.
  - It is a provable SVP algorithm, not pruned enumeration, and the analysis is asymptotic.
- **Prokop, Wallden and Joseph, IEEE TQE 2025** (arXiv 2402.13895, "Grover's oracle for the Shortest Vector
  Problem and its application in hybrid classical-quantum solvers") build a concrete Grover oracle for SVP.
  - The basis entries are loaded into qubit registers of the oracle (their Sec. 5.1). The paper does not
    discuss QRAM, and none is needed.
  - The search space is a box of coefficients, |x_i| ≤ d_i, and the oracle uses the basis directly: no
    Gram–Schmidt centres, no pruning, no cells.
  - The oracle is compiled to Clifford+T with Quipper (Table 2: n = 2 to 50; extended to about 100) but not
    simulated, and there is no measured classical baseline.

**What is ours.** The algorithm is Ludwig's (2003 paper, 2005 thesis), and the cells are Aono–Nguyen's.
- **Ours:**
  - **Non-uniform per-level weights on the tags,** where Ludwig's index digits are uniform. Amplitude
    amplification with a non-uniform sampler is Göpfert et al.'s mechanism. We found no paper that
    applies it to Ludwig's search.
  - **The concrete circuit** (fixed-point arithmetic, guard bits), verified exactly, simulated in full and
    compared with measured classical enumeration. We found no paper that does this for a Grover search for
    short lattice vectors.
- **Theirs:**
  - Grover over a sampler decoded in the circuit, with per-level ranges chosen from the Gram–Schmidt
    profile and zig-zag decoding (Ludwig, 2003 and 2005);
  - the cells, and the link between Schnorr's sampling and discrete pruning (Aono–Nguyen);
  - amplitude amplification with a non-uniform sampler (Göpfert et al.).
- This check covers the papers listed here, not a systematic survey.

**Context.**
- **Gama, Nguyen and Regev, EUROCRYPT 2010** (extreme pruning) is the classical bar, run through fplll's
  pruner and enumeration.
- **Bindel, Bonnetain, Tiepelt and Virdia, CRYPTO 2024** (eprint 2023/1423) lower-bound the cost of Aono et
  al.'s quantum enumeration with extreme cylinder pruning under MaxDepth (see "ML-KEM" above). They list
  "the extension of this work to other pruning techniques, such as discrete pruning" as an open direction
  (Sec. 1). This toy uses discrete pruning, but with plain Grover, not backtracking.
- **Bai, van Hoof, Johnson, Lange and Ngo, ASIACRYPT 2023** ("Concrete Analysis of Quantum Lattice
  Enumeration") give a concrete circuit for Montanaro-backtracking enumeration and its resource estimates.
- **A different kind of quantum attack.** Anthropic's quasi-polynomial quantum algorithm for module lattices
  (30 November 2026, [anthropics/formal-math](https://github.com/anthropics/formal-math/tree/main/lattices))
  works through their algebraic structure, not by speeding up BKZ, and its authors describe it as not practical
  for ML-KEM. Nothing in either search bears on it.
- **Doriguello et al. 2024** (eprint 2024/1692), Fact 7 p.21: 3.1·√(1/P) expected oracle calls when P is
  unknown.

### M13: the enumeration search at scheme block sizes (estimated)

`m13_enum_at_scale.py` costs ONE Grover iteration of the tag search at $d = \beta$ for the 12
parameter sets of `results/quantum/m11_beta_inputs.csv`. No fit from the toy circuits
($d \le 56$) is used (rule 1). Output: `results/quantum/m13_enum_rows.csv` and its `.meta.json`.

- **Instance (assumed).** A modelled instance, not a reduced basis: $r_i$ from the GSA at BKZ-$\beta$
  with the lattice-estimator's $\delta(\beta)$ (`reduction.py` `_delta`, `simulator.py` `GSA`), unit
  volume; $\mu$ lower triangular, off-diagonal uniform in $[-1/2, 1/2]$ (seeded);
  $R^2 = (1.05\,\mathrm{GH})^2$. Seeds 0 (headline), 1, 2. Coins: `tags.design_coins` defaults
  (scale 0.85, m_max 8, loss_bits 0.02), set on $d \le 56$, no range tried (`coin_design_label`).
- **Logical, per iteration (estimated).** Toffoli from `tag_oracle.formula`. Qubits are the sum of the
  `Layout` registers. CX comes from `forward_cx`, which mirrors `tag_oracle.forward` gate by gate.
  `tag_oracle` is imported without Qiskit through a temporary stub.
- **Coverage of the qubit and CX counts.** Qubits and oracle CX equal the 104 built M8 circuits
  ($w_x = 5$, $d$ = 8 to 56; pytest). Iteration CX, Toffoli and qubits equal 60 built Grover
  iterations under `qpython` (48 at $w_x = 5$, $d$ = 8 to 28; 12 at $w_x = 10$, $d$ = 8 to 12):
  `scripts/in-docker.sh qpython -m quantum.m13_enum_at_scale --qpython-check`, recorded in the
  meta (`qpython_check`). Nothing is built at $d = \beta$.
- **Precision (assumed).** `FixedPoint` defaults $F = 10$, $G = 12$, eps_bits $= 8$, Fn_max $= 8$,
  $w_x = 5$, guard from `tags.guard_bits`. Set on $d \le 56$ circuits, not validated at $d = \beta$.
  Sensitivities at the headline seed: $w_x$, $F$ and $G$ doubled one at a time.
- **Iterations (estimated, published fits).** $n(\beta) = \log_2$ nodes from ABLR21, ABFKSW20 and
  CheNgu12 as coded in lattice-estimator `reduction.py`, cycles-per-node term dropped. The
  $\beta > 97$ / $> 92$ branch: SVP calls inside BKZ on the scheme lattice ($d \approx 2n > 1.5\beta$);
  extrapolated beyond the fits' data range. $k = \lceil (\pi/4) \sqrt{2^{n}} \rceil$ (one marked
  element per $2^{n}$ samples, assumed). $k$ and the logical Toffoli per search are lower bounds
  for one machine running Grover in sequence.
- **Physical (estimated).** anb-estimator 0.4.0 (cat qubits, arXiv:2302.06639), error budget
  $10^{-3}$ per iteration, M11's guards. Runtime per search = anb serial runtime per iteration
  $\times k$. It is not a bound: the serial schedule charges every fan-out CX (overstates), and the
  code distance is set for one iteration, not for a $k$-iteration search (understates). QRAM: none.
- **What drives the cost.** CX outnumber Toffolis about 16 to 1 at $w_x = 5$
  (`logical_cx_per_iteration` / `logical_toffoli_per_iteration`). Most CX are the fan-out of the
  centre-table lookups ($2^{w_x}$ entries of $i \cdot W_c$ bits per level). With $w_x$ doubled,
  `precision_x2_wx_ratio_iteration_cx` is 35.6 to 35.9 and
  `precision_x2_wx_ratio_runtime_per_iteration` is 28.2 to 31.8 over the 36 headline rows.

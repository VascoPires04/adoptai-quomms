# Enumeration search: Grover over computed candidates, no QRAM (M6 to M9)

[Overview](../README.md) · [Sieve search](sieve-search.md) · **Enumeration search** ·
[Hardware](hardware.md) · [ML-KEM](mlkem.md) · [Running](running.md) · [Corrections](corrections.md)

Called "tag search" in the code (`tags.py`, `tag_oracle.py`, `m6_tag_*.py` to `m9_tag_*.py`) and in the
[dashboard](../../dashboard/quantum_tag_search.html).

**In short:**
- **No list, so no QRAM.** A register of random coins is decoded, inside the circuit, into a lattice vector:
  one cell of Aono–Nguyen discrete pruning. The only data are poly(d) constants from the reduced basis.
- **Exact (measured, M6 and M7).** None of the 2,426,523 inputs checked in 160 circuits gets a wrong phase
  or leaves a work qubit dirty; the full Grover run finds a vector with ‖v‖ ≤ 1.05·GH with probability 0.69 to 0.9999 on six non-trivial
  lattices (d = 36 to 48).
- **The gain over the same classical sampler keeps growing (estimated, M9 Level 1):** 0.48 bits per bit of
  classical work (Grover's ideal is 0.5), up to 9.6 bits. **Against the best classical enumeration it breaks
  even at best (M9 Level 2):** median 0.0 bits with the success probability P known, −2.0 bits with P unknown,
  and no crossover in sight up to d = 56.
- **It is Ludwig's algorithm** (2003, 2005). What we add is the concrete circuit, verified and priced, and
  non-uniform weights on the tags ([Prior work](#prior-work)).
- **No threat to ML-KEM:** the circuits are sized for d ≤ 56 and are not extrapolated
  ([mlkem.md](mlkem.md#quantum-backtracking-bbtv) for the stronger backtracking version). On Alice & Bob's
  roadmap only Neon (2034) fits any instance ([hardware.md](hardware.md#m10-the-enumeration-search-on-the-roadmap)).

## Why this avoids QRAM

M4 explains the bound: a Grover iteration over a stored list of N vectors must load an entry, and a lookup
costs about N Toffolis (QROM) or about √N with millions of extra qubits (select-swap). The square-root
saving is eaten by the lookup unless QRAM has unit cost. A search keeps its square-root saving without QRAM
only if each candidate is *generated* by a circuit of cost poly(d) instead of being read from memory.
Enumeration has this property: a candidate is a coefficient vector, and the lattice vector, its norm and the
test all follow from the basis. Laarhoven, Mosca and van de Pol (PQCrypto 2013, Sec. 1.3.2) state the
general rule: when the j-th element of a list "can be computed in time polynomial in the length of j", then
"look-up time is not an issue".

Being QRAM-free does not make it a QRAM-free quantum *sieve*. Like any Grover search over a predicate that a
circuit computes, its gain over the same classical search grows as a square root. On M4's axes its points lie
near M4's QRAM-at-unit-cost curve (a median 0.46 bits above it, within half a bit on 28 of 47 instances)
because the cost per candidate has a similar quantum/classical ratio (about 3 Toffolis per classical AND
gate) in both problems. The one point far below the curve (d44_s7_b20) is an instance where fixed-point false
positives carry 54 times the mass of its single solution. Whether the search helps depends on how it
compares with the best classical algorithm for the same task (M9, Level 2).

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
    amplification with a non-uniform sampler (Göpfert et al. 2017). The Gaussian matching is a heuristic: their
    optimal sampling reweights in proportion to p^(2/3) (Def. 2), which we have not tried.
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
     over 32 entries). These constants are added into every lower centre C_j with Cuccaro adders, which gives
     d(d−1)/2 additions per call.
3. **Norm:** at each level, look up (t_i, the position of c_i inside its unit interval), read from bits of C_i,
   in a table of r_i·y_i² in units of R²/2^12. Each table has at most 4·2^7 entries of constants. Add the
   result into an accumulator and compare it with 2^12.
4. **Range and flag:** x_i is in range if its top g + 1 bits are equal. The flag is (norm test) AND
   (some t_i ≥ 1) AND (every x_i in range).

**The range test.** `tags.guard_bits` takes g from a bound on |c_i| given in-range coefficients above level
i, so the first coefficient out of range always fits in 5 + g bits and is detected. Without it, coefficients
beyond [−16, 15] wrap around and the norm test scores a vector the register does not hold
([corrections.md](corrections.md#1-the-enumeration-oracle-had-no-range-check)). The test itself is 0.3 % of the gates,
but every centre and every lookup slot gets g bits wider: at the median that adds 3 % (d = 8) to 19 %
(d = 56) to the Toffolis per iteration (0.25 bits at d = 56) and 40 to 504 qubits; per instance the range is
1.6 to 24 % and 24 to 616 qubits. `quantum/tests/test_tag_oracle.py` runs the circuit on every coin value of
skewed bases that overflow, and `m9_mass_check` confirms that no vector outside the list of solutions is
marked.

Everything is computed in the circuit from the coins: no memory access depends on the search space. The
fixed-point norm test is not exact near the boundary. Over all instances, the listed vectors it wrongly marks
lie at most 0.77 % above R, and `m9_mass_check` finds no marked vector outside the list. It never marks 10 of
the 459 listed solution pairs ±v, all at most 0.73 % below R. A final classical check rejects the false
positives, and P_true counts only the solutions the circuit marks.

**Exact simulation of 2,000-qubit circuits.** Apart from the H gates on the coins, every gate permutes basis
states, so the state is at most 2^n branches, one per coin value, each holding a basis state of all qubits.
`tag_oracle.BranchSim` keeps the bits of every qubit for every branch, and one amplitude per branch. Every H
gate on a coin checks that all work qubits are 0, which makes each branch's coin value unique, and the H pairs
branches by that value. The simulator matches a dense statevector on a small test and Qiskit Aer on a
387-qubit Grover run.

**Instances** (`enum_instances.py`): q-ary lattices (q = 3329, k = d/2), reduced with LLL or BKZ-β, with
**every** solution ‖v‖ ≤ 1.05·GH listed by full enumeration (fplll). With BKZ-20, a basis vector is already
shorter than 1.05·GH up to about d = 40. Those instances are excluded from every cost claim, since the search
there has nothing to do. The instances are reproducible from their seeds.

## Results

How to run each one: [running.md](running.md).

**M6, oracle check (measured).** `m6_tag_oracle_check.csv` has 160 circuits and 2,426,523 inputs:
- 21 circuits were checked on every coin value. Their samplers have 12 to 20 coins: every instance up to
  d = 28 that a 14-coin sampler still solves, plus the seven non-trivial demos (d = 36 to 48, 16 to 20 coins).
- 139 circuits (full sampler, d = 16 to 56) were checked on 4,096 random coin values plus the coins of every
  listed solution.
- Errors: none. No input got the wrong phase, left a work qubit dirty, changed a coin, decoded the wrong
  vector or set the wrong flag. The closed-form Toffoli count matches every built circuit.
- 3,044 of the inputs, in 28 circuits (d ≥ 32), decode a coefficient out of range, so the range test is
  exercised too.
- Against the exact norms of the decoded vectors, the fixed-point test gives 27,939 true positives, 1,958
  false positives and 112 false negatives. The coins of solutions are over-represented on purpose.
  - 1,680 of the false positives come from d8_s3_b20, a tiny instance checked on every coin value.
  - Every false negative decodes to a listed solution just below R that the fixed-point test misses; 84 of
    them come from one LLL-reduced instance (d32_s1_b2).

**M7, Grover run: the full search finds short vectors, ‖v‖ ≤ 1.05·GH (measured).** `m7_tag_grover_runs.csv`:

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
- In d40_s7_b20, 189 of the 630 marked coin values are fixed-point false positives, vectors just above R, so
  the probability of a true solution peaks at 0.69. A classical check of the measured vector rejects them.
- Qiskit Aer (matrix product state) agrees with the branch simulator to 2.0·10⁻¹¹ (d = 8, 6 coins, 432 qubits,
  2 iterations).
- The 16- to 18-coin samplers were chosen knowing that a solution stays reachable, which was needed to fit an
  exact simulation. So these runs demonstrate the circuit. Cost claims use the full sampler, chosen without
  the solutions (M9).

**M8, circuit size (measured).** 104 circuits (every BKZ-20 instance, d = 8 to 56), and the closed form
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
- The guard bits are 1 to 3 at d ≤ 28, 3 or 4 at d = 32 and 4 or 5 at d ≥ 36.

**M9, against classical search (estimated, from measured inputs).** `m9_tag_summary.csv`, 47 non-trivial
instances (30 with BKZ-20 and the measured classical baseline).

*Level 1, the like-for-like comparison of M4:* the quantum search against the same sampler run classically,
with 1/P decodes at the same arithmetic counted as AND gates.

| | Grover's ideal | Measured inputs: slope | Intercept | Range over instances | Largest 1/P |
|---|---|---|---|---|---|
| known P (M4's convention) | 0.5 | 0.481 bits per bit | −1.1 bits | 2.7 to 9.6 bits | 2^21.8 |
| unknown P (3.1/√P, Doriguello et al. Fact 7) | 0.5 | 0.482 bits per bit | −3.2 bits | 0.7 to 7.7 bits | |

- The gain keeps growing because one iteration costs poly(d) Toffolis (3.0 × one classical decode, median),
  whatever the size of the search space.
- In M4 the gain is capped: 2.1 to 4.3 bits with unary-iteration QROM, levelling off at 5.4 to 8.3 bits with
  select-swap QROM (millions of extra qubits). Only "QRAM at unit cost" kept growing, and the left panel of
  `m9_tag_compare.png` puts the new points near that line (see [Why this avoids QRAM](#why-this-avoids-qram)
  for why that is not a QRAM-free sieve).
- Example: d52_s5_b20 (1/P = 2^21.5) needs 1,361 Grover iterations (2^27.6 Toffolis) against 2^21.5 classical
  decodes (2^37.2 AND gates).
- The classical side of Level 1, random sampling of cells, is a weak search (Buchmann and Ludwig 2006, in
  [Prior work](#prior-work)).

*Level 2, against the best classical enumeration measured here,* with the same per-node arithmetic as AND gates
(C_node = 2·Wc + 4·Wn + 2·wx = 118 to 126, which favours the classical side). The classical bar is, per
instance, the cheaper of re-randomised extreme pruning and the full enumeration tree (the full tree wins only
at d = 28). Extreme pruning is run for real (`enum_rerand`): each trial re-randomises the basis, re-reduces it
with BKZ-20 and runs one pruned enumeration, and it is priced at (mean tree nodes + mean re-reduction nodes,
fplll's own count) × trials / successes, with the pruner's coefficients or with coefficients re-optimised for
that price, whichever is cheaper.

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
  log2(1/P) ≈ log2(nodes) − 2.3 (measured median), that means about 2^21.7 nodes, or 2^17.8 with P known; the
  best classical search needs 2^18.2 at d = 56. Classical enumeration shares the work of a node among its
  whole subtree; each Grover iteration decodes a full path, O(d²) arithmetic.
- **Why the baseline is measured.** These instances have 1 to 12 solutions, and a pruned tree succeeds if it
  keeps *any* of them; measured trees succeed far more often (median 44 %) than fplll's one-target model
  predicts (1.4 to 2.0 % at d = 56). That model would overstate the classical cost by 2.15 bits and suggest a
  crossover near d = 59 (grey line in the right panel of `m9_tag_compare.png`), an artefact
  ([corrections.md](corrections.md#3-a-crossover-near-d--59-withdrawn)).
- In 20 % of trials (median) the re-reduced basis already holds a solution. These count as classical
  successes: the re-reduction is a search too, and its nodes are paid for.
- **Other classical baselines.** Against best-first discrete pruning, where every cell is decoded from scratch
  as in the quantum circuit, the gain ranges from −3.0 to +4.2 bits and is positive on 20 of 47 instances.
  Against the full enumeration tree alone it ranges from −3.6 to +12.5 bits.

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

## What this does not show

- **A gain over the best classical algorithm** (M9 Level 2). The classical side is fplll's enumeration with its
  default pruner; better-tuned pruning would only strengthen it.
- **Any gain in time.** M6 to M9 count gates, as M4 does: no error correction, no clock speed, Clifford gates
  not priced, so every quantum figure is optimistic. M10 adds error correction ([hardware.md](hardware.md)).
- **Some classical costs.** BKZ preprocessing is the same for both sides and is not counted. Re-randomisation
  is priced at the enumeration nodes of its BKZ-20 re-reduction; its LLL and size-reduction work is not
  counted, which favours the classical side, as does taking the cheaper of two pruning strategies.
- **Larger dimensions.** d = 60 was started but not finished: listing every solution took 30 minutes to 3.4
  hours per instance at d = 56, with eight runs sharing the machine.

Known P is M4's convention and gives the quantum side about 2 bits more than the unknown-P rule of Doriguello
et al. (Fact 7, 3.1·√(1/P) oracle calls). Both are reported.

## Prior work

**What is ours.** The algorithm is Ludwig's (2003 paper, 2005 thesis), and the cells are Aono–Nguyen's. Ours:
- **non-uniform per-level weights on the tags,** where Ludwig's index digits are uniform. Amplitude
  amplification with a non-uniform sampler is Göpfert et al.'s mechanism; we found no paper that applies it to
  Ludwig's search;
- **the concrete circuit** (fixed-point arithmetic, guard bits), verified exactly, simulated in full and
  compared with measured classical enumeration. We found no paper that does this for a Grover search for short
  lattice vectors.

This check covers the papers listed here, not a systematic survey.

**Where the idea comes from.**
- **Ludwig, ISAAC 2003** ("A faster lattice reduction method using quantum search") runs Grover over
  Schnorr's random sampling, with the oracle decoding the Grover index into a lattice vector inside the
  circuit: his ENUM "mimics Schnorr's algorithm SA; only the random bits are replaced by the input index"
  (Sec. 4). No stored list; uniform search; target ‖b‖² ≤ 0.99·‖b₁‖²; asymptotic analysis, no circuit.
- **Ludwig, PhD thesis, TU Darmstadt, 2005** (Ch. 4) is the algorithm this toy implements. QSR (Alg. 10) runs
  Grover over the generalised search space V_{c,B} (Def. 16), where level j takes any of the c_j integers
  nearest its centre (c_j from the Gram–Schmidt profile, in practice powers of two). Its oracle
  (SamplePredicate, Alg. 11) decodes the index level by level, zig-zagging around the centre, and adds up ‖v‖²
  without forming v: our decoding and norm, with uniform tags. (As printed, its offset formula (−1)^z·⌊z/2⌋
  would repeat 0; the comments beside it fix the intended range.) The basis sits in registers the oracle uses
  "like global read-only variables": no QRAM. The analysis is asymptotic: "it is therefore pointless to try to
  compare the O-constants" (Sec. 4.3). **We differ in two ways:** non-uniform dyadic tag weights, and the
  target ‖v‖ ≤ 1.05·GH.
- **Aono and Nguyen, EUROCRYPT 2017** define the cells and tags. Our decoding is their Alg. 3, and their
  Sec. 4.3 shows that Schnorr's sampling (so Ludwig 2003, with tags in {0, 1}) and Fukase–Kashiwabara are
  special cases of discrete pruning. M9's best-first baseline mimics their classical algorithm. No quantum
  algorithm.
- **Buchmann and Ludwig, ANTS 2006** define V_{c,B} classically (Sec. 5.3), our per-level tag ranges but
  enumerated uniformly and in full, and replace random sampling with a systematic walk because sampling misses
  at least a third of the points in |S| draws (Sec. 3.2).
- **Göpfert, van Vredendaal and Wunderer, PQCrypto 2017** (eprint 2017/221) use amplitude amplification with a
  non-uniform sampler built from uniform bits (Sec. 4.1) in a quantum hybrid attack on LWE: the mechanism of
  our coin register. Their optimal sampling (Def. 2, Sec. 5) was not tried here. No circuit.
- **Laarhoven, Mosca and van de Pol, PQCrypto 2013** state why a computed list needs no QRAM (Sec. 1.3.2) and
  note that "there seems to be no simple way to apply quantum search to the enumeration algorithms that are
  currently used in practice" (App. C.1).

**The same goal by other routes.**
- **Aono, Nguyen and Shen, ASIACRYPT 2018** (eprint 2018/546): a square-root speed-up of enumeration with
  cylinder or discrete pruning through Montanaro's quantum backtracking over the enumeration tree (for discrete
  pruning, over the tree of best cells chosen with Ambainis–Kokainis tree-size estimation, Sec. 7). Stronger
  than plain Grover over sampled cells; asymptotic. They cite Ludwig only as related work.
- **Bindel, Bonnetain, Tiepelt and Virdia, CRYPTO 2024** (eprint 2023/1423) lower-bound that backtracking with
  extreme cylinder pruning under a depth limit ([mlkem.md](mlkem.md#quantum-backtracking-bbtv)). They list
  "the extension of this work to other pruning techniques, such as discrete pruning" as open (Sec. 1).
- **Bai, van Hoof, Johnson, Lange and Ngo, ASIACRYPT 2023** give a concrete circuit for backtracking
  enumeration and its resource estimates.
- **Cao, Wang and Gao, 2024** (Research Square preprint; no peer-reviewed version found): nested Grover search
  level by level over the best cells; asymptotic, in the QRAM model.
- **Chen, Chung and Lai, QIC 2018** (arXiv 1709.00378): Grover with minimum finding over 3^n candidates computed
  from an index, which "does not need quantum RAM model for accessing classical memories"; a provable SVP
  algorithm, not pruned enumeration; asymptotic.
- **Prokop, Wallden and Joseph, IEEE TQE 2025** (arXiv 2402.13895): a concrete Grover oracle for SVP over a box
  of coefficients, with the basis in qubit registers (no QRAM), no centres, pruning or cells; compiled to
  Clifford+T with Quipper (n = 2 to 50, extended to about 100) but not simulated, and with no measured
  classical baseline.

**Context.** Gama, Nguyen and Regev, EUROCRYPT 2010 (extreme pruning) is the classical bar, run through fplll's
pruner and enumeration.

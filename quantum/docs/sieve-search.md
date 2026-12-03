# Sieve search: Grover over a stored list, which needs QRAM (M1 to M4)

[Overview](../README.md) · **Sieve search** · [Enumeration search](enumeration-search.md) ·
[Hardware](hardware.md) · [ML-KEM](mlkem.md) · [Running](running.md) · [Corrections](corrections.md)

**In short:** the oracle is exact (measured, M1 and M2), and the cost of a memory lookup decides the result
(estimated, M4): with lookups of about N Toffolis, quantum search is cheaper only for a bounded range of N;
select-swap QROM makes it cheaper by a constant factor, paid for with extra qubits; only QRAM at unit cost
keeps the gain growing as √N. The published ML-KEM gains all assume that last model
([mlkem.md](mlkem.md#m5-published-models-for-ml-kem)).

This is the optional toy circuit the mentors agreed to. It illustrates one step of a lattice sieve, the
partner search, which is the step that Grover-based quantum sieves speed up (Laarhoven, Mosca, van de Pol
2015; AGPS20; Doriguello et al. 2024). Quantum-walk sieves (Chailloux–Loyer 2021, Part A of `model/`)
restructure the search differently and are not modelled here. **It is not an attack and must not be
extrapolated to ML-KEM.**

## Where this sits in the attack

The primal attack on ML-KEM runs BKZ with block size β ≈ 406 (ML-KEM-512). BKZ calls an SVP oracle, a
sieve, in dimension about β. The sieve keeps a list of about 2^(0.2075 β) vectors and spends its time on
one search: for a vector v, find a list vector w with ‖v − w‖ < ‖v‖ or ‖v + w‖ < ‖v‖, that is,
2 |⟨v, w⟩| > ‖w‖². Grover search does this search with about √(N/M) oracle calls instead of N/M checks,
where N is the number of candidates and M the number of partners among them. This experiment builds that
oracle as a circuit.

## The circuit (`oracle.py`)

v is classical and is written into the circuit as constants. The list of N vectors with b-bit signed
coordinates is classical data, read through a QROM. One oracle call:

1. QROM load: |i⟩ → |i⟩|wᵢ⟩|‖wᵢ‖²⟩. The norm is stored with the vector, as sieves do. The predicate's
   answer is **not** precomputed.
2. Compute acc = ‖w‖² − 2⟨v,w⟩ with controlled constant additions, one per bit of w, then Z on the sign bit.
   This flips the phase when ‖v − w‖ < ‖v‖.
3. Compute acc = ‖w‖² + 2⟨v,w⟩, then Z on the sign bit. This flips the phase when ‖v + w‖ < ‖v‖. The two
   tests cannot both be true.
4. Uncompute the arithmetic and the QROM.

Gates used: X, CX, Toffoli, H, Z, so each Toffoli count is read directly off the circuit. The closed forms
are in `oracle_counts.py`, which needs no Qiskit.

Simplifications compared with an optimised circuit, which make the gate counts higher than they could be:
- a naive QROM, with two n-controlled gates per entry. Unary iteration (Babbush et al. 2018) needs N − 1
  Toffolis per lookup, and select-swap QROM (Berry et al. 2019) about 2√(N m) for m output bits, paid for
  with extra qubits. M4 uses all three;
- Cuccaro ripple-carry adders, one W-bit adder per bit of w;
- multi-controlled gates built as Toffoli V-chains with clean ancillas.

**Where the data comes from** (`lattice_toy.py`, `instances.py`): a Gauss sieve in numpy runs on random
q-ary lattices of dimension d. Every time it searches its list for a partner, the experiment can take N
random list vectors as the bucket (the candidates an LSF-style sieve would hand to the search).
Coordinates are rounded to b bits for the circuit.

**Why the simulation can go past 30 qubits.** Apart from the index register, every gate permutes basis
states, so the state never has more than N branches with a non-zero amplitude. Aer's matrix-product-state
method then simulates it exactly. The circuit is not transpiled, because Aer's 63-qubit limit is only
checked at transpilation and Aer runs X/CX/CCX/H/Z directly.

## Results

All runs used the Docker image (Qiskit 2.6.2, Qiskit Aer 0.18.4, lattice-estimator at the pinned commit
7d59f86). How to run each one: [running.md](running.md).

**M1, oracle check (measured).** 160 circuits built from real sieve search problems (d = 8 to 16, N = 4 to
16, b = 3 to 6). All 1664 basis inputs were checked, with 0 phase errors and 0 work registers left dirty.
Rounding to b bits changes the partner answer on 12 to 15 % of entries at b = 3, 1 to 7 % at b = 4, 0 to 2 %
at b = 5 and at most 0.1 % at b = 6 (`m1_quantisation.csv`).

**M2, Grover run: the circuit behaves as ideal Grover (measured).** Setting A (d = 8, b = 5, N = 8) uses 74
qubits and setting B (d = 12, b = 5, N = 16) uses 98. Over M = 0 to 8 and every iteration count, the
simulated success probability equals sin²((2k+1)θ) to within 10⁻⁶, which is the rounding of the CSV.
In one setting B instance, rounding marked 8 entries where the exact data has 7 partners: the circuit then
finds a true partner with probability 0.44 instead of 0.50. At these sizes Grover gains nothing: with
N = 16 and M = 1, three iterations (three oracle calls) reach 0.96, against 8.5 expected classical checks.

**M3, circuit size: where the gates go (measured).** Loading the list (QROM) grows linearly with N. The
arithmetic grows with d·b·W and does not depend on N. With b = 5, QROM dominates from N ≈ 2^5 (d = 2), and
from between 2^8 and 2^9 (d = 32). Qubit count grows with d·b and barely with N: 74 qubits for setting A,
about 210 for d = 32, b = 5. The closed form `oracle.formula` matches all 135 built circuits exactly.

**M4, memory models: classical vs quantum for one search, M = 1 (estimated).** Gate counts only,
optimistic for the quantum side (`m4_crossovers.csv`):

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
- **Lookups with about N Toffolis per call** (naive and unary-iteration QROM, and the bucket-brigade QRAM
  priced by Doriguello et al.): quantum is cheaper only in a bounded window of N.
- **Select-swap QROM**: the lookup costs about 2√(N m) Toffolis. Quantum then stays cheaper for every N on
  the grid, but only by a constant factor, because lookup and classical scan both grow linearly over the √N
  iterations. It pays for this with (k − 1)m extra qubits, about √(N m), and with about N m data CNOTs
  that a Toffoli count ignores. A metric that prices Clifford gates, such as Doriguello's active volume,
  would add that linear cost back. M12 does, and the CNOTs set the runtime ([hardware.md](hardware.md#m12-the-sieve-search-on-the-roadmap)).
- **QRAM at unit cost**: only here does the advantage keep growing as √N.

So "bounded window" holds only for a Toffoli count with linear-cost lookups. It is not a general result.

## Prior work

- **Laarhoven, Mosca, van de Pol 2015** (DCC, eprint 2014/907) put Grover search inside the partner search
  of sieves, which is the step this toy builds. Their exponents are asymptotic.
- **AGPS20** (Albrecht, Gheorghiu, Postlethwaite, Schanck, Asiacrypt 2020, eprint 2019/1161) is the closest
  prior circuit-level study, and M5's Kyber/MATZOV models come from it. Two differences from this toy:
  - Their Grover predicate is an XOR-and-popcount filter on short hashes (Sec 2.4 and Sec 4), because
    popcount "is significantly cheaper than an inner product" (p.8). This toy evaluates the exact
    inner-product test, like the plain sieves of Doriguello et al.
  - qRAM has unit cost in all their metrics (see M5).

  With the Gidney–Ekerå error-correction metric, they report a quantum gain of a factor 2^1.8 at d = 352,
  2^7.1 at d = 544 and 2^14.4 at d = 824, against 2^9.5, 2^14.7 and 2^22.5 from the naive 0.292d − 0.265d
  exponents (Sec 7.1, p.26).
- **Doriguello et al. 2024** (eprint 2024/1692) cost plain NVSieve and GaussSieve circuits with κ = 32-bit
  fixed-point arithmetic, a priced bucket-brigade QRAM (N − 2 Toffolis per access, Lemma 9 p.22), Grover
  with unknown M (Fact 7 p.21) and surface-code active volume. `model/doriguello.py` implements it (Part B).
  Before quoting this toy's gate counts as representative, note the open differences:
  - b-bit coordinates here, against κ = 32;
  - v folded into constant additions here, against general multipliers there;
  - known M = 1 here (M4), against Fact 7 there;
  - Toffoli counts here, against active volume there, which also prices the Clifford data writes of the
    lookup.
- **QROM costs.** Unary iteration is 4L − 4 T gates, L − 1 Toffolis, over L entries (Babbush et al. 2018,
  arXiv 1805.03662, Sec III). Clean select-swap ("QROAM") is ⌈N/k⌉ + m(k − 1) Toffolis to compute and
  ⌈N/k⌉ + k to uncompute, with (k − 1)m extra qubits (Berry et al. 2019, Quantum 3, 208, Sec 3.1 p.9; after
  Low, Kliuchnikov, Schaeffer 2018, arXiv 1812.00954).
- **Cho, Hhan, Kim, Lee, Shen 2024** (eprint 2024/1700) argue that, under reasonable assumptions, a quantum
  speed-up of lattice sieving requires QRAM. That agrees with M4: the gain that keeps growing with N appears
  only with QRAM at unit cost.

## What this does not show

- Any gain in time: these are gate counts, with no error correction, no clock speed, no depth limit
  (MAXDEPTH) and no parallelism. A logical Toffoli costs many orders of magnitude more than a classical AND,
  so M4 is optimistic for the quantum side. M12 adds error correction and a clock for the quantum side, but
  no classical time to compare with.
- Searches with no partner. A Gauss sieve ends the reduction of every vector with a search that finds none
  (M = 0). Grover cannot stop early there, and Doriguello et al. pay about 9.2√N·log₃(1/δ) queries for it
  (Fact 7 p.21). M4 only costs M = 1 with M known, which favours the quantum side.
- The cost of the rest of the sieve (sampling, bucketing, list updates) or of BKZ. Grover only replaces the
  partner search.
- Anything about ML-KEM directly. A toy LWE instance is not a small ML-KEM instance. The ML-KEM numbers are
  only those of [mlkem.md](mlkem.md).

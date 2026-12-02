# Part 3: QAOA on the shortest vector problem, and why we use Grover

Parts 1 and 2 use **Grover search** inside a lattice attack. A second family of quantum methods treats
the shortest vector problem (SVP) as an **optimisation problem**: write the length of a lattice vector
as an energy and let a quantum algorithm look for the lowest energy. The best-known such method is
**QAOA**, the Quantum Approximate Optimization Algorithm (Farhi, Goldstone and Gutmann 2014).

We built QAOA for SVP, ran it on small lattices, and compared it with Grover on the same problem.
This page explains how it works, what we ran and what came out, and why we chose Grover for this
project.

Every result is labelled **measured**, **sourced** or **estimated**, as in the rest of the repository.

**In short:**
- **What we ran (measured).** QAOA on 8 small lattices (d = 4 to 6 coefficients, 8 to 12 qubits), at depth
  p = 1 to 6, with two training scores, simulated exactly. The simulation matches Qiskit's own circuit on
  every lattice, and fplll confirms the shortest vector of every lattice.
- **QAOA works, but only a little (measured).** At depth 6, one measurement returns the shortest vector
  in 6 to 10 % of shots (median per dimension). That is 4 to 13 times more often than a random bit string.
  The best run of all reaches 11.8 %. Going deeper helps slowly, and sometimes not at all.
- **Grover does much better on the same problem (computed from Grover's exact formula).** Same qubits, same cost
  function, applied the same number of times: after 6 steps Grover's median success is 77 to 100 %.
  Stopped at its best count (4 to 12 iterations), it succeeds with at least 99.5 % on every lattice.
  It needs no training, and its success curve is known in advance.
- **QAOA has hidden costs (measured).**
  - Training the angles took about 34,000 score evaluations per lattice with the mean-energy score
    (6,000 to 29,000 with CVaR). On hardware, each one is a batch of shots. Classical brute force checks at most 728 vectors.
  - With the standard score, 27 to 45 % of shots return the zero vector, whose penalty sits just above
    the answer.
  - The zero-vector penalty adds 2^d − 1 multi-qubit terms to the circuit.
- **The literature agrees (sourced).** Prokop and Wallden (2025) fit QAOA's run time at about
  2^(0.695·d), against 2^(0.5·d) for Grover, "a bit worse than the fault-tolerant Grover approach".
  Albrecht et al. (2023): "we do not expect to do better than Grover".
- **Why we chose Grover.** Quomms sizes attacks for a fault-tolerant quantum computer with many
  logical qubits: the Alice & Bob roadmap of M10 and M11. QAOA's strengths are short circuits on
  today's noisy hardware, and they don't count there. Its weaknesses do: no guarantee, training, and a
  low success rate. Grover has a proven square-root speed-up, and it fits inside the real attacks as
  one step of a sieve or an enumeration (parts 1 and 2). QAOA would have to solve the whole SVP in one
  register.

## 1. SVP as an optimisation problem

A lattice vector is v = x₁b₁ + … + x_d b_d, with whole-number coefficients xᵢ and basis vectors bᵢ
(the rows of B). Its squared length is

  E(x) = ‖xB‖² = x G xᵀ, with G = B Bᵀ (the Gram matrix).

SVP asks for the **x ≠ 0 with the smallest E(x)**. So the shortest vector is the lowest point of an
"energy landscape" over the integer coefficients. `results/quantum/qaoa_svp_landscape.png` draws that
landscape for a 2-dimensional lattice: the shortest vector is the deepest valley next to the origin.

![Energy landscape of a 2-dimensional lattice](../results/quantum/qaoa_svp_landscape.png)

Two things have to be fixed before a quantum computer can search this landscape:

1. **The coefficients must fit in a few qubits.** We use the simplest encoding, two qubits per
   coefficient: xᵢ = z₂ᵢ − z₂ᵢ₊₁ ∈ {−1, 0, 1}, where z are the qubit values (as in Albrecht, Prokop, Shen,
   Wallden 2023, who call it the naive encoding). So d coefficients need n = 2d qubits, and only lattice
   vectors whose coefficients in the (LLL-reduced) basis are all −1, 0 or 1 can be found. A random bit
   string gives xᵢ = 0 with probability ½ (bits 00 or 11) and ±1 with probability ¼ each.
2. **The zero vector must be excluded.** x = 0 has energy 0, so without a correction it is always the
   lowest state. We give every bit string that decodes to x = 0 the energy P = ‖b₁‖² + 1. Because b₁ is
   itself a lattice vector, λ₁² ≤ ‖b₁‖² < P: every shortest nonzero vector stays strictly below the
   penalty, and the penalty needs no knowledge of the answer.

The energy is then a function of the bits, which is the input format of QAOA (a diagonal "cost
Hamiltonian" H_C = E/P, scaled to order 1).

## 2. How QAOA works

QAOA is a short quantum circuit with a few adjustable angles, wrapped in a classical optimisation loop.

1. **Start in a uniform superposition** |+⟩^⊗n: every bit string, so every candidate vector, is equally
   likely.
2. **Cost layer, exp(−iγ H_C).** Each bit string picks up a phase proportional to its energy: short
   vectors turn by a small angle, long vectors by a large one. Nothing measurable changes yet; the
   information sits in the phases.
3. **Mixer layer, exp(−iβ Σ Xⱼ).** Every qubit is rotated, so amplitude flows between bit strings that
   differ in one bit. Because of the phases from step 2, the flows interfere. With well-chosen angles,
   amplitude collects on low-energy (short) vectors.
4. **Repeat** steps 2 and 3 p times (the depth p), with angles γ₁…γ_p and β₁…β_p, then **measure**. One
   measurement gives one candidate vector.
5. **A classical optimiser tunes the 2p angles.** It runs the circuit, estimates a score from the
   measurements, changes the angles, and repeats until the score stops improving. Only then is the
   circuit used to sample answers.

We tried two scores:
- **mean**: the expected energy ⟨H_C⟩, standard QAOA;
- **CVaR (α = 0.1)**: the mean energy of the best 10 % of the measurement outcomes (Barkoutsos et al.,
  Quantum 4, 256, 2020). It ignores the bad tail, which suits a search where only the best sample
  counts. Its limit is built in: once 10 % of the probability sits on the shortest vector the score
  cannot improve, so the optimiser has no reason to push P(success) past about 0.10.

**QAOA and Grover are close relatives.** A Grover iteration is also "phase, then mix":
- the oracle is a cost layer whose phase is −1 for marked strings and +1 for the rest;
- the diffusion is a mixer, the reflection about the uniform superposition;
- the angles are not trained: theory fixes them, and the success probability after k iterations is
  known exactly, sin²((2k+1)θ) with sin²θ = M/N (M marked strings out of N).

So QAOA is a relative of Grover with three differences: a graded phase instead of a yes/no phase, a
mixer of independent single-qubit rotations instead of Grover's reflection about the uniform
superposition (a global operation that exp(−iβ Σ Xⱼ) cannot reproduce for any β), and angles found by
trial instead of by proof. (The variant with Grover's reflection as mixer is called Grover-mixer QAOA.)
One QAOA layer and one Grover iteration each apply the cost function once, so the results below compare
them step for step. That is a count of cost-function applications, not of gates: see the caveats in
section 5.

One real difference is in QAOA's favour: **Grover needs a threshold** (mark every vector with
‖v‖ ≤ R), while QAOA only minimises and needs none. In practice the threshold is not a problem. Part 2
uses R = 1.05·GH, which follows from the lattice volume alone, and Dürr–Høyer minimum finding turns
Grover into a minimiser at a constant-factor cost (expected time at most (45/4)√N + (7/10)·lg²N steps;
Dürr and Høyer 1996, Lemma 2).

## 3. The circuit

The cost layer exp(−iγ H_C) is diagonal. Written in Pauli Z operators (an exact Walsh–Hadamard
transform of the energy table), the length E(x) = x G xᵀ is cheap: each xᵢ = (Z₂ᵢ₊₁ − Z₂ᵢ)/2 is linear
in Z, so E only has two-qubit ZZ terms (2d² − d of them, one CX pair each). The zero-vector
penalty is what makes it expensive. "x = 0" means "every pair of qubits is equal", a condition on all
n qubits at once: the penalty is P·∏ᵢ(1 + Z₂ᵢZ₂ᵢ₊₁)/2, which expands into 2^d − 1 terms of weight 2, 4,
…, 2d. The number of terms grows exponentially with the dimension.

Gate counts from the Qiskit circuit, transpiled to {cx, rz, sx, x} (optimisation level 1), with generic
nonzero angles, so they describe the circuit and not one optimum.
The numpy statevector agrees with Qiskit's to better than 5·10⁻⁷ in every amplitude on all 8 lattices
(the CSV stores 0 at 6 decimals).

| d | Qubits | Pauli terms in H_C | Largest term (qubits) | CX gates, p = 6 | CX per layer | Depth, p = 6 |
|---|---|---|---|---|---|---|
| 4 | 8 | 39 | 8 | 480 | 80 | 507 |
| 5 | 10 | 71 | 10 | 888 | 148 | 891 |
| 6 | 12 | 123 | 12 | 1,512 | 252 | 1,437 |

The number of terms is 2d² − 2d + 2^d − 1: 2d² − d ZZ terms from the length and 2^d − 1 from the
penalty, d of them shared. The largest term always covers all 2d qubits: that is the zero-vector
penalty. The CX count per layer grows by a factor 1.7 to 1.9 with every extra dimension, following the
penalty's 2^d − 1 terms.

The `cx_count` and `depth` columns of `qaoa_svp.csv` are counted at each lattice's own CVaR optimum and
are slightly lower (452 to 480 CX at d = 4, for example): several of those optima end in layers with
β = 0, where the transpiler cancels gates. Such a "p = 6" optimum is effectively a shallower circuit,
because the warm start appends β = 0 layers and the optimiser sometimes leaves them there.
Prokop and Wallden's CM-QAOA avoids the penalty with a mixer that never leaves the zero vector's
subspace, but in their fits it scales worse (2^(0.895·m) at p = 3).

## 4. What we ran

Script: `quantum/qaoa_svp.py`. Run it from the repository root inside the container
(`docker run --rm -it -v "$PWD":/work adoptai-quomms`):

```
qpython -m quantum.qaoa_svp
```

| | |
|---|---|
| Lattices | 8 q-ary lattices (q = 3329, as in the rest of `quantum/`), LLL-reduced: d = 4 (seeds 3060, 3393), d = 5 (1444, 4005, 5374), d = 6 (1348, 1377, 1679) |
| Qubits | n = 2d: 8, 10, 12 |
| Instance rule | the shortest vector has all coefficients in {−1, 0, 1} (so the encoding can hold it) and is **not** a basis vector (so the search has something to do). Such lattices are rare: at d = 4 only two turned up below seed 5,400. The seeds are re-checked at run time. |
| Ground truth | λ₁² by exhaustive search over coefficients in [−3, 3]^d; checked independently with fplll's exact SVP solver on all 8 lattices (all agree). |
| QAOA | depth p = 1 to 6; two scores (mean, CVaR α = 0.1); COBYLA from 8 random starting points per (lattice, p, score), plus a warm start from the depth p − 1 optimum with one layer added, at most 200·p evaluations per start |
| Simulation | exact statevector in numpy (no noise, no shot noise). At the CVaR p = 6 optimum, the numpy state is checked against Qiskit's `Statevector` of the real circuit (H, `PauliEvolutionGate`, RX), which is then transpiled to {cx, rz, sx, x} for gate counts. |
| Reported | P(success): the probability that one measurement returns a shortest nonzero vector (+v or −v, every bit pattern that decodes to it); the same for a random bit string; Grover's exact P(success) on the same register; the number of score evaluations the optimiser used; the classical brute-force count 3^d − 1 |
| Output | `results/quantum/qaoa_svp.csv` (one row per lattice, score and p), `qaoa_svp_summary.csv` (medians), `qaoa_svp.png`, `qaoa_svp_landscape.png` |

A full run takes about 36 minutes in the Docker image on a laptop (2,184 s): 412,329 score
evaluations in total. `qpython -m quantum.qaoa_svp --figures` redraws both figures from the two CSVs in
seconds. It rebuilds the state in the right panel from the stored angles and checks it against the
stored P(success).

## 5. Results (measured, exact simulation)

**Success per shot** (median over the lattices of each dimension; `qaoa_svp_summary.csv`):

| d (qubits) | Random bit string | QAOA, mean energy, p = 1 / 3 / 6 | QAOA, CVaR, p = 1 / 3 / 6 | Grover, k = 1 / 3 / 6 iterations | Grover at its best k | Classical brute force |
|---|---|---|---|---|---|---|
| 4 (8) | 2.3 % | 5.6 / 8.3 / 10.0 % | 9.8 / 10.0 / 10.3 % | 19.7 / 74.4 / 77.1 % | ≥ 99.6 % (k = 4 to 6) | 80 vectors |
| 5 (10) | 1.6 % | 6.8 / 6.5 / 7.2 % | 7.5 / 9.6 / 10.0 % | 13.5 / 59.1 / 99.7 % | ≥ 99.5 % (k = 6 to 8) | 242 vectors |
| 6 (12) | 0.8 % | 5.0 / 5.4 / 5.9 % | 5.8 / 7.6 / 10.0 % | 6.9 / 33.7 / 83.4 % | ≥ 99.5 % (k = 8 to 12) | 728 vectors |

**What QAOA costs** (per lattice; `qaoa_svp.csv`):

| d | Score evaluations to train p = 1 … 6, mean energy | … CVaR | Shots per success at p = 6 (mean energy) | Shots that return the zero vector, p = 6, mean energy |
|---|---|---|---|---|
| 4 | 33,070 | 5,900 | 8 to 12 | 27 to 32 % |
| 5 | 33,736 | 15,314 | 12 to 21 | 42 to 45 % |
| 6 | 34,851 | 28,597 | 15 to 17 | 40 to 42 % |

(evaluation counts are medians.)

What the numbers show:

1. **QAOA does steer the search.** Its lead over random bit strings grows with the dimension: 4.5 times
   at d = 4, 8.8 times at d = 6 (mean energy, p = 6), up to 13 times with CVaR. The right panel of the
   figure shows the shift: QAOA moves probability from medium-length vectors onto the shortest one.
2. **Its success per shot still falls with size,** 10.0 → 7.2 → 5.9 % from d = 4 to 6 (mean energy,
   p = 6). The lead grows only because random guessing falls faster (2.3 → 1.6 → 0.8 %). With CVaR,
   success levels off near 10 %, because the score gives no reward beyond that (section 2); individual
   lattices end between 7.1 and 10.6 %.
3. **A low energy does not mean a correct answer.** With the mean-energy score, the average energy at
   p = 6 is only 1.08 to 1.15 times λ₁²: by its own measure the optimiser did well. But 27 to 45 % of
   the shots return the zero vector. Its penalty P = ‖b₁‖² + 1 is only 0.6 to 11 % above λ₁² on these
   lattices, and x = 0 has 2^d encodings (00 or 11 in every pair), so the zero vector is a cheap place
   to put probability. A larger penalty would separate them, but it also compresses every real vector
   into a smaller part of the energy scale.
4. **Deeper is not reliably better.** With the mean-energy score, P(success) went *down* in 10 of the
   40 steps from p to p + 1, by up to 0.9 percentage points. The optimiser minimises average energy, not
   success, and can trade the exact answer for many near-short vectors (or the zero vector).
5. **Training is the dominant cost.** About 34,000 score evaluations per lattice with the mean-energy
   score, 6,000 to 29,000 with CVaR (medians per dimension). With the mean-energy score at p = 6 the
   optimiser used 10,053 to 10,800 of the 10,800 evaluations it was allowed (9 starts × 1,200), so most
   starts stopped at the budget, not at convergence. On hardware, each evaluation is an expectation
   value that needs many shots. Classical brute force checks at most 728 vectors in total.
6. **Grover, step for step, wins.** Each Grover iteration and each QAOA layer applies the cost function
   once. After 6 steps Grover's median success is 77 to 100 %, against 6 to 10 % for QAOA. At its
   best iteration count Grover succeeds with at least 99.5 % on every lattice.
   Two caveats in fairness to QAOA:
   - Grover must stop at the right count. On d4_s3060 its best count is 4; by k = 6 it has overshot to
     55 %, which pulls the d = 4 median at k = 6 down to 77 %. When the number of solutions is
     unknown, standard variants (BBHT, Dürr–Høyer) handle this at a constant-factor cost.
   - Grover is given the exact threshold λ₁² and the exact number of solutions, which fixes its best
     k. QAOA gets neither. With a practical threshold such as 1.05·GH, more vectors would be marked.
   - We did not build a Grover oracle for this 2-qubit encoding, so the comparison is per application
     of the cost function, not per gate. A real threshold oracle computes E with arithmetic, compares
     and uncomputes, which costs more gates than one QAOA cost layer. Parts 1 and 2 build Grover oracles for the real attack steps
     and count their gates.

![QAOA and Grover success per shot, and what one measurement returns](../results/quantum/qaoa_svp.png)

## 6. Why QAOA is not worth it here, and why we chose Grover

1. **We are building for a fault-tolerant machine.** Quomms asks when an attack would fit on
   error-corrected hardware such as Alice & Bob's 2026–2034 cat-qubit roadmap (M10, M11), with logical
   qubits. QAOA was designed for the opposite situation: today's noisy machines, with few qubits, short
   circuits and no error correction. Prokop and Wallden name exactly this as its advantage: "Grover
   requires exponential depth, while each run of constant p fixed-angles QAOA requires polynomial
   depth". Once error correction removes the depth limit, total work is what matters, and there
   Grover is ahead.
2. **Grover's speed-up is proven; QAOA's is not.**
   - Grover finds one of M marked items among N in about (π/4)·√(N/M) iterations. The success
     probability after k iterations is known in advance; our part 1 circuits follow it to within
     10⁻⁶ (M2), and part 2 runs the full search on lattices up to d = 48 (M7).
   - QAOA is a heuristic. Here it plateaus at 4.8 to 11.8 % per shot on individual lattices at p = 6 (medians 6 to 10 %). The fitted trend in the literature
     is exponentially worse than Grover: about 2^(0.695·m) against 2^(0.5·m) (Prokop and Wallden 2025,
     m the lattice dimension, in their relaxed one-qubit-per-coefficient model).
   - Albrecht et al. (2023) expect "at most a small constant improvement to Grover" from any such
     variational method.
3. **On the same problem, Grover needs far fewer steps** (section 5): ≥ 99.5 % success in 4 to 12
   iterations, against a best of 11.8 % for QAOA after 6 layers and tens of thousands of training
   evaluations.
4. **QAOA has to be trained for every instance, and the training can mislead.**
   - The angles are found by trial, here 6,000 to 35,000 evaluations per lattice.
   - The score it optimises, average energy, rewards the zero vector and near-short vectors almost as
     much as the answer.
   - Fixed angles transferred from small instances save the training (Prokop and Wallden), but they are
     a heuristic too.
   - Grover's "angles" are fixed by theory.
5. **Grover fits inside the attacks; QAOA does not.**
   - Real attacks on ML-KEM run BKZ, which calls an SVP solver in dimension about 406 to 874 many times.
   - In parts 1 and 2, Grover replaces one well-defined step: the sieve's partner search, or the
     search over enumeration cells. The classical structure that makes the attack efficient (lattice
     reduction, sieving, pruning) stays in place.
   - QAOA as studied here encodes the whole SVP in one register and throws that structure away. It
     needs about (3/2)·n·log₂n qubits just to be sure the answer is in the search space (Joseph et al.
     2021; Albrecht et al. 2023), and the zero-vector penalty or constrained mixer grows with n.
6. **Combining them gives Grover back.** On a fault-tolerant machine, QAOA's output could be boosted
   with amplitude amplification, about √(1/P) repetitions of the QAOA circuit and its inverse. That is
   Grover with QAOA as the sampler. It is the structure part 2 already builds, a circuit that prepares
   a non-uniform distribution over candidates followed by amplitude amplification, and part 2
   measures how far that gets.

**What QAOA is good for here:** showing what the problem looks like. "The secret is the deepest valley
in an energy landscape" is the clearest picture of SVP for a non-specialist, and QAOA visibly moves
probability into that valley. It also needs no threshold, and at toy sizes it uses few qubits and short
circuits. So it works as a demonstration, but it is not an attack.

| | Grover (parts 1 and 2) | QAOA (part 3) |
|---|---|---|
| Speed-up | proven square root | none proven; fitted about 2^(0.695·m) vs Grover's 2^(0.5·m) (sourced) |
| Success per shot | known in advance; ≥ 99.5 % at the best count here | found by trial; 4.8 to 11.8 % here (p = 6) |
| Training | none | 6,000 to 35,000 evaluations per lattice here |
| Needs a length threshold | yes (1.05·GH, or Dürr–Høyer minimum finding) | no |
| Circuit per run | deep (about √(N/M) iterations) | shallow (p layers) |
| Suited to | error-corrected machines: our setting | noisy near-term machines, small problems |
| Place in the attack | replaces one step of a sieve or an enumeration | the whole SVP in one register |

## 7. What this does not show

- **Noise or shot noise.** The simulation is exact. On hardware, every score evaluation would be an
  estimate from a finite number of shots, and every gate would be noisy.
- **A scaling law.** Three dimensions (d = 4 to 6) are too few to fit an exponent. The trend with size
  comes from the literature (Prokop and Wallden 2025, up to dimension 22).
- **Lattices in general.** The encoding only holds coefficients −1, 0 and 1, and the 8 lattices were
  chosen so that the shortest vector fits. A real attack needs more qubits per coefficient: about
  (3/2)·n·log₂n qubits in total to be sure the shortest vector is in the search space (Joseph, Callison,
  Ling, Mintert 2021, Theorem III.1, for lattices with an optimal Hermite normal form; Albrecht et al.
  2023 for HKZ-reduced bases).
- **Any statement about ML-KEM.** Nothing here scales to the block sizes of 406 to 874 that BKZ needs
  against ML-KEM. The ML-KEM figures in this repository are only those of M5.
- **The best QAOA variant.** Other mixers (Prokop and Wallden's CM-QAOA keeps the zero vector out
  without a penalty), fixed angles transferred between instances, and larger p were not tried.

## 8. Relation to the literature

- **Farhi, Goldstone, Gutmann 2014** (arXiv 1411.4028) introduced QAOA.
- **Barkoutsos, Nannicini, Robert, Tavernelli, Woerner 2020** (Quantum 4, 256) introduced the CVaR
  score used here.
- **Joseph, Callison, Ling, Mintert 2021** ("Two quantum Ising algorithms for the Shortest Vector
  Problem: one for now and one for later", Phys. Rev. A 103, 032433) write SVP as an Ising problem for
  quantum annealing. The ground state is the zero vector and the shortest vectors sit in the first
  excited level. Their binary encoding needs at most (3N/2)·log N + N + log D qubits (Theorem III.1,
  lattices with an optimal Hermite normal form, covolume D). Experiments on D-Wave up to dimension 7.
- **Albrecht, Prokop, Shen, Wallden 2023** ("Variational quantum solutions to the Shortest Vector
  Problem", Quantum 7, 933) use VQE with a CVaR score, in emulation up to dimension 28 with 28 qubits.
  They write that "we do not expect to do better than Grover", and that query-complexity bounds allow
  "at most a small constant improvement to Grover".
- **Prokop and Wallden 2025** ("Heuristic Time Complexity of NISQ Shortest-Vector-Problem Solvers",
  IEEE Transactions on Quantum Engineering 6; arXiv 2502.05284) tune QAOA angles once on dimensions 4 to
  10 and reuse them unchanged on dimensions 11 to 22, 100 instances each, depth p ≤ 3, with a relaxed
  encoding of one qubit per coefficient. Fitted heuristic run times: fixed-angle QAOA at p = 3 about
  2^(0.695m), CM-QAOA about 2^(0.895m), against 2^(0.5m) for black-box Grover (m the lattice dimension;
  Sec. 5.2). In their words QAOA is "a bit worse than the fault-tolerant Grover approach", with the
  advantage that "Grover requires exponential depth, while each run of constant p fixed-angles QAOA
  requires polynomial depth" (abstract). They call the exponents "heuristic estimates rather than
  rigorous analytical results".
- **Dürr and Høyer 1996** (arXiv quant-ph/9607014) turn Grover into a minimum finder: the minimum of N
  values with probability at least ½ in O(√N) steps.

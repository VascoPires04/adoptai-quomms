# What is known at ML-KEM sizes

[Overview](../README.md) · [Sieve search](sieve-search.md) · [Enumeration search](enumeration-search.md) ·
[Hardware](hardware.md) · **ML-KEM** · [Running](running.md) · [Corrections](corrections.md)

Our circuits work on lattices of dimension up to 56; an attack on ML-KEM runs BKZ with block size 406 to 874.
We do not extrapolate them. Everything on this page comes from published cost models, either quoted
(sourced) or run by us on our parameter sets (estimated). **None of it claims a break or changes the
classical security estimates.**

## M5: published models for ML-KEM

Primal uSVP under classical and quantum versions of the published sieving cost models
(`estimator/quantum_sieve_models.sage`, `results/quantum/m5_estimator_quantum.csv`, sourced). Bits saved by
the quantum version of each model:

| | β | ADPS16 core-SVP | ChaLoy21 | Kyber/AGPS20: naive / gates / T / depth×width | MATZOV/AGPS20: naive / gates / T / depth×width |
|---|---|---|---|---|---|
| ML-KEM-512 | 406 | 11.0 | 14.2 | 18.6 / 9.7 / 10.7 / 7.6 | 16.5 / 7.8 / 8.8 / 5.8 |
| ML-KEM-768 | 624 | 16.8 | 21.8 | 25.0 / 15.7 / 16.7 / 13.6 | 23.3 / 14.0 / 15.0 / 11.9 |
| ML-KEM-1024 | 874 | 23.6 | 30.6 | 32.4 / 22.7 / 23.6 / 20.5 | 31.0 / 21.1 / 22.1 / 18.9 |

The ChaLoy21 gain is taken against ADPS16 classical. These are gains under each model's own assumptions, not a
measured speed-up.

**Every quantum column assumes QRAM at unit cost**, the most optimistic of M4's memory models:
- All four AGPS20 quantum metrics allow "unit cost table lookups in the form of qRAM" (AGPS20 Sec 2.1, p.4),
  and the authors call a unit-cost qRAM gate "a powerful, and potentially unrealistic, resource" (Sec 7.1,
  p.26). So the Kyber and MATZOV columns assume it.
- ChaLoy21 assumes it too (see `results/quantum_band_limits.md`).
- ADPS16's quantum exponent 2^(0.265β) is the Grover speed-up of sieving "shown [54, 56]", that is,
  Laarhoven's PhD thesis and Laarhoven, Mosca, van de Pol 2015 (ADPS16, USENIX Security 2016, Sec 6, p.8).
  ADPS16 do not discuss quantum memory. Chailloux and Loyer place that result in the model "where QRAM
  operations can be done efficiently. Notice that Laarhoven's result is in this model" (arXiv 2105.05608v1,
  Sec 1, p.3), with QRAM "constructed efficiently, typically in time O(d + log(N))" (Sec 2.2, p.5).

The sieve search (M4) shows that this one assumption decides whether the gain keeps growing with N, and M12
shows that with it the list must sit in a QRAM outside the machine ([hardware.md](hardware.md#m12-the-sieve-search-on-the-roadmap)).

## `model/`: Part A and Part B

Two cost models in `quantum/model/`, each with its scope and every limit in
[`results/quantum_band_limits.md`](../../results/quantum_band_limits.md). Read that file before quoting a
number from them.

- **Part A, the Chailloux–Loyer ceiling** (eprint 2021/570; `model/ceiling_cl.py`,
  `results/quantum_ceiling_cl.csv`, estimated). A ceiling on the quantum gain of one SVP call under the CL
  quantum-walk model, not a cost. With QRAM access priced (CL Cor 1, access cost r^(1/3)) the gain at
  ML-KEM-512 is about 4 bits (3.65 to 4.02); with QRAM access at unit cost (CL Thm 1) about 13 to 14 bits
  (13.10 to 14.41).
- **Part B, Doriguello et al.'s costing** (eprint 2024/1692; `model/doriguello.py`, `model/doriguello_run.py`,
  `results/quantum_doriguello.csv`, estimated). Plain NVSieve and GaussSieve, priced QRAM and surface-code
  error correction, whole run of one SVP sieve. It reproduces the paper's Tables 3 and 4 within 1 % at
  D = 400. Its net bits compare the quantum sieve with **the same plain sieve on one classical core**, not with
  the best classical sieve, and they always go with physical qubits: for ML-KEM-512, GaussSieve, 26.2 bits with
  at least 6.5·10^27 physical qubits. Its crossovers (D = 110 to 162) are lower than the paper's statement, for
  a reason not yet found.
- **M11** runs Part B's sieves through Alice & Bob's estimator instead of surface codes
  ([hardware.md](hardware.md#m11-doriguellos-quantum-sieves-on-cat-qubits)).

The three gain numbers (Part B net bits, the Part A ceiling and the Core-SVP gap) are different quantities.
They never share a column or a plot axis.

## Quantum backtracking (BBTV)

Our enumeration search is plain Grover over sampled cells. The stronger quantum enumeration is Montanaro's
backtracking over the enumeration tree (Aono, Nguyen and Shen, ASIACRYPT 2018). Bindel, Bonnetain, Tiepelt and
Virdia (CRYPTO 2024, eprint 2023/1423) lower-bound its cost with extreme cylinder pruning when circuit depth is
limited (MaxDepth = 2^40, 2^64, 2^96), and compare it with Grover on AES:
- In their attack, classical enumeration runs down to some level of the tree, and quantum backtracking then
  searches the subtrees below it.
- The unknown is the multiplicative Jensen's gap 2^z of the tree sizes: how far E[√#T] falls below √E[#T]
  (their Def. 1). The attack beats Grover on AES only if z reaches a threshold.
- Thresholds in the setting most favourable to the attacker (their Table 5, "LB/UB" columns), for MaxDepth
  from 2^40 to 2^96:
  - **Kyber-512:** z ≥ 0, so not ruled out.
  - **Kyber-768:** z ≥ 17 to 19 with their walk circuit (Sec. 4.2), or z ≥ 1 to 2 if each walk step counts
    as one query (Sec. 4.1).
  - **Kyber-1024:** z > 64 with the walk circuit, or z ≥ 49 to 51 in the query model.
- In the other columns, Kyber-512 needs z ≥ 7 to 40 and Kyber-768 needs z ≥ 56. The same figures appear in
  their talk ([slides](https://iacr.org/submit/files/slides/2024/crypto/crypto2024/343/slides.pdf), slide 13).
- Their conclusion (Sec. 1): quantum cylinder pruning enumeration techniques "are unlikely to affect larger
  parameters sets for lattice-based schemes when taking into consideration a MaxDepth constraint. While their
  effect on smaller parameters cannot be fully excluded, successful attacks are contingent on various unknown
  quantities being favorable to the attacker."

We did not implement it. Their paper is a cost model with no full circuit to build; a concrete backtracking
circuit already exists (Bai, van Hoof, Johnson, Lange and Ngo, ASIACRYPT 2023); and the quantity their verdict
depends on, the Jensen's gap at cryptographic sizes, cannot be measured on toy instances. They measured it
themselves at small dimension (App. D) and say those measurements "cannot be extrapolated into cryptanalytic
claims".

## Variational methods

The brief's third bullet asks to explore hybrid quantum-classical (variational) approaches on reduced
instances and measure their scalability. We ran one small variational experiment, QAOA on lattices of
dimension 4 to 6 ([`QAOA.md`](../QAOA.md)). At the size we can simulate, no experiment can measure the scaling
that matters. The reference study is Albrecht, Prokop, Shen and Wallden
(Quantum 7, 933, 2023; arXiv 2202.06757).
- *What they did (sourced).* They encode SVP as an energy-minimisation problem on qubits and solve it with VQE
  in noiseless simulation, up to lattice rank 28 on 28 qubits (p.2, p.9). They extrapolate classical
  experiments to "between 1,000 and 1,600 qubits" for dimension 180, the Darmstadt SVP-challenge record (p.2),
  and about 1,157 once the dual basis is reduced with BKZ-70 (p.9). They stress that this "does not imply such
  an algorithm will converge on a good solution efficiently but only that it can be run" (p.9).
- *Scalability, in their words (sourced).* They "do not address the scaling of the probability of success"
  (p.2). Extrapolating to dimensions of cryptographic interest "is infeasible from our experiments, because the
  way the probability of success decays cannot be extrapolated" (p.10). They "do not expect to do better than
  Grover" (p.4), and they note that cryptographic ranks are "≈ 400" (p.10).
- *Even the best case is slower than classical (estimated).* Their best hope for the running time with λ
  qubits is 2^(λ/2) (p.1–2). For 1,157 qubits that is about 2^578 at dimension 180. The classical formulas in
  their footnote 4 (p.2) give about 2^248 for enumeration and 2^53 for sieving at the same dimension. These are
  asymptotic formulas with lower-order terms dropped, so only the size of the gap counts. Our arithmetic, not
  a figure from the paper.

## Attacks on the algebraic structure

A different kind of quantum attack (Shor's family), and nothing in our two searches bears on it. Anthropic's
quasi-polynomial quantum algorithm for module lattices (30 November 2026,
[anthropics/formal-math](https://github.com/anthropics/formal-math/tree/main/lattices), not yet peer-reviewed)
works through their algebraic structure, not by speeding up BKZ. Its authors call it "galactic" and "not
practical for the parameter sets of ML-KEM and ML-DSA". It does not treat LWE on general lattices, the problem
behind FrodoKEM.

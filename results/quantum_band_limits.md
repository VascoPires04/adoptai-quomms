# Quantum gain band: limits

Scope note for `results/quantum_ceiling_cl.csv` (Part A) and, later, Part B.
Code: `quantum/model/ceiling_cl.py`, constants and citations in `quantum/model/constants.py`.

## Part A (Chailloux-Loyer 2021/570): what the numbers are

- Formula: $d = \beta - \mathrm{d4f}(\beta)$, $\Delta = (0.2925 - \tau_{M'})\,d$ (CSV column `delta_ceiling_bits`).
  Classical sieve $2^{0.2925d}$ (CL p.13). Quantum walk $2^{\tau_{M'} d}$ (CL Thm 6, Fig 5 p.25).
- $\log_2$ QRAM $= \gamma_{M'} d = M' d$, in QRAM registers (vectors). $\log_2$ quantum memory $= \mu_{M'} d$, in qubits (CL Thm 6). Both up to poly($d$) factors, which are dropped. A value of 0 means poly($d$), not zero. This happens for $M' \le 0.0578$, which includes the Laarhoven point.
- Classical memory is $2^{0.2075d}$ in every column, for the classical and the quantum attacker alike (CL Thm 6). $\Delta$ does not hide a memory difference.
- $\beta$: security-estimates 75c2694, classical Core-SVP rows of `results/core_svp_mlkem.csv` (estimated).
- d4f band edges: none, d4f $=0$ (assumed, Core-SVP convention); Ducas18 via lattice-estimator 7d59f86 `RC.Kyber.d4f` (estimated).
- Extra row: CL Cor 1 p.3, QRAM access cost $r^{1/3}$ of QRAM size, $\tau = 0.2826$ (sourced). Its $M' = 0.0767$ and $\mu = 0.0495$ are derived: taken from Theorem 1, supported by the proof, not stated in the paper.

## Part A is a ceiling

Part A is a ceiling on the quantum gain, under the CL model and the algorithms in CL. It is not a cost, and it is not a bound against future algorithms.

With a priced QRAM access (CL Cor 1, access cost $r^{1/3}$), the gain at ML-KEM-512 is about 4 bits (estimated: 3.65 with the Ducas18 edge, 4.02 with no d4f, primal). With QRAM access at unit cost (CL Thm 1) it is about 13 to 14 bits (estimated: 13.10 and 14.41).

## Part A: limits

1. **Logical cost only.** Asymptotic exponents, $o(d)$ terms dropped, poly($d$) factors dropped. No error correction. Not physical cost.
2. **QRAM access at unit cost.** CL Sec 2.2 p.5: QRAM "can be constructed efficiently, typically in time $O(d + \log(N))$". CL say themselves it is "very premature" to know if this is buildable (p.5). The Cor 1 row ($r^{1/3}$ access cost) shows how fast the gain shrinks once QRAM access has a price (see "Part A is a ceiling").
3. **Gate model.** CL count 1- and 2-qubit gates in unit time with no locality constraint (CL Sec 2.1 p.4). This is a second attacker-friendly assumption, next to unit-cost QRAM.
4. **One SVP call in dimension $d$**, not the whole BKZ loop. $\Delta$ assumes the number of SVP calls and the progressive-sieving overhead are the same for the classical and the quantum attacker, so they cancel. CL do not show this.
5. **Our derivation, not a paper number.** CL give exponents only. Doriguello et al. give only qualitative crossovers (after $D \approx 200$; about 300 for GaussSieve, p.43). They give no mapping to ML-KEM levels beyond "over 400" for level 1. Neither paper gives net bits per ML-KEM level. $\Delta$ per level and any crossover number are ours.
6. **Better exponents exist.** Bonnetain et al. $2^{0.2563d}$ is cited by Doriguello et al. (p.4). It is not in `docs/papers/` and is unverified. It would add at most $(0.2570 - 0.2563)\cdot 878 \approx 0.6$ bit at level 5.
7. **Three different algorithms.** The CL quantum random walk sieve, the Doriguello et al. NVSieve / GaussSieve circuits, and the G6K sieve are different algorithms. Their exponents and counts do not transfer between each other.
8. **CL exponents are never plugged into Doriguello circuits.** Part B will cost Doriguello's own algorithms with Doriguello's own circuits.
9. **Classical constant.** CL disagree with themselves: 0.2925 (Thm 3 p.4, Fig 5 p.25, p.13), 0.2926 (text p.25), 0.2927 (Thm 6 p.25). We use 0.2925. The spread moves $\Delta$ by at most $2\cdot10^{-4} d$, under 0.2 bit at $d = 878$.
10. **Ducas18 d4f** is the asymptotic formula of the lattice-estimator code. It is not checked against the Ducas18 paper (not in `docs/papers/`).
11. **Mixed model on the Ducas18 edge.** $\beta$ comes from security-estimates, which picks $\beta$ under $0.292\beta$ with no d4f. We then subtract the lattice-estimator d4f from that $\beta$. If d4f were in the cost, the optimiser would pick a different $\beta$. The spread of $\beta$ across tools (rule 7) is not shown yet: a lattice-estimator $\beta$ cross-check is open. Until then, the $\beta$ spread is "evidence insufficient".
12. **No time to break.** These are bit counts of one logical operation count. They are not a time to attack, and they do not support any claim of the form "secure for N years".
13. A lattice estimate does not cover every way ML-KEM can fail (side channels, decryption failures, implementation bugs).

## Part B (Doriguello et al. 2024/1692)

To be filled. Planned scope, for later:

- Part B will use the plain sieves, NVSieve and GaussSieve, with no hashing. Doriguello's best case uses spherical LSF, which we do not model. So Part B will not be the paper's best case for the quantum side.

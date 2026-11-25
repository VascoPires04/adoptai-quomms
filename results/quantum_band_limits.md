# Quantum gain band: limits

Scope note for `results/quantum_ceiling_cl.csv` (Part A) and `results/quantum_doriguello.csv` (Part B).
Code: Part A `quantum/model/ceiling_cl.py` (constants in `quantum/model/constants.py`); Part B `quantum/model/doriguello.py` and `quantum/model/doriguello_run.py` (constants in `quantum/model/constants_doriguello.py`).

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
5. **Our derivation, not a paper number.** CL give exponents only. Doriguello et al. give only qualitative crossovers (after $D \approx 200$; about 300 for GaussSieve, p.43). They give no mapping to ML-KEM levels beyond "over 400" for level 1 (p.46). Neither paper gives net bits per ML-KEM level. $\Delta$ per level and any crossover number are ours. Our Part B crossovers are lower than the paper's statement; the cause is unexplained (see Part B results).
6. **Better exponents exist.** Bonnetain et al. $2^{0.2563d}$ is cited by Doriguello et al. (p.4). It is not in `docs/papers/` and is unverified. It would add at most $(0.2570 - 0.2563)\cdot 878 \approx 0.6$ bit at level 5.
7. **Three different algorithms.** The CL quantum random walk sieve, the Doriguello et al. NVSieve / GaussSieve circuits, and the G6K sieve are different algorithms. Their exponents and counts do not transfer between each other.
8. **CL exponents are never plugged into Doriguello circuits.** Part B costs Doriguello's own algorithms with Doriguello's own circuits.
9. **Classical constant.** CL disagree with themselves: 0.2925 (Thm 3 p.4, Fig 5 p.25, p.13), 0.2926 (text p.25), 0.2927 (Thm 6 p.25). We use 0.2925. The spread moves $\Delta$ by at most $2\cdot10^{-4} d$, under 0.2 bit at $d = 878$.
10. **Ducas18 d4f** is the asymptotic formula of the lattice-estimator code. It is not checked against the Ducas18 paper (not in `docs/papers/`).
11. **Mixed model on the Ducas18 edge.** $\beta$ comes from security-estimates, which picks $\beta$ under $0.292\beta$ with no d4f. We then subtract the lattice-estimator d4f from that $\beta$. If d4f were in the cost, the optimiser would pick a different $\beta$. The spread of $\beta$ across tools (rule 7) is not shown yet: a lattice-estimator $\beta$ cross-check is open. Until then, the $\beta$ spread is "evidence insufficient".
12. **No time to break.** These are bit counts of one logical operation count. They are not a time to attack, and they do not support any claim of the form "secure for N years".
13. A lattice estimate does not cover every way ML-KEM can fail (side channels, decryption failures, implementation bugs).

## Part B (Doriguello et al. 2024/1692)

Scope and known problems in the paper:

- Part B uses the plain sieves, NVSieve and GaussSieve, with no hashing. Doriguello's best case uses spherical LSF, which we do not model. So Part B is not the paper's best case for the quantum side.
- Expressions and anchors: `docs/context/doriguello-expressions.md` (local, extracted by source-checker 2026-11-25).

### Inconsistencies in the paper

We found these when we recomputed the paper's own numbers. Each one is a finding, not a fix. Where we must choose, the choice is recorded.

1. **NVSieve list size versus Table 3.** The formula $|S| = 2^{0.2352D+0.102\log_2 D+2.45}$ (Sec 8.2 item 4, p.41) gives $2.108\cdot10^{29}$ at $D=400$. Table 3 (p.38) uses $2.15\cdot10^{29}$, which is 2 % higher. Only the table value reproduces the Table 3 Toffoli count to 1 % (the formula value is 2.9 % low). Our choice: the D = 400 tests use the table value as a sourced input. Everywhere else we use the formula.
2. **Factor 4 in the AV circuit times.** The printed active-volume circuit times, about 2,670 years for NVSieve (p.37) and about 4.4 years for GaussSieve (p.39), are exactly 1/4 of what the printed formula gives: logical cycles $= 2\,AV/n_Q$, times $d$ code cycles, times 100 ns. The paper does not explain the factor. Our choice: we implement the printed formula and add a sensitivity row with the factor 1/4. We do not test these two times. Open.
3. **AV logical cycles on p.39.** The paper prints $2(3.47\cdot10^{38})/(3.48\cdot10^{24}) = 6.03\cdot10^{15}$. The real quotient is $1.995\cdot10^{14}$. The printed value equals the baseline cycle count.
4. **NVSieve AV code distance.** The paper's rule $2\,AV\cdot d\cdot 0.1(100p_{phy})^{(d+1)/2}\le 10^{-3}$ (p.37) gives $d=33$ at $D=400$. The paper reports $d=34$ (Table 3, p.38). With $d=33$ the AV physical qubits are about 6 % below the printed $9.95\cdot10^{32}$. Our choice: we implement the rule as written. The test marks this as an expected deviation, and the sourced value stays in the CSV.
5. **Table 5 NVSieve multiplications.** Table 5 (p.42) prints $\tfrac12 D^2|L|^2$. The paper's LSH rows and our own count give $\tfrac12 D|L|^2$. This changes the classical NVSieve time by a factor $D$. Our choice: the primary result uses $\tfrac12 D|L|^2$ (estimated). The printed value is a sourced sensitivity. We report both crossovers.

### Part B results

All values below are from `results/quantum_doriguello.csv`, our derivation, label estimated. The whole-run structure is an assumed input (Sec 8.2, Fact 7 p.21), recorded in the `inputs` column. Whole run, plain sieve, one SVP sieve in dimension $D$. Net bits are $\log_2(T_{\text{classical}}/T_{\text{quantum}})$ against the same plain sieve on one 6 GHz core.

- **Reproduction at $D=400$.** One Grover search, QRAM priced: our model matches Tables 3 and 4 (p.38, p.40) within 1 %. Exception: NVSieve AV code distance 33 by the rule versus 34 printed (inconsistency 4).
- **Crossover.** Smallest integer $D$ in [50, 1000] where the quantum whole run is faster:
  - NVSieve: $D$ = 110 to 123 (primary count), 70 to 77 with the printed Table 5 count.
  - GaussSieve: $D$ = 146 to 162. The 0.491 fit gives the same $D$.
  - Label: **unexplained**. These are lower than the paper's statement, "most crossovers ... happen after dimension 200, or dimension 300 for GaussSieve" (Sec 8.2 p.43). Fig 6 (p.44) also has plain-sieve curves. Cause not found. Candidate causes: our whole-run summation (assumed), the classical op count (Table 5 p.42), the setup of Fig 6 (it plots reaction limits, not final times), and the scope of the quote, which says "most crossovers" and covers all curves, with and without LSH/LSF.
  - At the crossovers the baseline code distance is 10 to 15, so baseline qubits there are data qubits only, a lower bound.
- **ML-KEM rows.** Net bits against the same plain sieve: 22.2 to 93.2 with AV and the primary variants, 19.8 to 93.2 over both architectures, up to 102.4 with the printed Table 5 sensitivity. Example, GaussSieve, AV, QRAM priced, primal, d4f none:

  | Parameter set (CSV level) | $D$ | AV physical qubits (lower bound) | Net bits vs same plain sieve | $\log_2 T_q$ (s) |
  |---|---|---|---|---|
  | ML-KEM-512 (1) | 406 | $\ge 6.5\cdot10^{27}$ | 26.2 | 152.8 |
  | ML-KEM-768 (3) | 626 | $\ge 8.3\cdot10^{40}$ | 47.9 | 236.5 |
  | ML-KEM-1024 (5) | 878 | $\ge 6.7\cdot10^{55}$ | 72.6 | 332.3 |

- **Scale anchor (estimated, context only).** ML-KEM-512 Core-SVP classical is $2^{118}$ unit-cost operations. At an assumed 1 operation per cycle on a 6 GHz core this is $2^{85.5}$ s. The quantum GaussSieve run above takes $2^{152.8}$ s, about $2^{67}$ slower. Core-SVP counts operations, not seconds, so this is context, not a comparison. The CSV carries it in `core_svp_classical_log2_s_context`.
- **QRAM access at unit cost.** Net bits change by less than 0.5 bit with AV, because AV runs are reaction-limited and the QRAM depth is small against the arithmetic depth (Sec 8.3 p.45). With baseline they change by 1.0 to 1.7 bits. Physical qubits fall to about $10^8$ to $10^{10}$. These counts **exclude QRAM memory qubits**: zeroing the QRAM brace removes the $2N$ QRAM qubits.
- **Sensitivities that change nothing.** The AV time factor 1/4 changes no row, because every AV whole run is reaction-limited. The 0.491 iteration fit changes no net bits and no crossover, because $I$ multiplies both the quantum and the classical time. Only the absolute times move, by 0.156 in $\log_2$. Neither is a robustness check.
- **Direction of two choices.** The per-search failure target favours the attacker: a whole-run target would need a larger code distance. Memory access favours the classical side: the quantum side pays about $N$ Toffolis per QRAM access, while the classical side ignores memory access (p.6, p.7).

### Part B: limits

- One SVP sieve in dimension $D$, not the full BKZ loop.
- Doriguello et al. call their hardware assumptions optimistic (p.6): "although the values used here for circuit-level noise, code cycle, and reaction time are not strictly impossible, they are quite optimistic". Their costs are lower bounds under those assumptions.
- Plain sieves only, no hashing.
- **Net bits are not a comparison with the best classical attack.** `net_bits_vs_same_plain_sieve` $=\log_2(T_{\text{classical}}/T_{\text{quantum}})$ compares the quantum sieve with the same plain sieve (NVSieve or GaussSieve) on one 6 GHz classical core (Table 5, p.42). It does not compare with the best classical sieve, about $2^{0.292d}$, which is much faster. A positive net bit count does not mean the quantum attack beats the best classical attack.
- **Net bits always go with qubits.** In the CSV, `net_bits_vs_same_plain_sieve` sits next to `physical_qubits`. A time gain bought with about $10^{27}$ physical qubits is not comparable with one classical core. Costs and security stay separate (rule 5).
- **Failure probability.** The error target of $10^{-3}$ (Sec 3.2 p.14, Sec 8.2 item 15 p.42) is per Grover search, as in the paper. Label: assumed. A whole run has very many searches, so the whole-run failure probability is not $10^{-3}$. We do not claim a whole-run failure probability.
- **Physical qubits in the ML-KEM rows** come from the AV architecture and are a lower bound on qubits. Baseline qubits appear only where the factory footprint is known (sourced only at $d=34$ and $d=29$, p.37 and p.39). Elsewhere baseline qubits are data qubits only, marked as a lower bound.
- **AV time factor.** Both AV circuit-time variants are kept: the printed formula, and the factor 1/4 that matches the paper's printed times. The factor stays open.
- **Integer dimension.** The circuits need an integer $D$. For the ML-KEM rows we use $D = \mathrm{round}(d)$, with $d$ from `results/quantum_ceiling_cl.csv`. Label: assumed.
- **Extrapolated fits.** The paper states no fit range for the list-size and iteration fits. We assume the fits hold for $D \le 71$, the Appendix A simulation range ($40 \le D \le 71$, p.61). Every classical value is estimated. The `extrapolated` column is yes for $D > 71$, beyond the range where we assume the fits hold. The quantum rows use the same fits.
- **Model-internal absolute values.** The ML-KEM rows run at $D$ = 366 to 878, far beyond $D \le 71$, where we assume the fits hold. Every row with $D > 71$ has `extrapolated` = yes. The paper extrapolates the same way (Figs 5 and 6, up to $D = 1000$). So absolute times and qubit counts are model-internal. They compare the quantum and classical sides of one model. They are not a cost prediction.
- **Follow-up, reaction time.** The paper's reaction time of 1 µs is optimistic (p.15: "most previous works assume a reaction time of 10 µs"). AV runs are reaction-limited, so a slower reaction time lowers the net bits. Not quantified.
- **Never mix the three gain numbers.** `net_bits_vs_same_plain_sieve` (Part B), the Part A ceiling $\Delta$, and the Core-SVP gap of 9 / 17 / 24 bits (AFS-KEM Table 2) are different quantities. They never share a column or a plot axis.

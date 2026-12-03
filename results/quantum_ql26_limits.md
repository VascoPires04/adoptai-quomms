# Paper 1 (QL26): what it means for our parameter sets, and limits

Scope note for `results/quantum_ql26.csv`, `results/quantum_ql26_part1.csv`,
`results/quantum_ql26_family.csv` (and `_summary.csv`, `.png`), `results/quantum_ql26_keys.csv`
and `results/toy_ql26_slopes.csv`.
Code: `quantum/model/ql26.py`, `ql26_family.py`, `ql26_keys.py` (constants and page references in
`constants_ql26.py`), toy `toy/ql26_slopes.py`. Tests: `quantum/tests/test_ql26*.py`.

Paper 1: Anthropic, "Galactic quasi-polynomial quantum algorithms for integral and module lattices",
November 2026, `lattices/papers/01-quasi-polynomial-quantum-algorithms.pdf` in
github.com/anthropics/formal-math (file commit 44431b0, sha256 7b71950d…). Page numbers are printed
numbers. Every formula used was checked on the rendered page: the PDF text layer drops superscripts
(Theorem C's "2ηγ0" is $2^\eta\gamma_0$; Remark 23.9's "288k2" is $2^{88k^2}$).

## Bottom line

- The algorithm cannot run, not even at toy size, with the paper's parameters, and its Module-LWE
  algorithm needs at least $2^{10400}$ steps for ML-KEM-512 (rank of one sampling instance).
  Quantum Core-SVP is $2^{106}$. Nothing changes for the n = 256 schemes.
- Whether its theorem *covers* n = 256 is undecided, not "13 to 27 bits away" (see "Large
  modulus" below). The protection at n = 256 is the cost, not a failed hypothesis.
- Its lower bound on steps falls below quantum Core-SVP only from $n = 2^{16}$ (ML-KEM-512, 768
  families) or $2^{17}$ (ML-KEM-1024); from the stronger chain of the same remark, $2^{18}$ to
  $2^{20}$. Beyond that nothing follows: the upper bound $2^{C\log^2 m_*}$ has an unstated C.

## What the numbers are

Instances: key recovery as search Module-LWE, $t = As + e$ over $R = \mathbb Z[x]/(x^{256}+1)$,
$k = d + m$. ML-KEM: $d = m$ = 2/3/4, q = 3329, CBD(3/2/2). AFS-MLKEM: $d = m$ = 2/3/4,
q = 7681, CBD(5/4/3). Maul: $d$ = 2/3/4, $m = d + 1$, $q$ = 7681/7681/9473, Gaussian
$\sigma = 1$ (the repository's heuristic Hint-MLWE to MLWE mapping, DAKE Sec 5.4).

Theorem C (p.73) needs (Large modulus) $(q/\omega)^{dm/k} \ge \theta_q t_0^k$ with
$t_0 = 10(\ln n + 2)$, and (Small ratio) $\alpha_e \le q^{-d/k}/(2^\eta\gamma_0\sqrt{kn})$; it list-decodes with
$J$ = least integer with $v_J < \gamma_0$ and computes canonical filtrations of rank up to
$k_* = \max\{k+1, 2J-1\}$. Construction 11.13 always asks one query of rank $K = k + 1$ in ring
degree n; Remark 23.9 (p.154) gives sampling instances of rank $> n^{52K^2}$, and from the same chain
$> (2^{88K^2}(17n/2)^{88}/(2K))^{K^2}$. Writing down one vector of such a lattice takes at least
that many steps: a lower bound, our argument.

| Parameter set | (Large modulus) margin, printed $t_0$ (bits) | $t_0$ needed | margin at $t_0 = 9.48$ | $J_{\min}$ / $k_*$ | J for failure bound < 1 | $\log_2$ steps $>$ (printed / chain) | quantum Core-SVP |
|---|---|---|---|---|---|---|---|
| ML-KEM-512 | −13.75 | ≤ 6.97 | −1.78 | 3 / 5 | 5 | 10 400 / 79 309 | 106 |
| ML-KEM-768 | −20.37 | ≤ 7.17 | −2.42 | 3 / 7 | 5 | 20 384 / 258 911 | 164 |
| ML-KEM-1024 | −27.00 | ≤ 7.27 | −3.06 | 6 / 11 | 14 | 33 696 / 656 062 | 230 |
| AFS-MLKEM-1 | −13.04 | ≤ 7.87 | −1.07 | 2 / 5 | 3 | 10 400 / 79 309 | 101 |
| AFS-MLKEM-3 | −19.06 | ≤ 8.34 | −1.11 | 3 / 7 | 4 | 20 384 / 258 911 | 161 |
| AFS-MLKEM-5 | −25.09 | ≤ 8.58 | −1.14 | 3 / 9 | 4 | 33 696 / 656 062 | 218 |
| Maul512 | −16.70 | ≤ 7.45 | −1.74 | 1 / 6 | 1 | 14 976 / 149 044 | 89 |
| Maul768 | −22.54 | ≤ 8.10 | −1.59 | 1 / 8 | 1 | 26 624 / 422 637 | 147 |
| Maul1024 | −27.28 | ≤ 9.23 | −0.35 | 1 / 10 | 1 | 41 600 / 977 137 | 203 |

Theorem 9.1 (unique decoding, prime q) applies to none. Table 12.1's $\sigma\sqrt{kn} \le 0.86\,q^{m/k}$
holds for all three ML-KEM sets, as the paper says (p.77).

**Part 1, why it cannot run even small** (`quantum_ql26_part1.csv`, Table 5.1 p.33): one execution of
the decoder's circuit prepares $N/2$ copies of a class state. Rank 2: $2^{70.8}$. Rank 1024:
$N = 2^{841.1}$, so $2^{840.1}$ copies, as printed (p.40). The copies drop below the bounds
$2^{0.146m}$ and $2^{0.1235m}$ only from m = 8795 and m = 10856 (printed "about 8800" and
"about 10 900"). Those two bounds are algorithms for rotations of $\mathbb Z^m$ (search ZLIP),
not attacks on ML-KEM.

**Keys** (`quantum_ql26_keys.csv`, measured, 200 keys per set, numpy PCG64, seed 20261201). With
$r = \|(s,e)\|$ and $\lambda_q = q^{m/k} = \mathrm{nd}(\Lambda_A) \ge \mathrm{nd_{min}}(\Lambda_A)$:

- ML-KEM and AFS: every key has $r \ge \lambda_q/2$, so unique decoding (Corollary 11.15) cannot
  return it; this is certain, not heuristic. The list decoder needs $J \ge 3$ or 4 (ML-KEM-512, 768),
  5 to 8, mostly 6 (ML-KEM-1024), 2 or 3 (AFS).
- Maul (mapped instance): every key has $r < \lambda_q/2$ ($\lambda_q/r$ = 3.2 to 6.4); unique decoding
  is not excluded.
- The key's rank-one submodule $L = R(-s, e, 1)$ of the embedding lattice X: $\mathrm{nd}(L) < \mathrm{nd}(X)$
  with $w = \lambda_q/2$ for 100 % of ML-KEM-512, ML-KEM-768 and AFS keys and 88 % of ML-KEM-1024 keys
  (mean ratio 0.988); with the decoder's $w = r/\sqrt J$, for 100 % of all keys.

**Toy** (`toy_ql26_slopes.csv`, not evidence): at n = 8 and 16 (rank 40 and 80, ML-KEM-512 shape,
q = 107 and 211), LLL or BKZ-15 returns a vector of $L$ in 40 of 40 instances and the key is read off.
With $w = 1$, $L$ is usually *not* denser than X (ratio 0.85 to 1.34), and reduction still finds it.
At n = 32 the 2016 estimate asks for BKZ block size about 70; not run.

## Review of the first assessment (2026-12-01)

The first write-up (pasted from another session) is right in its numbers and its conclusion, and
wrong or misleading on these points:

1. **Copies at rank 1024.** "Needs $N = 2\mu w^{\kappa-2}$ copies … about $2^{841}$." $N$ bounds the
   applications of Prep (Theorem 4.11); one execution prepares about $N/2 \approx 2^{840}$ copies (p.40).
2. **"Crossovers against existing attacks" at 8795 and 10856.** The values are right, but the
   comparison is with algorithms for rotations of $\mathbb Z^m$, not with attacks on ML-KEM.
3. **"Still above $2^{468}$ at ring degree n = 2."** That is the rank-3 case (Ring-LWE, one sample).
   For the ML-KEM-512 shape ($K = 5$) at n = 2 the printed bound is $2^{1300}$. Also, $n^{52K^2}$ is the
   paper's weak form; the chain in the same remark gives $2^{79309}$ at n = 256.
4. **"The theorem doesn't cover your parameters … by 13 to 27 bits."** The margins are right with the
   printed $t_0 = 75.45$, but Remark 9.2 (p.42) allows any $t_0$ satisfying (12.2). (Large modulus)
   holds at n = 256 iff (12.2) holds with $t_0 \le$ 6.97 to 9.23 (column `t0_max_for_lm`).
   $R$ itself forces $t_0 \ge 1.51$; a packing argument (ours, below) proves (12.2) for every ideal
   with $t_0 = 9.48$, leaving 0.35 to 3.06 bits. So the status is undecided; it is not a
   security margin.
5. **"Item 3 … how exposed each level is."** A key submodule denser than the embedding lattice is the
   module form of the gap that every LWE instance with a unique short solution has, the structure
   the classical primal attack uses. It depends on the embedding factor $w$ (88 % with $w = \lambda_q/2$,
   100 % with the decoder's $w$, mostly not at $w = 1$) and says nothing about cost. "Weakness" and
   "exposure" are the wrong words. The keys were sampled, not "real keys".
6. **"No key falls inside the unique-decoding radius."** True for ML-KEM and AFS, false for Maul
   under the repository's mapping.
7. **"My Core-SVP estimate matches … 406/623/873 against 406/626/878."** It did not match at
   levels 3 and 5. `ql26_family.py` evaluates security-estimates' own basis-shape simulation in closed
   form and gives 406/626/878 (and AFS 386/614/832) exactly; the tests compare it with the original code.
8. **Paper 3 "only for power-of-two moduli".** Its converse of the dual attack (Theorem A,
   Corollary 5.2) has no modulus condition; the power-of-two modulus belongs to its Part 2
   (Theorem B), which also has a version for other moduli (Remark 18.7). Paper 3 does not bear on
   ML-KEM for other reasons: it proves reductions (hardness), not attacks; Part 2 needs
   $\alpha q \ge \tilde O(n^{5/2})$, while ML-KEM has $\alpha q \approx \sigma \approx 1$; and the paper says its
   reductions "give no meaningful bounds for concrete parameters" (p.5).
9. Confirmed as stated: $2^{10400}$ for ML-KEM-512; (Large modulus) first holds at $n = 2^{28}$ in the
   families (printed $t_0$); the $2^{16}$/$2^{17}$ crossovers; papers 2 and 4 are reductions with
   nothing to run; the CIRG statement (30 Nov 2026) recommends "the highest security level each
   application can support" and "hybrids that combine schemes based on different mathematical
   foundations". The "stored notes (deadline, roles)" it mentions do not exist on this machine.

## The constant $t_0$ (our derivation)

For a fractional ideal $\mathfrak a$ of R with the coefficient norm,
$\|x\|^2 = \frac1n\sum_\sigma|\sigma(x)|^2 \ge N(x)^{2/n} \ge N(\mathfrak a)^{2/n} = \mathrm{nd}(\mathfrak a)^2$ (AM-GM), so
$\lambda_1(\mathfrak a) \ge \mathrm{nd}(\mathfrak a)$, and likewise for $\mathfrak a^*$, which is again a fractional ideal.
Disjoint balls of radius $\lambda_1/2$ give $\#\{x \in \mathfrak a: 0 < \|x\| \le r\} \le (1 + 2r/\mathrm{nd})^n$, and
summation by parts gives
$\rho_{\mathrm{nd}/t_0}(\mathfrak a) - 1 \le \int_1^\infty (1+2u)^n\, 2\pi t_0^2 u\, e^{-\pi t_0^2u^2}\,du$.
This is at most 1/2 from $t_0 = 9.48$ on (n = 256). The bound grows like $\sqrt n$, so it does not
help in the families. $t_0 \ge 1.51$ because $R = \mathbb Z^n$ divides q: $\theta_3(t_0)^{256} \le 3/2$.

## Limits

1. **Asymptotic algorithm.** The paper's running times have unstated constants; only lower bounds are
   computed here. They are not costs and support no time-to-break claim.
2. **The lower bound counts one thing.** The rank of one sampling instance, which one written vector
   must cover. It ignores everything else, so it is very loose, and still decisive at n = 256.
3. **Which query.** We use the rank-$(k+1)$ query in degree n, which Construction 11.13 always asks.
   Queries of rank $2J-1$ in lower degrees are asked only in some executions and are not counted.
   Remark 23.9 states the bound for every terminating execution of the second stage of Approx.
4. **Hypotheses not literally met.** ML-KEM's A is expanded from a seed (modelled uniform, as in the
   paper). Maul's Hint-MLWE does not satisfy Theorem C's independence hypotheses; the σ = 1 mapping is
   the repository's heuristic. Ciphertexts (rounded samples, Theorem C(c)) are not modelled.
5. **Failure bound choices.** CBD keys use $B_0 = \eta/\sigma$, $p_0 = 0$ (our choice); the Gaussian
   mapping uses Remark 12.12 ($B_0 = \ln n$). `J_nonvacuous` depends on this choice.
6. **Core-SVP.** n = 256 values from the repository (min of primal and dual). The family scan uses
   security-estimates' primal attack only (dual 1 to 2 bits lower at n = 256), $q$ = least prime
   $\ge 13n$ (assumed), up to $(k+1)n$ samples. Core-SVP is itself a model: logical cost, QRAM free.
7. **Keys** are sampled with numpy, not with FIPS 203's PRF (same distribution). A is not needed:
   $\lambda_q$ bounds $\mathrm{nd_{min}}$ from above, so "outside unique radius" is certain and $J$ is a lower bound.
8. **The density ratio** is not an attack criterion (toy: found even when not denser).
9. **Run environment.** Generated in the Docker image (`adoptai-quomms`, sha256:1ebf387721dc…, built
   2026-11-27 from the current Dockerfile) at commit a5b5449. The 178 tests pass in the image, and
   the numbers equal those of the first run on the host. The `.meta.json` files name the image. To
   regenerate, in the container: `python -m quantum.model.ql26 --force`,
   `qpython -m quantum.model.ql26_family --force --plot`, `qpython -m quantum.model.ql26_keys --force`,
   `python toy/ql26_slopes.py`.
10. **Never mix** these lower bounds with the Part A ceiling, the Part B net bits or the Core-SVP
    gaps of `quantum_band_limits.md`: different quantities.
11. A lattice estimate does not cover side channels, decryption failures or implementation bugs.

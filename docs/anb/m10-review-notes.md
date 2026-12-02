# M10 review notes (for Titouan)

From João, 2026-12-02. Branch `joao/anb-sieve`, cut from `anb-tag-estimator` at 46fcd0d.

Status: **preliminary**. Written from a read of the code, README and CSVs with `git show`. Nothing was rerun. A full results-reviewer pass is still to come. Each point is a question or a request, not a verdict. None of your files are edited on this branch.

## What M10 does well

- The gate set check (`--check-gates`) and the one-qubit sensitivity (`oneq_as_cx`) are clear.
- The README states that the ML-KEM rows are extrapolations and a lower bound on width.
- The anb-estimator version is pinned (`anb-estimator==0.4.0`) and read back at run time.
- The conclusion matches M9 and Bindel et al. (CRYPTO 2024).

## Points to check

1. **Extrapolation from d ≤ 56 to β = 406 to 874.** The ML-KEM rows come from polynomial fits through the measured circuits. Team rule: never extrapolate from small dimensions to block sizes above 400 as if it were evidence. Proposal: keep the rows, but label them "extrapolated, not evidence" in the CSV and the dashboard, next to the measured rows, never mixed. Show the fit degree and the d range in the row.
2. **Block sizes.** M10 uses β = 406 / 624 / 874. Our security-estimates baseline (commit 75c2694, primal Core-SVP) gives 406 / 626 / 878. Which tool and commit gave 624 and 874? Please record it in the row. If there is no source, use one of the committed baselines.
3. **Provenance.** No `.meta.json` sits next to the M10 outputs in `results/quantum/`. Team rule: every result gets one (`scripts/provenance.sh <label> "<description>"`). Please record the Python version, the anb-estimator version, the run command, the error budget and the input sha256s (`m8`/`m9` CSVs).
4. **Timeline wording.** "The first machine that fits is Neon (2034)" reads close to a date claim. Team rule: costs and security stay separate, no "secure for N years", no "safe until". Proposal: write "fits the published Neon resource figures (Alice & Bob roadmap, accessed 2026-12-02)". Keep the year as a column, not as a conclusion.
5. **Labels per column.** Roadmap figures are sourced (web page, access date). The cat-qubit model parameters inside anb-estimator are assumed (its defaults). Physical qubits and runtime are estimated. The M8/M9 counts are measured. One label per number. Today the CSV has one label per row.
6. **Logical against physical.** The README compares pre-layout logical qubits with the roadmap's logical count. That is right to flag. Please keep "pre-layout" in the column name.
7. **2^64 Toffoli limit.** The full search does not fit in the estimator's integer. The per-iteration estimate is then scaled up. That is fine. Please state in the CSV which columns are per iteration and which are scaled.

## What I add on this branch

`docs/anb/sieve-on-cat-qubits-plan.md`: a second workload for anb-estimator. The tag search stays as it is. We add Doriguello et al. (2024/1692) quantum sieving, with spherical LSH and LSF, at the block sizes the lattice estimator gives for each scheme. The two workloads sit side by side, never in one column.

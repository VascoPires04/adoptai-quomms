# M10 review notes (for Titouan)

From João, 2026-12-02. Branch `joao/anb-sieve`, cut from `anb-tag-estimator` at 46fcd0d.

Status: checked by a results-reviewer pass on 2026-12-02. The reviewer reran `python -m quantum.m10_anb_estimate --no-plot` in a scratch venv (anb-estimator 0.4.0, Python 3.11). The CSVs came out byte-identical. `test_anb_estimate.py`: 9 passed, 1 skipped (Qiskit gate test). The input sha256s match the M8 and M9 files. Only points that the review confirmed are listed. Each point is a request, not a verdict on the whole module. None of your files are edited on this branch.

## What M10 does well

- The gate set check (`--check-gates`) and the one-qubit sensitivity (`oneq_as_cx`) are clear.
- The README states that the ML-KEM rows are extrapolations and a lower bound on width.
- The anb-estimator version is pinned (`anb-estimator==0.4.0`) and read back at run time.
- The conclusion matches M9 and Bindel et al. (CRYPTO 2024).

## Points to check

1. **Extrapolation from d ≤ 56 to β = 406 to 874.** `anb_estimate.py:387-412` fits medians at d = 8 to 56: qubits with degree 1, CX and CCX with degree 2. `anb_estimate.py:433-435` evaluates the fits at β = 406 to 874, 7 to 16 times past the data. The fits use fixed precision (wx = 5, Wc = 15, Wn = 20, `m9_tag_compare.py:254`), which is not a valid circuit at β = 874. Team rule: never extrapolate from small dimensions to block sizes above 400 as if it were evidence. Proposal: label every ML-KEM row "estimated, extrapolated from d ≤ 56, not evidence". Add the columns `fit_degree`, `fit_d_range` and `max_residual` (today only in `m10_anb_summary.json`; qubit residual up to 7.75 %). Take `log10_years_*` out of the README headline, or mark it as a lower bound (see point 9).
2. **Block sizes.** β = 406 / 624 / 874 is lattice-estimator 7d59f86 `primal_usvp` (M5, `results/quantum/m5_estimator_quantum.csv`, hard-coded at `m9_tag_compare.py:259`). Our baseline, security-estimates 75c2694 primal Core-SVP, gives 406 / 626 / 878. The effect is tiny (about 0.03 bits per iteration), but the source is not recorded. Please add a `beta_source` column with tool and commit, or switch to the baseline. Also: M5 labels its lattice-estimator output "sourced" (`quantum_sieve_models.sage:48`). It should be "estimated".
3. **Provenance.** No `.meta.json` sits next to any output in `results/quantum/`. Team rule: every result gets one (`scripts/provenance.sh <label> "<description>"`). The summary JSON already has the anb-estimator version, error budget, input sha256s and date. Missing: repo commit and dirty flag, Python and numpy versions, CPU, run command. The run is on a host venv, not in Docker. The README says why (the wheel is cp311 only). Please keep that reason in the meta.
4. **Timeline wording.** "The first machine that fits any measured instance is Neon (2034)" reads close to a date claim. Team rule: costs and security stay separate, no "secure for N years", no "safe until". Proposal: write "fits the published Neon resource figures (Alice & Bob roadmap, accessed 2026-12-02)". Keep the year as a column, not as a conclusion. Also drop `headline.first_year_with_any_fit` from `m10_anb_summary.json`.
5. **Labels per column.** `m10_anb_instances.csv` already has one label per column group (measured, estimated, sourced). The open items are elsewhere. `m10_anb_roadmap.csv` uses the composite label "sourced roadmap + estimated fit". `m10_anb_by_dimension.csv` labels `median_logical_qubits` "estimated", but it is measured. `m10_anb_mlkem.csv` has one label per row. The cat-qubit hardware parameters inside anb-estimator are not recorded as assumed; only `error_total` is varied. The roadmap is a live web page with an access date and no archived copy.
6. **Logical against physical.** The README compares pre-layout logical qubits with the roadmap's logical count. That is right to flag. "pre-layout" appears only in the README and the summary JSON. Please put it in the column name `logical_qubits` in the instances, mlkem and by_dimension CSVs.
7. **2^64 Toffoli limit.** The per-iteration estimate is scaled up. That is fine. In `m10_anb_mlkem.csv` these columns are per iteration but not named so: `physical_qubits`, `code_distance`, `code_alpha2`, `factories`, `total_error`, `physical_qubits_oneq_as_cx`, `runtime_hours_oneq_as_cx`. Scaled: `log10_years_*` and `log2_total_*`. Please name each one.

## Points found by the review

8. **oneq_as_cx claim.** "oneq_as_cx changes physical qubits by under 0.2 %" (`anb_estimate.py:24`, README, commit message) does not hold. Row d44_s3_b20: 93,563 against 107,276, that is +14.7 %. Row d28_s3_b20 goes down, 60,610 to 60,515. The roadmap fit does not change, because d44 already fails on logical qubits. The sentence must change.
9. **Scaled runtime is a lower bound.** Each ML-KEM estimate uses error_total = 1/3 for one iteration (code distance 13 to 15). Scaling by $2^{100}$ to $2^{261}$ iterations ignores the larger code distance the full search needs. So `log10_years_*` is a lower bound under the model. Please label it that way, as `physical_qubits_is_lower_bound` does for width.
10. **"Same fits as M9".** M10 refits medians (`anb_estimate.py:387`). M9 fits single BKZ-20 rows (`m9_tag_compare.py:252`). log2 of `ccx_per_iteration` is 21.51 / 22.63 / 23.53 in M10, 21.7 / 22.8 / 23.8 in M9. `log2_iterations` (`anb_estimate.py:440`) mixes the two fits. So the totals are about 0.2 to 0.3 bits off M9. Please fix the docstring at `anb_estimate.py:31` and the README, or use M9's per-iteration value.
11. **Two QEC architectures.** anb-estimator models cat qubits with a repetition code. Carbon, Oxygen and Neon list LDPC plus repetition. So the physical comparison is not like for like. The binding constraint is logical anyway (d40_s7: fits physical, fails logical). Please say the physical column is indicative only.
12. **No test reproduces a published number.** `test_anb_estimate.py` has smoke and mapping tests only. Team rule: one test reproduces a published number. Example: an anb-estimator or 2302.06639 ECDLP or RSA figure.
13. **Closed form.** `tag_oracle.formula` (`quantum/tag_oracle.py:429`) matches every M8 circuit exactly. A synthetic instance at β, with precision scaled to β, would give a closed-form lower bound instead of a fit. A suggestion, not a defect.
14. **Minor.** "d = 40 misses by 48 logical qubits" holds for s7 only; s4 misses by 62. "134,882 physical qubits and 1.3–9.9 hours" mixes a median with a range; the median runtime is 2.0 h. `requirements-anb.txt` pins anb-estimator only (numpy and qualtran unpinned). `.venv-anb` is not in `.gitignore`. `anb_estimate.py:568` hard-codes "anb-estimator 0.4.0" in the plot note. M10 numbers are not yet in our `key-numbers.md`; I add them on my side before any plot or pitch uses them.

## What I add on this branch

`docs/anb/sieve-on-cat-qubits-plan.md`: a second workload for anb-estimator. The tag search stays as it is. We add Doriguello et al. (2024/1692) quantum sieving, with spherical LSH and LSF, at the block sizes the lattice estimator gives for each scheme. The two workloads sit side by side, never in one column.

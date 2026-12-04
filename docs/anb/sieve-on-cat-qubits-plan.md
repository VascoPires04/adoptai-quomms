# Plan: quantum sieving on cat qubits (M11)

From João, 2026-12-02. Branch `joao/anb-sieve`, on top of M10.

> Status on 2026-12-04: this plan is implemented. The sieve rows are M11 (`quantum/m11_anb_sieve.py`, `results/quantum/m11_*`), the sieve search on the roadmap is M12 (`quantum/m12_anb_partner_search.py`) and the enumeration search at scheme block sizes is M13 (`quantum/m13_enum_at_scale.py`). How to run them: `quantum/docs/running.md`. The text below is the original plan, kept for the record; its open questions were settled in that code and its meta files.

## Goal

Price the quantum sieving step of a lattice attack on cat-qubit hardware, for every scheme in the tool.

- **Algorithm:** quantum sieving after Doriguello et al., eprint 2024/1692. NVSieve and GaussSieve, plain and with hashing (angular LSH, spherical LSH, spherical LSF).
- **Size:** the sieve dimension comes from the lattice estimator's block size β for each scheme and level. Bigger β means a bigger and longer sieve.
- **Hardware:** Alice & Bob's `anb-estimator` (cat qubits, repetition code, magic-state factories), the same tool and version as M10.

## Pipeline

1. **β per scheme.** ML-KEM, AFS-MLKEM, Maul (DAKE), later FrodoKEM. One rule for all: the same tool, commit and cost model. Sieve dimension $D = \beta - d_{4f}(\beta)$, with $d = \beta$ as a sensitivity. The values come from committed result files, never from new scaling.
2. **Logical counts per $D$.** Extend `quantum/model/doriguello.py` (Part B, already in `main`) with the hashing rows. Output per Grover search: logical qubits, Toffoli count, CNOT count. Doriguello gives Toffoli and logical qubits. CNOT counts are only partly given ("extra CNOTs"). The missing CNOTs are labelled assumed, with the rule we use.
3. **Hardware layer.** Feed (qubits, CX, Toffoli) to `anb-estimator`. Use the baseline layout counts, not active volume: active volume is a surface-code layout, and cat qubits replace the surface code.
4. **Scale up.** One search is above the 2^64 Toffoli limit at ML-KEM sizes. Estimate one oracle call or one Grover iteration, then multiply by the iteration count from the paper. Report which columns are scaled.
5. **Compare.** Net bits against the same classical sieve on one core, as in Part B. Never against the best classical attack. Never in one column with Core-SVP bits.

## Rules for every row

- **QRAM:** state the model. Priced (bucket brigade, counted in Toffolis) or unit cost. Report both.
- **Error correction:** cat qubits plus repetition code (anb-estimator). The hardware parameters are anb-estimator defaults: label assumed, and try a range.
- **Logical or physical:** every column name says which.
- **Fits:** Doriguello's list-size fits come from small dimensions. Rows above the fit range are extrapolated. Add a second edge with the heuristic list size $(4/3)^{D/2}$ and report a band.
- **Scope:** one sieve call, not the whole BKZ tour. Say so.
- **Labels:** measured, sourced, estimated, assumed, unknown. One per number. A `.meta.json` next to every output.
- **No dates as conclusions:** a roadmap generation is a resource comparison, not a forecast.

## Open questions

1. Does Doriguello give CNOT counts for the adders, multipliers and QRAM? If not, which published adder construction do we use for CX?
2. Which β source for all schemes: security-estimates Core-SVP or lattice-estimator ADPS16? They differ on the dual attack.
3. Does anb-estimator accept a QRAM of $10^{20}$ or more logical qubits, or does it overflow like the Toffoli count?
4. Should M10 and M11 share one wrapper (`quantum/anb_estimate.py`)? Proposal: M11 imports it, and we do not edit it without asking you.

## Decisions (2026-12-02)

From João, after the source checks and the first M11 run (3e73852).

- **β source (open question 2, closed).** Primal Core-SVP block size for every scheme: security-estimates 75c2694 for ML-KEM and AFS-MLKEM, dake_estimator `Maul.py` 883bf0f for Maul. Recorded per row in `beta_source`.
- **CX rule (open question 1, closed).** Doriguello gives no CX count for adders, comparators or QRAM as a stated cost. Gidney 2018 (arXiv:1709.06648) prints none either. Primary CX = the CNOTs Doriguello gives (Gauss extra CNOTs, multiplier copies, Lemma 9 QRAM blocks) plus the adder CX $5\kappa-3$ forward and $5\kappa-3$ inverse, counted from Gidney Fig 4(b), p.4. The logical AND is not expanded, since anb-estimator takes Toffoli as its own gate. Controlled adder and comparator get the adder CX. Copy Toffolis, Grover diffusion and classical hashing add 0 CX. The internal adders of each multiplier are counted with the same rule, $(\kappa-1)(5\kappa-6)$, labelled assumed. The adder CX parts are labelled assumed (João, 2026-12-02, review finding 6). CX total: estimated. Sensitivity: multiplier internal adder CX at 0. Band: all CX $\times0.5$ and $\times2$, assumed.
- **LSF.** Primary rows: plain, angular LSH, spherical LSH. LSF reproduces the printed $D = 400$ values (sourced). At other $D$, sensitivity rows only, $\alpha = 0.5134$ held constant, "assumed (back-solved at D = 400, constant in D assumed)", headline no.
- **Qubits into anb.** Pre-layout logical qubits: the paper's count without its baseline layout factor 2. anb adds its own layout.
- **No net bits in M11.** M11 reports physical qubits and runtime per iteration only. The runtime column says "serial runtime (anb)": anb runs gates one after another, the paper assumes parallel reaction depth. Net bits stay in Part B only.
- **Error budget.** $10^{-3}$ per iteration (assumed). The scaled runtime is a lower bound.
- **Priced QRAM.** Physical cost stays unknown: the counts exceed $2^{64}$ or anb fails. Logical counts are still reported. Exception: 17 LSF sensitivity rows at level 1 (16 for ML-KEM, Maul and AFS-MLKEM; 1 for FrodoKEM-640, added 2026-12-02) (non-headline) fit in anb with priced QRAM. They keep their physical estimate, labelled "estimated, sensitivity only (LSF alpha assumed; priced QRAM; not headline)".
- **anb-estimator.** Pinned submodule `external/anb-estimator` at v0.4.0 (6aa0608), as a reference copy. Code runs from the pip wheel anb-estimator==0.4.0. The wheel version matches the tag.
- **Open question 4 (shared wrapper).** M11 imports `quantum/anb_estimate.py` and does not edit it.

## Work split (proposal)

- Source check of the hashing rows in 2024/1692: João.
- Logical counts and anb mapping (M11): João.
- M10 points in `m10-review-notes.md`: Titouan, if you agree.
- Final review of both workloads before the dashboard: one shared pass.

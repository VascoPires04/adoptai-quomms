# Plan: quantum sieving on cat qubits (M11)

From João, 2026-12-02. Branch `joao/anb-sieve`, on top of M10.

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

## Work split (proposal)

- Source check of the hashing rows in 2024/1692: João.
- Logical counts and anb mapping (M11): João.
- M10 points in `m10-review-notes.md`: Titouan, if you agree.
- Final review of both workloads before the dashboard: one shared pass.

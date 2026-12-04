# Running the experiments

[Overview](../README.md) · [Sieve search](sieve-search.md) · [Enumeration search](enumeration-search.md) ·
[Hardware](hardware.md) · [ML-KEM](mlkem.md) · **Running** · [Corrections](corrections.md)

Run everything from the repository root. Every output goes to `results/quantum/` unless stated.

## Environments

| Name | What it is | How to get it |
|---|---|---|
| `python` | G6K / fpylll environment of the Docker image | `docker run --rm -it -v "$PWD":/work adoptai-quomms` |
| `qpython` | Qiskit environment of the same image (Qiskit 2.6.2, Qiskit Aer 0.18.4) | same container |
| `sage` | SageMath, with the lattice-estimator at the pinned commit | same container |
| `.venv-anb` | Python 3.11 with `anb-estimator` 0.4.0, for M10 to M12 | see [below](#alice--bob-estimator-m10-m11-m12) |

pytest is not in the Qiskit environment: `/opt/quantum-env/bin/pip install pytest` first.

## Sieve search (M1 to M5)

| Experiment | Command | What it does | Output |
|---|---|---|---|
| M1 oracle check | `qpython -m quantum.m1_oracle_check` | simulates the oracle on every basis input; measures how often rounding to b bits changes the answer | `m1_oracle_check.csv`, `m1_quantisation.csv` |
| M2 Grover run | `qpython -m quantum.m2_grover` | full Grover circuit, M = 0, 1, 2, …, exact Aer matrix-product-state simulation (about 10 minutes) | `m2_grover.csv`, `m2_grover.png` |
| M3 circuit size | `qpython -m quantum.m3_resources` | builds circuits for N ≤ 2^10, d ≤ 32, b ∈ {4, 5, 8} without simulating them; checks `oracle.formula` | `m3_resources.csv`, `m3_resources.png` |
| M4 memory models | `qpython -m quantum.m4_compare` | one search, M = 1, N ≤ 2^40, four memory models | `m4_compare.csv`, `m4_crossovers.csv`, `m4_compare.png` |
| M5 published models | `sage estimator/quantum_sieve_models.sage` | primal uSVP on ML-KEM under each model, classical and quantum | `m5_estimator_quantum.csv` |

## Enumeration search (M6 to M9)

| Experiment | Command | What it does | Output |
|---|---|---|---|
| Instances | `python -m quantum.enum_instances` | q-ary lattices, LLL or BKZ-β; every solution ‖v‖ ≤ 1.05·GH by full enumeration (fplll); full-tree nodes; fplll's pruner | `enum_instances.json` |
| Classical extreme pruning | `python -m quantum.enum_rerand` | 48 pruned trees per instance on re-randomised, re-reduced bases, with the pruner's coefficients and re-optimised ones | `enum_rerand.json` |
| M6 oracle check | `qpython -m quantum.m6_tag_oracle_check` | simulates the oracle on every coin value (≤ 20 coins) or 4,096 random ones plus every solution's | `m6_tag_oracle_check.csv` |
| M7 Grover run | `qpython -m quantum.m7_tag_grover` | full Grover circuit on six non-trivial instances (16 to 18 coins), plus an Aer cross-check | `m7_tag_grover.csv`, `m7_tag_grover_runs.csv`, `m7_tag_aer_check.csv`, `m7_tag_grover.png` |
| M8 circuit size | `qpython -m quantum.m8_tag_resources` | builds the oracle for every BKZ-20 instance without simulating it; checks `tag_oracle.formula` | `m8_tag_resources.csv`, `m8_tag_resources.png` |
| M9 against classical | `qpython -m quantum.m9_tag_compare` | Level 1 (same sampler), Level 2 (best measured enumeration), best-first discrete pruning | `m9_tag_compare.csv`, `m9_tag_summary.csv`, `m9_tag_compare.png` |
| M9 mass check | `qpython -m quantum.m9_mass_check` | 2^24 Monte Carlo samples per instance (d ≥ 36) through the emulator | `m9_mass_check.csv` |

`enum_instances` ran d = 52 and 56 as eight runs of one seed each (`--dims 52,56 --seeds 1 --seed0 k --slack 0.01
--out PART`), then `--merge`; their solutions are listed up to 1.01 R.

## Alice & Bob estimator (M10, M11, M12)

`anb-estimator` publishes CPython 3.11 wheels and the Docker image's main Python is 3.12, so these run from a
separate Python 3.11 environment. The committed outputs come from it. In the Docker image it is already installed
and `anbpython` runs it (use `anbpython` where the table below says `.venv-anb/bin/python`). Outside Docker:

```
git submodule update --init external/anb-estimator
python3.11 -m venv .venv-anb && .venv-anb/bin/pip install -r quantum/requirements-anb.txt
# without python3.11:  uv venv --python 3.11 .venv-anb
#                      uv pip install --python .venv-anb/bin/python -r quantum/requirements-anb.txt
```

| Experiment | Command | Label | Output |
|---|---|---|---|
| M10 enumeration search on the roadmap | `.venv-anb/bin/python -m quantum.m10_anb_estimate` | estimated, from measured inputs; roadmap sourced | `m10_anb_instances.csv`, `m10_anb_roadmap.csv`, `m10_anb_by_dimension.csv`, `m10_anb_budget.csv`, `m10_anb_summary.json`, `m10_anb_roadmap.png` |
| M11 Doriguello sieves on cat qubits | `.venv-anb/bin/python -m quantum.m11_anb_sieve --provenance <scratch>/prov.json --replace` | estimated | `m11_beta_inputs.csv`, `m11_d400_check.csv`, `m11_sieve_rows.csv`, each with a `.meta.json` |
| M12 sieve search on the roadmap | `.venv-anb/bin/python -m quantum.m12_anb_partner_search` | estimated, from closed-form counts; roadmap sourced | `m12_anb_searches.csv`, `m12_anb_roadmap.csv`, `m12_anb_budget.csv`, `m12_anb_m11_roadmap.csv`, each with a `.meta.json`; `m12_anb_roadmap.png` |

- **M10**: add `--check-gates` in `qpython` to build a d = 8 circuit and check the gate set and the closed-form
  one-qubit count.
- **M11** reads a provenance file made just before the run by `scripts/provenance.sh estimated "M11 ..."`, and
  refuses one with `repo_dirty = true`, so run it from a clean commit. **`scripts/provenance.sh` is not in the
  repository**, so M11 cannot be rerun from it as it stands. The run checks that the wheel version equals the
  pinned submodule (`external/anb-estimator`, tag v0.4.0, commit 6aa0608275b90a70ab197dc13526351d06d6521b) and
  fails on a mismatch; path, tag and commit go into every M11 `.meta.json`.
- **M12** refuses a dirty tree unless `--allow-dirty` is given. Every `.meta.json` records the commit, the dirty
  flag, the wheel and submodule versions, and SHA-256 hashes of its code and inputs.

## QAOA (part 3)

| Experiment | Command | What it does | Output |
|---|---|---|---|
| QAOA on SVP | `qpython -m quantum.qaoa_svp` | QAOA (depth 1 to 6, mean-energy and CVaR scores, COBYLA) on 8 non-trivial q-ary lattices, d = 4 to 6, two qubits per coefficient, zero vector penalised; exact statevector simulation, cross-checked against Qiskit, with gate counts; Grover's exact success on the same register for comparison. About 35 minutes. `--figures` redraws the figures from the CSVs. | `qaoa_svp.csv`, `qaoa_svp_summary.csv`, `qaoa_svp.png`, `qaoa_svp_landscape.png` |

## Cost models (`model/`)

| Model | Command | Label | Output |
|---|---|---|---|
| Part A, Chailloux–Loyer ceiling | `python -m quantum.model.ceiling_cl` | estimated | `results/quantum_ceiling_cl.csv` |
| Part B, Doriguello et al. | `python -m quantum.model.doriguello_run` | estimated | `results/quantum_doriguello.csv` |

Scope and limits of both: [`results/quantum_band_limits.md`](../../results/quantum_band_limits.md).

## Tests

`qpython -m pytest quantum/tests` runs the unit tests, among them the enumeration oracle against the emulator
on every coin value of bases that overflow 5-bit coefficients. The tests that need `anb-estimator` are skipped
without it.

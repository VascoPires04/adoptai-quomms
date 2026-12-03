# Corrections

[Overview](../README.md) · [Sieve search](sieve-search.md) · [Enumeration search](enumeration-search.md) ·
[Hardware](hardware.md) · [ML-KEM](mlkem.md) · [Running](running.md) · **Corrections**

Results we published in an earlier version and then corrected or withdrew. The other pages give only the
current results; this page keeps the record of what changed and why.

## 1. The enumeration oracle had no range check

- **What was wrong.** The first version of the enumeration search's oracle kept coefficients in 5 bits with no
  range check. A coefficient beyond [−16, 15] wrapped around, and the norm test then scored a vector that the
  register did not hold. On d52_s0_b20, d56_s6_b20 and d56_s7_b20 the circuit marked coins that decode to
  vectors of 46 to 58·R, up to 10 % of the marked mass.
- **Why the checks missed it.** M6 compares the circuit with the emulator, and the emulator wrapped the same
  way.
- **The fix** (PR #11). Guard bits, set per basis by `tags.guard_bits`, so that the first coefficient out of
  range is always detected; `quantum/tests/test_tag_oracle.py` and `m9_mass_check` now check it
  ([enumeration-search.md](enumeration-search.md#the-circuit-tag_oraclepy)).
- **What it changed.** The Toffolis per iteration grew by 3 % (d = 8) to 19 % (d = 56) at the median. On Alice &
  Bob's roadmap the circuits grew by 196 to 616 logical qubits, which moved the d = 36 instance off Neon: 3 of
  30 instances fitted Neon before the fix, 2 of 30 after (M10).

## 2. The classical baseline of M9 was priced too low

- **What was wrong.** The first version of M9 charged each re-randomisation of extreme pruning 2^12
  enumeration nodes. The BKZ-20 re-reduction it ran spends 2^13.2 (d = 28) to 2^16.4 (d = 56) nodes, so it
  understated the classical cost by 0.9 to 3.0 bits.
- **What it changed.** The first version reported the quantum search 1.4 to 2.5 bits behind the best classical
  search (P known) and 3.4 to 4.5 bits behind (P unknown). Now each re-randomisation is priced at the nodes its
  re-reduction actually spends, and the median gain is 0.0 bits (P known) and −2.0 bits (P unknown). At the old
  price, the current circuits would be 2.3 bits (P known) and 4.3 bits (P unknown) behind at the median: the
  dotted line in the right panel of `m9_tag_compare.png`.

## 3. A crossover near d = 59, withdrawn

- **What was wrong.** An earlier estimate put the crossover of the enumeration search with classical
  enumeration near d = 59. It came from fplll's one-target pruning model, which ignores that these instances
  have 1 to 12 solutions, while a pruned tree succeeds if it keeps any of them.
- **The measurement.** At d = 56 that model gives each tree a 1.4 to 2.0 % chance; the measured trees succeed
  far more often (median over all BKZ-20 instances: 44 %). At its own price of 2^12 nodes per
  re-randomisation, the model overstates the classical cost by 2.15 bits (median). The classical baseline is
  now measured (`enum_rerand`), and no crossover is in sight up to d = 56. The withdrawn estimate is the grey
  line in the right panel of `m9_tag_compare.png`.

## 4. Extrapolations of the enumeration circuits to ML-KEM, withdrawn

- **What was wrong.** The first version of M9 ("Level 3") extrapolated the enumeration circuits to BKZ block
  sizes β = 406 to 874, and an earlier version of M10 fitted polynomials through the d ≤ 56 circuits to
  estimate one Grover iteration there on Alice & Bob's estimator.
- **Why withdrawn.** The circuits use 5-bit coefficients and 10 fractional bits, sized for d ≤ 56, and the toy
  task (any vector ≤ 1.05·GH, 1 to 12 solutions) is not the unique-SVP regime of the attack. Fits through
  them say nothing about circuits at ML-KEM block sizes.
- **What replaces them.** Nothing of ours: for quantum enumeration at ML-KEM sizes, see Bindel et al.
  ([mlkem.md](mlkem.md#quantum-backtracking-bbtv)).

## 5. M11 results rerun

The first M11 results (commit 3e73852) are superseded. Three reruns followed:
- **Round 2** (code a873b43, results 9e8ecfc) changed the method: anb now gets the pre-layout qubit count, the
  paper's count divided by its layout factor 2; the runtime is named `serial_runtime_anb`, since it is not the
  paper's time model; M11 reports no net bits (they stay in Part B); and the run checks the anb-estimator pin.
- **Labels and a CX sensitivity** (code 4e5fc2f, results d461e85): labels taken from each row's status, and the
  sensitivity with the multipliers' internal adders at 0 CX.
- **More schemes** (code 4c7b327, results e6229db): the FrodoKEM rows, which also cover eFrodoKEM, and the dual
  Core-SVP block size as an information column.

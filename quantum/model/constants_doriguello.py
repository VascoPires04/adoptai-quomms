"""Constants for the Doriguello et al. plain-sieve cost model (Part B).

Paper: Doriguello, Giapitzakis, Luongo, Morolia, "On the practicality of
quantum sieving algorithms for the shortest vector problem", eprint
2024/1692 (arXiv:2410.13759v2). Page convention: printed page = PDF page.

Every constant has one label:
  sourced  = printed in the paper (section, page, equation or table given),
  assumed  = our choice (why and range given).
Model outputs are labelled in doriguello.py, not here.

Scope: plain NVSieve and plain GaussSieve, no hashing. The paper's best
quantum case (spherical LSF) is not modelled.
"""

# ==========================================================================
# Arithmetic and circuit constants
# ==========================================================================

# Bits per vector entry. Sec 4, p.17: "Throughout this work, we assume
# kappa = 32". label: sourced.
KAPPA = 32
KAPPA_SOURCE = "2024/1692 Sec 4 p.17"

# Active volume of distilling one |CCZ>. Sec 3.4 p.17 ("has an active volume
# of 65") and Sec 8.1.1 p.36. Includes the AV magic-state factories, so the
# AV architecture adds no factory footprint (p.37, p.39). label: sourced.
C_CCZ = 65
C_CCZ_SOURCE = "2024/1692 Sec 3.4 p.17; Sec 8.1.1 p.36"

# Grover failure probability per search, used in Fact 7 (p.21) for the
# M = 0 query count ceil(9.2 sqrt(N) log_3(1/delta)).
# Sec 8.2 item 15 p.42; Table 3 and 4 captions. label: sourced.
DELTA = 1e-3
DELTA_SOURCE = "2024/1692 Sec 8.2 item 15 p.42; Fact 7 p.21"

# Fact 7 (p.21, from Cade et al. Lemma 4): expected queries.
#   M >= 1 : ceil(3.1 sqrt(N/M))
#   M = 0  : ceil(9.2 sqrt(N) log_3(1/delta))
GROVER_C_FOUND = 3.1
GROVER_C_NONE = 9.2
GROVER_SOURCE = "2024/1692 Fact 7 p.21"

# ==========================================================================
# Error correction (Sec 3, p.13 to 17)
# ==========================================================================

# Physical error rate. Sec 3.1 p.14: "an optimistic but not unrealistic
# assumption". label: sourced. (The authors call it optimistic, p.6.)
P_PHY = 1e-5
P_PHY_SOURCE = "2024/1692 Sec 3.1 p.14"

# Logical error per logical qubit per code cycle:
#   p_L(p_phy, d) = 0.1 (100 p_phy)^((d+1)/2)
# Sec 3.2 p.14 (unnumbered, cites [80]). label: sourced.
P_L_PREFACTOR = 0.1
P_L_BASE_FACTOR = 100.0
P_L_SOURCE = "2024/1692 Sec 3.2 p.14"

# Failure target per Grover search: T n p_L < 0.001.
# Sec 3.2 p.14; Sec 8.2 item 15 p.42. label: sourced.
FAILURE_TARGET = 1e-3
FAILURE_TARGET_SOURCE = "2024/1692 Sec 3.2 p.14; Sec 8.2 item 15 p.42"

# Smallest code distance we allow. assumed: smallest surface code with any
# error correction; never binding at D >= 50 (range tried: 3 only).
D_MIN = 3

# Code cycle time. Sec 3.2 p.14: "quite an optimistic but not unrealistic
# assumption". label: sourced.
CODE_CYCLE_S = 100e-9
CODE_CYCLE_SOURCE = "2024/1692 Sec 3.2 p.14"

# Reaction time tau_r. Sec 3.3 p.15: "an optimistic assumption, as most
# previous works assume a reaction time of 10 us". label: sourced.
REACTION_TIME_S = 1e-6
REACTION_TIME_SOURCE = "2024/1692 Sec 3.3 p.15"

# Baseline: logical cycles = 2 x reaction depth (= 4 x Toffoli depth, each
# Toffoli layer 4 logical cycles, Sec 3.3 p.15; p.36 and p.39). sourced.
BASELINE_CYCLES_PER_REACTION_DEPTH = 2
# Baseline: physical qubits per logical qubit = 2 d^2 (data + measurement).
# Sec 3.2 p.14; p.37. AV: d^2 per module, Sec 3.3 p.15; p.37. sourced.
BASELINE_PHYS_PER_LOGICAL_D2 = 2
AV_PHYS_PER_LOGICAL_D2 = 1
# AV: logical cycles = 2 AV / n_Q, spacetime volume = 2 AV (p.37, p.39).
AV_SPACETIME_FACTOR = 2
EC_SOURCE = "2024/1692 Sec 3.2-3.3 p.14-15; Sec 8.1 p.36-39"

# Baseline Toffoli-layer period in code cycles = 4 d. Ambiguous: 2024/1692
# Sec 8.1.1 p.37 prints "4d = 132" at d = 34, but 4*34 = 136, and only 136
# reproduces the printed 8.54e28 factories. We use 4 d. label: sourced (rule).
TOFFOLI_LAYER_CODE_CYCLES_PER_D = 4

# Baseline magic-state factories, recipe
#   (15-to-1)^4_{ceil(d/4),ceil(d/8),ceil(d/8)} x
#   (15-to-1)^4_{ceil(d/2),ceil(d/4),ceil(d/4)} x (8-to-CCZ)_{d,ceil(d/2),ceil(d/2)}
# Footprints are printed only at two distances. Sec 3.4 (p.16-17) gives the
# Litinski per-block footprint 2(dX+4dZ)*3dX+4dm for one 15-to-1 block, but
# no closed footprint of the three-level factory as a function of d (the
# paper uses Litinski's Python file). So we have no footprint at other d.
# Keys: code distance d. label: sourced.
#   phys_qubits     : physical qubits per factory
#   cycles_per_ccz  : code cycles per output |CCZ>
#   out_error       : output |CCZ> error rate
BASELINE_FACTORIES = {
    34: {"phys_qubits": 111_192, "cycles_per_ccz": 108, "out_error": 5.4e-50,
         "source": "2024/1692 Sec 8.1.1 p.37"},
    29: {"phys_qubits": 84_308, "cycles_per_ccz": 96, "out_error": 1.0e-43,
         "source": "2024/1692 Sec 8.1.2 p.39"},
}
FACTORY_RECIPE = ("(15-to-1)^4_{ceil(d/4),ceil(d/8),ceil(d/8)} x "
                  "(15-to-1)^4_{ceil(d/2),ceil(d/4),ceil(d/4)} x "
                  "(8-to-CCZ)_{d,ceil(d/2),ceil(d/2)}")

# ==========================================================================
# Classical reference (Sec 1.2 item 6 p.6; Sec 8.2 item 14 p.42; Table 5 p.42)
# ==========================================================================

# 6 GHz single core, "GHz" = 1e9 operations per second. Memory access
# ignored (p.6, p.7). label: sourced.
CLASSICAL_HZ = 6e9
CLASSICAL_ADD_CYCLES = 1
CLASSICAL_MULT_CYCLES = 4
CLASSICAL_SOURCE = "2024/1692 Sec 1.2 item 6 p.6; Sec 8.2 item 14 p.42"

# ==========================================================================
# List-size and iteration fits (Sec 8.2 p.41-42; Sec 7.2.1 p.32)
# ==========================================================================

# NVSieve: |S| = 2^{0.2352 D + 0.102 log2 D + 2.45}, constant per sieve step;
# initial list |L| = D |S|, falling by |S| per step (Sec 8.2 items 1, 4).
NV_S_A, NV_S_B, NV_S_C = 0.2352, 0.102, 2.45
NV_SIZE_SOURCE = "2024/1692 Sec 8.2 items 1, 4 p.41"

# GaussSieve: max list |L| = 2^{0.193 D + 2.325}, constant over the run
# (Sec 8.2 items 6, 7). Iterations I = 2^{0.283 D + c}, with
#   c = 0.335 (Sec 8.2 item 6 p.41, from Mariano et al.; primary), or
#   c = 0.491 (Sec 7.2.1 item 4 p.32, the authors' own fit; second row).
GAUSS_L_A, GAUSS_L_C = 0.193, 2.325
GAUSS_I_A = 0.283
GAUSS_I_C = {"0.335": 0.335, "0.491": 0.491}
GAUSS_SIZE_SOURCE = "2024/1692 Sec 8.2 items 6, 7 p.41"
GAUSS_I_SOURCE = {"0.335": "2024/1692 Sec 8.2 item 6 p.41",
                  "0.491": "2024/1692 Sec 7.2.1 item 4 p.32"}

# Fit range taken as D <= 71. The paper states no fit range for any of the
# fits above (Sec 7.1.1 item 1 p.25, Sec 7.2.1 items 2 and 4 p.31-32). Our
# choice: the Appendix A simulation range 40 <= D <= 71 (2024/1692 App A
# p.61, GaussSieve without LSH/LSF). A row with D > 71 is extrapolated, i.e.
# beyond the range where we assume the fits hold. label: assumed (range
# tried: 71 only).
FIT_D_MAX = 71
FIT_RANGE_TEXT = (f"fit range taken as D <= {FIT_D_MAX} (assumed; Appendix A "
                  f"simulation range 40 <= D <= {FIT_D_MAX}, 2024/1692 App A "
                  f"p.61; the paper states no fit range); D > {FIT_D_MAX} "
                  f"extrapolated")

# ==========================================================================
# Sourced table values at D = 400 (test inputs and Step 3 fallback)
# ==========================================================================

# Ambiguous: 2024/1692 Table 3 p.38 uses |S| = 2.15e29, 2% above the value
# 2.108e29 of the Sec 8.2 item 4 p.41 formula; only 2.15e29 reproduces the
# table to 1%. Our choice: 2.15e29 as a sourced test input only; the model
# rows use the formula.
TABLE3_NV_S = 2.15e29
TABLE3_SOURCE = "2024/1692 Table 3 p.38 (one Grover search, M=1, D=400)"

# Table 3 NVSieve row, D = 400, QRAM priced. label: sourced.
TABLE3_NV = {
    "toffoli": 3.09e44, "logical_qubits": 8.61e29,
    "reaction_depth": 1.64e18, "active_volume": 4.27e46,   # AV: p.36
    "baseline_distance": 34, "av_distance": 34,
    "baseline_phys_qubits": 1.15e34, "av_phys_qubits": 9.95e32,
    "baseline_data_phys_qubits": 1.99e33,                  # p.37
    "baseline_factory_phys_qubits": 9.50e33,               # p.37
    "baseline_final_time_h": 3.10e9, "reaction_limit_h": 4.55e8,
    "av_final_time_h": 4.55e8,
}
# NV AV code distance. Ambiguous: the rule 2 AV d p_L(d) <= 1e-3 (2024/1692
# Sec 8.1.1 p.37) gives d = 33, Table 3 p.38 reports 34. Our choice: the
# model uses the rule (33); the sourced 34 and 9.95e32 are kept in the
# table-as-printed CSV rows.
TABLE3_NV_AV_DISTANCE = 34
TABLE3_NV_AV_PHYS_QUBITS = 9.95e32

# Table 4 (p.40) GaussSieve row = loop 1, D = 400, QRAM priced,
# |L| = 8.70e23 (formula). label: sourced.
TABLE4_GAUSS = {
    "toffoli": 2.51e36, "logical_qubits": 3.48e24,
    "reaction_depth": 3.01e15, "active_volume": 3.47e38,   # AV: p.39
    "baseline_distance": 29, "av_distance": 28,
    "baseline_phys_qubits": 3.62e28, "av_phys_qubits": 2.73e27,
    "baseline_final_time_h": 4.85e6, "reaction_limit_h": 8.37e5,
    "av_final_time_h": 8.37e5,
}
TABLE4_SOURCE = "2024/1692 Table 4 p.40 (loop 1, one Grover search, M=1, D=400)"

# Sec 8.3 p.45, D = 1000: QRAM reaction-depth term (390) and arithmetic
# term (932) of one Grover iteration (GaussSieve). label: sourced.
SEC83_D1000_QRAM_DEPTH_TERM = 390
SEC83_D1000_ARITH_DEPTH_TERM = 932
SEC83_SOURCE = "2024/1692 Sec 8.3 p.45"

# ==========================================================================
# Model strings
# ==========================================================================
QRAM_PRICED = "priced"
QRAM_UNIT = "unit"
QRAM_MODEL_TEXT = {
    QRAM_PRICED: "QRAM priced (bucket-brigade, Lemma 9, 2024/1692 p.22)",
    QRAM_UNIT: ("QRAM access at unit cost (QRAM brace zeroed in Toffoli, "
                "qubits, AV and depth; qubit count excludes QRAM memory "
                "qubits; 2024/1692 Sec 8.3 p.43 "
                "'zeroing out all contributions from QRAM'; the paper does "
                "not list the zeroed terms, our choice: the whole Sec 8.1 "
                "QRAM brace incl. the D*kappa-1 input register, diffusion "
                "kept)"),
}
EC_NONE = "none (logical count)"
EC_BASELINE = ("surface code, baseline architecture (Litinski), "
               "p_phy=1e-5, code cycle 100 ns, reaction time 1 us, "
               "2d^2 qubits per logical qubit (2024/1692 Sec 3.1-3.4 p.14-17)")
EC_AV = ("surface code, active-volume architecture (Litinski-Nickerson), "
         "p_phy=1e-5, code cycle 100 ns, reaction time 1 us, d^2 qubits per "
         "logical qubit, factories inside C_CCZ=65 (2024/1692 Sec 3.3-3.4 "
         "p.15-17)")

SECONDS_PER_HOUR = 3600.0
# Julian year. assumed: only used to print years; the paper does not state
# its year length (365 to 365.25 d moves "years" by 0.07%).
SECONDS_PER_YEAR = 365.25 * 24 * 3600.0

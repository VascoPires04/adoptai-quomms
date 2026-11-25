"""Constants for the quantum sieving cost model, with citations and labels.

Every constant below has one label: sourced (paper, page, table or theorem),
estimated (output of a tool, with commit) or assumed (our choice, with range).

Papers (PDFs in docs/papers/):
  CL  = Chailloux, Loyer, "Lattice sieving via quantum random walks",
        eprint 2021/570. Page numbers are PDF page indices (1..31); the PDF
        has no printed page numbers. Table checked with
        `pdftotext -layout -f 25 -l 25 docs/papers/2021-570_Chailloux-Loyer.pdf -`.

Notation (CL): d is the sieving dimension. Costs are 2^{x d + o(d)}; this
model keeps x d and drops o(d).
"""

# --------------------------------------------------------------------------
# Classical reference sieve exponent.
# sourced: CL p.13, "T = N^{1.4094+o(1)} = 2^{0.2925 d + o(d)}" (c -> 0,
# Becker et al. [Bec+16] / BDGL), and CL Fig 5 p.25, column M' = 0.
#
# KNOWN CONFLICT inside CL for the constant of the fixed-QRAM trade-off:
#   Theorem 3 (p.4):  tau_{M'} in 0.2925 - 0.4647 M' - [0, 6e-4]
#   Theorem 6 (p.25): tau_{M'} in 0.2927 - 0.4647 M' - [0, 6e-4]
#   Text before Thm 6 (p.25): "0.2926 - 0.4647 M'"
# The user chose 0.2925, the Fig 5 table value at M' = 0 and the p.13 value.
# The spread 0.2925..0.2927 moves Delta by at most 2e-4 * d (< 0.2 bit at
# d = 878). See docs/context/quantum-expressions.md, Gaps item 8.
CLASSICAL_SIEVE_EXP = 0.2925
CLASSICAL_SIEVE_EXP_SOURCE = "CL 2021/570 p.13 (N^1.4094) and Fig 5 p.25 M'=0"
CLASSICAL_SIEVE_EXP_LABEL = "sourced"

# --------------------------------------------------------------------------
# CL Fig 5 (p.25): "Time, QRAM and quantum memory values for our algorithm",
# the tabulated points of Theorem 6 (trade-off for fixed QRAM 2^{M' d}).
#   tau   : time exponent,           time        = 2^{tau d + o(d)}
#   gamma : QRAM exponent (= M'),    QRAM size   = poly(d) 2^{gamma d}
#   mu    : quantum memory exponent, q. memory   = poly(d) 2^{mu d}
# Classical memory is poly(d) 2^{0.2075 d} in every column (Thm 6).
# Columns: M'=0 is [Bec+16]; M'=0.0578 is [Laa16]; M'=0.0767 is CL Thm 1.
# The paper's text also gives 0.0577 (p.4) and 0.0579 (p.25) for the [Laa16]
# point; we use the table value 0.0578.
# QRAM model: QRAM access at unit cost. CL Sec 2.2 p.5: QRAM "can be
# constructed efficiently, typically in time O(d + log(N))".
# Gate model: 1- and 2-qubit gates in unit time, no locality constraint
# (CL Sec 2.1 p.4). Both are attacker-friendly assumptions.
# label: sourced (every entry).
CL_FIG5 = (
    # (M_prime, tau,    mu,     comment)
    (0.0,    0.2925, 0.0,    "[Bec+16] alg., classical point"),
    (0.02,   0.2827, 0.0,    ""),
    (0.04,   0.2733, 0.0,    ""),
    (0.0578, 0.2653, 0.0,    "[Laa16] alg., Core-SVP quantum"),
    (0.065,  0.2621, 0.0190, ""),
    (0.070,  0.2598, 0.0324, ""),
    (0.0767, 0.2570, 0.0495, "CL Thm 1"),
)
CL_FIG5_SOURCE = "CL 2021/570 Thm 6 / Fig 5 p.25"
CL_FIG5_LABEL = "sourced"
CL_QRAM_MODEL_UNIT = "QRAM access at unit cost (CL Sec 2.2 p.5)"

# --------------------------------------------------------------------------
# CL Corollary 1 (p.3): if a QRAM access to r registers costs r^{1/3}, the
# Thm 1 algorithm runs in 2^{0.2570 d} * (2^{0.0767 d})^{1/3} = 2^{0.2826 d}.
# tau = 0.2826: sourced (Cor 1 p.3).
# M' = 0.0767 and mu = 0.0495: derived. Taken from Theorem 1 (p.3). The Cor 1
# proof uses 2^{0.0767 d} and says Cor 1 is "a direct consequence of
# Theorem 1" (same algorithm), but Cor 1 does not state M' or mu.
# Decision (user, 2026-11-25): keep the row, label M' and mu with
# CL_COR1_DERIVED_NOTE. Row label stays "estimated" (one of the five labels).
CL_COR1 = {
    "M_prime": 0.0767,
    "tau": 0.2826,
    "mu": 0.0495,
}
CL_COR1_SOURCE = "CL 2021/570 Cor 1 p.3 (tau); Thm 1 p.3 (M', mu, derived)"
CL_COR1_TAU_LABEL = "sourced"
CL_COR1_DERIVED_NOTE = ("derived: mu and M' taken from Theorem 1, supported by "
                        "the proof, not stated in the paper")
CL_QRAM_MODEL_COR1 = "QRAM access cost r^(1/3) of QRAM size (CL Cor 1 p.3)"

# CL Sec 8 p.26 (paraphrase): a claim of 128 bits of security under the
# 0.2653 exponent must be reduced "to 124 bits of quantum security" under
# 0.2570. sourced. Used as a test anchor.
CL_SEC8_CLAIM_BEFORE = 128
CL_SEC8_CLAIM_AFTER = 124

# --------------------------------------------------------------------------
# Core-SVP exponents of external/security-estimates (model_BKZ.py) @ 75c2694.
# Reference only: Part A uses CL's 0.2925 for the classical side. These are
# the constants behind results/core_svp_mlkem.csv.
#   classical  log2 sqrt(3/2)  = 0.29248...
#   quantum    log2 sqrt(13/9) = 0.26526...
#   paranoid   log2 sqrt(4/3)  = 0.20752...
# label: sourced (security-estimates model_BKZ.py, commit below).
SECURITY_ESTIMATES_COMMIT = "75c26949a902ca297b181375bfb7cfaf22cce784"

# --------------------------------------------------------------------------
# Dimensions for free (d4f). Two band edges, user decision.
#   "none"    : d4f = 0, d = beta. label assumed. Range tried: {0, Ducas18}.
#               Why: security-estimates Core-SVP convention, model_BKZ.py
#               sieves on the full block size with no d4f.
#   "ducas18" : d4f(beta) = max(beta ln(4/3) / ln(beta / (2 pi e)), 0),
#               unfloored float. label estimated. Source: lattice-estimator
#               estimator/reduction.py RC.Kyber.d4f (lines 753-768, cites
#               EC:Ducas18) and its unfloored use at line 800.
LATTICE_ESTIMATOR_COMMIT = "7d59f866655362ea8eab803dbc833710c2bc362a"
D4F_EDGES = ("none", "ducas18")

# --------------------------------------------------------------------------
# Cost kind for every Part A row.
# The demo reads the CSV, not the limits note, so the scope goes in each row.
# "poly(d) dropped" covers log2_qmem = 0: it means poly(d) qubits, not zero.
COST_KIND = ("ceiling under the CL model, not a cost; logical, not physical cost; "
             "asymptotic, o(d) and poly(d) dropped (log2 0 means poly(d), not zero); "
             "one SVP call in dimension d, not the BKZ loop; "
             "gate model with unit-time non-local 2-qubit gates (CL Sec 2.1 p.4); "
             "no error correction")
ROW_LABEL = "estimated"

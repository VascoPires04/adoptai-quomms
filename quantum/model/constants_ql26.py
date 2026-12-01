"""Constants for the paper-1 cost model (ql26.py, ql26_family.py, ql26_keys.py).

Paper ("QL26"): Anthropic, "Galactic quasi-polynomial quantum algorithms for integral and
module lattices", November 2026. File lattices/papers/01-quasi-polynomial-quantum-algorithms.pdf
of github.com/anthropics/formal-math, last changed in commit PAPER_FILE_COMMIT, sha256
PAPER_SHA256. Page numbers are the printed numbers, which equal the PDF page indices.
Every formula below was checked against the rendered page, not only against extracted text
(the text layer drops superscripts: "2ηγ0" in Theorem C is 2^η γ0).

Labels: sourced (paper, page), estimated (our evaluation of a sourced formula),
assumed (our choice, with the reason). Measured values live in ql26_keys.py.
"""
import math

PAPER = ("Anthropic, Galactic quasi-polynomial quantum algorithms for integral and module "
         "lattices, Nov 2026")
PAPER_URL = ("https://github.com/anthropics/formal-math/blob/main/lattices/papers/"
             "01-quasi-polynomial-quantum-algorithms.pdf")
PAPER_FILE_COMMIT = "44431b0b294e191241f480adc840c811fda1f44e"
PAPER_SHA256 = "7b71950d47bea41760b3e32908c7f90f470074d2d8e289c5daec01c139559b22"
PAPER3_SHA256 = "e298dbf0ffcf6e514ae50ce96c83328e39e51865a25ec0fcac770d8b5367f29d"
SRC = "QL26"  # short tag used in the source columns

# --------------------------------------------------------------------------
# Part 1: parameters of the circuit of Theorem 5.2 (Table 5.1, p.33). log = log2.
#   lambda = ceil(log(4 r R)); d = 16 lambda^2; kappa = least integer with 2^kappa >= 2 d R;
#   w = r^2 + 1; mu = r^2 + ceil(log(16 kappa (r + 1))); N(r, R) = 2 mu w^(kappa - 2).
# N bounds the applications of Prep (Theorem 4.11, p.32); one execution of the circuit
# prepares about N/2 copies of the class state (Section 8, p.40).
# The decoder of Proposition 6.3 uses r = m + 1 and R = 145 m^2 (Section 8, p.39).
TABLE51_SOURCE = f"{SRC} Table 5.1 p.33; Theorem 4.11 (4.1) p.32"
DECODER_R_FACTOR = 145  # R = 145 m^2, Section 8 p.39 (sourced)

# Section 8, p.40 (sourced): printed values for m = 1024 and m = 9000, and the comparison with
# algorithms for rotations of Z^m (search ZLIP). These are NOT attacks on ML-KEM: they are the
# heuristic classical 2^(0.146 m) and the quantum (QRAM) 2^(0.1235 m) for Z^m (Sections 1.1, 1.4).
SEC8_M1024 = {"r": 1025, "lambda": 40, "d": 25600, "kappa": 43, "log2_N": 841, "log2_copies": 840}
SEC8_M9000 = {"log2_N": 1288, "zlip_classical_bits": 1314}
SEC8_CROSSOVER_ABOUT = {"0.146": 8800, "0.1235": 10900}  # "about", p.40
ZLIP_CLASSICAL_EXP = 0.146   # heuristic, [DPPvW22, Sec 4.2], p.14 and p.40
ZLIP_QUANTUM_EXP = 0.1235    # quantum with QRAM, [Duc24]+[HKKL26], p.14 and p.40
SEC8_SOURCE = f"{SRC} Sec 8 p.39-40"

# --------------------------------------------------------------------------
# Part 2: Module-LWE, Theorem C (p.73), Definitions 11.7 (p.63), 12.5 (p.71), 12.8 (p.72).
#   t0 = 10 (ln n + 2)                                   (reverse Minkowski, Fact 12.3 p.70)
#   (Large modulus)  (q/omega)^(dm/k) >= theta_q t0^k,   k = d + m
#   (Small ratio)    alpha_e <= q^(-d/k) / (2^eta gamma0 sqrt(kn)),  alpha_e = sigma / q,
#                    sigma = sigma_s^(d/k) sigma_e^(m/k)  (Def 12.8)
#   J = least integer with v_J < gamma0, k* = max{k + 1, 2J - 1}
#   v_J = (J + 1)^((J + 1)/(2J)) / J^(1/2)                (Def 11.7)
#   failure bound 12 (3/2)^k ln(2q) e^(-eta n/5) + exp(-eta^2 k n / B0^4) + p0
#   theta_q^n = number of ideals of R that divide q       (Def 12.5)
# Remark 9.2 (p.42): t0 "may be replaced by any number t0 >= 1 that satisfies (12.2),
# because Proposition 12.7 holds for every such number". (12.2), p.71:
#   rho_{a/t0}(a) <= 3/2 and rho_{1/(a t0)}(a*) <= 3/2 for all ideals a | q.
THEOREM_C_SOURCE = f"{SRC} Theorem C p.73; Def 11.7 p.63; Def 12.5 p.71; Def 12.8 p.72"
REMARK_92_SOURCE = f"{SRC} Remark 9.2 p.42 and (12.2) p.71"
FAILURE_CONST = 12.0  # 12 (3/2)^k ln(2q) e^(-eta n / 5), Theorem C(a)


def t0_paper(n):
    """t0 = 10 (ln n + 2), Theorem C (sourced)."""
    return 10.0 * (math.log(n) + 2.0)


def v_J(J):
    """v_J of Definition 11.7 (sourced). v_1 = 2, decreasing to 1 (Lemma 11.12)."""
    return (J + 1) ** ((J + 1) / (2.0 * J)) / math.sqrt(J)


# Theorem 9.1 (p.42), prime q: q^(dm/k) >= 2 (10 (ln n + 2))^k and 3 sigma sqrt(kn) <= q^(m/k).
THEOREM_91_SOURCE = f"{SRC} Theorem 9.1 p.42"

# Table 12.1 (p.78): ML-KEM families: prime q >= 13 n, m >= d,
# B0 sigma_s <= (q/n)^(1/2) (Theorem C(c)), sigma sqrt(kn) <= 0.86 q^(m/k).
# "The conditions of Table 12.1 hold in all parameter sets and in the families" (p.77).
TABLE121_Q_FACTOR = 13
TABLE121_SIGMA_FACTOR = 0.86
TABLE121_SOURCE = f"{SRC} Table 12.1 p.78; Sec 12.5 p.77"

# Remark 23.9 (p.154): with delta = 2k and n = 2N, D >= 2^(88 k^2) (17 N)^88, in particular
# D >= 2k n^52, and some sampling instances have rank N rk L_{D,k} > (D/(2k))^(k^2) >= n^(52 k^2).
# Section 9.6 p.49 and Sec 12.5 p.78 apply it to ML-KEM-512: rank 5, n^(52*5^2) = 2^10400.
REMARK_239_SOURCE = f"{SRC} Remark 23.9 p.154; Sec 9.6 p.49"
SEC96_MLKEM512_LOG2_RANK = 10400  # sourced, p.49 and p.78

# Remark 12.12 (p.79): Gaussian coefficients: B0 = ln n for n >= 4, p0 <= kn exp(-(B0 - 1)^2 / 2).
REMARK_1212_SOURCE = f"{SRC} Remark 12.12 p.79"

# --------------------------------------------------------------------------
# Core-SVP exponents of security-estimates model_BKZ.py (commit below), used by the family scan.
SECURITY_ESTIMATES_COMMIT = "75c26949a902ca297b181375bfb7cfaf22cce784"
SVP_QUANTUM_EXP = math.log2(math.sqrt(13 / 9.0))   # 0.2653, [Laarhoven thesis]
SVP_CLASSICAL_EXP = math.log2(math.sqrt(3 / 2.0))  # 0.2925

# --------------------------------------------------------------------------
# Scope text carried in every row (the dashboard reads the CSV, not the note).
COST_KIND = ("lower bound on steps from the rank of one sampling instance (writing one vector "
             "takes at least rank many steps); the paper's upper bound 2^(C log^2 m*) has an "
             "unstated constant C, so no cost estimate is possible; asymptotic algorithm")
LIMITS_NOTE = "results/quantum_ql26_limits.md"

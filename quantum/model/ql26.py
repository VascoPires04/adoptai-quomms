"""Paper 1 (QL26) per parameter set: the hypotheses of its Module-LWE theorem, the ranks of
the filtrations it computes, and a lower bound on the number of steps; plus the Part 1 copy
counts that keep the algorithm from running even at toy size.

Run from the repo root:
    python -m quantum.model.ql26 [--force]
Writes results/quantum_ql26.csv (nine rows: ML-KEM, AFS-MLKEM and Maul at levels 1, 3, 5),
results/quantum_ql26_part1.csv (Table 5.1 copy counts) and a .meta.json for each.
Pure stdlib. Constants and page references: constants_ql26.py. Limits and the review of the
first assessment: results/quantum_ql26_limits.md.

The instance per parameter set (assumed, as in the paper's Sec 12.5 for keys)
--------------------------------------------------------------------------------
Key recovery as search Module-LWE over R = Z[x]/(x^n + 1): t = A s + e with A in R_q^(m x d).
  ML-KEM-512/768/1024: d = m = 2/3/4, q = 3329, s and e from CBD(eta1), eta1 = 3/2/2
      (security-estimates Kyber.py parameter sets, FIPS 203).
  AFS-MLKEM-1/3/5:     d = m = k, q = 7681, CBD(eta1) (estimator/afs_params.py, AFS Fig. 9).
  Maul512/768/1024:    d = k, m = k + 1, Gaussian sigma = 1: the repository's heuristic mapping
      of Hint-MLWE to MLWE (estimator/maul_params.py, DAKE Sec 5.4). Theorem C assumes
      independent coefficients and a uniform A, which Hint-MLWE does not literally satisfy.

What the columns are (k = d + m throughout, as in the paper)
------------------------------------------------------------
lm_*            (Large modulus) (q/omega)^(dm/k) >= theta_q t0^k, in log2, with the printed
                t0 = 10 (ln n + 2). Margin = lhs - rhs; negative means the hypothesis fails.
t0_max_for_lm   the largest t0 for which (Large modulus) would hold.
t0_floor_R      no valid t0 is smaller: R itself divides q and is Z^n, and (12.2) for R needs
                theta_3(t0)^n <= 3/2 (our computation).
t0_packing      a t0 that provably satisfies (12.2) for every ideal at this n (our derivation:
                lambda_1(a) >= nd(a) for ideals of R by AM-GM, the packing bound
                #{x in a : |x| <= r} <= (1 + 2r/nd(a))^n, and the Gaussian sum written as an
                integral). Remark 9.2 allows any t0 satisfying (12.2) in place of the printed one.
small_ratio_max q^(m/k) / (sigma sqrt(kn)): (Small ratio) holds iff 2^eta gamma0 <= this number.
J_min, kstar_min   least J with v_J < small_ratio_max, and k* = max{k + 1, 2J - 1}.
J_nonvacuous    least J >= J_min for which Theorem C's failure bound is below 1, with
                gamma0 -> v_J from above and eta = min(1, log2(small_ratio_max / v_J)).
query_rank      k + 1: the rank of the one filtration query that Construction 11.13 always asks
                (ring degree n). Further queries, of rank <= 2J - 1 in degrees n/2^h, are only
                asked in some executions.
log2_rank_lb_*  Remark 23.9: some sampling instance has rank > n^(52 K^2) ("printed") and, from
                the same chain, > (2^(88 K^2) (17 n/2)^88 / (2K))^(K^2) ("chain"), K = query_rank.
                Writing down one vector of that lattice takes at least that many steps, so log2 of
                the number of steps is at least this (our argument; a lower bound, not a cost).
core_svp_q_*    quantum Core-SVP (0.265 beta), min over primal and dual, from the repository.

Labels: rows "estimated" (sourced formulas, our evaluation). Inputs in column "inputs".
"""
import argparse
import csv
import math
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import constants_ql26 as K
from . import ql26_meta

REPO = Path(__file__).resolve().parents[2]
_EST = REPO / "estimator"
if str(_EST) not in sys.path:
    sys.path.insert(0, str(_EST))
import afs_params as AP  # noqa: E402
import maul_params as MP  # noqa: E402

OUT_CSV = REPO / "results" / "quantum_ql26.csv"
PART1_CSV = REPO / "results" / "quantum_ql26_part1.csv"
CORE_SVP_CSV = REPO / "results" / "core_svp_mlkem.csv"
ROW_LABEL = "estimated"


# --------------------------------------------------------------------------
# Number theory helpers

def is_prime(x):
    """Deterministic Miller-Rabin for x < 3.3e24 (bases 2..37)."""
    if x < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small:
        if x % p == 0:
            return x == p
    d, s = x - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
        y = pow(a, d, x)
        if y in (1, x - 1):
            continue
        for _ in range(s - 1):
            y = y * y % x
            if y == x - 1:
                break
        else:
            return False
    return True


def order_mod_power_of_two(q, mod):
    """Multiplicative order of odd q modulo mod = 2^a (always a power of two)."""
    if mod & (mod - 1) or q % 2 == 0:
        raise ValueError("need odd q and a power-of-two modulus")
    f, y = 1, q % mod
    while y != 1 % mod:
        y = y * y % mod
        f *= 2
    return f


def theta_q(q, n):
    """(theta_q, f): theta_q^n = number of ideals of R dividing q (Def 12.5).

    For an odd prime q, qR is the product of n/f distinct primes, f = order of q modulo 2n
    ([Was97, Thm 2.13], quoted in the proof of Lemma 12.6(b)), so there are 2^(n/f) ideals
    dividing q and theta_q = 2^(1/f)."""
    if not is_prime(q) or q == 2:
        raise ValueError(f"q = {q}: only odd primes are handled")
    f = order_mod_power_of_two(q, 2 * n)
    return 2.0 ** (1.0 / f), f


# --------------------------------------------------------------------------
# The constant t0 of (12.2)

@lru_cache(maxsize=None)
def t0_floor_R(n):
    """Smallest t0 with rho_{1/t0}(Z^n) <= 3/2, i.e. theta_3(t0)^n <= 3/2.

    R = Z^n (coefficient norm) divides q, and R* = Z^n, so (12.2) can hold for no smaller t0."""
    def excess(t):
        th = 1.0 + 2.0 * sum(math.exp(-math.pi * t * t * j * j) for j in range(1, 12))
        return n * math.log(th) - math.log(1.5)
    lo, hi = 0.3, 20.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if excess(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return hi


def _packing_integral_log(t, n, points=2000):
    """log of I(t) = int_1^inf (1 + 2u)^n 2 pi t^2 u exp(-pi t^2 u^2) du, or +inf if the
    integrand still grows at u = 1 (then I(t) is far above 1/2)."""
    def phi(u):
        return n * math.log1p(2.0 * u) + math.log(2.0 * math.pi * t * t * u) - math.pi * t * t * u * u
    slope = 2.0 * n / 3.0 + 1.0 - 2.0 * math.pi * t * t   # phi'(1); phi' decreases in u
    if slope >= 0:
        return math.inf
    length = 60.0 / (-slope)                                # phi drops by > 60 over this range
    h = length / points
    vals = [phi(1.0 + i * h) for i in range(points + 1)]
    top = max(vals)
    acc = 0.0
    for i, v in enumerate(vals):                            # composite Simpson
        wgt = 1 if i in (0, points) else (4 if i % 2 else 2)
        acc += wgt * math.exp(v - top)
    return top + math.log(acc * h / 3.0)


@lru_cache(maxsize=None)
def t0_packing(n):
    """Smallest t0 for which the packing argument proves (12.2) for every ideal of R.

    For a fractional ideal a of R with the coefficient norm, |x|^2 = (1/n) sum |sigma(x)|^2 >=
    N(x)^(2/n) >= N(a)^(2/n) = nd(a)^2 (AM-GM), so lambda_1(a) >= nd(a); the same holds for a*,
    which is again a fractional ideal. Disjoint balls of radius lambda_1/2 give
    #{x in a : 0 < |x| <= r} <= (1 + 2r/nd(a))^n. Summation by parts then bounds
    rho_{nd/t0}(a) - 1 by I(t0) above, and (12.2) needs it <= 1/2. Our derivation."""
    target = math.log(0.5)
    lo, hi = 1.0, max(200.0, 4.0 * math.sqrt(n))   # the bound grows like sqrt(n)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _packing_integral_log(mid, n) <= target:
            hi = mid
        else:
            lo = mid
    return hi


# --------------------------------------------------------------------------
# Parameter sets

@dataclass(frozen=True)
class PSet:
    name: str
    scheme: str
    level: str
    n: int
    q: int
    d: int
    m: int
    sigma_s: float
    sigma_e: float
    coeff: str          # "cbd" or "gaussian"
    eta: int            # CBD parameter (0 for the Gaussian mapping)
    instance: str
    source: str

    @property
    def k(self):
        return self.d + self.m


MLKEM_SOURCE = ("FIPS 203 parameter sets as in security-estimates Kyber.py __main__ "
                f"(commit {K.SECURITY_ESTIMATES_COMMIT[:7]})")


def param_sets():
    """The nine parameter sets, in the order ML-KEM, AFS-MLKEM, Maul, by level."""
    out = []
    for level, name, k, eta in (("1", "ML-KEM-512", 2, 3), ("3", "ML-KEM-768", 3, 2),
                                ("5", "ML-KEM-1024", 4, 2)):
        sig = math.sqrt(eta / 2.0)
        out.append(PSet(name, "ML-KEM", level, 256, 3329, k, k, sig, sig, "cbd", eta,
                        f"key t = A s + e, A in R_q^({k}x{k}), s, e from CBD({eta})",
                        MLKEM_SOURCE))
    for name, p in AP.AFS.items():
        sig = AP.sigma_cb(p["eta1"])
        out.append(PSet(name, "AFS-MLKEM", p["level"], AP.N, p["q"], p["k"], p["k"], sig, sig,
                        "cbd", p["eta1"],
                        f"key as MLWE_(B_eta1,k,k,q): A in R_q^({p['k']}x{p['k']}), "
                        f"s, e from CBD({p['eta1']})", AP.TABLE2_SOURCE + " (estimator/afs_params.py)"))
    for name, p in MP.MAUL.items():
        sig = MP.sigma_mlwe(p["eta"])
        out.append(PSet(name, "Maul", p["level"], MP.N, p["q"], p["k"], p["k"] + 1, sig, sig,
                        "gaussian", 0,
                        f"Hint-MLWE mapped to MLWE, A in R_q^({p['k'] + 1}x{p['k']}), "
                        f"Gaussian sigma = {sig:g} (heuristic mapping, assumed)",
                        MP.TABLE5_SOURCE + "; " + MP.MAPPING_SOURCE + " (estimator/maul_params.py)"))
    return out


def b0_p0(ps):
    """(B0, p0) for the failure bound of Theorem C(a).

    CBD(eta): |x| <= eta always, so B0 = eta / sigma = sqrt(2 eta) gives p0 = 0 (our choice).
    Gaussian mapping: Remark 12.12, B0 = ln n (n >= 4), p0 <= kn exp(-(B0 - 1)^2 / 2)."""
    if ps.coeff == "cbd":
        return max(ps.eta / ps.sigma_s, ps.eta / ps.sigma_e), 0.0
    b0 = math.log(ps.n)
    return b0, min(1.0, ps.k * ps.n * math.exp(-0.5 * (b0 - 1.0) ** 2))


# --------------------------------------------------------------------------
# Theorem C, Theorem 9.1, Table 12.1, Remark 23.9

def least_J(ratio, j_max=100000):
    """Least J >= 1 with v_J < ratio, or None if ratio <= 1."""
    if ratio <= 1.0:
        return None
    for j in range(1, j_max + 1):
        if K.v_J(j) < ratio:
            return j
    return None


def failure_bound(J, ratio, k, n, q, B0, p0):
    """(eta, bound) for gamma0 -> v_J from above and the largest eta <= 1 allowed by
    (Small ratio). bound is Theorem C(a)'s failure probability bound."""
    vj = K.v_J(J)
    if ratio <= vj:
        return None, math.inf
    eta = min(1.0, math.log2(ratio / vj))
    first = K.FAILURE_CONST * 1.5 ** k * math.log(2 * q) * math.exp(-eta * n / 5.0)
    second = math.exp(-eta * eta * k * n / B0 ** 4)
    return eta, first + second + p0


def log2_rank_lb_printed(K_rank, n):
    """Remark 23.9: rank > n^(52 K^2)."""
    return 52.0 * K_rank * K_rank * math.log2(n)


def log2_rank_lb_chain(K_rank, n):
    """Remark 23.9: rank > (D/(2K))^(K^2) with D >= 2^(88 K^2) (17 N)^88, N = n/2."""
    N = n / 2.0
    return K_rank * K_rank * (88.0 * K_rank * K_rank + 88.0 * math.log2(17.0 * N)
                              - math.log2(2.0 * K_rank))


def theorem_c(ps):
    """Dict of the Theorem C quantities for one parameter set (unrounded)."""
    n, q, d, m, k = ps.n, ps.q, ps.d, ps.m, ps.k
    omega = ps.sigma_e / ps.sigma_s
    if omega < 1.0:
        raise ValueError("Definition 12.8 needs sigma_e >= sigma_s")
    theta, f = theta_q(q, n)
    t0 = K.t0_paper(n)
    lhs = (d * m / k) * math.log2(q / omega)
    rhs = math.log2(theta) + k * math.log2(t0)
    t0_pack = t0_packing(n)
    sigma = ps.sigma_s ** (d / k) * ps.sigma_e ** (m / k)
    ratio = q ** (m / k) / (sigma * math.sqrt(k * n))
    B0, p0 = b0_p0(ps)
    J_min = least_J(ratio)
    J_nv, eta_nv, bound_nv = None, None, math.inf
    if J_min is not None:
        for J in range(J_min, J_min + 2000):
            eta, bound = failure_bound(J, ratio, k, n, q, B0, p0)
            if bound < 1.0:
                J_nv, eta_nv, bound_nv = J, eta, bound
                break
    sig91 = max(ps.sigma_s, ps.sigma_e)
    thm91 = ((d * m / k) * math.log2(q) >= 1.0 + k * math.log2(t0)
             and 3.0 * sig91 * math.sqrt(k * n) <= q ** (m / k))
    return {
        "omega": omega, "theta_q": theta, "q_order_mod_2n": f,
        "t0_paper": t0, "lm_lhs_log2": lhs, "lm_rhs_log2": rhs, "lm_margin_bits": lhs - rhs,
        "lm_holds": lhs >= rhs,
        "t0_max_for_lm": 2.0 ** ((lhs - math.log2(theta)) / k),
        "t0_floor_R": t0_floor_R(n), "t0_packing": t0_pack,
        "lm_margin_bits_t0_packing": lhs - (math.log2(theta) + k * math.log2(t0_pack)),
        "lambda_q": omega ** (d / k) * q ** (m / k),
        "sigma_def128": sigma,
        "small_ratio_max": ratio,
        "unique_decoding_possible": ratio > 2.0,
        "theorem91_holds": thm91,
        "table121_sigma_holds": sigma * math.sqrt(k * n) <= K.TABLE121_SIGMA_FACTOR * q ** (m / k),
        "B0": B0, "p0": p0,
        "J_min": J_min,
        "kstar_min": None if J_min is None else max(k + 1, 2 * J_min - 1),
        "J_nonvacuous": J_nv, "eta_nonvacuous": eta_nv, "failure_bound_nonvacuous": bound_nv,
        "kstar_nonvacuous": None if J_nv is None else max(k + 1, 2 * J_nv - 1),
        "query_rank": k + 1,
        "log2_rank_lb_printed": log2_rank_lb_printed(k + 1, n),
        "log2_rank_lb_chain": log2_rank_lb_chain(k + 1, n),
    }


# --------------------------------------------------------------------------
# Core-SVP from the repository

def _mlkem_core_svp_quantum():
    """{level: (bits, attack, beta)} for the quantum Core-SVP rows of core_svp_mlkem.csv."""
    cands = {}
    with open(CORE_SVP_CSV, newline="") as f:
        for r in csv.DictReader(f):
            if r["cost_model"].startswith("Core-SVP 0.265"):
                cands.setdefault(r["level"], {})[r["attack"]] = (int(r["bits"]), int(r["block_size"]))
    out = {}
    for level, c in cands.items():
        best = MP.argmin_attack(c, MP.CORE_ATTACK_ORDER)
        out[level] = (c[best][0], best, c[best][1])
    return out


def core_svp_quantum(ps):
    """(bits, attack, beta, source): quantum Core-SVP, min of primal and dual."""
    if ps.scheme == "ML-KEM":
        bits, attack, beta = _mlkem_core_svp_quantum()[ps.level]
        return bits, attack, beta, (f"results/core_svp_mlkem.csv (security-estimates "
                                    f"{K.SECURITY_ESTIMATES_COMMIT[:7]})")
    table = AP.CORE_SVP_BETA if ps.scheme == "AFS-MLKEM" else MP.CORE_SVP_BETA
    bp, bd = table[ps.name]
    c = {"primal": (MP.core_bits(13 / 9.0, bp), bp), "dual": (MP.core_bits(13 / 9.0, bd), bd)}
    best = MP.argmin_attack(c, MP.CORE_ATTACK_ORDER)
    src = ("estimator/afs_params.py CORE_SVP_BETA (security-estimates)" if ps.scheme == "AFS-MLKEM"
           else "estimator/maul_params.py CORE_SVP_BETA (dake_estimator Maul.py)")
    return c[best][0], best, c[best][1], src


# --------------------------------------------------------------------------
# Rows

COLUMNS = [
    "param_set", "scheme", "level", "instance", "n", "q", "d", "m", "k", "sigma_s", "sigma_e",
    "theta_q", "q_order_mod_2n",
    "t0_paper", "lm_lhs_log2", "lm_rhs_log2", "lm_margin_bits", "lm_holds",
    "t0_max_for_lm", "t0_floor_R", "t0_packing", "lm_margin_bits_t0_packing",
    "lambda_q", "small_ratio_max", "unique_decoding_possible", "theorem91_holds",
    "table121_sigma_holds", "B0", "p0",
    "J_min", "kstar_min", "J_nonvacuous", "eta_nonvacuous", "failure_bound_nonvacuous",
    "kstar_nonvacuous",
    "query_rank", "log2_rank_lb_printed", "log2_rank_lb_chain",
    "core_svp_q_bits", "core_svp_q_attack", "core_svp_q_beta", "gap_bits_printed",
    "label", "cost_kind", "inputs", "source",
]


def build_rows():
    rows = []
    for ps in param_sets():
        tc = theorem_c(ps)
        bits, attack, beta, core_src = core_svp_quantum(ps)
        inputs = "; ".join([
            f"n, q, d, m, sigma sourced ({ps.source})",
            f"instance assumed: {ps.instance}",
            "t0 = 10(ln n + 2) sourced (Theorem C p.73)",
            "t0_floor_R and t0_packing estimated (our derivation, limits note)",
            "B0, p0: " + ("B0 = eta/sigma, p0 = 0 (our choice)" if ps.coeff == "cbd"
                          else "Remark 12.12 p.79, B0 = ln n"),
            f"Core-SVP estimated ({core_src})",
        ])
        row = {
            "param_set": ps.name, "scheme": ps.scheme, "level": ps.level,
            "instance": ps.instance, "n": ps.n, "q": ps.q, "d": ps.d, "m": ps.m, "k": ps.k,
            "sigma_s": ps.sigma_s, "sigma_e": ps.sigma_e,
            "core_svp_q_bits": bits, "core_svp_q_attack": attack, "core_svp_q_beta": beta,
            "gap_bits_printed": tc["log2_rank_lb_printed"] - bits,
            "label": ROW_LABEL, "cost_kind": K.COST_KIND, "inputs": inputs,
            "source": "; ".join([K.THEOREM_C_SOURCE, K.REMARK_92_SOURCE, K.REMARK_239_SOURCE,
                                 K.THEOREM_91_SOURCE, K.TABLE121_SOURCE]),
        }
        row.update({c: tc[c] for c in COLUMNS if c in tc})
        rows.append(row)
    return rows


# --------------------------------------------------------------------------
# Part 1: Table 5.1 copy counts

def ceil_log2_int(x):
    """ceil(log2(x)) for an integer x >= 1."""
    return (int(x) - 1).bit_length()


def table51(r, R):
    """Parameters of Table 5.1 for integer r >= 1 and integer R >= 2."""
    lam = ceil_log2_int(4 * r * R)
    d = 16 * lam * lam
    kappa = ceil_log2_int(2 * d * R)
    w = r * r + 1
    mu = r * r + ceil_log2_int(16 * kappa * (r + 1))
    log2_N = 1.0 + math.log2(mu) + (kappa - 2) * math.log2(w)
    return {"r": r, "R": R, "lambda": lam, "d": d, "kappa": kappa, "w": w, "mu": mu,
            "log2_N": log2_N, "log2_copies": log2_N - 1.0}


def decoder(m):
    """Table 5.1 for the decoder of Proposition 6.3 on rank m: r = m + 1, R = 145 m^2."""
    return table51(m + 1, K.DECODER_R_FACTOR * m * m)


def first_crossover(exponent, key="log2_copies", m_max=40000):
    """Smallest m with decoder(m)[key] < exponent * m that stays below up to m_max."""
    first = None
    for m in range(1, m_max + 1):
        below = decoder(m)[key] < exponent * m
        if below and first is None:
            first = m
        elif not below:
            first = None
    return first


PART1_COLUMNS = ["row_kind", "m", "r", "R", "lambda", "d", "kappa", "log2_w", "log2_mu",
                 "log2_N", "log2_copies", "zlip_classical_bits", "zlip_quantum_bits",
                 "copies_below_zlip_classical", "copies_below_zlip_quantum", "note", "label",
                 "source"]
PART1_GRID = (1, 2, 4, 8, 16, 64, 256, 1024, 4096, 9000, 16384)


def build_part1_rows():
    rows = []

    def row(kind, m, note):
        t = decoder(m)
        zc, zq = K.ZLIP_CLASSICAL_EXP * m, K.ZLIP_QUANTUM_EXP * m
        return {"row_kind": kind, "m": m, "r": t["r"], "R": t["R"], "lambda": t["lambda"],
                "d": t["d"], "kappa": t["kappa"], "log2_w": math.log2(t["w"]),
                "log2_mu": math.log2(t["mu"]), "log2_N": t["log2_N"],
                "log2_copies": t["log2_copies"], "zlip_classical_bits": zc,
                "zlip_quantum_bits": zq,
                "copies_below_zlip_classical": t["log2_copies"] < zc,
                "copies_below_zlip_quantum": t["log2_copies"] < zq,
                "note": note, "label": ROW_LABEL,
                "source": f"{K.TABLE51_SOURCE}; {K.SEC8_SOURCE}"}

    for m in PART1_GRID:
        rows.append(row("grid", m, "copies = N/2 per execution of the circuit of Theorem 5.2 "
                                   "(Sec 8 p.40); rank m, R = 145 m^2"))
    for exp, label in ((K.ZLIP_CLASSICAL_EXP, "0.146"), (K.ZLIP_QUANTUM_EXP, "0.1235")):
        m = first_crossover(exp)
        rows.append(row("crossover", m,
                        f"first m with N/2 < 2^({label} m), the ZLIP bound for rotations of Z^m "
                        f"(not an ML-KEM attack); paper: about {K.SEC8_CROSSOVER_ABOUT[label]}"))
    return rows


# --------------------------------------------------------------------------
# Output

def _fmt(v):
    if isinstance(v, bool):
        return "yes" if v else "no"
    if v is None:
        return ""
    if isinstance(v, float):
        if math.isinf(v):
            return "inf"
        return f"{v:.4f}"
    return v


def write_csv(rows, columns, path):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        for r in rows:
            w.writerow({c: _fmt(r[c]) for c in columns})


DESCRIPTION = (
    "Paper 1 (QL26, Anthropic Nov 2026) Module-LWE algorithm (Theorem C) on the nine parameter "
    "sets ML-KEM, AFS-MLKEM, Maul x levels 1/3/5, key-recovery instances. (Large modulus) with "
    "the printed t0 = 10(ln n + 2), and with t0_floor_R / t0_packing (our derivation; Remark 9.2 "
    "allows any t0 satisfying (12.2)). (Small ratio), J and k* = max{k+1, 2J-1}, Theorem C's "
    "failure bound. Lower bound on steps: log2 rank of a sampling instance from Remark 23.9 "
    "(printed n^(52K^2) and the chain bound), K = d+m+1. Quantum Core-SVP from the repository. "
    "Asymptotic algorithm; lower bounds, not costs. Limits: results/quantum_ql26_limits.md.")
PART1_DESCRIPTION = (
    "Paper 1 (QL26) Part 1: copies of the class state per execution of the circuit of Theorem 5.2 "
    "in the decoder of Proposition 6.3 (Table 5.1 p.33, r = m+1, R = 145 m^2; copies = N/2, "
    "Sec 8 p.40), against the ZLIP bounds 2^(0.146 m) and 2^(0.1235 m) for rotations of Z^m "
    "(not ML-KEM attacks). Reproduces the printed m = 1024 and m = 9000 values.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="overwrite existing outputs")
    args = ap.parse_args(argv)
    for path in (OUT_CSV, PART1_CSV):
        if path.exists() and not args.force:
            print(f"refusing to overwrite {path.relative_to(REPO)} (use --force)", file=sys.stderr)
            return 1
    rows = build_rows()
    write_csv(rows, COLUMNS, OUT_CSV)
    ql26_meta.write_meta(OUT_CSV, label=ROW_LABEL, description=DESCRIPTION,
                         command=["python -m quantum.model.ql26 --force"], force=True)
    p1 = build_part1_rows()
    write_csv(p1, PART1_COLUMNS, PART1_CSV)
    ql26_meta.write_meta(PART1_CSV, label=ROW_LABEL, description=PART1_DESCRIPTION,
                         command=["python -m quantum.model.ql26 --force"], force=True)
    print(f"wrote {OUT_CSV.relative_to(REPO)} ({len(rows)} rows), "
          f"{PART1_CSV.relative_to(REPO)} ({len(p1)} rows)")
    print(f"{'set':<13}{'LM margin':>10}{'t0max':>7}{'@t0pack':>9}{'ratio':>7}{'J':>4}"
          f"{'J_nv':>6}{'K':>3}{'log2 rank >':>13}{'chain':>9}{'CoreSVPq':>9}")
    for r in rows:
        print(f"{r['param_set']:<13}{r['lm_margin_bits']:>10.2f}{r['t0_max_for_lm']:>7.2f}"
              f"{r['lm_margin_bits_t0_packing']:>9.2f}{r['small_ratio_max']:>7.3f}"
              f"{str(r['J_min']):>4}{str(r['J_nonvacuous']):>6}{r['query_rank']:>3}"
              f"{r['log2_rank_lb_printed']:>13.0f}{r['log2_rank_lb_chain']:>9.0f}"
              f"{r['core_svp_q_bits']:>9}")
    print(f"t0_floor_R(256) = {rows[0]['t0_floor_R']:.4f}, t0_packing(256) = "
          f"{rows[0]['t0_packing']:.4f}, t0_paper(256) = {rows[0]['t0_paper']:.4f}")
    for r in p1:
        if r["row_kind"] == "crossover" or r["m"] in (2, 1024, 9000):
            print(f"Part 1 {r['row_kind']:<9} m = {r['m']:>6}: log2 N = {r['log2_N']:.2f}, "
                  f"log2 copies = {r['log2_copies']:.2f}, 0.146 m = {r['zlip_classical_bits']:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

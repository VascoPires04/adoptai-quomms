"""M11: Doriguello et al. (2024/1692) hashing rows and per-iteration counts.

Extends quantum/model/doriguello.py (Part B) by importing it. Nothing in
doriguello.py is changed: the per-search templates are reused with the
searched list N replaced by the candidate list |C| (2024/1692 p.41: "replacing
|L| or |S| with |C| within a Grover's search").

Scope
-----
- NVSieve and GaussSieve loop 1 (the only hashed loop tabulated, Table 4
  caption p.40), plain and with angular LSH, spherical LSH, spherical LSF.
- One Grover search on the maximum list with M = 1 (Tables 3, 4), and one
  Grover iteration (oracle + diffusion). Not the whole sieve, not BKZ.
- Hashing is classical (p.28, p.33). Its cost is not in the per-search
  counts, as in Tables 3 and 4.

Pure stdlib (math, functools). Runs on the host and in the container.

How k, t and |C| are obtained (LSH)
-----------------------------------
The paper gives the rules but not the evaluation method (doriguello-hashing.md
Ambiguities 3, 4). The method below reproduces the printed k, t and |C| of
Tables 3 and 4 at D = 400 to 0.2 % (tests):
  k(t)  angular:   k = log_{3/2} t - log_{3/2} ln(1/eps)       (p.11, item 11)
        spherical: k = 6 (ln t - ln ln(1/eps)) / sqrt(D)       (p.12, item 12)
        unrounded inside the balance and inside p2*; the printed k is
        ceil(k). With ceil(k) inside p2* the printed |C| is NOT reproduced
        (off by up to 250x), so the paper must have used the unrounded k.
  p2*   Eq. (1) (angular) and Eq. (3) (spherical), p.11-12, with the o(1)
        dropped, averaged over theta in [pi/3, pi/2] with the density of the
        angle between two uniform directions on S^{D-1}, proportional to
        sin^{D-2}(theta), conditioned on that interval. The paper writes the
        integral with no density; our method is a stated choice that
        reproduces the table, not a paper statement.
  t     from the quantum balance of Sec 8.2 (p.42):
        NV   : D^2 sqrt(|L| p2*) = k t h(D),  |L| = D |S| (|L|/|S| = D, p.42)
        Gauss: D I sqrt(|L| p2*) = k t |L| h(D), I = 2^{0.283 D + 0.335}
        h(D) = 1 (angular), D 2^{sqrt D} (spherical LSH).
        Deviation: item 11/12 print D^2 |L| sqrt(|S| p2*) = k t |L| for NV
        (|S| under the root). Only |L| = D|S| under the root reproduces
        Table 3 (the printed form is a factor sqrt(D) = 20 off at D = 400).
  |C|   = |S| p2* (NV) or |L| p2* (Gauss), item 5 and item 10 (p.41-42).

LSF
---
The printed LSF values (k = 1, t = 2.84e38, |C| = 1.35e15 / 5.48e9) are not
reproducible from the text (doriguello-hashing.md Ambiguity 1): alpha is
printed as pi/3, which is impossible. We back-solve alpha from the printed t
with t = ln(1/eps)/W_D(alpha, alpha, pi/3) (p.12, p.29), giving
alpha = 0.5134. With that alpha, |C| = N t C_D(alpha)^2 is a factor 0.316
of the printed |C| for both sieves (a second inconsistency, recorded). LSF at
other D is a sensitivity only: alpha held constant (assumed).

CX counts (João's decision 1, 2026-12-02)
-----------------------------------------
The paper gives no complete CNOT count (doriguello-hashing.md Sec 4). Per
oracle call (Table 2 p.26, all subroutines with their inverse):
  qram          Lemma 9 proof p.22, with 2^n -> N, n = ceil(log2 N):
                (N - 2) + kappa N + (N - n - 1). The kappa N classically
                controlled CNOTs are all counted (the paper notes half are
                performed on average). 0 at QRAM unit cost.
  adders        2 (5 kappa - 3) each: Gidney Fig 4(b) p.4 (1709.06648),
                counted from the figure, forward + inverse, AND not expanded
                (anb takes Toffoli natively). gidney-adder.md. assumed.
  mult_copy     2 kappa^2 - 2 kappa per multiplier (p.19, with inverse).
  mult_adders   the kappa - 1 internal i-bit adders of each multiplier
                (p.19, i = 1..kappa-1), same adder rule: sum 2 (5 i - 3)
                = (kappa - 1)(5 kappa - 6). The partial-product Toffolis add
                0 CX (native Toffoli). assumed (same rule as adders).
  extra         Gauss loop 1: 2 D kappa + 4 (Table 2 p.26). NV: 0.
  diffusion     0 (H, X are free in anb; the multi-controlled X is Toffolis).
  hashing       0 (classical).
Comparators count as adders (Sec 4.2 p.18, Table 2) and follow the adder
rule. No controlled adder appears in the Table 2 oracles; the rule
"controlled adder CX = adder CX" is recorded but unused.
"""
import functools
import math

from . import constants_doriguello as K
from . import doriguello as G

PAPER = "2024/1692"

# eps of p1* >= 1 - eps, Tables 3 and 4 captions and p.40. label: sourced.
EPS = 1e-3
EPS_SOURCE = f"{PAPER} p.40; Table 3 p.38 and Table 4 p.40 captions"

PLAIN = "plain"
ANGULAR = "angular_lsh"
SPHERICAL = "spherical_lsh"
LSF = "spherical_lsf"
HASHINGS = (PLAIN, ANGULAR, SPHERICAL, LSF)

LIST_FIT = "paper_fit"
LIST_HEUR = "heuristic_4/3"
LIST_MODELS = (LIST_FIT, LIST_HEUR)

# Heuristic list size (4/3)^{D/2}: 2024/1692 uses |L| = |S| = (4/3)^{D/2+o(D)}
# in its asymptotic analysis (Sec 7.1.4 p.28, Sec 7.1.5 p.29, Sec 7.1.6 p.30).
# label: sourced (formula); the o(D) term dropped is assumed.
HEUR_SOURCE = (f"(4/3)^(D/2): {PAPER} Sec 7.1.4 p.28, Sec 7.1.5 p.29, "
               f"Sec 7.1.6 p.30 (|L| = |S| = (4/3)^(D/2+o(D))), sourced; "
               f"o(D) dropped, assumed")
LIST_SOURCE = {
    LIST_FIT: {G.NV: f"|S| fit, {K.NV_SIZE_SOURCE}",
               G.GAUSS: f"|L| fit, {K.GAUSS_SIZE_SOURCE}"},
    LIST_HEUR: {G.NV: f"|S| = {HEUR_SOURCE}",
                G.GAUSS: f"|L| = {HEUR_SOURCE}"},
}

# Printed hashing rows, Table 3 p.38 (NV, |S| = 2.15e29) and Table 4 p.40
# (Gauss loop 1, |L| = 8.70e23), D = 400, one Grover search, M = 1, QRAM
# priced. label: sourced.
TABLE3_SOURCE = f"{PAPER} Table 3 p.38"
TABLE4_SOURCE = f"{PAPER} Table 4 p.40"
PRINTED_D400 = {
    (G.NV, ANGULAR): {"C": 3.46e21, "k": 83, "t": 2.28e15,
                      "logical_qubits": 1.39e22, "toffoli": 6.32e32},
    (G.NV, SPHERICAL): {"C": 2.71e20, "k": 5, "t": 2.75e7,
                        "logical_qubits": 1.08e21, "toffoli": 1.38e31},
    (G.NV, LSF): {"C": 1.35e15, "k": 1, "t": 2.84e38,
                  "logical_qubits": 5.42e15, "toffoli": 1.55e23},
    (G.GAUSS, ANGULAR): {"C": 5.00e14, "k": 99, "t": 1.57e18,
                         "logical_qubits": 2.00e15, "toffoli": 3.47e22},
    (G.GAUSS, SPHERICAL): {"C": 3.90e12, "k": 7, "t": 5.31e9,
                           "logical_qubits": 1.56e13, "toffoli": 2.39e19},
    (G.GAUSS, LSF): {"C": 5.48e9, "k": 1, "t": 2.84e38,
                     "logical_qubits": 2.19e10, "toffoli": 1.26e15},
}
# The printed LSF t, shared by the NV and Gauss rows. label: sourced.
LSF_PRINTED_T = 2.84e38

# Simpson panels for the p2* integral. assumed: converged to < 1e-6
# relative at D = 400 against 4x more panels (test).
P2_PANELS = 4000

# Iteration fit used in the Gauss balance: Sec 8.2 item 6 p.41 (c = 0.335),
# the one that reproduces Table 4. label: sourced.
GAUSS_FIT = "0.335"


# ==========================================================================
# LSH hash parameters (Sec 2.2.1-2.2.2 p.11-12; Sec 8.2 items 11-12 p.42)
# ==========================================================================

def k_angular(t, eps=EPS):
    """k = log_{3/2} t - log_{3/2} ln(1/eps), p.11 and item 11 p.42.
    Unrounded."""
    return math.log(t, 1.5) - math.log(math.log(1.0 / eps), 1.5)


def k_spherical(D, t, eps=EPS):
    """k = 6 (ln t - ln ln(1/eps)) / sqrt(D), p.12 and item 12 p.42.
    Unrounded."""
    return 6.0 * (math.log(t) - math.log(math.log(1.0 / eps))) / math.sqrt(D)


def _k(family, D, t, eps=EPS):
    if family == ANGULAR:
        return k_angular(t, eps)
    if family == SPHERICAL:
        return k_spherical(D, t, eps)
    raise ValueError(f"LSH family must be {ANGULAR!r} or {SPHERICAL!r}")


def collision(family, D, theta, k):
    """Single-table collision probability p(theta)^k, o(1) dropped.
    angular   (1 - theta/pi)^k                     p.11 (Charikar)
    spherical exp(-k sqrt(D)/2 tan^2(theta/2))     p.12 (Andoni et al.)"""
    if family == ANGULAR:
        return (1.0 - theta / math.pi) ** k
    if family == SPHERICAL:
        return math.exp(-k * math.sqrt(D) / 2.0 * math.tan(theta / 2.0) ** 2)
    raise ValueError(f"LSH family must be {ANGULAR!r} or {SPHERICAL!r}")


def _one_minus_pow(p, t):
    """1 - (1 - p)^t, stable for tiny p and huge t."""
    if p >= 1.0:
        return 1.0
    return -math.expm1(t * math.log1p(-p))


def _simpson(f, a, b, n):
    if n % 2:
        n += 1
    h = (b - a) / n
    s = f(a) + f(b)
    for i in range(1, n):
        s += f(a + i * h) * (4 if i % 2 else 2)
    return s * h / 3.0


def p2_star(family, D, k, t, panels=P2_PANELS):
    """Far-pair collision probability p2*, Eq. (1) (angular) or Eq. (3)
    (spherical), 2024/1692 p.11-12, evaluated as the average of
    1 - (1 - p(theta)^k)^t over theta in [pi/3, pi/2] with density
    sin^{D-2}(theta) (uniform directions on S^{D-1}), conditioned on that
    interval. Method: our choice; it reproduces Tables 3 and 4 at D = 400."""
    a, b = math.pi / 3.0, math.pi / 2.0

    def w(x):
        return math.exp((D - 2) * math.log(math.sin(x)))

    num = _simpson(lambda x: _one_minus_pow(collision(family, D, x, k), t)
                   * w(x), a, b, panels)
    den = _simpson(w, a, b, panels)
    return num / den


def hash_cost_factor(family, D):
    """Hashing cost per (vector, table, k): 1 for angular (the k t |L| side
    of item 11), D 2^{sqrt D} for spherical LSH (item 12 p.42)."""
    if family == ANGULAR:
        return 1.0
    if family == SPHERICAL:
        return D * 2.0 ** math.sqrt(D)
    raise ValueError(f"LSH family must be {ANGULAR!r} or {SPHERICAL!r}")


BALANCE_TEXT = {
    G.NV: ("NV balance D^2 sqrt(|L| p2*) = k t h(D), |L| = D|S| "
           f"({PAPER} Sec 8.2 items 11-12 p.42; deviation: the printed form "
           "has |S| under the root, only |L| = D|S| reproduces Table 3)"),
    G.GAUSS: ("Gauss balance D I sqrt(|L| p2*) = k t |L| h(D), "
              f"I = 2^(0.283D+0.335) ({PAPER} Sec 8.2 items 6, 11-12 "
              "p.41-42)"),
}
P2_METHOD_TEXT = ("p2* = Eq. (1)/(3) (p.11-12) averaged over theta in "
                  "[pi/3, pi/2] with density sin^(D-2), o(1) dropped, "
                  "unrounded k (method our choice; reproduces Tables 3, 4 "
                  "at D = 400 to 0.2 %); printed k = ceil(k)")


@functools.lru_cache(maxsize=None)
def solve_lsh(sieve, family, D, N, eps=EPS, gauss_fit=GAUSS_FIT,
              panels=P2_PANELS):
    """Solve the Sec 8.2 quantum balance for t, with k = k(t) unrounded and
    p2* = p2_star(k, t). N is the base list (NV: |S|, Gauss: |L|).

    Returns dict: k (unrounded), k_printed (ceil), t, p2, C = N p2."""
    hc = hash_cost_factor(family, D)
    if sieve == G.GAUSS:
        log_I = G.gauss_log2_I(D, gauss_fit) * math.log(2.0)
    elif sieve != G.NV:
        raise ValueError(f"sieve must be {G.NV!r} or {G.GAUSS!r}")

    def gap(lt):
        t = math.exp(lt)
        k = _k(family, D, t, eps)
        p = p2_star(family, D, k, t, panels)
        if p <= 0.0:
            return -math.inf
        if sieve == G.NV:
            lhs = 2 * math.log(D) + 0.5 * (math.log(D * N) + math.log(p))
            rhs = math.log(k * t * hc)
        else:
            lhs = math.log(D) + log_I + 0.5 * (math.log(N) + math.log(p))
            rhs = math.log(k * t * hc) + math.log(N)
        return lhs - rhs

    # Bracket in ln t: k(t) > 0 needs t > ln(1/eps).
    lo = math.log(math.log(1.0 / eps)) + 1e-6
    hi = math.log(1e300)
    if not (gap(lo) > 0 > gap(hi)):
        raise ValueError(f"no balance bracket for {sieve} {family} D={D}")
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if gap(mid) > 0:
            lo = mid
        else:
            hi = mid
    t = math.exp(0.5 * (lo + hi))
    k = _k(family, D, t, eps)
    p = p2_star(family, D, k, t, panels)
    return {"k": k, "k_printed": math.ceil(k), "t": t, "p2": p, "C": N * p}


# ==========================================================================
# Spherical LSF (Sec 2.2.3 p.12-13; Sec 7.1.6 p.29-30; Sec 8.2 item 13)
# ==========================================================================

def lsf_log_W(D, alpha):
    """ln W_D(alpha, alpha, pi/3) = D/2 ln(1 - 4 alpha^2 / 3), Eq. (5)
    p.13 with cos(pi/3) = 1/2, o(1) dropped."""
    return D / 2.0 * math.log(1.0 - 4.0 * alpha**2 / 3.0)


def lsf_log_C(D, alpha):
    """ln C_D(alpha) = D/2 ln(1 - alpha^2), p.13, o(1) dropped."""
    return D / 2.0 * math.log(1.0 - alpha**2)


def lsf_alpha_from_t(t=LSF_PRINTED_T, D=400, eps=EPS):
    """Back-solve alpha from t = ln(1/eps)/W_D(alpha, alpha, pi/3)
    (p.29, item 13 p.42), default the printed t at D = 400."""
    x = math.exp(2.0 / D * (math.log(math.log(1.0 / eps)) - math.log(t)))
    return math.sqrt(0.75 * (1.0 - x))


# The constant alpha used for the LSF sensitivity rows. label: assumed
# (back-solved at D = 400, constant in D assumed).
LSF_ALPHA = lsf_alpha_from_t()
LSF_ALPHA_LABEL = "assumed (back-solved at D = 400, constant in D assumed)"


def lsf_params(D, N, alpha=LSF_ALPHA, eps=EPS):
    """k = 1, t = ln(1/eps)/W_D, |C| = N t C_D^2 (p.29, item 5, item 10,
    item 13). Returns floats and ln values (ln t can exceed float range only
    far above D = 1000)."""
    log_t = math.log(math.log(1.0 / eps)) - lsf_log_W(D, alpha)
    log_C = math.log(N) + log_t + 2.0 * lsf_log_C(D, alpha)
    return {"k": 1, "k_printed": 1, "t": math.exp(log_t), "alpha": alpha,
            "C": math.exp(log_C), "log2_t": log_t / math.log(2.0)}


# ==========================================================================
# Base list and candidate list
# ==========================================================================

def base_log2_list(sieve, D, list_model=LIST_FIT):
    """log2 of the list one search would scan without hashing.
    paper_fit: NV |S| (item 4 p.41), Gauss |L| (item 6 p.41).
    heuristic_4/3: (4/3)^{D/2} for both (p.28-30)."""
    if list_model == LIST_FIT:
        if sieve == G.NV:
            return G.nv_log2_S(D)
        if sieve == G.GAUSS:
            return G.gauss_log2_L(D)
        raise ValueError(f"sieve must be {G.NV!r} or {G.GAUSS!r}")
    if list_model == LIST_HEUR:
        if sieve not in (G.NV, G.GAUSS):
            raise ValueError(f"sieve must be {G.NV!r} or {G.GAUSS!r}")
        return D / 2.0 * math.log2(4.0 / 3.0)
    raise ValueError(f"list_model must be one of {LIST_MODELS}")


def list_extrapolated(D, list_model):
    """'yes' / 'no' for the paper fit (doriguello.fit_extrapolated, fit
    range taken as D <= 71, assumed); 'not a fit' for the heuristic."""
    if list_model == LIST_HEUR:
        return "not a fit"
    return "yes" if G.fit_extrapolated(D) else "no"


def candidate_list(sieve, hashing, D, list_model=LIST_FIT, N=None):
    """Candidate list |C| that one Grover search scans.
    plain: |C| = N. LSH: solve_lsh. LSF: lsf_params with LSF_ALPHA.
    N overrides the base list (test input, e.g. Table 3 |S| = 2.15e29)."""
    if N is None:
        N = 2.0 ** base_log2_list(sieve, D, list_model)
    out = {"sieve": sieve, "hashing": hashing, "D": D,
           "list_model": list_model, "N": N,
           "k": None, "k_printed": None, "t": None, "p2": None,
           "alpha": None}
    if hashing == PLAIN:
        out.update({"C": N, "method": "plain: |C| = base list"})
    elif hashing in (ANGULAR, SPHERICAL):
        r = solve_lsh(sieve, hashing, D, N)
        out.update(r)
        out["method"] = f"{P2_METHOD_TEXT}; {BALANCE_TEXT[sieve]}"
    elif hashing == LSF:
        r = lsf_params(D, N)
        out.update(r)
        out["method"] = (f"LSF k = 1, t = ln(1/eps)/W_D, |C| = N t C_D^2 "
                         f"({PAPER} p.29, Sec 8.2 items 5, 10, 13); alpha = "
                         f"{LSF_ALPHA:.4f} {LSF_ALPHA_LABEL}")
    else:
        raise ValueError(f"hashing must be one of {HASHINGS}")
    return out


# ==========================================================================
# CX per Grover iteration (João's decision 1; see module docstring)
# ==========================================================================

ADDER_CX_RULE = ("adder CX 2(5 kappa - 3) = 5 kappa - 3 forward + 5 kappa - 3 "
                 "inverse, counted from Gidney 1709.06648 Fig 4(b) p.4, AND "
                 "not expanded (assumed)")
CX_RULES = (
    f"qram: Lemma 9 proof {PAPER} p.22, (N-2) + kappa N (all classically "
    f"controlled CNOTs counted, half performed on average) + (N-n-1), "
    f"2^n -> N; 0 at QRAM unit cost | adders and comparators: "
    f"{ADDER_CX_RULE} | mult_copy: 2 kappa^2 - 2 kappa ({PAPER} p.19, with "
    f"inverse) | mult_adders: kappa-1 internal i-bit adders per multiplier "
    f"({PAPER} p.19), same adder rule, (kappa-1)(5 kappa-6) (assumed) | "
    f"extra: Gauss loop 1 2 D kappa + 4 ({PAPER} Table 2 p.26) | "
    f"controlled adder CX = adder CX, copy Toffolis 0 CX (assumed; none in "
    f"the Table 2 oracles) | diffusion and hashing 0 CX (native Toffoli, "
    f"free 1-qubit gates, hashing classical; assumed)")


def oracle_counts(sieve, D, loop=1):
    """Adders and multipliers per oracle call, Table 2 p.26."""
    if sieve == G.NV:
        return {"adders": 2 * D, "mults": D, "extra_cnot": 0}
    if sieve == G.GAUSS and loop == 1:
        return {"adders": 4 * D - 2, "mults": 2 * D,
                "extra_cnot": 2 * D * K.KAPPA + 4}
    raise ValueError("only NVSieve and GaussSieve loop 1 are modelled")


def cx_per_iteration(sieve, D, N, qram_mode=K.QRAM_PRICED, kappa=K.KAPPA):
    """CX per Grover iteration (one oracle call incl. inverse, one
    diffusion). Returns {part: count} and 'total'."""
    oc = oracle_counts(sieve, D)
    if oc["extra_cnot"]:
        oc["extra_cnot"] = 2 * D * kappa + 4
    n = math.ceil(math.log2(N))
    adder = 2 * (5 * kappa - 3)
    mult_adders = sum(2 * (5 * i - 3) for i in range(1, kappa))
    parts = {
        "qram": ((N - 2) + kappa * N + (N - n - 1)
                 if qram_mode == K.QRAM_PRICED else 0),
        "adders": oc["adders"] * adder,
        "mult_copy": oc["mults"] * (2 * kappa**2 - 2 * kappa),
        "mult_adders": oc["mults"] * mult_adders,
        "extra": oc["extra_cnot"],
        "diffusion": 0,
    }
    parts["total"] = sum(parts.values())
    return parts


# ==========================================================================
# Per iteration and per search (logical)
# ==========================================================================

def per_iteration(sieve, D, C, qram_mode=K.QRAM_PRICED):
    """Logical counts of one Grover iteration and of one Grover search over
    |C| (M = 1, loop 1), from doriguello.per_search with N = |C|.

    Per iteration: logical qubits (Sec 8.1 templates, outer factor 2, as
    Tables 3, 4), Toffoli = the bracket of the Toffoli template, CX =
    cx_per_iteration. Per search: x Q = ceil(3.1 sqrt(|C|)) (Fact 7)."""
    ps = G.per_search(sieve, D, N=C, M=1, loop=1, qram_mode=qram_mode)
    tof_iter = sum(ps["terms"]["toffoli"].values())
    cx = cx_per_iteration(sieve, D, C, qram_mode)
    return {
        "sieve": sieve, "D": D, "C": C, "qram_mode": qram_mode,
        "logical_qubits": ps["logical_qubits"],
        "toffoli_per_iteration": tof_iter,
        "cx_per_iteration": cx["total"],
        "cx_parts": cx,
        "iterations": ps["Q"],
        "toffoli_per_search": ps["toffoli"],
        "cx_per_search": ps["Q"] * cx["total"],
        "reaction_depth_per_search": ps["reaction_depth"],
        "qram_model": ps["qram_model"],
        "source": ps["source"],
        "label": "estimated",
        "cost_kind": "logical",
    }

"""Paper 1 (QL26) on the ML-KEM parameter families: where its hypotheses start to hold, and
where its lower bound on steps drops below quantum Core-SVP, for n = 2^8 .. 2^30.

Run from the repo root:
    python -m quantum.model.ql26_family [--force] [--plot]
Writes results/quantum_ql26_family.csv (one row per family and n),
results/quantum_ql26_family_summary.csv (one row per family) and their .meta.json files.
--plot also writes results/quantum_ql26_family.png (needs matplotlib: run with qpython in the
container). The tables are pure stdlib.

Families (QL26 Sec 12.5 p.77-78, Table 12.1; key-recovery instances)
--------------------------------------------------------------------
One family per ML-KEM parameter set: n a power of two >= 256, d = m = k (2, 3, 4), s and e from
CBD(eta1) with eta1 = 3, 2, 2, and a prime q >= 13 n. We take q = the least prime >= 13 n
(assumed; at n = 256 this is 3329, the ML-KEM modulus). The paper models A as uniform.

Core-SVP for a family member (estimated)
----------------------------------------
security-estimates (commit in constants_ql26) MLWE_optimize_attack with LWE_primal_cost, the
same convention as results/core_svp_mlkem.csv: LWE dimension k n, up to (k + 1) n samples
(Kyber_to_MLWE), s = sqrt(eta1 / 2). Its basis-shape simulation (model_BKZ.construct_BKZ_shape)
takes O(n) time per call; core_svp_primal_beta evaluates the same shape in closed form, so the
scan reaches n = 2^30. The tests compare the closed form with the original code and the
block sizes at n = 256 with the repository's (406 / 626 / 878). Primal only: at n = 256 the
dual is 1 to 2 bits lower (core_svp_mlkem.csv).

The comparison
--------------
log2_rank_lb_printed and log2_rank_lb_chain are ql26.py's lower bounds on log2 of the number of
steps (Remark 23.9). Where they exceed quantum Core-SVP, the algorithm cannot beat Core-SVP.
Where they do not, nothing follows: the paper's upper bound 2^(C log^2 m*) has an unstated C.
"""
import argparse
import csv
import math
import sys
from functools import lru_cache
from pathlib import Path

from . import constants_ql26 as K
from . import ql26
from . import ql26_meta

REPO = ql26.REPO
OUT_CSV = REPO / "results" / "quantum_ql26_family.csv"
SUMMARY_CSV = REPO / "results" / "quantum_ql26_family_summary.csv"
PLOT_PNG = REPO / "results" / "quantum_ql26_family.png"
ROW_LABEL = "estimated"

FAMILIES = (("ML-KEM-512", 2, 3), ("ML-KEM-768", 3, 2), ("ML-KEM-1024", 4, 2))
LOG2_N = tuple(range(8, 31))


# --------------------------------------------------------------------------
# Core-SVP primal (security-estimates), closed form

def delta_bkz(b):
    """model_BKZ.delta_BKZ, same expression."""
    return ((math.pi * b) ** (1. / b) * b / (2 * math.pi * math.exp(1))) ** (1. / (2. * b - 2.))


def bkz_shape_last_block_log(q, nq, n1, b):
    """log of model_BKZ.BKZ_last_block_length(q, nq, n1, b), in O(log(nq + n1)) time.

    construct_BKZ_shape builds L = [log q]*nq + [log q + i*slope, i = 1..B] + [0]*n1, slides a
    window of length d = nq + n1 to the right until its sum is at most nq log q, spreads the
    remaining volume over the slope region of the window, and returns exp(L[d - b])."""
    d = nq + n1
    lq = math.log(q)
    slope = -2 * math.log(delta_bkz(b))
    B = int(math.floor(lq / -slope))
    glv = nq * lq

    def g(j):                      # sum_{i=1}^{j} (lq + i slope)
        return j * lq + slope * j * (j + 1) / 2.0

    def window_sum(x):             # sum of L[x : x + d]
        part_q = max(0, nq - x) * lq
        lo, hi = max(x, nq), min(x + d, nq + B)
        return part_q + (g(hi - nq) - g(lo - nq) if hi > lo else 0.0)

    lo, hi = 0, nq + B             # window_sum is non-increasing and window_sum(nq + B) = 0
    while lo < hi:
        mid = (lo + hi) // 2
        if window_sum(mid) <= glv:
            hi = mid
        else:
            lo = mid + 1
    x = lo
    lv = window_sum(x)
    a = max(0, nq - x)
    bw = min(B, d - a)
    j = d - b                      # index in the window
    t = x + j                      # index in L
    if t < nq:
        val = lq
    elif t < nq + B:
        val = lq + (t - nq + 1) * slope
    else:
        val = 0.0
    if bw > 0 and a <= j < a + bw:
        val += (glv - lv) / bw
    return val


def primal_feasible(q, n_lwe, m, s, b):
    """LWE_primal_cost(q, n_lwe, m, s, b) < infinity, i.e. s sqrt(b) < last block length."""
    return s * math.sqrt(b) < math.exp(bkz_shape_last_block_log(q, m, n_lwe + 1, b))


def core_svp_primal_beta(q, n_lwe, max_m, s):
    """Least block size b in [50, n_lwe + max_m) that MLWE_optimize_attack accepts.

    For each b the original loop tries m = max_m first and stops at the first failure, so b is
    accepted iff the attack succeeds with max_m samples. Acceptance is monotone in b (checked by
    the tests at n = 256), so bisection finds the least accepted b."""
    lo, hi = 50, n_lwe + max_m - 1
    if not primal_feasible(q, n_lwe, max_m, s, hi):
        return None
    while lo < hi:
        mid = (lo + hi) // 2
        if primal_feasible(q, n_lwe, max_m, s, mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


# --------------------------------------------------------------------------
# Family rows

@lru_cache(maxsize=None)
def family_q(n):
    """Least prime >= 13 n (assumed choice of q in the family)."""
    q = K.TABLE121_Q_FACTOR * n
    while not ql26.is_prime(q):
        q += 1
    return q


def family_pset(name, k, eta, n):
    sig = math.sqrt(eta / 2.0)
    return ql26.PSet(f"{name} family", "ML-KEM family", "", n, family_q(n), k, k, sig, sig,
                     "cbd", eta, f"key t = A s + e, A in R_q^({k}x{k}), CBD({eta}), q = least "
                     "prime >= 13 n", "QL26 Sec 12.5 p.77, Table 12.1 p.78")


COLUMNS = [
    "family", "log2_n", "n", "q", "theta_q", "d", "m", "k", "sigma",
    "lm_margin_bits", "lm_holds", "t0_packing", "lm_margin_bits_t0_packing",
    "small_ratio_max", "J_min", "kstar_min", "J_nonvacuous", "kstar_nonvacuous",
    "failure_bound_nonvacuous", "query_rank", "log2_rank_lb_printed", "log2_rank_lb_chain",
    "core_svp_primal_beta", "core_svp_q_bits", "core_svp_c_bits",
    "lb_printed_minus_core_q", "lb_printed_above_core_q", "lb_chain_above_core_q",
    "label", "inputs", "source",
]


def build_rows(log2_ns=LOG2_N):
    rows = []
    for name, k, eta in FAMILIES:
        for a in log2_ns:
            n = 2 ** a
            ps = family_pset(name, k, eta, n)
            tc = ql26.theorem_c(ps)
            beta = core_svp_primal_beta(ps.q, k * n, (k + 1) * n, ps.sigma_s)
            q_bits = beta * K.SVP_QUANTUM_EXP
            rows.append({
                "family": name, "log2_n": a, "n": n, "q": ps.q, "theta_q": tc["theta_q"],
                "d": k, "m": k, "k": 2 * k, "sigma": ps.sigma_s,
                "lm_margin_bits": tc["lm_margin_bits"], "lm_holds": tc["lm_holds"],
                "t0_packing": tc["t0_packing"],
                "lm_margin_bits_t0_packing": tc["lm_margin_bits_t0_packing"],
                "small_ratio_max": tc["small_ratio_max"], "J_min": tc["J_min"],
                "kstar_min": tc["kstar_min"], "J_nonvacuous": tc["J_nonvacuous"],
                "kstar_nonvacuous": tc["kstar_nonvacuous"],
                "failure_bound_nonvacuous": tc["failure_bound_nonvacuous"],
                "query_rank": tc["query_rank"],
                "log2_rank_lb_printed": tc["log2_rank_lb_printed"],
                "log2_rank_lb_chain": tc["log2_rank_lb_chain"],
                "core_svp_primal_beta": beta, "core_svp_q_bits": q_bits,
                "core_svp_c_bits": beta * K.SVP_CLASSICAL_EXP,
                "lb_printed_minus_core_q": tc["log2_rank_lb_printed"] - q_bits,
                "lb_printed_above_core_q": tc["log2_rank_lb_printed"] > q_bits,
                "lb_chain_above_core_q": tc["log2_rank_lb_chain"] > q_bits,
                "label": ROW_LABEL,
                "inputs": ("q = least prime >= 13 n assumed; CBD(eta1) and ranks sourced (Table 12.1, "
                           "FIPS 203); Core-SVP estimated (security-estimates LWE_primal_cost, closed "
                           f"form, commit {K.SECURITY_ESTIMATES_COMMIT[:7]}, up to (k+1) n samples); "
                           "lower bounds estimated (ql26.py)"),
                "source": f"{K.TABLE121_SOURCE}; {K.THEOREM_C_SOURCE}; {K.REMARK_239_SOURCE}",
            })
    return rows


SUMMARY_COLUMNS = ["family", "first_log2_n_lm_holds", "first_log2_n_lm_holds_t0_packing",
                   "first_log2_n_lb_printed_not_above_core_q",
                   "first_log2_n_lb_chain_not_above_core_q", "core_svp_primal_beta_n256",
                   "J_min_n256", "kstar_min_n256", "label", "note"]


def _first(rows, key, want=True):
    """Smallest log2_n from which rows[key] == want for every larger n in the scan."""
    first = None
    for r in rows:
        if r[key] == want:
            if first is None:
                first = r["log2_n"]
        else:
            first = None
    return first


def build_summary(rows):
    out = []
    for name, _, _ in FAMILIES:
        fr = [r for r in rows if r["family"] == name]
        r256 = next(r for r in fr if r["n"] == 256)
        lm_pack = [dict(r, _h=r["lm_margin_bits_t0_packing"] >= 0) for r in fr]
        out.append({
            "family": name,
            "first_log2_n_lm_holds": _first(fr, "lm_holds"),
            "first_log2_n_lm_holds_t0_packing": _first(lm_pack, "_h"),
            "first_log2_n_lb_printed_not_above_core_q": _first(fr, "lb_printed_above_core_q", False),
            "first_log2_n_lb_chain_not_above_core_q": _first(fr, "lb_chain_above_core_q", False),
            "core_svp_primal_beta_n256": r256["core_svp_primal_beta"],
            "J_min_n256": r256["J_min"], "kstar_min_n256": r256["kstar_min"],
            "label": ROW_LABEL,
            "note": ("empty = not reached for n <= 2^30. Below first_log2_n_lb_*, the lower bound on "
                     "steps exceeds quantum Core-SVP; from there on nothing follows (upper bound has "
                     "an unstated constant)."),
        })
    return out


# --------------------------------------------------------------------------
# Plot (optional, needs matplotlib)

def plot(rows, summary, path=PLOT_PNG):
    from quantum import plotstyle as ST
    import matplotlib.pyplot as plt

    from matplotlib.lines import Line2D

    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    lm_first = min((s["first_log2_n_lm_holds"] for s in summary
                    if s["first_log2_n_lm_holds"] is not None), default=None)
    if lm_first is not None:
        ax.axvspan(LOG2_N[0], lm_first, color=ST.GRID, alpha=0.6, lw=0)
        ax.text(LOG2_N[0] + 0.3, 4e8, "(Large modulus) fails with the printed t0",
                fontsize=7, color=ST.TEXT2, va="top")
    for i, (name, _, _) in enumerate(FAMILIES):
        fr = [r for r in rows if r["family"] == name]
        xs = [r["log2_n"] for r in fr]
        col = ST.SERIES[i]
        ax.plot(xs, [r["core_svp_q_bits"] for r in fr], color=col, lw=2)
        ax.plot(xs, [r["log2_rank_lb_printed"] for r in fr], color=col, lw=1.4, ls="--")
        ax.plot(xs, [r["log2_rank_lb_chain"] for r in fr], color=col, lw=1, ls=":")
    ax.set_yscale("log")
    ax.set_xlabel("log2 n (ring degree)")
    ax.set_ylabel("log2 of the number of operations")
    ax.set_title("Paper 1 Module-LWE algorithm vs quantum Core-SVP, ML-KEM families")
    ax.set_xlim(LOG2_N[0], LOG2_N[-1])
    fam = ax.legend(handles=[Line2D([], [], color=ST.SERIES[i], lw=2, label=name)
                             for i, (name, _, _) in enumerate(FAMILIES)],
                    loc="lower right", title="family", title_fontsize=8)
    ax.add_artist(fam)
    ax.legend(handles=[Line2D([], [], color=ST.TEXT2, lw=2, label="quantum Core-SVP"),
                       Line2D([], [], color=ST.TEXT2, lw=1.4, ls="--",
                              label="lower bound n^(52K^2)"),
                       Line2D([], [], color=ST.TEXT2, lw=1, ls=":",
                              label="lower bound, chain of Rem. 23.9")],
              loc="lower center", bbox_to_anchor=(0.58, 0.0), title="quantity",
              title_fontsize=8)
    ST.note(fig, "Estimated. Lower bounds on the paper's steps (Remark 23.9), not costs; its upper "
                 "bound has an unstated constant.\nCore-SVP: "
                 "security-estimates primal (closed form), q = least prime >= 13n, up to (k+1)n "
                 "samples. results/quantum_ql26_family.csv")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


# --------------------------------------------------------------------------
# Output

DESCRIPTION = (
    "Paper 1 (QL26) on the ML-KEM parameter families of Sec 12.5 / Table 12.1 (d = m = 2, 3, 4; "
    "CBD(3, 2, 2); q = least prime >= 13 n, assumed), n = 2^8..2^30. (Large modulus) with the "
    "printed t0 and with t0_packing; J, k*, failure bound; lower bounds on log2 steps (Remark 23.9) "
    "against quantum Core-SVP (security-estimates LWE_primal_cost in closed form, up to (k+1) n "
    "samples, primal only). Lower bounds, not costs. Limits: results/quantum_ql26_limits.md.")
SUMMARY_DESCRIPTION = (
    "Per ML-KEM family: first n (log2) from which (Large modulus) holds (printed t0; t0_packing), "
    "and first n from which the paper-1 lower bound on steps is no longer above quantum Core-SVP "
    "(printed and chain bounds). From results/quantum_ql26_family.csv.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="overwrite existing outputs")
    ap.add_argument("--plot", action="store_true", help="also write the PNG (needs matplotlib)")
    args = ap.parse_args(argv)
    for path in (OUT_CSV, SUMMARY_CSV):
        if path.exists() and not args.force:
            print(f"refusing to overwrite {path.relative_to(REPO)} (use --force)", file=sys.stderr)
            return 1
    rows = build_rows()
    summary = build_summary(rows)
    ql26.write_csv(rows, COLUMNS, OUT_CSV)
    ql26.write_csv(summary, SUMMARY_COLUMNS, SUMMARY_CSV)
    cmd = ["python -m quantum.model.ql26_family --force" + (" --plot" if args.plot else "")]
    ql26_meta.write_meta(OUT_CSV, label=ROW_LABEL, description=DESCRIPTION, command=cmd, force=True)
    ql26_meta.write_meta(SUMMARY_CSV, label=ROW_LABEL, description=SUMMARY_DESCRIPTION, command=cmd,
                         force=True)
    print(f"wrote {OUT_CSV.relative_to(REPO)} ({len(rows)} rows), "
          f"{SUMMARY_CSV.relative_to(REPO)} ({len(summary)} rows)")
    for s in summary:
        print(s)
    for r in rows:
        if r["log2_n"] in (8, 12, 15, 16, 17, 20, 27, 28, 29, 30):
            print(f"{r['family']:<12} n=2^{r['log2_n']:<3} q={r['q']:<12} LM {r['lm_margin_bits']:8.2f} "
                  f"beta {r['core_svp_primal_beta']:>11} CoreQ {r['core_svp_q_bits']:12.1f} "
                  f"LB {r['log2_rank_lb_printed']:9.0f} chain {r['log2_rank_lb_chain']:9.0f} "
                  f"J {r['J_min']} J_nv {r['J_nonvacuous']}")
    if args.plot:
        print(f"wrote {plot(rows, summary).relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

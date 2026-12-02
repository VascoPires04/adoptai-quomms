"""M9 - QRAM-free quantum enumeration against classical search, in M4's unit (estimated, built on M6-M8).

Task: on a reduced basis, find a nonzero v with ||v|| <= R = 1.05 GH (SVP-challenge criterion).
Only non-trivial instances count: no basis vector already satisfies the bound. Costs are
Toffoli gates (quantum) and AND gates of the same Cuccaro arithmetic (classical), as in M4;
reading classical memory and drawing random numbers are free, as in M4.

Per instance (P_true, P_marked: exact sampler masses from the listed solutions, tags.classify):
  quantum, known P     M4's convention: k = floor(pi / (4 theta)), sin^2 theta = P_marked, repeated
                       until a true solution is found, plus one classical check per attempt
  quantum, unknown P   3.1 / sqrt(P_marked) oracle calls per marked hit (Doriguello et al.
                       2024/1692 Fact 7 p.21), times P_marked / P_true hits per true solution
  classical, same sampler      1 / P_true samples, one decode each (formula "classical_sample_and")
  classical, best-first cells  rank of the best solution cell when cells are listed by expected
                       norm (Aono-Nguyen discrete pruning), one decode each; counted on a 2^-10 grid
  classical, extreme pruning (measured)   enum_rerand.py: 48 trees on re-randomised, re-reduced
                       bases with the fplll pruner's coefficients (as optimised for 2^12 nodes per
                       re-randomisation, or re-optimised for the measured price, whichever is
                       cheaper); expected nodes = (mean tree nodes + measured re-reduction nodes, at
                       least 2^12) x trials / successes, x C_node. It counts every solution, as the
                       quantum P does.
  classical, extreme pruning (single-target model)   fplll pruner's repeated cost for ONE target:
                       overstates the classical cost when there are several solutions (kept for
                       reference only)
  classical, full enumeration     nodes of fplll's full enumeration tree at radius R (measured) x C_node
  classical, best measured        the cheaper of the two above, per instance (the Level-2 bar)
  C_node = 2 Wc + 4 Wn + 2 wx AND gates: one centre update, one norm add, one compare and one
  zig-zag step per node, with y^2 r_i read from a table (estimated; favours classical).
Level 1 compares the quantum search with the same sampler run classically (like M4: Grover
against a classical scan of the same list). Level 2 compares it with the best classical
enumeration measured here, on BKZ-20 instances up to d = 56, and fits the trend of the gap.
There is no Level 3 here: the first version extrapolated these toy circuits (5-bit coefficients,
10 fractional bits) to ML-KEM block sizes, which they cannot represent; see quantum/README.md
for what the literature says about quantum enumeration at those sizes.

Run:  qpython -m quantum.m9_tag_compare
Writes results/quantum/m9_tag_compare.csv, m9_tag_summary.csv, m9_tag_compare.png
"""
import csv
import json
import math
import os

import numpy as np

from .instances import OUT
from .plotstyle import SERIES, note, plt
from .tag_oracle import formula
from .tags import classify, exact_tags, gso, make_instance

INST = os.path.join(OUT, "enum_instances.json")
RERAND = os.path.join(OUT, "enum_rerand.json")
GROVER_C_UNKNOWN = 3.1          # Doriguello et al. 2024/1692, Fact 7 p.21
TMAX = 12                       # tags counted by the best-first cell count


def nontrivial(e):
    B = np.array(e["basis"])
    return bool((np.einsum("ij,ij->i", B, B) > e["R2"]).all())


def bestfirst_rank(e):
    """Number of cells (tag vectors) whose expected squared norm is at most that of the best
    solution cell: the cells discrete pruning decodes before reaching a solution."""
    B = np.array(e["basis"])
    r, mu = gso(B)
    rho = r / e["R2"]
    U = 2 ** 10
    t = np.arange(TMAX)
    costs = [np.rint(U * rho[i] * (t * t / 4 + t / 4 + 1 / 12)).astype(int) for i in range(len(r))]
    costs = [c - c[0] for c in costs]
    sols = [np.array(s["x"]) for s in e["solutions"] if s["norm2"] <= e["R2"]]
    best = min(sum(int(costs[i][min(tt[i], TMAX - 1)]) for i in range(len(r)))
               for x in sols for tt in (exact_tags(x, mu), exact_tags(-x, mu)))
    cnt = np.zeros(best + 1)
    cnt[0] = 1.0
    for c in costs:
        new = np.zeros(best + 1)
        for ct in c:
            if ct <= best:
                new[ct:] += cnt[:best + 1 - ct]
        cnt = new
    return float(cnt.sum())


def analyse(e, rr):
    inst = make_instance(np.array(e["basis"]), e["R2"])
    cl = classify(inst, [(s["x"], s["norm2"]) for s in e["solutions"]], e["R2"])
    if cl["true"] == -math.inf:
        return None
    Pt = 2.0 ** cl["true"]
    Pm = Pt + (2.0 ** cl["fp"] if cl["fp"] > -math.inf else 0.0)
    f = formula(inst)
    C_it, C_c = f["iteration_toffoli"], f["classical_sample_and"]
    fx = inst.fx
    C_node = 2 * fx.Wc + 4 * inst.Wn + 2 * fx.wx
    theta = math.asin(math.sqrt(Pm))
    k = max(1, math.floor(math.pi / (4 * theta)))
    p = math.sin((2 * k + 1) * theta) ** 2 * Pt / Pm
    q_known = (k * C_it + C_c) / p
    q_unknown = (GROVER_C_UNKNOWN / math.sqrt(Pm) * C_it + C_c) * (Pm / Pt)
    pr = e.get("pruned", {})
    rec = rr.get(e["key"])
    full_ok = 0 < e["full_nodes"] < 2 ** 60          # one fplll run reported 2^64 nodes: discarded
    row = {"key": e["key"], "d": e["d"], "beta": e["beta"], "seed": e["seed"], "nontrivial": nontrivial(e),
           "solutions": e["n_solutions_R"], "coins": inst.coins.n_coins,
           "log2_1_over_P_true": -cl["true"], "fp_over_true": (Pm - Pt) / Pt, "fn_solutions": cl["n_fn"],
           "unreachable_solutions": cl["unreachable"], "missed_solution_pairs": cl["missed_pairs"],
           "max_marked_norm_over_R": cl["max_marked_norm_over_R"], "min_missed_norm_over_R": cl["min_missed_norm_over_R"],
           "listed_up_to_R_times": 1 + e.get("slack", 0.03),
           "iteration_toffoli": C_it, "classical_sample_and": C_c, "node_and": C_node,
           "grover_iterations_known_P": k,
           "log2_quantum_known_P": math.log2(q_known), "log2_quantum_unknown_P": math.log2(q_unknown),
           "log2_classical_same_sampler": math.log2(C_c / Pt),
           "log2_bestfirst_cells": math.log2(bestfirst_rank(e)),
           "pruned_trials": rec["trials"] if rec else None,
           "pruned_successes": rec["successes"] if rec else None,
           "pruned_successes_fixed_coefficients": rec["strategies"]["fixed"]["successes"] if rec else None,
           "log2_pruned_nodes_measured": (math.log2(rec["expected_nodes_measured"] or rec["expected_nodes_measured_lower_bound"])
                                          if rec else None),
           "pruned_measured_is_lower_bound": bool(rec and not rec["successes"]),
           "pruned_strategy": rec["strategy"] if rec else None,
           "pruned_trivial_fraction": rec["trivial_fraction"] if rec else None,
           "log2_reduction_nodes_mean": math.log2(max(rec["mean_reduction_nodes"], 1)) if rec else None,
           "log2_pruned_nodes_preproc_2^12": (math.log2(rec["expected_nodes_preproc_2^12"])
                                              if rec and rec["expected_nodes_preproc_2^12"] else None),
           "log2_pruned_nodes_model_any": math.log2(rec["expected_nodes_model_any"]) if rec else None,
           "log2_pruned_nodes_model_single": math.log2(max(pr.get("repeated_nodes", 1), 1)),
           "log2_full_nodes_measured": math.log2(e["full_nodes"]) if full_ok else None}
    row["log2_classical_bestfirst"] = row["log2_bestfirst_cells"] + math.log2(C_c)
    meas = [v for v in (row["log2_pruned_nodes_measured"], row["log2_full_nodes_measured"]) if v is not None]
    row["log2_best_nodes_measured"] = min(meas) if meas else None
    for name in ("pruned_nodes_measured", "pruned_nodes_model_any", "pruned_nodes_model_single", "full_nodes_measured",
                 "best_nodes_measured", "pruned_nodes_preproc_2^12"):
        v = row["log2_" + name]
        row["log2_classical_" + name.replace("_nodes", "")] = v + math.log2(C_node) if v is not None else None
    for k2 in ("same_sampler", "bestfirst", "pruned_measured", "pruned_model_any", "pruned_model_single", "full_measured",
               "best_measured", "pruned_preproc_2^12"):
        base = row["log2_classical_" + k2]
        for conv in ("known_P", "unknown_P"):
            row["gain_bits_vs_%s_%s" % (k2, conv)] = base - row["log2_quantum_" + conv] if base is not None else None
    row["label"] = "estimated (built on measured P, circuits and node counts)"
    return row


def fit(x, y):
    A = np.vstack([np.asarray(x, float), np.ones(len(x))]).T
    (a, b), *_ = np.linalg.lstsq(A, np.asarray(y, float), rcond=None)
    return a, b


def rng(rows, key):
    v = [r[key] for r in rows if r[key] is not None]
    return "%.1f to %.1f" % (min(v), max(v)) if v else "n/a"


def per_d_median(rows, key):
    ds = sorted({r["d"] for r in rows if r[key] is not None})
    return ds, [float(np.median([r[key] for r in rows if r["d"] == d and r[key] is not None])) for d in ds]


def main():
    with open(INST) as f:
        db = json.load(f)
    rr = {}
    if os.path.exists(RERAND):
        with open(RERAND) as f:
            rr = {r["key"]: r for r in json.load(f)}
    rows = [r for r in (analyse(e, rr) for e in db if e["n_solutions_R"] > 0 and e["d"] >= 16) if r]
    with open(os.path.join(OUT, "m9_tag_compare.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    nt = [r for r in rows if r["nontrivial"]]
    nt20 = [r for r in nt if r["beta"] == 20 and r["log2_classical_best_measured"] is not None]
    print("instances with a solution: %d, non-trivial: %d (BKZ-20 with the measured baseline: %d)"
          % (len(rows), len(nt), len(nt20)))

    # Level 1: gain against the same sampler, as a function of the classical work 1/P
    x1 = [r["log2_1_over_P_true"] for r in nt]
    a1k, b1k = fit(x1, [r["gain_bits_vs_same_sampler_known_P"] for r in nt])
    a1u, b1u = fit(x1, [r["gain_bits_vs_same_sampler_unknown_P"] for r in nt])
    # Level 2: gap to the best measured classical enumeration, BKZ-20, per dimension (medians), linear in d
    ds, gu = per_d_median(nt20, "gain_bits_vs_best_measured_unknown_P")
    _, gk = per_d_median(nt20, "gain_bits_vs_best_measured_known_P")
    _, gold = per_d_median(nt20, "gain_bits_vs_pruned_preproc_2^12_unknown_P")
    _, goldk = per_d_median(nt20, "gain_bits_vs_pruned_preproc_2^12_known_P")
    sel = [i for i, d in enumerate(ds) if d >= 36]          # where every dimension has several instances
    g1u, g0u = fit([ds[i] for i in sel], [gu[i] for i in sel])
    g1k, g0k = fit([ds[i] for i in sel], [gk[i] for i in sel])
    d_cross_u = -g0u / g1u if g1u > 0 else float("inf")
    d_cross_k = -g0k / g1k if g1k > 0 else float("inf")
    # the same against the single-target pruner model (for reference: overstates classical cost)
    _, gs = per_d_median(nt20, "gain_bits_vs_pruned_model_single_unknown_P")
    g1s, g0s = fit([ds[i] for i in sel], [gs[i] for i in sel])
    _, cq_med = per_d_median(nt20, "log2_quantum_unknown_P")
    _, cc_med = per_d_median(nt20, "log2_classical_best_measured")
    summary = []

    def add(name, value, label, how):
        summary.append({"quantity": name, "value": value, "label": label, "how": how})
        print("%-66s %s" % (name, value))
    add("non-trivial instances (all preprocessings)", len(nt), "measured", "no basis vector of the reduced basis is short enough")
    add("Level 1 gain slope vs log2(1/P), known P", round(a1k, 3), "estimated", "least squares over non-trivial instances (ideal: 0.5)")
    add("Level 1 gain intercept, known P (bits)", round(b1k, 2), "estimated", "gain = slope * log2(1/P) + intercept")
    add("Level 1 gain slope vs log2(1/P), unknown P", round(a1u, 3), "estimated", "least squares")
    add("Level 1 gain intercept, unknown P (bits)", round(b1u, 2), "estimated", "")
    add("Level 1 gain range, known P (bits)", rng(nt, "gain_bits_vs_same_sampler_known_P"), "estimated", "non-trivial instances")
    add("Level 1 gain range, unknown P (bits)", rng(nt, "gain_bits_vs_same_sampler_unknown_P"), "estimated", "non-trivial instances")
    add("largest classical work 1/P reached (log2)", round(max(x1), 1), "measured", "exact sampler mass of the solutions")
    add("Level 2 gain vs best measured classical enumeration, unknown P: range (bits)",
        rng(nt20, "gain_bits_vs_best_measured_unknown_P"), "estimated", "BKZ-20 non-trivial instances")
    add("Level 2 gain vs best measured classical enumeration, known P: range (bits)",
        rng(nt20, "gain_bits_vs_best_measured_known_P"), "estimated", "BKZ-20 non-trivial instances")
    add("Level 2 instances where the quantum search is cheaper, unknown P / known P",
        "%d / %d of %d" % (sum(r["gain_bits_vs_best_measured_unknown_P"] > 0 for r in nt20),
                           sum(r["gain_bits_vs_best_measured_known_P"] > 0 for r in nt20), len(nt20)),
        "estimated", "BKZ-20 non-trivial instances")
    add("Level 2 median gain over all instances, unknown P / known P (bits)",
        "%.1f / %.1f" % (np.median([r["gain_bits_vs_best_measured_unknown_P"] for r in nt20]),
                         np.median([r["gain_bits_vs_best_measured_known_P"] for r in nt20])),
        "estimated", "BKZ-20 non-trivial instances")
    for d, a, b, c1, c2 in zip(ds, gu, gk, cq_med, cc_med):
        add("Level 2 median gain at d = %d, unknown P / known P (bits)" % d, "%.1f / %.1f" % (a, b), "estimated",
            "median log2 cost: quantum %.1f Toffoli, classical %.1f AND" % (c1, c2))
    add("Level 2 median gain with re-randomisation priced at 2^12 nodes (first version), unknown P / known P",
        "%.1f / %.1f" % (np.median([r["gain_bits_vs_pruned_preproc_2^12_unknown_P"] for r in nt20
                                    if r["gain_bits_vs_pruned_preproc_2^12_unknown_P"] is not None]),
                         np.median([r["gain_bits_vs_pruned_preproc_2^12_known_P"] for r in nt20
                                    if r["gain_bits_vs_pruned_preproc_2^12_known_P"] is not None])),
        "estimated", "for comparison: the BKZ-20 re-reduction it ran costs 2^13 to 2^16.5 nodes (measured)")
    add("median log2 nodes of one BKZ-20 re-reduction, per dimension",
        " ".join("d%d: %.1f" % (d, m) for d, m in zip(*per_d_median(nt20, "log2_reduction_nodes_mean"))),
        "measured", "fplll C++ BKZ node counter, mean over 48 trials, median over instances")
    add("median fraction of trials whose re-reduced basis already holds a solution",
        round(float(np.median([r["pruned_trivial_fraction"] for r in nt20])), 2), "measured",
        "the re-reduction, not the pruned tree, found it; counted as a classical success")
    add("Level 2 trend of the median gain (bits per dimension), unknown P", round(g1u, 3), "estimated",
        "line through the per-d medians, d >= 36; <= 0 means the gap does not close in the measured range")
    add("Level 2 trend of the median gain (bits per dimension), known P", round(g1k, 3), "estimated", "same, known P")
    add("Level 2 crossover dimension fitted from the trend, unknown P", round(d_cross_u, 0) if math.isfinite(d_cross_u) else "none",
        "estimated", "median gain = %.3f d %+.2f" % (g1u, g0u))
    add("Level 2 crossover dimension fitted from the trend, known P", round(d_cross_k, 0) if math.isfinite(d_cross_k) else "none",
        "estimated", "median gain = %.3f d %+.2f" % (g1k, g0k))
    # where a crossover needs to be: quantum ~ 3.1 sqrt(1/P) C_it, classical ~ nodes C_node, 1/P ~ nodes 2^delta_m
    dmax = max(ds)
    C_it_max = float(np.median([r["iteration_toffoli"] for r in nt20 if r["d"] == dmax]))
    C_node_max = float(np.median([r["node_and"] for r in nt20 if r["d"] == dmax]))
    add("for reference: crossover against the single-target pruner model", round(-g0s / g1s, 0) if g1s > 0 else "none",
        "estimated", "that model ignores the other solutions and overstates the classical cost")
    add("median measured success per pruned tree, with the pruner's coefficients",
        round(float(np.median([r["pruned_successes_fixed_coefficients"] / r["pruned_trials"] for r in nt20])), 3),
        "measured", "48 re-randomised trees per instance; the one-target model predicts 1 to 2 % at d = 56")
    add("median log2(single-target model nodes / measured nodes), both at 2^12 nodes per re-randomisation",
        round(float(np.median([r["log2_pruned_nodes_model_single"] - r["log2_pruned_nodes_preproc_2^12"] for r in nt20])), 2),
        "measured / estimated", "how much the one-target model overstates classical cost, at its own price")
    add("gain vs best-first discrete pruning, unknown P: range (bits)", rng(nt, "gain_bits_vs_bestfirst_unknown_P"),
        "estimated", "cells counted on a 2^-10 grid, O(d^2) decode per cell")
    add("gain vs full enumeration tree, unknown P: range (bits)", rng(nt, "gain_bits_vs_full_measured_unknown_P"),
        "estimated", "measured node counts x C_node")
    delta = float(np.median([r["log2_1_over_P_true"] - r["log2_pruned_nodes_model_single"] for r in nt20]))
    delta_m = float(np.median([r["log2_1_over_P_true"] - r["log2_best_nodes_measured"] for r in nt20]))
    need = 2 * math.log2(GROVER_C_UNKNOWN * C_it_max / C_node_max) + delta_m
    need_k = 2 * math.log2(math.pi / 4 * C_it_max / C_node_max) + delta_m
    have = float(np.median([r["log2_best_nodes_measured"] for r in nt20 if r["d"] == dmax]))
    add("classical nodes a crossover needs at d = %d (log2), unknown P" % dmax, round(need, 1), "estimated",
        "2 log2(3.1 C_it / C_node) + median(log2(1/P) - log2 nodes); C_it = %.0f, C_node = %.0f" % (C_it_max, C_node_max))
    add("classical nodes a crossover needs at d = %d (log2), known P" % dmax, round(need_k, 1), "estimated",
        "same with pi/4 in place of 3.1 (M4's convention)")
    add("classical nodes measured at d = %d (log2, median)" % dmax, round(have, 1), "measured",
        "best measured classical enumeration, 48 re-randomised trees per instance")
    ratio = float(np.median([r["iteration_toffoli"] / r["classical_sample_and"] for r in nt]))
    add("fixed point: solution pairs +-v the circuit never marks / listed solution pairs",
        "%d / %d" % (sum(r["missed_solution_pairs"] for r in rows), sum(r["solutions"] for r in rows)), "measured",
        "every instance with a solution; smallest missed norm %.4f R" % min(r["min_missed_norm_over_R"] for r in rows))
    add("fixed point: largest norm / R among marked listed vectors", round(max(r["max_marked_norm_over_R"] for r in rows), 4),
        "measured", "vectors are listed up to 1.03 R (1.01 R at d >= 52); m9_mass_check finds no marked vector outside the list")
    add("median log2(1/P) - log2(single-target model nodes)", round(delta, 2), "measured / estimated", "BKZ-20 non-trivial")
    add("median log2(1/P) - log2(best measured classical nodes)", round(delta_m, 2), "measured", "BKZ-20 non-trivial")
    add("median Toffolis per iteration / ANDs per classical sample", round(ratio, 2), "measured", "M8 formula")
    with open(os.path.join(OUT, "m9_tag_summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["quantity", "value", "label", "how"])
        w.writeheader()
        w.writerows(summary)

    # ---------------------------------------------------------------- figure
    with open(os.path.join(OUT, "m4_compare.csv")) as f:
        m4 = [r for r in csv.DictReader(f)]
    fig, (ax, bx, cx) = plt.subplots(1, 3, figsize=(16, 5.0), gridspec_kw={"width_ratios": [1.25, 1, 1]})
    names = {"quantum_qrom_unary": ("M4: Grover in a sieve, unary-iteration QROM", "--", SERIES[2]),
             "quantum_qrom_select_swap": ("M4: select-swap QROM (10^7 extra qubits)", "-.", SERIES[4]),
             "quantum_qram_free": ("M4: QRAM at unit cost (assumption)", ":", SERIES[3])}
    sub = [r for r in m4 if r["d"] == "64" and r["b"] == "8"]
    xs = [math.log2((int(r["N"]) + 1) / 2) for r in sub]
    for k, (lab, ls, c) in names.items():
        ax.plot(xs, [float(r["log2_toffoli_classical"]) - float(r["log2_toffoli_" + k]) for r in sub],
                ls=ls, color=c, lw=1.6, label=lab)
    for beta, c, mk in ((2, SERIES[1], "o"), (10, SERIES[0], "s"), (20, SERIES[5], "D")):
        pts = [r for r in nt if r["beta"] == beta]
        if pts:
            ax.plot([r["log2_1_over_P_true"] for r in pts], [r["gain_bits_vs_same_sampler_known_P"] for r in pts],
                    mk, color=c, ms=5, mec="white", mew=0.6,
                    label="new: QRAM-free tag search, %s instances" % ("LLL" if beta == 2 else "BKZ-%d" % beta))
    xx = np.linspace(min(x1), 40, 50)
    ax.plot(xx, a1k * xx + b1k, "-", color="#0b0b0b", lw=1.2, alpha=0.8,
            label="fit to the new points: %.2f x %+.1f (extrapolated past them)" % (a1k, b1k))
    ax.axhline(0, color="#b0afab", lw=0.8)
    ax.set_xlim(0, 40)
    ax.set_ylim(-6, 20)
    ax.set_xlabel("log2 classical work: expected checks (M4: (N+1)/2; new: 1/P samples)")
    ax.set_ylabel("quantum gain over the same classical search (bits)")
    ax.set_title("Level 1: the gain keeps growing, no QRAM")
    ax.legend(fontsize=6.6, loc="upper left")
    # middle: costs against dimension, BKZ-20 non-trivial instances
    for key, lab, c, mk, dx in (("log2_classical_full_measured", "classical: full enumeration tree", SERIES[7], "v", 0),
                                ("log2_classical_bestfirst", "classical: best-first discrete pruning", SERIES[6], "^", 0),
                                ("log2_classical_pruned_measured", "classical: extreme pruning, re-randomised (measured)", SERIES[2], "s", -0.5),
                                ("log2_quantum_unknown_P", "quantum tag search (unknown P)", SERIES[0], "o", 0.5)):
        pts = [r for r in nt20 if r[key] is not None]
        bx.plot([r["d"] + dx for r in pts], [r[key] for r in pts], mk, color=c, ms=4, mec="white", mew=0.5,
                alpha=0.9, label=lab)
    bx.plot(ds, cq_med, "-", color=SERIES[0], lw=1.4)
    bx.plot(ds, cc_med, "-", color=SERIES[2], lw=1.4, label="median of the best measured classical")
    bx.set_xlabel("lattice dimension d (BKZ-20, non-trivial instances)")
    bx.set_ylabel("log2 expected Toffoli (quantum) / AND (classical) gates")
    bx.set_title("Level 2: costs per instance")
    bx.legend(fontsize=6.8, loc="upper left")
    # right: the gap and where it closes
    pts = [r for r in nt20]
    cx.plot([r["d"] for r in pts], [r["gain_bits_vs_best_measured_unknown_P"] for r in pts], "o", color=SERIES[0],
            ms=4, alpha=0.45, mec="white", mew=0.4, label="per instance, unknown P")
    cx.plot(ds, gu, "o-", color=SERIES[0], lw=1.6, ms=6, label="median, unknown P")
    cx.plot(ds, gk, "D-", color=SERIES[5], lw=1.2, ms=4, label="median, known P (M4's convention)")
    cx.plot(ds, gold, ":", color="#8a8985", lw=1.0,
            label="median, unknown P, re-randomisation at 2^12 nodes\n(first version: understated classical cost)")
    _, gsm = per_d_median(nt20, "gain_bits_vs_pruned_model_single_unknown_P")
    cx.plot(ds, gsm, "x--", color="#8a8985", lw=1.0, ms=5,
            label="median, unknown P, against fplll's one-target model\n(ignores the other solutions: flatters quantum)")
    cx.axhline(0, color="#0b0b0b", lw=0.8)
    cx.text(0.03, 0.97, "unknown P: a crossover needs classical searches of ~2^%.0f nodes\n"
                        "(measured at d = %d: 2^%.1f), estimated" % (need, dmax, have),
            transform=cx.transAxes, va="top", fontsize=7.5)
    cx.set_ylim(-17, 6)
    cx.set_xlabel("lattice dimension d (BKZ-20, non-trivial instances)")
    cx.set_ylabel("quantum gain over the best measured classical (bits)")
    cx.set_title("Level 2: gain over the best measured classical")
    cx.legend(fontsize=6.6, loc="lower left")
    note(fig, "Estimated from measured inputs: exact sampler probabilities (all solutions listed by full enumeration), "
              "Toffoli counts of the verified circuits (M6, M8), fplll node counts and 48 re-randomised pruned trees per instance.\n"
              "Left: M4's convention (known P, repeated until success). Middle and right: unknown P (3.1/sqrt(P), Doriguello et al. "
              "Fact 7) unless marked. Gate counts only: no error correction, no depth limit, classical node = %d to %d AND gates."
              % (min(r["node_and"] for r in nt20), max(r["node_and"] for r in nt20)))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(os.path.join(OUT, "m9_tag_compare.png"), dpi=160)
    print("wrote m9_tag_compare.csv, m9_tag_summary.csv and m9_tag_compare.png")


if __name__ == "__main__":
    main()

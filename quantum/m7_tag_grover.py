"""M7 - the full QRAM-free Grover search finds SVP-challenge solutions (measured, exact simulation).

For the non-trivial SVP instances of m6.DEMOS, with samplers of 16 to 18 coins (tags.budget_coins), this runs the full
Grover circuit of tag_oracle.py: H on every coin, then k times (oracle, diffusion), every gate on
every qubit, with the exact branch simulator tag_oracle.BranchSim (one branch per coin value,
checked at every H gate). After every iteration it records, over the coin register:
  p_marked  - probability of measuring coins that the circuit marks
  p_true    - probability of measuring coins that decode to a nonzero v with ||v|| <= R exactly
  p_theory  - sin^2((2k+1) theta), sin^2 theta = P_marked (ideal Grover)
and, at the best iteration, the most likely measurement and the vector it decodes to.

Every instance is non-trivial: no basis vector of the reduced basis satisfies the bound, so the
search does real work (d = 36 to 48, 1,700 to 2,400 qubits, 2^16 to 2^18 branches). The small
samplers were picked knowing that a listed solution stays reachable (needed to fit the exact
simulation): these runs check that the circuit works end to end, M9 makes the cost claims.

Cross-check with Qiskit Aer: for the smallest instance the same circuit is also run with Aer's
matrix-product-state method (no transpile, as in M2), and both probability vectors are compared.

Run:  qpython -m quantum.m7_tag_grover
Writes results/quantum/m7_tag_grover.csv, m7_tag_grover_runs.csv, m7_tag_aer_check.csv and m7_tag_grover.png
"""
import csv
import json
import math
import os
import sys
import time

import numpy as np

from .instances import OUT
from .m6_tag_oracle_check import DEMOS, demo_instance, nontrivial
from .plotstyle import SERIES, note, plt
from .tag_oracle import BranchSim, _ops, formula, grover_parts
from .tags import all_coins, emulate, gaussian_heuristic2, tags_from_coins

INST = os.path.join(OUT, "enum_instances.json")
RUN_KEYS = [k for k, c in DEMOS.items() if c <= 18]     # 2^16 to 2^18 branches
AER_KEY = "d8_s0_b20"          # trivial and tiny: for the Aer cross-check only
AER_COINS = 6


def truth(inst):
    """Marked and truly-short sets over every coin value (emulator = circuit, checked in M6)."""
    em = emulate(inst, tags_from_coins(inst, all_coins(inst)))
    v = em["x"] @ inst.B
    n2 = np.einsum("ij,ij->i", v, v)
    short = (n2 <= inst.R2) & (em["x"] != 0).any(axis=1)
    return em, n2, short


def run(e, inst, k_extra=1.3):
    em, n2, short = truth(inst)
    marked = em["marked"]
    Pm, Pt = marked.mean(), (marked & short).mean()
    theta = math.asin(math.sqrt(Pm))
    k_opt = max(1, math.floor(math.pi / (4 * theta)))
    k_max = max(k_opt + 2, math.ceil(k_extra * k_opt))
    prep, orc, dif, lay = grover_parts(inst)
    coin_q = [prep.find_bit(q).index for q in prep.qregs[0]]
    sim = BranchSim(prep.num_qubits, coin_q)
    ops_o, ops_d = _ops(orc), _ops(dif)
    rows, t0 = [], time.time()
    sim.run(_ops(prep))
    best = None
    for k in range(k_max + 1):
        if k:
            sim.run(ops_o)
            sim.run(ops_d)
        p = sim.probabilities()
        rows.append({"key": e["key"], "d": e["d"], "beta": e["beta"], "nontrivial": nontrivial(e),
                     "coins": inst.coins.n_coins, "qubits": prep.num_qubits, "k": k,
                     "p_marked": "%.6f" % p[marked].sum(), "p_true": "%.6f" % p[marked & short].sum(),
                     "p_theory": "%.6f" % math.sin((2 * k + 1) * theta) ** 2,
                     "label": "measured"})
        if k == k_opt:
            c = int(np.argmax(p))
            best = {"k_opt": k_opt, "best_coin": c, "best_prob": float(p[c]),
                    "x": em["x"][c].tolist(), "norm_over_gh": math.sqrt(n2[c] / gaussian_heuristic2(inst.r)),
                    "is_solution": bool(short[c] and marked[c])}
    assert sim.work_clean() and np.array_equal(np.sort(sim.coin_values()), np.arange(sim.N))
    f = formula(inst)
    summary = {"key": e["key"], "d": e["d"], "beta": e["beta"], "nontrivial": nontrivial(e),
               "coins": inst.coins.n_coins, "qubits": prep.num_qubits,
               "toffoli_per_iteration": f["iteration_toffoli"],
               "marked": int(marked.sum()), "true_short": int((marked & short).sum()),
               "log2_1_over_P_true": round(-math.log2(Pt), 3), "k_opt": k_opt,
               "p_true_at_k_opt": round(float(rows[k_opt]["p_true"]), 6),
               "classical_expected_samples": round(1 / Pt, 1),
               "best_outcome_prob": round(best["best_prob"], 6),
               "best_outcome_norm_over_gh": round(best["norm_over_gh"], 4),
               "best_outcome_is_solution": best["is_solution"],
               "best_outcome_x": " ".join(map(str, best["x"])),
               "max_abs_p_minus_theory": round(max(abs(float(r["p_marked"]) - float(r["p_theory"])) for r in rows), 8),
               "h_gates_checked": sim.h_checks, "sim_seconds": round(time.time() - t0, 1),
               "label": "measured"}
    print({k: summary[k] for k in ("key", "coins", "qubits", "toffoli_per_iteration", "log2_1_over_P_true",
                                    "k_opt", "p_true_at_k_opt", "best_outcome_norm_over_gh",
                                    "best_outcome_is_solution", "max_abs_p_minus_theory", "sim_seconds")}, flush=True)
    return rows, summary


def aer_check(e):
    """Same circuit through Qiskit Aer (matrix product state), compared with BranchSim."""
    from qiskit_aer import AerSimulator
    inst = demo_instance(e, AER_COINS)
    prep, orc, dif, lay = grover_parts(inst)
    em, n2, short = truth(inst)
    theta = math.asin(math.sqrt(em["marked"].mean()))
    k_opt = max(1, math.floor(math.pi / (4 * theta)))
    qc = prep.copy()
    coins = list(qc.qregs[0])
    qc.save_probabilities(coins, label="k0")
    for k in range(1, k_opt + 1):
        qc.compose(orc, inplace=True)
        qc.compose(dif, inplace=True)
        qc.save_probabilities(coins, label="k%d" % k)
    t0 = time.time()
    res = AerSimulator(method="matrix_product_state").run(qc).result()
    dt = time.time() - t0
    coin_q = [prep.find_bit(q).index for q in coins]
    sim = BranchSim(prep.num_qubits, coin_q)
    sim.run(_ops(prep))
    dev = 0.0
    for k in range(k_opt + 1):
        if k:
            sim.run(_ops(orc))
            sim.run(_ops(dif))
        pa = np.asarray(res.data()["k%d" % k])
        dev = max(dev, float(np.max(np.abs(pa - sim.probabilities()))))
    out = {"key": e["key"], "coins": inst.coins.n_coins, "qubits": qc.num_qubits, "iterations": k_opt,
           "aer_seconds": round(dt, 1), "max_abs_diff_aer_vs_branchsim": dev, "label": "measured"}
    print(out, flush=True)
    return out


def main():
    with open(INST) as f:
        db = {e["key"]: e for e in json.load(f)}
    all_rows, summaries = [], []
    for key in sorted(RUN_KEYS, key=lambda k: (db[k]["d"], k)):
        e = db[key]
        inst = demo_instance(e, DEMOS[key])
        rows, s = run(e, inst)
        all_rows += rows
        summaries.append(s)
    aer = None
    if "--no-aer" not in sys.argv:
        try:
            aer = aer_check(db[AER_KEY])
        except Exception as ex:  # noqa: BLE001
            print("Aer cross-check skipped:", repr(ex))
    with open(os.path.join(OUT, "m7_tag_grover.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0]))
        w.writeheader()
        w.writerows(all_rows)
    with open(os.path.join(OUT, "m7_tag_grover_runs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summaries[0]))
        w.writeheader()
        w.writerows(summaries)
    if aer:  # the Aer instance (AER_KEY) is not one of the runs above, so it gets its own file
        with open(os.path.join(OUT, "m7_tag_aer_check.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(aer))
            w.writeheader()
            w.writerow(aer)
    # figure: p_true (markers) against ideal Grover (lines), one panel per instance
    ncol = 3
    nrow = math.ceil(len(summaries) / ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(3.4 * ncol, 3.0 * nrow + 0.6), sharey=True, squeeze=False)
    axes = axes.ravel()
    for ax in axes[len(summaries):]:
        ax.axis("off")
    for ax, s, c in zip(axes, summaries, SERIES):
        pts = [r for r in all_rows if r["key"] == s["key"]]
        ks = [r["k"] for r in pts]
        Pm = s["marked"] / 2 ** s["coins"]
        th = math.asin(math.sqrt(Pm))
        kk = np.linspace(0, max(ks), 300)
        ratio = s["true_short"] / s["marked"]
        ax.plot(kk, ratio * np.sin((2 * kk + 1) * th) ** 2, color=c, lw=1.2, alpha=0.7, label="ideal Grover")
        ax.plot(ks, [float(r["p_true"]) for r in pts], "o", color=c, ms=4, label="full circuit (exact)")
        ax.axvline(s["k_opt"], color="#b0afab", lw=0.8, ls=":")
        ax.set_title("%s: d = %d, %d coins, %d qubits" % (s["key"], s["d"], s["coins"], s["qubits"]), fontsize=8.5)
        ax.set_xlabel("Grover iterations k")
        ax.text(0.03, 0.97, "classical: %.0f samples\nquantum: %d iterations" % (s["classical_expected_samples"], s["k_opt"]),
                transform=ax.transAxes, va="top", fontsize=7.5)
    for ax in axes[::ncol]:
        ax.set_ylabel("P(||v|| <= 1.05 GH)")
    axes[0].legend(loc="center left", fontsize=7)
    note(fig, "Measured: every gate of the full Grover circuit simulated exactly (one branch per coin value, checked at every H gate). "
              "Lines: sin^2((2k+1)theta) scaled by true/marked.\nq-ary lattices, q = 3329; non-trivial = no basis vector of the reduced basis is short enough.")
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(os.path.join(OUT, "m7_tag_grover.png"), dpi=160)
    print("wrote m7_tag_grover.csv, m7_tag_grover_runs.csv, m7_tag_aer_check.csv and m7_tag_grover.png")


if __name__ == "__main__":
    main()

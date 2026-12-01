"""Classical extreme pruning, measured with re-randomised bases (the Level-2 baseline of M9).

The fplll pruner (enum_instances.py, "pruned") prices extreme pruning for ONE target vector.
Instances here usually have several solutions (||v|| <= R = 1.05 GH, 3 to 10 pairs at d >= 44),
and a pruned tree succeeds if it keeps ANY of them, so the single-target model overstates the
classical cost by about log2(number of solutions). This script measures the real algorithm instead:

  for each trial: randomise the reduced basis (fpylll BKZ2.randomize_block: row permutation and a
  random unimodular lower-triangular transform with entries -1, 0, 1), LLL + BKZ-beta again
  (fplll), then ONE pruned enumeration at radius R with the pruner's coefficients for this
  instance; record its nodes and whether it found a nonzero v with ||v|| <= R.

  expected classical nodes = (mean nodes per tree + PREPROC_NODES) * trials / successes
  (re-randomisation priced at 2^12 nodes as in the pruner model; BKZ-20 re-reduction measured
  2^13 to 2^15 enumeration nodes, so this favours the classical side)

It also evaluates the pruner's own success model per solution (a vector of norm rho survives with
the probability of the coefficients scaled by R^2 / rho^2) and combines the solutions as
independent events: p_any = 1 - prod(1 - p(v)), expected nodes (single + preproc) / p_any.

Runs in the G6K / fpylll environment (`python`). Writes results/quantum/enum_rerand.json.
Run:  python -m quantum.enum_rerand [--trials 48] [--min-d 24] [--jobs 8]
"""
import argparse
import json
import math
import os
import random
import time
from multiprocessing import Pool

import numpy as np
from fpylll import BKZ, GSO, LLL, Enumeration, EnumerationError, IntegerMatrix, Pruning
from fpylll.algorithms.bkz2 import BKZReduction

from .enum_instances import OUT as INST, PREPROC_NODES

OUT = os.path.join(os.path.dirname(INST), "enum_rerand.json")


def nontrivial(e):
    B = np.array(e["basis"])
    return bool((np.einsum("ij,ij->i", B, B) > e["R2"]).all())


def model_any(e):
    """Pruner success model, per solution, combined as independent events."""
    pr_e = e["pruned"]
    c = pr_e["coefficients"]
    pr = Pruning.Pruner(e["R2"], PREPROC_NODES, [e["r"]], 0.5, metric=Pruning.PROBABILITY_OF_SHORTEST)
    ps = []
    for s in e["solutions"]:
        if s["norm2"] > e["R2"]:
            continue
        scale = e["R2"] / s["norm2"]
        ps.append(min(1.0, pr.measure_metric([min(1.0, x * scale) for x in c])))
    p_any = 1.0 - float(np.prod([1.0 - p for p in ps])) if ps else 0.0
    return {"p_single_model": pr_e["success"], "p_per_solution_model": ps, "p_any_model": p_any,
            "expected_nodes_model_any": (pr_e["single_nodes"] + PREPROC_NODES) / p_any if p_any > 0 else None}


def trials(args):
    e, n_trials, seed = args
    d, beta = e["d"], e["beta"]
    coeffs = e["pruned"]["coefficients"]
    random.seed(seed)
    from fpylll import FPLLL
    FPLLL.set_random_seed(seed)
    nodes, found, secs = [], [], []
    for t in range(n_trials):
        t0 = time.time()
        A = IntegerMatrix.from_matrix(e["basis"])
        M = GSO.Mat(A)
        M.update_gso()
        bkz = BKZReduction(M)
        bkz.randomize_block(0, d, density=max(1, d // 4))
        LLL.reduction(A)
        if beta > 2:
            par = BKZ.Param(block_size=min(beta, d), strategies=BKZ.DEFAULT_STRATEGY, max_loops=8,
                            flags=BKZ.AUTO_ABORT | BKZ.MAX_LOOPS)
            BKZ.reduction(A, par)
        M = GSO.Mat(A)
        M.update_gso()
        enum = Enumeration(M)
        ok = False
        try:
            sols = enum.enumerate(0, d, e["R2"], 0, pruning=coeffs)
            for dist, x in sols:
                xi = [int(round(v)) for v in x]
                v = np.array(xi) @ np.array([[A[i, j] for j in range(d)] for i in range(d)])
                if any(xi) and int(v @ v) <= e["R2"]:
                    ok = True
        except EnumerationError:
            pass
        nodes.append(int(enum.get_nodes()))
        found.append(ok)
        secs.append(time.time() - t0)
    succ = sum(found)
    mean_nodes = float(np.mean(nodes))
    out = {"key": e["key"], "d": d, "beta": beta, "trials": n_trials, "successes": succ,
           "mean_tree_nodes": mean_nodes, "median_tree_nodes": float(np.median(nodes)),
           "preproc_nodes": PREPROC_NODES,
           "expected_nodes_measured": (mean_nodes + PREPROC_NODES) * n_trials / succ if succ else None,
           "expected_nodes_measured_lower_bound": (mean_nodes + PREPROC_NODES) * n_trials / max(succ, 1),
           "seconds": float(np.sum(secs)), "label": "measured"}
    out.update(model_any(e))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=48)
    ap.add_argument("--min-d", type=int, default=24)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--keys", default="")
    a = ap.parse_args()
    with open(INST) as f:
        db = json.load(f)
    todo = [e for e in db if e["d"] >= a.min_d and e["n_solutions_R"] > 0 and nontrivial(e) and "pruned" in e]
    if a.keys:
        todo = [e for e in todo if e["key"] in a.keys.split(",")]
    done = {}
    if os.path.exists(OUT):
        with open(OUT) as f:
            done = {r["key"]: r for r in json.load(f)}
    jobs = [(e, a.trials, 1000 * e["d"] + e["seed"] + 7) for e in todo
            if e["key"] not in done or done[e["key"]]["trials"] < a.trials]
    with Pool(a.jobs) as pool:
        for r in pool.imap_unordered(trials, jobs):
            done[r["key"]] = r
            em = r["expected_nodes_measured"]
            print("%s: %d/%d trees succeed, tree 2^%.1f nodes, expected 2^%s measured, 2^%.1f model-any "
                  "(single-target model p %.3f, any %.3f), %.0fs"
                  % (r["key"], r["successes"], r["trials"], math.log2(max(r["mean_tree_nodes"], 1)),
                     "%.1f" % math.log2(em) if em else "inf", math.log2(r["expected_nodes_model_any"]),
                     r["p_single_model"], r["p_any_model"], r["seconds"]), flush=True)
            with open(OUT, "w") as f:
                json.dump(sorted(done.values(), key=lambda r: (r["d"], r["beta"], r["key"])), f)


if __name__ == "__main__":
    main()

"""Classical extreme pruning, measured with re-randomised bases (the Level-2 baseline of M9).

The fplll pruner (enum_instances.py, "pruned") prices extreme pruning for ONE target vector.
Instances here usually have several solutions (||v|| <= R = 1.05 GH, 3 to 10 pairs at d >= 44),
and a pruned tree succeeds if it keeps ANY of them, so the single-target model overstates the
classical cost by about log2(number of solutions). This script measures the real algorithm instead:

  for each trial: randomise the reduced basis (fpylll BKZ2.randomize_block: row permutation and a
  random unimodular lower-triangular transform with entries -1, 0, 1), LLL + BKZ-beta again
  (fplll's C++ BKZ, which counts the enumeration nodes it spends), then ONE pruned enumeration at
  radius R; record both node counts, whether it found a nonzero v with ||v|| <= R, and whether the
  re-reduced basis already contained one ("trivial": the reduction, not the tree, found it).

  expected classical nodes = (mean tree nodes + P) * trials / successes,
  P = max(2^12, mean re-reduction nodes) per re-randomisation

Two sets of pruning coefficients, each with its own trials:
  fixed        the instance's coefficients (fplll pruner, optimised assuming 2^12 nodes per
               re-randomisation, enum_instances.py)
  reoptimised  the pruner re-optimised with the measured P of `fixed` (only when P > 2^12)
The baseline is the cheaper of the two (the minimum of two estimates: favours the classical
side). LLL and size reduction are not counted, which also favours it: after LLL alone (beta = 2)
P is the 2^12 floor, the price the fplll pruner model uses. A BKZ node is priced like a node
of the dimension-d tree.

The first version charged 2^12 nodes per re-randomisation while the BKZ-20 re-reduction it ran
costs 2^13 to 2^16.5 nodes (d = 28 to 56), so it understated the classical cost by 2^0.9 to 2^3.0
(`expected_nodes_preproc_2^12` keeps that price for comparison).

It also evaluates the pruner's own success model per solution (a vector of norm rho survives with
the probability of the coefficients scaled by R^2 / rho^2) and combines the solutions as
independent events: p_any = 1 - prod(1 - p(v)), expected nodes (single + measured preproc) / p_any.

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


def model_any(e, preproc):
    """Pruner success model, per solution, combined as independent events."""
    pr_e = e["pruned"]
    c = pr_e["coefficients"]
    pr = Pruning.Pruner(e["R2"], preproc, [e["r"]], 0.5, metric=Pruning.PROBABILITY_OF_SHORTEST)
    ps = []
    for s in e["solutions"]:
        if s["norm2"] > e["R2"]:
            continue
        scale = e["R2"] / s["norm2"]
        ps.append(min(1.0, pr.measure_metric([min(1.0, x * scale) for x in c])))
    p_any = 1.0 - float(np.prod([1.0 - p for p in ps])) if ps else 0.0
    return {"p_single_model": pr_e["success"], "p_per_solution_model": ps, "p_any_model": p_any,
            "expected_nodes_model_any": (pr_e["single_nodes"] + preproc) / p_any if p_any > 0 else None}


def run_trials(e, coeffs, n_trials, seed):
    """n_trials re-randomise / re-reduce / prune rounds; per trial: tree and reduction nodes,
    found (the tree found a solution), trivial (the re-reduced basis already held one)."""
    d, beta = e["d"], e["beta"]
    random.seed(seed)
    from fpylll import FPLLL
    FPLLL.set_random_seed(seed)
    out = []
    for t in range(n_trials):
        t0 = time.time()
        A = IntegerMatrix.from_matrix(e["basis"])
        M = GSO.Mat(A)
        M.update_gso()
        BKZReduction(M).randomize_block(0, d, density=max(1, d // 4))
        LLL.reduction(A)
        red_nodes = 0
        if beta > 2:
            par = BKZ.Param(block_size=min(beta, d), strategies=BKZ.DEFAULT_STRATEGY, max_loops=8,
                            flags=BKZ.AUTO_ABORT | BKZ.MAX_LOOPS)
            M = GSO.Mat(A)
            M.update_gso()
            bkz = BKZ.Reduction(M, LLL.Reduction(M), par)      # same result as BKZ.reduction(A, par)
            bkz()
            red_nodes = int(bkz.nodes)
        rows = np.array([[A[i, j] for j in range(d)] for i in range(d)])
        trivial = bool((np.einsum("ij,ij->i", rows, rows) <= e["R2"]).any())
        M = GSO.Mat(A)
        M.update_gso()
        enum = Enumeration(M)
        ok = False
        try:
            for dist, x in enum.enumerate(0, d, e["R2"], 0, pruning=coeffs):
                xi = [int(round(v)) for v in x]
                v = np.array(xi) @ rows
                if any(xi) and int(v @ v) <= e["R2"]:
                    ok = True
        except EnumerationError:
            pass
        out.append({"tree_nodes": int(enum.get_nodes()), "reduction_nodes": red_nodes, "found": ok,
                    "trivial": trivial, "seconds": time.time() - t0})
    return out


def price(tr, preproc=None):
    """Expected nodes to a solution: (mean tree + re-randomisation price) * trials / successes,
    the price being max(2^12, measured mean re-reduction nodes) unless `preproc` is given."""
    T, S = len(tr), sum(t["found"] for t in tr)
    mean_tree = float(np.mean([t["tree_nodes"] for t in tr]))
    pre = max(PREPROC_NODES, float(np.mean([t["reduction_nodes"] for t in tr]))) if preproc is None else preproc
    return {"trials": T, "successes": S, "trivial": sum(t["trivial"] for t in tr),
            "found_and_trivial": sum(t["found"] and t["trivial"] for t in tr),
            "mean_tree_nodes": mean_tree, "preproc_nodes": pre,
            "expected_nodes": (mean_tree + pre) * T / S if S else None,
            "expected_nodes_lower_bound": (mean_tree + pre) * T / max(S, 1)}


def trials(args):
    e, n_trials, seed = args
    d = e["d"]
    t0 = time.time()
    fixed = run_trials(e, e["pruned"]["coefficients"], n_trials, seed)
    pf = price(fixed)
    pre = pf["preproc_nodes"]
    strategies = {"fixed": pf}
    if pre > PREPROC_NODES:
        pr = Pruning.Pruner(e["R2"], pre, [e["r"]], 0.5, metric=Pruning.PROBABILITY_OF_SHORTEST,
                            flags=Pruning.GRADIENT | Pruning.NELDER_MEAD)
        c2 = pr.optimize_coefficients([1.0] * d)
        pro = price(run_trials(e, c2, n_trials, seed + 4))
        pro["model"] = {"single_nodes": pr.single_enum_cost(c2), "success": pr.measure_metric(c2),
                        "repeated_nodes": pr.repeated_enum_cost(c2)}
        strategies["reoptimised"] = pro
    ok = {k: v for k, v in strategies.items() if v["expected_nodes"]}
    best = min(ok, key=lambda k: ok[k]["expected_nodes"]) if ok else None
    out = {"key": e["key"], "d": d, "beta": e["beta"], "trials": n_trials,
           "successes": strategies[best]["successes"] if best else 0,
           "strategy": best, "strategies": strategies,
           "mean_tree_nodes": pf["mean_tree_nodes"],
           "mean_reduction_nodes": float(np.mean([t["reduction_nodes"] for t in fixed])),
           "median_reduction_nodes": float(np.median([t["reduction_nodes"] for t in fixed])),
           "preproc_nodes": pre,
           "trivial_fraction": pf["trivial"] / n_trials,
           "expected_nodes_measured": ok[best]["expected_nodes"] if best else None,
           "expected_nodes_measured_lower_bound": min(v["expected_nodes_lower_bound"] for v in strategies.values()),
           "expected_nodes_preproc_2^12": price(fixed, PREPROC_NODES)["expected_nodes"],
           "seconds": time.time() - t0, "label": "measured"}
    out.update(model_any(e, pre))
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
            if e["key"] not in done or done[e["key"]]["trials"] < a.trials or "strategies" not in done[e["key"]]]
    with Pool(a.jobs) as pool:
        for r in pool.imap_unordered(trials, jobs):
            done[r["key"]] = r
            em = r["expected_nodes_measured"]
            old = r["expected_nodes_preproc_2^12"]
            print("%s: %s, %d/%d trees succeed (%d trivial), tree 2^%.1f + re-reduction 2^%.1f nodes, "
                  "expected 2^%s (2^%s at 2^12 per re-randomisation), 2^%.1f model-any, %.0fs"
                  % (r["key"], r["strategy"], r["successes"], r["trials"], r["strategies"]["fixed"]["trivial"],
                     math.log2(max(r["mean_tree_nodes"], 1)), math.log2(max(r["mean_reduction_nodes"], 1)),
                     "%.1f" % math.log2(em) if em else "inf", "%.1f" % math.log2(old) if old else "inf",
                     math.log2(r["expected_nodes_model_any"]), r["seconds"]), flush=True)
            with open(OUT, "w") as f:
                json.dump(sorted(done.values(), key=lambda r: (r["d"], r["beta"], r["key"])), f)


if __name__ == "__main__":
    main()

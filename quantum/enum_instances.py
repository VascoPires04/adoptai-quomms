"""SVP instances for the QRAM-free enumeration toy, and the classical enumeration baselines.

Runs in the G6K / fpylll environment (`python`, not `qpython`): fplll does the reduction,
lists every solution and prices the classical enumeration. The quantum scripts (m6-m9)
read the JSON this writes and need only numpy and Qiskit.

Task: find a nonzero v in L with ||v|| <= R, R = 1.05 GH(L) (the Darmstadt SVP-challenge
criterion). Lattices are random q-ary lattices like lattice_toy.qary_basis (k = d/2 rows q e_i),
q = 3329 (the ML-KEM modulus, so det^(1/d) = sqrt(q)). The basis is LLL then BKZ-beta reduced
(fplll defaults); instances with lambda_1 > R are kept and flagged (no solution).

Per instance it records (all measured with fplll unless noted):
  basis           the reduced integer basis (rows)
  solutions       every coefficient vector with ||v|| <= R (1 + slack), one per +-pair,
                  with its exact squared norm (full enumeration, no pruning)
  full_nodes      nodes of that full Schnorr-Euchner enumeration at radius R
  pruned          fplll pruner (Gama-Nguyen-Regev extreme pruning, numerical optimisation)
                  for target success 0.5 under its own success model: single-tree nodes,
                  success probability, and expected total nodes with re-randomised trees,
                  each re-randomisation priced at `preproc` nodes (estimated by fplll)
  pruned_measured nodes of one pruned enumeration with those coefficients on this basis,
                  and whether it found a vector of norm <= R (pruned_found)

Run:  python -m quantum.enum_instances [--dims 16,24,32] [--seeds 4] [--seed0 0] [--beta 20] [--out FILE]
      python -m quantum.enum_instances --merge part1.json,part2.json   (parallel runs, then merge)
Writes results/quantum/enum_instances.json (appends / replaces entries by key).
"""
import argparse
import json
import math
import os
import time

import numpy as np
from fpylll import BKZ, GSO, LLL, Enumeration, EnumerationError, IntegerMatrix, Pruning

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "results", "quantum", "enum_instances.json")
Q = 3329
GH_FACTOR = 1.05
SLACK = 0.03          # solutions are listed up to R (1 + SLACK) to measure fixed-point errors (default)
PREPROC_NODES = 2.0 ** 12


def qary(d, q, rng):
    k = d // 2
    B = np.zeros((d, d), dtype=np.int64)
    for i in range(k):
        B[i, i] = q
    for j in range(k, d):
        B[j, :k] = rng.integers(0, q, size=k)
        B[j, j] = 1
    return B


def gh2(r):
    d = len(r)
    log_vol = 0.5 * sum(math.log(x) for x in r)
    log_ball = (d / 2) * math.log(math.pi) - math.lgamma(d / 2 + 1)
    return math.exp(2 * (log_vol - log_ball) / d)


def instance(d, seed, beta, slack=SLACK):
    rng = np.random.default_rng(1000 * d + seed)
    A = IntegerMatrix.from_matrix(qary(d, Q, rng).tolist())
    LLL.reduction(A)
    if beta > 2:
        par = BKZ.Param(block_size=min(beta, d), strategies=BKZ.DEFAULT_STRATEGY, max_loops=8,
                        flags=BKZ.AUTO_ABORT | BKZ.MAX_LOOPS)
        BKZ.reduction(A, par)
    M = GSO.Mat(A)
    M.update_gso()
    r = [M.get_r(i, i) for i in range(d)]
    R2 = GH_FACTOR ** 2 * gh2(r)
    out = {"key": "d%d_s%d_b%d" % (d, seed, beta), "d": d, "seed": seed, "beta": beta, "q": Q,
           "basis": [[int(A[i, j]) for j in range(d)] for i in range(d)],
           "r": r, "R2": R2, "gh2": gh2(r), "b0_norm2": r[0]}
    # every solution up to R (1 + SLACK), full enumeration (no pruning)
    t0 = time.time()
    enum = Enumeration(M, nr_solutions=200000)
    try:
        sols = enum.enumerate(0, d, R2 * (1 + slack) ** 2, 0)
    except EnumerationError:
        sols = []
    out["enum_seconds_slack"] = time.time() - t0
    out["slack"] = slack
    out["solutions"] = []
    for dist, coeffs in sols:
        x = [int(round(c)) for c in coeffs]
        v = np.array(x) @ np.array(out["basis"])
        out["solutions"].append({"x": x, "norm2": int(v @ v)})
    out["solutions"].sort(key=lambda s: s["norm2"])
    out["n_solutions_R"] = sum(1 for s in out["solutions"] if s["norm2"] <= R2)
    out["lambda1_2"] = out["solutions"][0]["norm2"] if out["solutions"] else None
    # node count of the full enumeration at radius exactly R (the classical exhaustive baseline)
    t0 = time.time()
    enum = Enumeration(M, nr_solutions=200000)
    try:
        enum.enumerate(0, d, R2, 0)
    except EnumerationError:
        pass
    out["full_nodes"] = int(enum.get_nodes())
    out["full_seconds"] = time.time() - t0
    # fplll pruner: extreme pruning optimised for this GSO profile
    try:
        pr = Pruning.Pruner(R2, PREPROC_NODES, [r], 0.5, metric=Pruning.PROBABILITY_OF_SHORTEST,
                            flags=Pruning.GRADIENT | Pruning.NELDER_MEAD)
        coeffs = pr.optimize_coefficients([1.0] * d)
        out["pruned"] = {"single_nodes": pr.single_enum_cost(coeffs),
                         "success": pr.measure_metric(coeffs),
                         "repeated_nodes": pr.repeated_enum_cost(coeffs),
                         "preproc_nodes": PREPROC_NODES, "coefficients": list(coeffs)}
        enum = Enumeration(M)
        try:
            found = enum.enumerate(0, d, R2, 0, pruning=coeffs)
            out["pruned_found"] = bool(found)
        except EnumerationError:
            out["pruned_found"] = False
        out["pruned_measured_nodes"] = int(enum.get_nodes())
    except Exception as e:  # noqa: BLE001
        out["pruned_error"] = repr(e)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dims", default="16,20,24,28,32,36,40,44,48")
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--beta", type=int, default=20)
    ap.add_argument("--seed0", type=int, default=0)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--merge", default="")
    ap.add_argument("--slack", type=float, default=SLACK,
                    help="list solutions up to R (1 + slack); false positives of the fixed-point norm "
                         "test reach at most 1.0053 R on d <= 48 (1.0077 R at d = 56), so 0.01 suffices and saves "
                         "time at d >= 52")
    a = ap.parse_args()
    db = {}
    if os.path.exists(OUT if a.merge else a.out):
        with open(OUT if a.merge else a.out) as f:
            db = {e["key"]: e for e in json.load(f)}
    if a.merge:
        for part in a.merge.split(","):
            with open(part) as f:
                db.update({e["key"]: e for e in json.load(f)})
        with open(OUT, "w") as f:
            json.dump(sorted(db.values(), key=lambda e: (e["d"], e["beta"], e["seed"])), f)
        print("merged %s into %s (%d instances)" % (a.merge, OUT, len(db)))
        return
    for d in [int(x) for x in a.dims.split(",")]:
        for seed in range(a.seed0, a.seed0 + a.seeds):
            t0 = time.time()
            e = instance(d, seed, a.beta, a.slack)
            db[e["key"]] = e
            pr = e.get("pruned", {})
            print("%s: %d solutions <= R (%d listed), lambda1/R = %.3f, full nodes 2^%.1f, "
                  "pruned 2^%.1f (succ %.2f, measured single 2^%.1f), %.1fs"
                  % (e["key"], e["n_solutions_R"], len(e["solutions"]),
                     math.sqrt(e["lambda1_2"] / e["R2"]) if e["lambda1_2"] else float("nan"),
                     math.log2(max(e["full_nodes"], 1)), math.log2(pr.get("repeated_nodes", 1)),
                     pr.get("success", 0), math.log2(max(e.get("pruned_measured_nodes", 1), 1)),
                     time.time() - t0), flush=True)
            os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
            with open(a.out, "w") as f:
                json.dump(sorted(db.values(), key=lambda e: (e["d"], e["beta"], e["seed"])), f)


if __name__ == "__main__":
    main()

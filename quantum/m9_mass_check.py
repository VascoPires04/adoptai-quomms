"""M9 check - Monte Carlo through the bit-exact emulator, against M9's exact sampler masses (measured).

M9 computes P_true and P_marked exactly from the listed solutions (tags.classify: encode each
listed vector, take its sampler probability). That is complete only if the circuit marks no vector
outside the list (every vector up to R (1 + slack), from full enumeration). This draws tag vectors
from the sampler's own distribution, decodes them with tags.emulate (= the circuit, checked in M6)
and counts
  marked and ||v|| <= R        -> Monte Carlo P_true, compared with M9's exact value (z score)
  marked                       -> Monte Carlo P_marked, likewise
  marked and v not listed      -> unlisted marks: would make M9 understate P_marked
  largest ||v|| / R among marked vectors
The first version of the circuit failed this check: coefficients beyond 5 bits wrapped, and
d52_s0_b20, d56_s6_b20 and d56_s7_b20 had unlisted marks of 46 to 58 R (fixed with guard bits,
tags.guard_bits).

Run:  qpython -m quantum.m9_mass_check [--samples 16777216] [--min-d 36] [--jobs 8] [--keys K1,K2]
Writes results/quantum/m9_mass_check.csv
"""
import argparse
import csv
import json
import math
import os
from multiprocessing import Pool

import numpy as np

from .instances import OUT
from .tags import classify, emulate, make_instance

INST = os.path.join(OUT, "enum_instances.json")
CHUNK = 1 << 19


def nontrivial(e):
    B = np.array(e["basis"])
    return bool((np.einsum("ij,ij->i", B, B) > e["R2"]).all())


def run(args):
    e, n_samples, seed = args
    inst = make_instance(np.array(e["basis"]), e["R2"])
    cl = classify(inst, [(s["x"], s["norm2"]) for s in e["solutions"]], e["R2"])
    listed = set()
    for s in e["solutions"]:
        listed.add(tuple(s["x"]))
        listed.add(tuple(-np.array(s["x"])))
    probs = [inst.coins.probs(i) for i in range(inst.d)]
    rng = np.random.default_rng(seed)
    n_marked = n_true = n_unlisted = 0
    max_ratio = 0.0
    done = 0
    while done < n_samples:
        n = min(CHUNK, n_samples - done)
        tags = np.zeros((n, inst.d), dtype=np.int64)
        for i in inst.coins.active:
            tags[:, i] = rng.choice(4, size=n, p=probs[i])
        em = emulate(inst, tags)
        mk = em["marked"]
        if mk.any():
            x = em["x"][mk]
            v = x @ inst.B
            n2 = np.einsum("ij,ij->i", v, v)
            n_marked += int(mk.sum())
            n_true += int((n2 <= e["R2"]).sum())
            max_ratio = max(max_ratio, float(np.sqrt(n2.max() / e["R2"])))
            n_unlisted += sum(tuple(xi.tolist()) not in listed for xi in x)
        done += n
    Pt = 2.0 ** cl["true"]
    Pm = Pt + (2.0 ** cl["fp"] if cl["fp"] > -math.inf else 0.0)

    def z(mc, exact):
        sd = math.sqrt(exact * (1 - exact) / n_samples)
        return round((mc - exact) / sd, 2) if sd else None
    return {"key": e["key"], "d": e["d"], "guard_bits": inst.fx.guard, "samples": n_samples,
            "listed_up_to_R_times": 1 + e.get("slack", 0.03),
            "exact_P_true": Pt, "mc_P_true": n_true / n_samples, "hits_true": n_true,
            "z_true": z(n_true / n_samples, Pt),
            "exact_P_marked": Pm, "mc_P_marked": n_marked / n_samples, "hits_marked": n_marked,
            "z_marked": z(n_marked / n_samples, Pm),
            "unlisted_marked": n_unlisted, "max_marked_norm_over_R": round(max_ratio, 5),
            "label": "measured (Monte Carlo through the emulator)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=1 << 24)
    ap.add_argument("--min-d", type=int, default=36)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--keys", default="")
    a = ap.parse_args()
    with open(INST) as f:
        db = json.load(f)
    todo = [e for e in db if e["d"] >= a.min_d and e["beta"] == 20 and e["n_solutions_R"] > 0 and nontrivial(e)]
    if a.keys:
        todo = [e for e in db if e["key"] in a.keys.split(",")]
    jobs = [(e, a.samples, 1000 * e["d"] + e["seed"] + 13) for e in todo]
    out = []
    with Pool(a.jobs) as pool:
        for r in pool.imap_unordered(run, jobs):
            print({k: r[k] for k in ("key", "hits_true", "z_true", "hits_marked", "z_marked", "unlisted_marked",
                                     "max_marked_norm_over_R")}, flush=True)
            out.append(r)
    out.sort(key=lambda r: (r["d"], r["key"]))
    with open(os.path.join(OUT, "m9_mass_check.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    zs = [abs(r[k]) for r in out for k in ("z_true", "z_marked") if r[k] is not None]
    print("%d instances, %d samples each: unlisted marks %d, max |z| %.2f, largest marked norm %.4f R"
          % (len(out), a.samples, sum(r["unlisted_marked"] for r in out), max(zs),
             max(r["max_marked_norm_over_R"] for r in out)))
    print("wrote m9_mass_check.csv")


if __name__ == "__main__":
    main()

"""Grover toy circuit on your own small sieve setting, for the dashboard Lab.

    qpython -m quantum.run_custom PARAMS.json OUT.json

PARAMS.json (written by api/tools.py after validation):
  {"d": 8, "q": 31, "b": 5, "N": 8, "seed": 0, "simulate": true, "extra_iterations": 2}

  d      lattice dimension of the toy sieve (q-ary lattice, LLL, Gauss sieve)
  q      modulus of the q-ary lattice
  b      bits per coordinate in the circuit (rounding of the list vectors)
  N      bucket size searched by Grover (a power of two)
  seed   sieve seed; the first search problem with at least one partner is used
  simulate  run the exact Aer matrix-product-state simulation (M2 method); otherwise
            only build the circuit and count its resources (M3 method)

What it does: runs a Gauss sieve on a random q-ary lattice of dimension d, takes one real
search problem (a vector v and a bucket of N list vectors), rounds the coordinates to b
bits, builds the oracle of quantum/oracle.py plus diffusion, and
  * counts qubits, Toffoli, CX and depth of one oracle call and one Grover iteration
    (measured on the built circuit) and checks them against oracle.formula();
  * if simulate: the probability of measuring a partner after k iterations, against the
    ideal Grover curve sin^2((2k+1) theta), sin theta = sqrt(M/N).

All outputs are measured on toy sizes. It is not an attack and must not be extrapolated to
ML-KEM (see quantum/README.md).
"""
import json
import math
import os
import sys
import time

import numpy as np

from .instances import search_problems
from .lattice_toy import partners, quantise
from .oracle import (counts, diffusion, formula, make_layout, new_circuit, oracle, oracle_circuit,
                     pad_list)


def say(*a):
    print(*a, flush=True)


def pick_problem(d, q, N, b, seed, tries=6):
    """First search problem with at least one partner on the rounded data; else the first one."""
    first = None
    for s in range(seed, seed + tries):
        probs = search_problems(d, q, N, s)
        say("sieve seed %d: %d search problems with a bucket of %d" % (s, len(probs), N))
        for v, Lb in probs:
            vq, Lq, scale = quantise(v, Lb, b)
            mq = partners(vq, Lq)
            item = {"seed": s, "v": v, "L": Lb, "vq": vq, "Lq": Lq, "M": int(mq.sum()),
                    "M_exact": int(partners(v, Lb).sum()), "marked_q": mq, "marked_exact": partners(v, Lb)}
            if first is None:
                first = item
            if item["M"] >= 1:
                return item
    return first


def main(params_path, out_path):
    with open(params_path) as f:
        P = json.load(f)
    d, q, b, N, seed = int(P["d"]), int(P["q"]), int(P["b"]), int(P["N"]), int(P["seed"])
    t_start = time.time()
    inst = pick_problem(d, q, N, b, seed)
    if inst is None:
        raise SystemExit("the sieve produced no bucket of %d vectors for d=%d q=%d; try a larger q or smaller N" % (N, d, q))
    say("search problem: sieve seed %d, M = %d partners after rounding (%d exact)" % (inst["seed"], inst["M"], inst["M_exact"]))

    qc_o, lay = oracle_circuit(inst["vq"], inst["Lq"], b)
    co = counts(qc_o)
    qc_d, r = new_circuit(lay)
    diffusion(qc_d, r, lay)
    cd = counts(qc_d)
    f = formula(N, d, b)
    resources = {"qubits": co["qubits"], "oracle_toffoli": co["toffoli"], "oracle_cx": co["cx"],
                 "oracle_depth": co["depth"], "oracle_toffoli_depth": co["toffoli_depth"],
                 "diffusion_toffoli": cd["toffoli"], "iteration_toffoli": co["toffoli"] + cd["toffoli"],
                 "formula_oracle_toffoli_worst_case": f["oracle_toffoli"], "formula_qubits": f["qubits"],
                 "accumulator_bits": lay.W}
    say("circuit: %d qubits, %d Toffolis per oracle call, %d per iteration"
        % (co["qubits"], co["toffoli"], resources["iteration_toffoli"]))

    M = inst["M"]
    k_opt = int(math.floor(math.pi / 4 * math.sqrt(N / M))) if M else 0
    curve = []
    sim_seconds = None
    if P.get("simulate", True):
        from qiskit_aer import AerSimulator
        k_max = (k_opt if M else int(math.ceil(math.pi / 4 * math.sqrt(N)))) + int(P.get("extra_iterations", 2))
        L = pad_list(inst["Lq"], N)
        qc, rr = new_circuit(lay)
        for qb in rr["idx"]:
            qc.h(qb)
        qc.save_probabilities(rr["idx"], label="k0")
        for k in range(1, k_max + 1):
            oracle(qc, rr, lay, inst["vq"], L)
            diffusion(qc, rr, lay)
            qc.save_probabilities(rr["idx"], label="k%d" % k)
        say("simulating %d Grover iterations on %d qubits (Aer, matrix product state) ..." % (k_max, qc.num_qubits))
        t0 = time.time()
        res = AerSimulator(method="matrix_product_state").run(qc).result()
        sim_seconds = round(time.time() - t0, 2)
        theta = math.asin(math.sqrt(M / N)) if M else 0.0
        mq = np.zeros(N, dtype=bool)
        mq[:len(inst["marked_q"])] = inst["marked_q"]
        mt = np.zeros(N, dtype=bool)
        mt[:len(inst["marked_exact"])] = inst["marked_exact"]
        for k in range(k_max + 1):
            p = np.asarray(res.data()["k%d" % k])
            row = {"k": k, "p_success": round(float(p[mq].sum()), 6), "p_true": round(float(p[mt].sum()), 6),
                   "p_theory": round(math.sin((2 * k + 1) * theta) ** 2, 6)}
            curve.append(row)
            say("k=%2d  P(partner) = %.4f   ideal %.4f" % (k, row["p_success"], row["p_theory"]))
        say("simulation done (%.1f s)" % sim_seconds)

    best = max(curve, key=lambda r: r["p_success"]) if curve else None
    out = {
        "label": "measured",
        "instance": {"d": d, "q": q, "b": b, "N": N, "sieve_seed": inst["seed"], "M": M, "M_exact": inst["M_exact"]},
        "resources": resources,
        "grover": {"k_optimal": k_opt, "curve": curve, "best": best,
                   "classical_checks_expected": (N / M) if M else None,
                   "grover_calls_expected": (math.pi / 4 * math.sqrt(N / M)) if M else None,
                   "sim_seconds": sim_seconds,
                   "max_deviation_from_ideal": max((abs(r["p_success"] - r["p_theory"]) for r in curve), default=None)},
        "seconds": round(time.time() - t_start, 1),
        "caveat": ("Measured on a toy circuit: logical qubits and gates, no error correction, naive QROM. "
                   "Illustrates the partner search of a sieve; it is not an attack and is not extrapolated to ML-KEM."),
    }
    tmp = out_path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(out, fh, indent=1)
    os.replace(tmp, out_path)
    say("done (%.1f s)" % out["seconds"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: qpython -m quantum.run_custom PARAMS.json OUT.json")
    main(sys.argv[1], sys.argv[2])

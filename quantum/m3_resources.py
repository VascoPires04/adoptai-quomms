"""M3 - quantum resources of one oracle call and one Grover iteration (measured counts).

Builds the circuits of oracle.py, without simulating them, for a grid of list sizes N,
dimensions d and bit sizes b, and reads qubits, Toffoli count, CX count, depth and Toffoli
depth off each circuit, split into QROM (load + unload), arithmetic (three inner-product
passes) and diffusion. Each measured Toffoli count is compared with the closed form
oracle.formula(); M4 uses that formula beyond the sizes built here.

Inputs are random: v and the list have no zero coordinates, which is the worst case for
the gate count (a zero coordinate or zero entry lets the circuit skip gates).

Run:  qpython -m quantum.m3_resources
Writes results/quantum/m3_resources.csv and results/quantum/m3_resources.png
"""
import csv
import os
import time

import numpy as np

from .instances import OUT
from .oracle import (counts, diffusion, formula, inner_product_pass, make_layout, new_circuit,
                    oracle_circuit, qrom)
from .plotstyle import SERIES, note, plt

os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(0)

NS = [2 ** n for n in range(2, 11)]
DS = [2, 4, 8, 16, 32]
BS = [4, 5, 8]


def nonzero(size, b):
    top = 2 ** (b - 1) - 1
    x = rng.integers(1, top + 1, size=size)
    return x * rng.choice([-1, 1], size=size)


rows = []
for b in BS:
    for d in DS:
        v = nonzero(d, b)
        for N in NS:
            t0 = time.time()
            L = nonzero((N, d), b)
            lay = make_layout(N, d, b)
            qc_q, r = new_circuit(lay)
            qrom(qc_q, r, lay, L)
            cq = counts(qc_q)
            qc_a, r = new_circuit(lay)
            for m in (-2, 4, -2):
                inner_product_pass(qc_a, r, lay, v, m)
            ca = counts(qc_a)
            qc_d, r = new_circuit(lay)
            diffusion(qc_d, r, lay)
            cd = counts(qc_d)
            qc_o, _ = oracle_circuit(v, L, b)
            co = counts(qc_o)
            f = formula(N, d, b)
            rows.append({"N": N, "d": d, "b": b, "W": lay.W, "qubits": co["qubits"],
                         "qrom_load_toffoli": cq["toffoli"], "arith_toffoli": ca["toffoli"],
                         "diffusion_toffoli": cd["toffoli"], "oracle_toffoli": co["toffoli"],
                         "oracle_cx": co["cx"], "oracle_depth": co["depth"],
                         "oracle_toffoli_depth": co["toffoli_depth"],
                         "iteration_toffoli": co["toffoli"] + cd["toffoli"],
                         "formula_oracle_toffoli": f["oracle_toffoli"],
                         "formula_qubits": f["qubits"],
                         "formula_matches": co["toffoli"] == f["oracle_toffoli"] and co["qubits"] == f["qubits"]
                                            and cq["toffoli"] == f["qrom_load_toffoli"]
                                            and ca["toffoli"] == f["arith_toffoli"],
                         "label": "measured"})
            print("b=%d d=%2d N=%5d: %3d qubits, %7d Toffolis per oracle (QROM %d, arithmetic %d), %.1fs"
                  % (b, d, N, co["qubits"], co["toffoli"], 2 * cq["toffoli"], ca["toffoli"], time.time() - t0),
                  flush=True)

with open(os.path.join(OUT, "m3_resources.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("formula matches the built circuits on %d of %d points" % (sum(r["formula_matches"] for r in rows), len(rows)))

# left: where the Toffolis of one oracle call go, for b = 5. QROM depends only on N,
# arithmetic only on d, so their crossing shows when loading the list dominates.
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4))
sub = [r for r in rows if r["b"] == 5]
a1.plot(NS, [2 * r["qrom_load_toffoli"] for r in sub if r["d"] == DS[0]], color=SERIES[0], marker="o",
        mec=plt.rcParams["axes.facecolor"], mew=2, label="QROM load + unload (any d)")
for c, d in zip(SERIES[1:], DS):
    a1.plot(NS, [r["arith_toffoli"] for r in sub if r["d"] == d], color=c, lw=1.4, ls="--",
            label="arithmetic, d = %d" % d)
a1.set_xscale("log", base=2)
a1.set_yscale("log", base=2)
a1.set_xlabel("list size N (bucket searched)")
a1.set_ylabel("Toffoli gates per oracle call")
a1.set_title("Toffolis per oracle call, b = 5 bits")
a1.legend(loc="upper left")
# right: qubits, which grow with d * b and barely with N
for c, b in zip(SERIES, BS):
    pts = [r for r in rows if r["b"] == b and r["N"] == NS[-1]]
    a2.plot([r["d"] for r in pts], [r["qubits"] for r in pts], color=c, marker="o",
            mec=plt.rcParams["axes.facecolor"], mew=2, label="b = %d" % b)
a2.set_xscale("log", base=2)
a2.set_xlabel("dimension d")
a2.set_ylabel("logical qubits")
a2.set_title("Logical qubits, N = %d" % NS[-1])
a2.legend(title="bits per coordinate")
note(fig, "Measured: gate counts read off the built circuits (naive QROM, Cuccaro adders, V-chain multi-controlled gates). "
          "No error correction.")
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(os.path.join(OUT, "m3_resources.png"), dpi=160)
print("wrote m3_resources.csv and m3_resources.png")

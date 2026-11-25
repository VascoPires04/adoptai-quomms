"""M2 - Grover behaviour on real sieve search problems (measured, exact simulation).

For each setting in instances.SETTINGS, take one search problem per number of partners M,
build the full Grover circuit (oracle of oracle.py + diffusion) and simulate it with Qiskit
Aer's matrix-product-state method. The state never has more than N branches, so the
simulation is exact and cheap even above 60 qubits. The probability distribution of the
index register is saved after every iteration k, so one run gives every k.

Reported per (problem, k):
  p_success  - probability of measuring an index the circuit marks (rounded data)
  p_true     - probability of measuring a true partner of v (exact integer data)
  p_theory   - sin^2((2k+1) theta), sin theta = sqrt(M/N), ideal Grover

Run:  qpython -m quantum.m2_grover   (about 10 minutes on 8 cores)
      qpython -m quantum.m2_grover --plot-only   (redraw the figure from the CSV)
Writes results/quantum/m2_grover.csv and results/quantum/m2_grover.png
"""
import csv
import math
import os
import sys
import time

import numpy as np
from qiskit_aer import AerSimulator

from .instances import OUT, SETTINGS, pick_by_M
from .oracle import diffusion, make_layout, new_circuit, oracle, pad_list
from .plotstyle import SERIES, note, plt

os.makedirs(OUT, exist_ok=True)
TARGET_M = {"A": [0, 1, 2, 3, 4], "B": [0, 1, 2, 4, 8]}
sim = AerSimulator(method="matrix_product_state")

rows = []
PLOT_ONLY = "--plot-only" in sys.argv
if PLOT_ONLY:
    with open(os.path.join(OUT, "m2_grover.csv")) as f:
        rows = [dict(r, k=int(r["k"]), M=int(r["M"]), qubits=int(r["qubits"])) for r in csv.DictReader(f)]
for name, s in ({} if PLOT_ONLY else SETTINGS).items():
    d, q, b, N = s["d"], s["q"], s["b"], s["N"]
    k_max = math.ceil(math.pi / 4 * math.sqrt(N)) + 2
    for inst in pick_by_M(d, q, N, b, TARGET_M[name]):
        lay = make_layout(N, d, b)
        L = pad_list(inst["Lq"], N)
        qc, r = new_circuit(lay)
        for qb in r["idx"]:
            qc.h(qb)
        qc.save_probabilities(r["idx"], label="k0")
        for k in range(1, k_max + 1):
            oracle(qc, r, lay, inst["vq"], L)
            diffusion(qc, r, lay)
            qc.save_probabilities(r["idx"], label="k%d" % k)
        t0 = time.time()
        res = sim.run(qc).result()          # no transpile: Aer runs X/CX/CCX/H/Z directly
        dt = time.time() - t0
        marked_q, marked_t = inst["marked_q"], inst["marked_exact"]   # buckets hold exactly N vectors
        theta = math.asin(math.sqrt(inst["M"] / N))
        for k in range(k_max + 1):
            p = np.asarray(res.data()["k%d" % k])
            rows.append({"setting": name, "d": d, "q": q, "b": b, "N": N, "qubits": qc.num_qubits,
                         "sieve_seed": inst["seed"], "M": inst["M"], "M_exact": inst["M_exact"],
                         "k": k, "p_success": "%.6f" % p[marked_q].sum(),
                         "p_true": "%.6f" % p[marked_t].sum(),
                         "p_theory": "%.6f" % math.sin((2 * k + 1) * theta) ** 2,
                         "sim_seconds": "%.1f" % dt, "label": "measured"})
        dev = max(abs(float(rr["p_success"]) - float(rr["p_theory"])) for rr in rows[-(k_max + 1):])
        print("setting %s M=%d (exact %d): %d qubits, %d iterations, %.1fs, max |p - theory| = %.1e"
              % (name, inst["M"], inst["M_exact"], qc.num_qubits, k_max, dt, dev), flush=True)

if not PLOT_ONLY:
    with open(os.path.join(OUT, "m2_grover.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

# one panel per setting: theory as lines, simulated points as markers, one colour per M
fig, axes = plt.subplots(1, len(SETTINGS), figsize=(10, 4.6), sharey=True)
for ax, (name, s) in zip(axes, SETTINGS.items()):
    sub = [r for r in rows if r["setting"] == name]
    Ms = sorted({r["M"] for r in sub})
    for c, M in zip(SERIES, Ms):
        pts = [r for r in sub if r["M"] == M]
        ks = [r["k"] for r in pts]
        kk = np.linspace(0, max(ks), 200)
        th = math.asin(math.sqrt(M / s["N"]))
        ax.plot(kk, np.sin((2 * kk + 1) * th) ** 2, color=c, lw=1.2, alpha=0.7)
        ax.plot(ks, [float(r["p_success"]) for r in pts], "o", color=c, mec=plt.rcParams["axes.facecolor"],
                mew=2, label="M = %d" % M)
    ax.set_title("Setting %s: d=%d, b=%d, N=%d, %d qubits" % (name, s["d"], s["b"], s["N"], sub[0]["qubits"]))
    ax.set_xlabel("Grover iterations k")
    ax.set_ylim(-0.03, 1.03)
    ax.legend(title="partners M in the bucket", loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=5)
axes[0].set_ylabel("P(measured index is a partner)")
note(fig, "Measured: exact Aer MPS simulation of the full circuit on search problems from a Gauss sieve run (points). "
          "Lines: ideal Grover, sin²((2k+1)θ).")
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(os.path.join(OUT, "m2_grover.png"), dpi=160)
print("wrote m2_grover.png" if PLOT_ONLY else "wrote m2_grover.csv and m2_grover.png")

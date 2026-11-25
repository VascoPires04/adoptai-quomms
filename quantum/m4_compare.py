"""M4 - one partner search, classical vs quantum, in the same unit (estimated, built on M3).

Cost of finding the single partner (M = 1) of v among N candidates, counted in AND /
Toffoli gates of the same ripple-carry arithmetic:

  classical        (N + 1) / 2 expected checks, each one inner-product pass
                   (oracle.formula "arith_pass_toffoli", evaluated as AND gates);
                   reading the list from classical memory is counted as free
  quantum, known M floor(pi / (4 theta)) Grover iterations, repeated until success
                   (probability sin^2((2k+1) theta)), plus one classical check per attempt.
                   Knowing M in advance favours the quantum side.
    (a) naive QROM          measured circuits of M3, via oracle.formula (2 n-controlled gates per entry)
    (b) unary-iteration QROM N - 1 Toffolis per lookup (Babbush et al. 2018), sourced
    (c) select-swap QROM     "QROAM", clean ancillas (Berry et al. 2019, Quantum 3, 208, Sec 3.1 p.9,
                             after Low, Kliuchnikov, Schaeffer 2018): compute ceil(N/k) + m(k - 1)
                             Toffolis with (k - 1) m extra qubits, measurement-based uncompute
                             ceil(N/k') + k'; m = d b + W output bits, k and k' powers of two chosen to
                             minimise Toffolis, with no limit on the extra qubits. sourced cost.
                             Its N m data CNOTs are Clifford and not counted, as in every variant here.
    (d) QRAM at unit cost    loading the list is free: an assumption, not a circuit

Everything is a gate count: no error correction, no clock speed, no parallelism. A logical
Toffoli costs far more than a classical AND, so this comparison is optimistic for the quantum side.

Run:  qpython -m quantum.m4_compare
Writes results/quantum/m4_compare.csv, results/quantum/m4_crossovers.csv and m4_compare.png
"""
import csv
import math
import os

import numpy as np

from .instances import OUT
from .oracle import formula
from .plotstyle import SERIES, note, plt

os.makedirs(OUT, exist_ok=True)
PANELS = [(8, 5, "toy arithmetic (setting A)"), (64, 8, "larger arithmetic")]
LOG_NS = range(3, 41)
M = 1


def select_swap(N, m):
    # Berry et al. 2019 Sec 3.1 p.9: clean-ancilla QROAM, Toffoli counts minimised over k, k'
    ks = [2 ** j for j in range(int(math.log2(N)) + 1)]
    k = min(ks, key=lambda k: math.ceil(N / k) + m * (k - 1))
    ku = min(ks, key=lambda k: math.ceil(N / k) + k)
    return {"compute": math.ceil(N / k) + m * (k - 1), "uncompute": math.ceil(N / ku) + ku,
            "k": k, "extra_qubits": (k - 1) * m}


def costs(N, d, b):
    f = formula(N, d, b)
    N = f["N"]
    check = f["arith_pass_toffoli"]
    classical = (N + 1) / (M + 1) * check
    theta = math.asin(math.sqrt(M / N))
    k = max(1, math.floor(math.pi / (4 * theta)))
    p = math.sin((2 * k + 1) * theta) ** 2
    rest = f["arith_toffoli"] + f["diffusion_toffoli"]          # per iteration, without the lookups
    ss = select_swap(N, d * b + f["W"])
    per_iter = {"quantum_qrom_naive": rest + 2 * f["qrom_load_toffoli"],
                "quantum_qrom_unary": rest + 2 * (N - 1),
                "quantum_qrom_select_swap": rest + ss["compute"] + ss["uncompute"],
                "quantum_qram_free": rest}
    out = {"N": N, "d": d, "b": b, "M": M, "grover_iterations": k, "p_success": p,
           "classical": classical, "select_swap_k": ss["k"],
           "select_swap_extra_qubits": ss["extra_qubits"]}
    for key, it in per_iter.items():
        out[key] = (k * it + check) / p
    return out


rows = [costs(2 ** n, d, b) for d, b, _ in PANELS for n in LOG_NS]
keys = ["classical", "quantum_qrom_naive", "quantum_qrom_unary", "quantum_qrom_select_swap",
        "quantum_qram_free"]
with open(os.path.join(OUT, "m4_compare.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["N", "d", "b", "M", "grover_iterations", "p_success"] + ["log2_toffoli_" + k for k in keys]
               + ["select_swap_k", "select_swap_extra_qubits", "label"])
    for r in rows:
        w.writerow([r["N"], r["d"], r["b"], r["M"], r["grover_iterations"], "%.4f" % r["p_success"]]
                   + ["%.2f" % math.log2(r[k]) for k in keys]
                   + [r["select_swap_k"], r["select_swap_extra_qubits"], "estimated"])

# where each quantum variant is cheaper than classical, on the grid N = 2^3 .. 2^40
cross = []
for d, b, _ in PANELS:
    sub = [r for r in rows if r["d"] == d and r["b"] == b]
    for k in keys[1:]:
        win = [r for r in sub if r[k] < r["classical"]]
        best = min(sub, key=lambda r: r[k] / r["classical"])
        cross.append({"d": d, "b": b, "variant": k,
                      "cheaper_from_N": "2^%d" % round(math.log2(win[0]["N"])) if win else "never",
                      "cheaper_until_N": "2^%d" % round(math.log2(win[-1]["N"])) if win else "never",
                      "best_gain_bits": "%.1f" % math.log2(best["classical"] / best[k]),
                      "at_N": "2^%d" % round(math.log2(best["N"])),
                      "grid": "N = 2^3 .. 2^40", "label": "estimated"})
with open(os.path.join(OUT, "m4_crossovers.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(cross[0]))
    w.writeheader()
    w.writerows(cross)
for c in cross:
    print(c)

names = {"classical": "classical, (N+1)/2 checks",
         "quantum_qrom_naive": "quantum, naive QROM (M3 circuits)",
         "quantum_qrom_unary": "quantum, unary-iteration QROM (sourced cost)",
         "quantum_qrom_select_swap": "quantum, select-swap QROM (sourced cost)",
         "quantum_qram_free": "quantum, QRAM at unit cost (assumption)"}
styles = {"classical": "-", "quantum_qrom_naive": "-", "quantum_qrom_unary": "--",
          "quantum_qrom_select_swap": "-.", "quantum_qram_free": ":"}
# colours fixed per series, so the earlier four keep the colours of the first version of the figure
colours = {"classical": SERIES[0], "quantum_qrom_naive": SERIES[1], "quantum_qrom_unary": SERIES[2],
           "quantum_qram_free": SERIES[3], "quantum_qrom_select_swap": SERIES[4]}
fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
for ax, (d, b, title) in zip(axes, PANELS):
    sub = [r for r in rows if r["d"] == d and r["b"] == b]
    Ns = [r["N"] for r in sub]
    for k in keys:
        ax.plot(Ns, [r[k] for r in sub], color=colours[k], ls=styles[k], label=names[k])
    ax.set_xscale("log", base=2)
    ax.set_yscale("log", base=2)
    ax.set_xlabel("candidates N (one partner, M = 1)")
    ax.set_title("d = %d, b = %d: %s" % (d, b, title))
axes[0].set_ylabel("expected Toffoli / AND gates per search")
axes[0].legend(loc="upper left")
note(fig, "Estimated from the M3 gate counts (formula checked exactly on the built circuits).\nGate counts only: "
          "no error correction, no clock speed, no depth limit, Clifford gates not counted; optimistic for the quantum side.")
fig.tight_layout(rect=(0, 0.07, 1, 1))
fig.savefig(os.path.join(OUT, "m4_compare.png"), dpi=160)
print("wrote m4_compare.csv, m4_crossovers.csv and m4_compare.png")

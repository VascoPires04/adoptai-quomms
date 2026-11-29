"""M1 - oracle correctness (measured).

For every search problem below, feed each index i in as a basis state and simulate the
oracle exactly (it contains only X, CX, CCX, Z). The oracle is correct on i when the output
is |i>|0...0> (all work registers restored) with sign -1 exactly when L[i] is a partner of v
on the rounded data. Separately, count how often rounding to b bits changes the answer
compared with the exact integer data (the quantisation mismatch).

Run:  qpython -m quantum.m1_oracle_check
Writes results/quantum/m1_oracle_check.csv and results/quantum/m1_quantisation.csv
"""
import csv
import os

import numpy as np

from .instances import OUT, SETTINGS, search_problems
from .lattice_toy import partners, quantise
from .oracle import oracle_circuit, pad_list, run_reversible

os.makedirs(OUT, exist_ok=True)

# sieve settings checked: the two M2 settings plus smaller and larger ones
GRID = [(d, q, N, b) for (d, q, N) in [(8, 31, 4), (8, 31, 8), (12, 61, 8), (12, 61, 16), (16, 127, 16)]
        for b in (3, 4, 5, 6)]
PROBLEMS_PER_SETTING = 8      # exhaustively checked circuits per (d, q, N, b)

check_rows, quant_rows = [], []
for d, q, N, b in GRID:
    problems = search_problems(d, q, N, seed=0)
    # quantisation mismatch over every search problem of the run (classical, cheap)
    mism = tot = 0
    for v, Lb in problems:
        vq, Lq, _ = quantise(v, Lb, b)
        mism += int((partners(v, Lb) != partners(vq, Lq)).sum())
        tot += len(Lb)
    quant_rows.append({"d": d, "q": q, "N": N, "b": b, "search_problems": len(problems),
                       "entries": tot, "mismatches": mism,
                       "mismatch_rate": "%.4f" % (mism / tot), "label": "measured"})
    # exhaustive oracle check on a spread of problems
    picks = np.linspace(0, len(problems) - 1, PROBLEMS_PER_SETTING).astype(int)
    for p in picks:
        v, Lb = problems[p]
        vq, Lq, _ = quantise(v, Lb, b)
        qc, lay = oracle_circuit(vq, Lq, b)
        truth = partners(vq, pad_list(Lq, 2 ** lay.n))
        phase_err = work_err = 0
        for i in range(2 ** lay.n):
            out, ph = run_reversible(qc, i)
            work_err += out != i
            phase_err += (ph == -1) != truth[i]
        check_rows.append({"d": d, "q": q, "N": N, "b": b, "problem": int(p),
                           "qubits": qc.num_qubits, "M": int(truth.sum()),
                           "indices_checked": 2 ** lay.n, "phase_errors": phase_err,
                           "work_register_errors": work_err, "label": "measured"})
    print("d=%d q=%d N=%d b=%d: %d circuits checked, mismatch rate %.3f"
          % (d, q, N, b, len(picks), mism / tot), flush=True)

for name, rows in [("m1_oracle_check.csv", check_rows), ("m1_quantisation.csv", quant_rows)]:
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

bad = sum(r["phase_errors"] + r["work_register_errors"] for r in check_rows)
print("circuits: %d, indices checked: %d, errors: %d"
      % (len(check_rows), sum(r["indices_checked"] for r in check_rows), bad))

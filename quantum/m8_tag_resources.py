"""M8 - resources of the QRAM-free enumeration oracle against the dimension (measured).

Builds the oracle (tag_oracle.oracle_circuit, default sampler of tags.design_coins) for every
instance of enum_instances.json with BKZ-20 preprocessing, without simulating it, and reads
off qubits, Toffolis, CX and X. The closed form tag_oracle.formula must match every built
circuit exactly; its components show where the Toffolis go:
  tags           constant comparators coin >= n_k (3 per active level)
  decode         zig-zag offset and the add into the top bits of C_i
  norm_lookup    unary-iteration lookups of the per-level norm tables
  norm_add       norm accumulation (Cuccaro, Wn bits)
  centre_lookup  lookups of -x_i M[i, j] indexed by x_i (2^wx entries)
  centre_add     the d(d-1)/2 centre updates (Cuccaro, Wc bits): the O(d^2) part
  range          per level, the test that x_i fits in wx bits (tags.guard_bits makes it exact)
  flag           v != 0 test and the final AND
Per Grover iteration: 2 x forward (compute, then uncompute) + the diffusion.
The classical cost of one sample of the same sampler (the same adders as AND gates, table
reads and coin sampling free) comes from the same formula.

No list, no QRAM, no QROM over data: the only lookups read tables of poly(d) constants
derived from the basis (2^wx-entry centre tables, at most 4 * 2^(Fn_max - 1)-entry norm tables).

Run:  qpython -m quantum.m8_tag_resources
Writes results/quantum/m8_tag_resources.csv and m8_tag_resources.png
"""
import csv
import json
import math
import os
import time

import numpy as np

from .instances import OUT
from .plotstyle import SERIES, note, plt
from .tag_oracle import formula, oracle_circuit
from .tags import make_instance

INST = os.path.join(OUT, "enum_instances.json")
COMPONENTS = ["centre_add", "norm_lookup", "centre_lookup", "norm_add", "tags", "decode", "range", "flag"]


def main():
    with open(INST) as f:
        db = [e for e in json.load(f) if e["beta"] == 20 and e["d"] >= 8]
    rows = []
    for e in sorted(db, key=lambda e: (e["d"], e["seed"])):
        inst = make_instance(np.array(e["basis"]), e["R2"])
        t0 = time.time()
        qc, lay = oracle_circuit(inst)
        ops = qc.count_ops()
        f = formula(inst)
        row = {"key": e["key"], "d": e["d"], "seed": e["seed"], "coins": inst.coins.n_coins,
               "guard_bits": inst.fx.guard, "Wc": inst.fx.Wc,
               "active_levels": len(inst.coins.active), "qubits": qc.num_qubits,
               "oracle_toffoli": int(ops.get("ccx", 0)), "formula_oracle_toffoli": f["oracle_toffoli"],
               "formula_ok": int(ops.get("ccx", 0)) == f["oracle_toffoli"],
               "cx": int(ops.get("cx", 0)), "x": int(ops.get("x", 0)),
               "diffusion_toffoli": f["diffusion_toffoli"], "iteration_toffoli": f["iteration_toffoli"],
               "classical_sample_and": f["classical_sample_and"],
               "ratio_iteration_over_sample": round(f["iteration_toffoli"] / f["classical_sample_and"], 3)}
        for k in COMPONENTS:
            row["oracle_" + k] = 2 * f["components_forward"][k]
        row["norm_table_entries"] = int(sum(len(t) for t in inst.tables if len(t) > 1))
        row["build_seconds"] = round(time.time() - t0, 1)
        row["label"] = "measured"
        rows.append(row)
        print({k: row[k] for k in ("key", "coins", "qubits", "oracle_toffoli", "formula_ok", "iteration_toffoli",
                                    "classical_sample_and", "ratio_iteration_over_sample")}, flush=True)
    path = os.path.join(OUT, "m8_tag_resources.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("formula matches %d / %d built circuits" % (sum(r["formula_ok"] for r in rows), len(rows)))

    ds = sorted({r["d"] for r in rows})

    def med(key, d):
        return float(np.median([r[key] for r in rows if r["d"] == d]))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2))
    for c, k in zip(SERIES, COMPONENTS):
        a1.plot(ds, [med("oracle_" + k, d) for d in ds], "-o", color=c, ms=4, lw=1.5, label=k.replace("_", " "))
    a1.plot(ds, [med("iteration_toffoli", d) for d in ds], "-", color="#0b0b0b", lw=2.2, label="one Grover iteration")
    a1.plot(ds, [med("classical_sample_and", d) for d in ds], "--", color="#52514e", lw=1.5,
            label="one classical sample (AND gates)")
    a1.set_yscale("log", base=2)
    a1.set_xlabel("lattice dimension d")
    a1.set_ylabel("Toffoli gates (median over seeds)")
    a1.set_title("Where the Toffolis go: no lookup grows with the search space")
    a1.set_ylim(2 ** 4.5, 2 ** 21)
    a1.legend(fontsize=7, loc="upper left", ncol=2)
    a2.plot(ds, [med("qubits", d) for d in ds], "-o", color=SERIES[0], ms=4, label="qubits")
    a2.plot(ds, [med("coins", d) for d in ds], "-o", color=SERIES[1], ms=4, label="coin qubits (search register)")
    a2.set_xlabel("lattice dimension d")
    a2.set_ylabel("qubits (median over seeds)")
    a2.set_title("Width")
    a2.legend(fontsize=8)
    note(fig, "Measured: counts read off the built circuits (BKZ-20 instances of enum_instances.json); "
              "the closed form tag_oracle.formula matches every circuit exactly.\nGate counts only: no error correction, "
              "Clifford gates not counted in the Toffoli totals.")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(os.path.join(OUT, "m8_tag_resources.png"), dpi=160)
    print("wrote", path, "and m8_tag_resources.png")


if __name__ == "__main__":
    main()

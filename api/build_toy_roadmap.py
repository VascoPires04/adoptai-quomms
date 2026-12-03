"""Build the Lab toy-run roadmap data as JSON. Stdlib only.

    python3 api/build_toy_roadmap.py            # writes web/src/lab/data/quantum_toy.json
    python3 api/build_toy_roadmap.py --check    # exit 1 if the committed JSON differs from a rebuild

Inputs (read only): results/quantum/m12_anb_searches.csv (+ .meta.json), results/quantum/m12_anb_roadmap.csv.

What it keeps: the toy partner search of the part 1 circuit with the naive QROM, d = 8, b = 5,
N = 2^3 to 2^5, the strictest error budget (1e-3, the budget the Lab quantum cards use), exactly as
the CSV states it; and the Alice & Bob roadmap generations (sourced). Nothing is computed here.
"""
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEARCHES = "results/quantum/m12_anb_searches.csv"
SEARCHES_META = "results/quantum/m12_anb_searches.meta.json"
ROADMAP = "results/quantum/m12_anb_roadmap.csv"
OUT = "web/src/lab/data/quantum_toy.json"
KEEP = ["log2_N", "N", "grover_iterations", "logical_qubits_prelayout", "toffoli_per_iteration", "cx_per_iteration",
        "physical_qubits", "runtime_hours", "code_distance", "anb_status", "first_generation"]
INT = {"log2_N", "N", "grover_iterations", "logical_qubits_prelayout", "toffoli_per_iteration", "cx_per_iteration",
       "physical_qubits", "code_distance"}


def read(path):
    with open(os.path.join(ROOT, path), newline="") as f:
        return list(csv.DictReader(f))


def build():
    rows = []
    for r in read(SEARCHES):
        if r["d"] == "8" and r["b"] == "5" and r["memory_model"] == "qrom_naive" and float(r["error_total"]) == 0.001 \
                and r["log2_N"] in ("3", "4", "5"):
            o = {"d": 8, "b": 5}
            for k in KEEP:
                v = r[k]
                o[k] = int(v) if k in INT else (float(v) if k == "runtime_hours" else (v or None))
            o["counts_label"], o["physical_label"], o["roadmap_label"] = r["counts_label"], r["physical_label"], r["roadmap_label"]
            rows.append(o)
    gens, seen = [], set()
    for r in read(ROADMAP):
        g = r["generation"]
        if g in seen:
            continue
        seen.add(g)
        gens.append({"generation": g, "year": int(r["year"]), "physical_qubits": int(r["generation_physical_qubits"]),
                     "logical_qubits": int(r["generation_logical_qubits"]) if r["generation_logical_qubits"] else None})
    with open(os.path.join(ROOT, SEARCHES_META)) as f:
        meta = json.load(f)
    assert len(rows) == 3 and len(gens) == 6, (len(rows), len(gens))
    return {"source": SEARCHES, "memory_model": "naive QROM", "error_budget": 0.001,
            "estimator": meta["anb_model"].split(":")[0], "roadmap": meta["roadmap"], "roadmap_label": rows[0]["roadmap_label"],
            "generations": gens, "rows": rows}


def main(argv):
    text = json.dumps(build(), indent=1, sort_keys=True) + "\n"
    path = os.path.join(ROOT, OUT)
    if "--check" in argv:
        same = os.path.exists(path) and open(path).read() == text
        print("ok" if same else "differs")
        return 0 if same else 1
    with open(path, "w") as f:
        f.write(text)
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

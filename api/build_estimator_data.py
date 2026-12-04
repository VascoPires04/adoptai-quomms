"""Build the Lab data for the Lattice estimator and Classical attack tabs as JSON. Stdlib only.

    python3 api/build_estimator_data.py            # writes web/src/lab/data/estimator_saved.json
    python3 api/build_estimator_data.py --check    # exit 1 if the committed JSON differs from a rebuild

Inputs (read only):
    results/estimates.csv                 ML-KEM, lattice-estimator, 5 classical models (no beta saved)
    results/frodo_security.csv            FrodoKEM, lattice-estimator rows (tool = lattice-estimator)
    results/afs_security.csv              AFS-MLKEM, idem (default noise B_eta1 only)
    results/maul_security.csv             Maul, idem (default noise DiscreteGaussian(1) only)
    results/headline.csv                  the Calculator's Core-SVP and ADPS16 figures per scheme and level
    results/predict_kyberlike.txt         estimator's predicted beta (primal uSVP) for the G6K instances
    results/g6k_kyberlike_summary.csv     our measured G6K runs (extra_dim4free 12)

Nothing is computed except picking rows: values are copied as saved, with their source file.
The output has no timestamp, so a rebuild is byte-identical.
"""
import csv
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = "web/src/lab/data/estimator_saved.json"

# Lab preset -> (source file, scheme name in that file, headline params, level)
PRESETS = {
    "ML-KEM-512": ("results/estimates.csv", "ML-KEM-512", "ML-KEM", "1"),
    "ML-KEM-768": ("results/estimates.csv", "ML-KEM-768", "ML-KEM", "3"),
    "ML-KEM-1024": ("results/estimates.csv", "ML-KEM-1024", "ML-KEM", "5"),
    "FrodoKEM-640": ("results/frodo_security.csv", "FrodoKEM-640", "FrodoKEM", "1"),
    "FrodoKEM-976": ("results/frodo_security.csv", "FrodoKEM-976", "FrodoKEM", "3"),
    "FrodoKEM-1344": ("results/frodo_security.csv", "FrodoKEM-1344", "FrodoKEM", "5"),
    "AFS-MLKEM-1": ("results/afs_security.csv", "AFS-MLKEM-1", "AFS-MLKEM", "1"),
    "AFS-MLKEM-3": ("results/afs_security.csv", "AFS-MLKEM-3", "AFS-MLKEM", "3"),
    "AFS-MLKEM-5": ("results/afs_security.csv", "AFS-MLKEM-5", "AFS-MLKEM", "5"),
    "Maul512": ("results/maul_security.csv", "Maul512", "Maul", "1"),
    "Maul768": ("results/maul_security.csv", "Maul768", "Maul", "3"),
    "Maul1024": ("results/maul_security.csv", "Maul1024", "Maul", "5"),
}
# Saved model names as the Lab names them (the *_security.csv files call the quantum model ADPS16-quantum too).
MODELS = ("MATZOV", "ADPS16", "BDGL16", "Kyber", "GJ21", "ADPS16-quantum")
# The default noise of each scheme's saved run; other rows are alternatives the Lab does not offer.
DEFAULT_NOISE = {"AFS-MLKEM": "CenteredBinomial(eta1=", "Maul": "DiscreteGaussian("}


def path(rel):
    return os.path.join(ROOT, rel)


def read_csv(rel):
    with open(path(rel), newline="") as f:
        return list(csv.DictReader(f))


def num(v):
    """A saved cell as a number, None for empty, inf or not a number."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return int(f) if f == int(f) else f


def saved_rows(src, scheme, params):
    rows, commits = [], set()
    if src == "results/estimates.csv":
        for r in read_csv(src):
            if r["variant"] == scheme and r["model"] in MODELS:
                rows.append({"model": r["model"], "attack": r["attack"], "log2_rop": num(r["log2_operations"]), "beta": None})
                commits.add(r["estimator_commit"])
    else:
        noise = DEFAULT_NOISE.get(params)
        for r in read_csv(src):
            if r["scheme"] != scheme or r["tool"] != "lattice-estimator" or r["attack"] == "default_min":
                continue
            if r["cost_model"] not in MODELS or (noise and not r["noise"].startswith(noise)):
                continue
            rows.append({"model": r["cost_model"], "attack": r["attack"], "log2_rop": num(r["log2_rop"]), "beta": num(r["beta"])})
            commits.add(r["tool_commit"])
    if not rows:
        raise SystemExit("no saved rows for %s in %s" % (scheme, src))
    if len(commits) != 1:
        raise SystemExit("saved rows for %s come from several estimator commits: %s" % (scheme, sorted(commits)))
    return rows, commits.pop()


def reference(params, level):
    """The Calculator's figures for this scheme and level (every headline row of a scheme repeats them)."""
    vals = {(r["core_svp_c"], r["core_svp_c_primal"], r["core_svp_c_dual"], r["le_adps16_min"])
            for r in read_csv("results/headline.csv") if r["params"] == params and r["level"] == level}
    if len(vals) != 1:
        raise SystemExit("headline.csv: %d different figures for %s level %s" % (len(vals), params, level))
    c, p, d, a = vals.pop()
    return {"core_svp": num(c), "core_svp_primal": num(p), "core_svp_dual": num(d), "adps16_min": num(a)}


def g6k():
    pred = {}
    with open(path("results/predict_kyberlike.txt")) as f:
        for line in f.read().splitlines()[1:]:
            n, model, beta, d = line.split()
            pred.setdefault(int(n), {})[model] = int(beta)
    for n, m in pred.items():
        if len(set(m.values())) != 1:
            raise SystemExit("predict_kyberlike.txt: ADPS16 and MATZOV disagree at n = %d" % n)
    measured = [{"n": int(r["n"]), "seed": int(r["seed"]), "threads": int(r["threads"]), "beta": int(r["measured_beta"]),
                 "time_s": float(r["time_s"]), "recovered": r["secret_recovered"] == "True"}
                for r in read_csv("results/g6k_kyberlike_summary.csv")]
    return {
        "source_predicted": "results/predict_kyberlike.txt (estimator/predict_kyberlike.sage: LWE.primal_usvp, "
                            "q = 3329, CBD(3), m = n; ADPS16 and MATZOV give the same beta)",
        "source_measured": "results/g6k_kyberlike_summary.csv (kyberlike/g6k_kyberlike.py, extra_dim4free 12)",
        "q": 3329, "eta": 3,
        "predicted": [{"n": n, "beta": next(iter(m.values()))} for n, m in sorted(pred.items())],
        "measured": measured,
    }


def build():
    out = {"label": "estimated", "presets": {}}
    for name, (src, scheme, params, level) in PRESETS.items():
        rows, commit = saved_rows(src, scheme, params)
        out["presets"][name] = {"source": src, "estimator_commit": commit, "rows": rows,
                                "reference": reference(params, level)}
    out["g6k"] = g6k()
    return out


def dumps(obj):
    return json.dumps(obj, indent=1, sort_keys=False, ensure_ascii=False) + "\n"


def main(argv):
    text = dumps(build())
    if "--check" in argv:
        try:
            with open(path(OUT)) as f:
                same = f.read() == text
        except FileNotFoundError:
            same = False
        print("%s is %s" % (OUT, "up to date" if same else "OUT OF DATE: run python3 api/build_estimator_data.py"))
        return 0 if same else 1
    with open(path(OUT), "w") as f:
        f.write(text)
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

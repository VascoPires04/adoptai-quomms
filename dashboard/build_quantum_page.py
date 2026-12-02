"""Builds dashboard/quantum_tag_search.html from the CSVs of quantum/m6-m9 (results/quantum/).

Every number on the page is read from those files here, so rerunning the experiments and then
this script refreshes the page. Run from the repository root:  python3 dashboard/build_quantum_page.py
"""
import csv
import json
import math
import os
import re
import statistics as st
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results", "quantum")
OUT = os.path.join(ROOT, "dashboard", "quantum_tag_search.html")


def rows(name):
    with open(os.path.join(RES, name)) as f:
        return list(csv.DictReader(f))


def main():
    m4 = [r for r in rows("m4_compare.csv") if r["d"] == "64" and r["b"] == "8"]
    m4c = {k: [[round(math.log2((int(r["N"]) + 1) / 2), 3),
                round(float(r["log2_toffoli_classical"]) - float(r["log2_toffoli_quantum_" + k]), 3)] for r in m4]
           for k in ("qrom_unary", "qrom_select_swap", "qram_free")}
    m9 = rows("m9_tag_compare.csv")
    nt = [r for r in m9 if r["nontrivial"] == "True"]
    pts = [[float(r["log2_1_over_P_true"]), float(r["gain_bits_vs_same_sampler_known_P"])] for r in nt]
    # distance of each new point from M4's QRAM-at-unit-cost curve (linear interpolation in log2 work)
    unit = sorted(m4c["qram_free"])

    def unit_at(x):
        for (x0, y0), (x1, y1) in zip(unit, unit[1:]):
            if x0 <= x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        raise ValueError(x)
    diffs = [(p[1] - unit_at(p[0]), r) for p, r in zip(pts, nt)]
    low = min(diffs, key=lambda t: t[0])
    m4unit = {"median": st.median(t[0] for t in diffs), "within": sum(abs(t[0]) <= 0.5 for t in diffs), "n": len(diffs),
              "low_key": low[1]["key"], "low_diff": low[0], "low_fp": float(low[1]["fp_over_true"])}
    srows = rows("m9_tag_summary.csv")
    summ = {r["quantity"]: r["value"] for r in srows}
    how = " ".join(r["how"] for r in srows)
    c_it, c_node = (int(re.search(k + r" = (\d+)", how).group(1)) for k in ("C_it", "C_node"))
    def wins(col):
        v = [float(r[col]) for r in nt if r[col] not in ("", "None", "nan")]
        return {"pos": sum(x > 0 for x in v), "n": len(v), "max": max(v)}
    # Level 2: BKZ-20 non-trivial instances against the best measured classical enumeration, medians per d
    b20 = [r for r in nt if r["beta"] == "20" and r["log2_classical_best_measured"] not in ("", "None")]
    by = defaultdict(list)
    for r in b20:
        by[int(r["d"])].append(r)
    lvl2 = [{"d": d, "n": len(rs),
             "q": st.median(float(r["log2_quantum_unknown_P"]) for r in rs),
             "qk": st.median(float(r["log2_quantum_known_P"]) for r in rs),
             "c": st.median(float(r["log2_classical_best_measured"]) for r in rs),
             "c0": st.median(float(r["log2_classical_pruned_preproc_2^12"]) for r in rs),
             "c1": st.median(float(r["log2_classical_pruned_model_single"]) for r in rs),
             "g": st.median(float(r["gain_bits_vs_best_measured_unknown_P"]) for r in rs),
             "gk": st.median(float(r["gain_bits_vs_best_measured_known_P"]) for r in rs)} for d, rs in sorted(by.items())]
    gu = [float(r["gain_bits_vs_best_measured_unknown_P"]) for r in b20]
    gk = [float(r["gain_bits_vs_best_measured_known_P"]) for r in b20]
    gk0 = [float(r["gain_bits_vs_pruned_preproc_2^12_known_P"]) for r in b20]
    gu0 = [float(r["gain_bits_vs_pruned_preproc_2^12_unknown_P"]) for r in b20]
    l2 = {"n": len(b20), "pos_u": sum(g > 0 for g in gu), "pos_k": sum(g > 0 for g in gk),
          "med_u": st.median(gu), "med_k": st.median(gk), "med_u0": st.median(gu0), "med_k0": st.median(gk0),
          "max_k": max(gk), "max_u": max(gu)}
    # M7: exact Grover runs
    runs = [r for r in rows("m7_tag_grover_runs.csv") if r["nontrivial"] == "True"]
    m7 = rows("m7_tag_grover.csv")
    grover = []
    for r in runs:
        ks = [x for x in m7 if x["key"] == r["key"]]
        grover.append({"key": r["key"], "d": int(r["d"]), "qubits": int(r["qubits"]), "coins": int(r["coins"]),
                       "tof": int(r["toffoli_per_iteration"]), "kopt": int(r["k_opt"]),
                       "samples": float(r["classical_expected_samples"]), "p": float(r["p_true_at_k_opt"]),
                       "gh": float(r["best_outcome_norm_over_gh"]), "pm": int(r["marked"]) / 2 ** int(r["coins"]),
                       "ratio": int(r["true_short"]) / int(r["marked"]),
                       "k": [int(x["k"]) for x in ks], "pt": [float(x["p_true"]) for x in ks]})
    grover.sort(key=lambda g: (g["d"], g["key"]))
    aer = rows("m7_tag_aer_check.csv") if os.path.exists(os.path.join(RES, "m7_tag_aer_check.csv")) else []
    with open(os.path.join(RES, "enum_instances.json")) as f:
        nsol = {e["key"]: e["n_solutions_R"] for e in json.load(f)}
    sols = sorted(nsol[r["key"]] for r in b20)
    # M6 and M8 totals
    m6 = rows("m6_tag_oracle_check.csv")
    m6t = {"circuits": len(m6), "inputs": sum(int(r["inputs"]) for r in m6),
           "errors": sum(int(r[k]) for r in m6 for k in ("phase_errors", "dirty_bits", "coin_errors",
                                                          "decode_errors", "flag_errors")),
           "formula_bad": sum(r["formula_ok"] != "True" for r in m6),
           "exhaustive": sum(r["mode"] == "exhaustive" for r in m6),
           "sampled": sum(r["mode"] == "sampled" for r in m6),
           "dmax": max(int(r["d"]) for r in m6)}
    m8 = rows("m8_tag_resources.csv")
    m8d = defaultdict(list)
    for r in m8:
        m8d[int(r["d"])].append(r)
    res = [{"d": d, "qubits": st.median(int(r["qubits"]) for r in rs), "coins": st.median(int(r["coins"]) for r in rs),
            "tof": st.median(int(r["iteration_toffoli"]) for r in rs),
            "cl": st.median(int(r["classical_sample_and"]) for r in rs),
            "share_centre": st.median(int(r["oracle_centre_add"]) / int(r["oracle_toffoli"]) for r in rs),
            "share_norm": st.median(int(r["oracle_norm_lookup"]) / int(r["oracle_toffoli"]) for r in rs),
            "shares": {k: st.median(int(r["oracle_" + k]) / int(r["oracle_toffoli"]) for r in rs)
                       for k in ("centre_add", "norm_lookup", "centre_lookup", "norm_add", "tags", "decode", "range", "flag")}}
           for d, rs in sorted(m8d.items())]
    mc = rows("m9_mass_check.csv")
    mass = {"n": len(mc), "samples": int(mc[0]["samples"]), "unlisted": sum(int(r["unlisted_marked"]) for r in mc),
            "maxz": max(abs(float(r[k])) for r in mc for k in ("z_true", "z_marked") if r[k] not in ("", "None")),
            "maxnorm": max(float(r["max_marked_norm_over_R"]) for r in mc)}
    data = {"m4": m4c, "pts": pts, "fit": [float(summ["Level 1 gain slope vs log2(1/P), known P"]),
                                           float(summ["Level 1 gain intercept, known P (bits)"])],
            "summ": summ, "lvl2": lvl2, "l2": l2, "mass": mass, "grover": grover, "m6": m6t, "res": res,
            "aer": float(aer[0]["max_abs_diff_aer_vs_branchsim"]) if aer else None,
            "aer_qubits": int(aer[0]["qubits"]) if aer else None,
            "c_it": c_it, "c_node": c_node,
            "bestfirst": wins("gain_bits_vs_bestfirst_unknown_P"), "fulltree": wins("gain_bits_vs_full_measured_unknown_P"),
            "sols": [sols[0], st.median(sols), sols[-1]],
            "qubits_max_d": max(m8, key=lambda r: int(r["qubits"]))["d"],
            "m4unit": m4unit,
            "best_gain": max(p[1] for p in pts), "maxw": max(p[0] for p in pts),
            "qubits_max": max(int(r["qubits"]) for r in m8), "n_nt": len(nt)}
    with open(os.path.join(os.path.dirname(OUT), "quantum_tag_search.template.html")) as f:
        page = f.read()
    page = page.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
    with open(OUT, "w") as f:
        f.write(page)
    print("wrote", OUT, len(page), "bytes")


if __name__ == "__main__":
    main()

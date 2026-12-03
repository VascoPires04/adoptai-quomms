"""Build the Lab quantum lookup data (M11 sieve search, M13 enumeration search) as JSON. Stdlib only.

    python3 api/build_quantum_data.py            # writes web/src/lab/data/quantum_m11.json, quantum_m13.json
    python3 api/build_quantum_data.py --check    # exit 1 if the committed JSON differs from a rebuild

Inputs (read only):
    results/quantum/m11_sieve_rows.csv, results/quantum/m11_beta_inputs.csv,
    results/quantum/m11_sieve_rows.meta.json, results/quantum/m13_enum_rows.csv,
    results/quantum/m13_enum_rows.meta.json, results/quantum/m12_anb_m11_roadmap.csv,
    results/quantum/m12_anb_m11_roadmap.meta.json, results/quantum/m12_anb_roadmap.csv

The withdrawn M10 ML-KEM rows (m10_anb_mlkem.csv, deleted on main in 1dde966) are not read.
The enumeration card reads M13 only (docs/context/briefs-2026-12-03-quantum.md, brief Q3).

Rules (docs/context/briefs-2026-12-02.md, brief D2):
  * no row is dropped, no column is dropped; every label, source and unknown reason is kept;
  * repeated text is stored once (`texts`), the `inputs` column as indices of its "; " parts,
    so the bundle stays small; `expand_row` in the tests restores the CSV row exactly;
  * derived fields sit under `derived` and carry their own label; nothing else is computed;
  * the output has no timestamp, so a rebuild is byte-identical.

Sources of the derived text: João's decisions of 2026-12-02 (docs/context/lab-report.md).
Years are not computed here: the Lab converts seconds with years = s / 3.156e7 (brief D3).
"""
import csv
import hashlib
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M11_CSV = "results/quantum/m11_sieve_rows.csv"
M11_BETA = "results/quantum/m11_beta_inputs.csv"
M11_META = "results/quantum/m11_sieve_rows.meta.json"
M12_ROADMAP = "results/quantum/m12_anb_m11_roadmap.csv"
M12_ROADMAP_META = "results/quantum/m12_anb_m11_roadmap.meta.json"
M12_YEARS = "results/quantum/m12_anb_roadmap.csv"
M13_CSV = "results/quantum/m13_enum_rows.csv"
M13_META = "results/quantum/m13_enum_rows.meta.json"
OUT_DIR = "web/src/lab/data"
OUT_M11 = OUT_DIR + "/quantum_m11.json"
OUT_M13 = OUT_DIR + "/quantum_m13.json"

SECONDS_PER_YEAR = 3.156e7  # brief spec "Years"; Julian year 365.25 d = 3.15576e7 s, rounded
LOG2_SECONDS_PER_YEAR = math.log2(SECONDS_PER_YEAR)

# Text columns stored once per distinct value. `inputs` is split on "; " (68 distinct parts).
INPUTS_SEP = "; "
HASHING_TOLERANCE = 0.0002  # "almost unchanged (under 0.02 %)", decision 2026-12-02, unit QRAM only
PER_ITERATION_COLS = (
    "logical_qubits_prelayout",
    "logical_toffoli_per_iteration",
    "logical_cx_per_iteration",
    "physical_qubits",
    "physical_serial_runtime_anb_s_per_iteration",
)

EFRODO_NOTE = "covers eFrodoKEM (lattice parameters; byte counts differ)"
CAT_CITATION_NOTE = (
    "Cat-qubit facts: arXiv:2302.06639 (Gouzien et al., PRL 131, 040602) only. "
    "arXiv:2311.05801, also named in cost_model, is the Azure Quantum Resource Estimator paper and "
    "has no cat-qubit content (open item, fix on main)."
)
ANB_HARDWARE = "anb-estimator 0.4.0 default hardware: assumed, unchecked (no source states its values)"
QRAM_UNIT_HEADER = "QRAM: free"
PRIMAL_DUAL_LINE = (
    "Cost of one SVP-oracle call at the primal Core-SVP block size. The dual block size is within "
    "a few dimensions. The dual attack's extra steps are not costed."
)


def path(rel):
    return os.path.join(ROOT, *rel.split("/"))


def sha256(rel):
    with open(path(rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_csv(rel):
    with open(path(rel), newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def column_types(fields, rows):
    """Per column: 'int', 'float', 'bool' or 'str'. A column is numeric only if every
    non-empty cell parses as a finite number; else it stays text."""
    types = {}
    for c in fields:
        vals = [r[c] for r in rows if r[c] != ""]
        if vals and all(v in ("True", "False") for v in vals):
            types[c] = "bool"
            continue
        try:
            nums = [float(v) for v in vals]
        except ValueError:
            types[c] = "str"
            continue
        if not vals or not all(math.isfinite(x) for x in nums):
            types[c] = "str"
        elif all(v.lstrip("-").isdigit() for v in vals):
            types[c] = "int"
        else:
            types[c] = "float"
    return types


def convert(value, kind):
    if value == "":
        return None
    if kind == "int":
        return int(value)
    if kind == "float":
        return float(value)
    if kind == "bool":
        return value == "True"
    return value


class Interner:
    """One list of distinct strings per column; rows keep the index."""

    def __init__(self):
        self.tables = {}

    def add(self, col, s):
        t = self.tables.setdefault(col, {})
        if s not in t:
            t[s] = len(t)
        return t[s]

    def dump(self):
        return {c: list(t) for c, t in self.tables.items()}


def split_band(status):
    """'x0.5: <s>; x2: <s>' -> {'x0.5': s, 'x2': s}."""
    head, sep, tail = status.partition("; x2: ")
    if not sep or not head.startswith("x0.5: "):
        raise ValueError("unexpected band status: %r" % status)
    return {"x0.5": head[len("x0.5: "):], "x2": tail}


def reason(status):
    """'ok' -> None; 'unknown: <why>' -> '<why>'."""
    if status == "ok":
        return None
    if not status.startswith("unknown: "):
        raise ValueError("unexpected status: %r" % status)
    return status[len("unknown: "):]


def variant(qubits, runtime, status, label):
    r = reason(status)
    return {
        "physical_qubits": qubits,
        "serial_runtime_s_per_iteration": runtime,
        "status": status,
        "unknown_reason": r,
        "label": label if r is None else "unknown",
        "label_text": label,
    }


def m11_derived(row):
    """Fields the Lab shows, read from the row; no new number."""
    band = split_band(row["physical_band_status"])
    band_label = row["physical_band_label"]
    derived = {
        "unknown_reason": reason(row["physical_status"]),
        "qram_header": QRAM_UNIT_HEADER if row["qram_mode"] == "unit" else "QRAM: priced",
        "cx_variants": {
            "base": variant(row["physical_qubits"], row["physical_serial_runtime_anb_s_per_iteration"],
                            row["physical_status"], row["physical_label"]),
            "x0.5": variant(row["physical_qubits_cx_x0.5"],
                            row["physical_serial_runtime_anb_s_per_iteration_cx_x0.5"],
                            band["x0.5"], band_label if reason(band["x0.5"]) is None else "unknown"),
            "x2": variant(row["physical_qubits_cx_x2"],
                          row["physical_serial_runtime_anb_s_per_iteration_cx_x2"],
                          band["x2"], band_label if reason(band["x2"]) is None else "unknown"),
            "no_mult_adders": variant(row["physical_qubits_no_mult_adders"],
                                      row["physical_serial_runtime_anb_s_per_iteration_no_mult_adders"],
                                      row["physical_no_mult_adders_status"],
                                      row["physical_no_mult_adders_label"]),
        },
        "scheme_display_note": EFRODO_NOTE if row["scheme"] == "FrodoKEM" else None,
    }
    # base label: first word of the CSV label ("estimated", "unknown"); full text kept in label_text
    base = derived["cx_variants"]["base"]
    base["label"] = "unknown" if base["unknown_reason"] else row["physical_label"].split(",")[0]
    nm = derived["cx_variants"]["no_mult_adders"]
    nm["label"] = "unknown" if nm["unknown_reason"] else row["physical_no_mult_adders_label"].split(" ")[0]
    for k in ("x0.5", "x2"):
        v = derived["cx_variants"][k]
        v["label_text"] = band_label
        if not v["unknown_reason"]:
            v["label"] = band_label.split(" ")[0]
    return derived


def hashing_spread(rows):
    """Largest relative spread over the hashing variants of one group (same set, sieve,
    list model, D rule), unit QRAM only, per per-iteration column."""
    groups = {}
    for r in rows:
        if r["qram_mode"] != "unit":
            continue
        key = (r["param_set"], r["sieve"], r["list_model"], r["d_rule"])
        groups.setdefault(key, []).append(r)
    out = {}
    for c in PER_ITERATION_COLS:
        worst = 0.0
        for g in groups.values():
            vals = [r[c] for r in g if r[c] is not None]
            if len(vals) > 1:
                worst = max(worst, (max(vals) - min(vals)) / min(vals))
        out[c] = worst
    return out


def roadmap_note():
    """The M12 one-liner for the sieve card. The sentence is written only if the M12 file backs it:
    every headline row of M11 is in the file and no row fits any generation. Years from M12's roadmap table."""
    _, rows = read_csv(M12_ROADMAP)
    fits = [c for c in rows[0] if c.startswith("fits_")]
    n_fit = sum(1 for r in rows if any(r[c] == "True" for c in fits))
    gens = {c[len("fits_"):].capitalize() for c in fits}
    _, yrows = read_csv(M12_YEARS)
    years = sorted({int(r["year"]) for r in yrows if r["generation"] in gens})
    with open(path(M12_ROADMAP_META), encoding="utf-8") as f:
        meta = json.load(f)
    ok = n_fit == 0 and len(rows) == 144 and years
    return {
        "text": ("No Alice & Bob roadmap machine (%d to %d) fits any headline row." % (years[0], years[-1])) if ok else None,
        "tag": "estimated, resource comparison, not a date",
        "rows": len(rows),
        "rows_fitting": n_fit,
        "generations": sorted(gens),
        "year_first": years[0],
        "year_last": years[-1],
        "source": meta["roadmap"],
        "label": meta["label"],
    }


def build_m11():
    fields, raw = read_csv(M11_CSV)
    types = column_types(fields, raw)
    typed = [{c: convert(r[c], types[c]) for c in fields} for r in raw]

    constants = {c: typed[0][c] for c in fields if len({json.dumps(r[c]) for r in typed}) == 1}
    texts = Interner()
    interned = [
        c for c in fields
        if c not in constants and c != "inputs" and types[c] == "str"
        and max(len(r[c]) for r in raw) > 40 and len({r[c] for r in raw}) <= 50
    ]
    rows = []
    for r_raw, r in zip(raw, typed):
        out = {}
        for c in fields:
            if c in constants:
                continue
            if c == "inputs":
                out[c] = [texts.add("inputs", p) for p in r_raw[c].split(INPUTS_SEP)]
            elif c in interned:
                out[c] = texts.add(c, r_raw[c])
            else:
                out[c] = r[c]
        out["derived"] = m11_derived(r)
        rows.append(out)

    bfields, braw = read_csv(M11_BETA)
    btypes = column_types(bfields, braw)
    beta_inputs = [{c: convert(r[c], btypes[c]) for c in bfields} for r in braw]

    with open(path(M11_META), encoding="utf-8") as f:
        meta = json.load(f)

    spread = hashing_spread(typed)
    return {
        "schema": "quomms-lab-quantum-m11 v1",
        "generated_by": "python3 api/build_quantum_data.py",
        "inputs": {p: sha256(p) for p in (M11_CSV, M11_BETA, M11_META, M12_ROADMAP, M12_ROADMAP_META, M12_YEARS)},
        "source_meta": {k: meta[k] for k in (
            "label", "repo_commit", "repo_dirty", "anb_estimator_version", "error_budget",
            "priced_qram_physical", "scope", "anb_limits", "output_sha256") if k in meta},
        "row_count": len(rows),
        "headline_count": sum(1 for r in typed if r["headline"] == "yes"),
        "columns": fields,
        "column_types": types,
        "encoding": {
            "constants": "columns with one value in every row; read from `constants`, absent from rows",
            "interned": interned,
            "interned_rule": "row value is an index into texts[column]",
            "inputs": "row value is a list of indices into texts['inputs']; join the parts with '; '",
        },
        "constants": constants,
        "texts": texts.dump(),
        "notes": {
            "qram_unit_header": QRAM_UNIT_HEADER,
            "primal_dual": PRIMAL_DUAL_LINE,
            "efrodo": EFRODO_NOTE,
            "cat_citation": CAT_CITATION_NOTE,
            "anb_hardware": ANB_HARDWARE,
            "years": "years = seconds / 3.156e7; estimated, lower bound, attacker cost",
            "roadmap": roadmap_note(),
            "hashing": {
                "text": "almost unchanged (under 0.02 %)",
                "scope": "per-iteration cost across hashing variants, unit QRAM only; with priced QRAM "
                         "the per-iteration cost grows with |C| (2024/1692 p.7)",
                "tolerance": HASHING_TOLERANCE,
                "max_relative_spread_unit_qram": spread,
                "label": "estimated (spread over the M11 rows)",
            },
        },
        "beta_inputs": beta_inputs,
        "rows": rows,
    }


def build_m13():
    """M13, the enumeration search at the 12 scheme sizes. Same encoding as M11; no row, no column dropped."""
    fields, raw = read_csv(M13_CSV)
    types = column_types(fields, raw)
    typed = [{c: convert(r[c], types[c]) for c in fields} for r in raw]
    constants = {c: typed[0][c] for c in fields if len({json.dumps(r[c]) for r in typed}) == 1}
    texts = Interner()
    interned = [
        c for c in fields
        if c not in constants and c != "inputs" and types[c] == "str"
        and max(len(r[c]) for r in raw) > 40 and len({r[c] for r in raw}) <= 50
    ]
    rows = []
    for r_raw, r in zip(raw, typed):
        out = {}
        for c in fields:
            if c in constants:
                continue
            if c == "inputs":
                out[c] = [texts.add("inputs", p) for p in r_raw[c].split(INPUTS_SEP)]
            elif c in interned:
                out[c] = texts.add(c, r_raw[c])
            else:
                out[c] = r[c]
        rows.append(out)
    with open(path(M13_META), encoding="utf-8") as f:
        meta = json.load(f)
    return {
        "schema": "quomms-lab-quantum-m13 v1",
        "generated_by": "python3 api/build_quantum_data.py",
        "inputs": {p: sha256(p) for p in (M13_CSV, M13_META)},
        "source_meta": {k: meta[k] for k in (
            "label", "repo_commit", "repo_dirty", "anb_estimator_version", "error_budget", "scope",
            "rule_1", "not_dates", "sensitivity_summary", "output_sha256") if k in meta},
        "row_count": len(rows),
        "headline_count": sum(1 for r in typed if r["headline"] == "yes"),
        "columns": fields,
        "column_types": types,
        "encoding": {
            "constants": "columns with one value in every row; read from `constants`, absent from rows",
            "interned": interned,
            "interned_rule": "row value is an index into texts[column]",
            "inputs": "row value is a list of indices into texts['inputs']; join the parts with '; '",
        },
        "constants": constants,
        "texts": texts.dump(),
        "notes": {
            "not_a_bound": "Estimate, not a bound: the anb serial schedule overstates, the per-iteration code "
                           "distance understates (physical_scaled_label).",
            "fit_extrapolated": "The iteration count comes from published enumeration fits, evaluated beyond their data range.",
            "wx_x2": "Sensitivity (assumed): doubling the precision w_x. Runtime per iteration about x30 (x28 to x32), qubits x1.15 to x1.27.",
            "years": "years = seconds / 3.156e7; estimated, not a bound, attacker cost",
            "cat_citation": CAT_CITATION_NOTE,
            "anb_hardware": ANB_HARDWARE,
            "no_qram": "No quantum memory: enumeration needs none (qram_mode none).",
        },
        "rows": rows,
    }


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"


def main(argv):
    outputs = {OUT_M11: dumps(build_m11()), OUT_M13: dumps(build_m13())}
    if "--check" in argv:
        bad = []
        for rel, text in outputs.items():
            try:
                with open(path(rel), encoding="utf-8") as f:
                    if f.read() != text:
                        bad.append(rel)
            except FileNotFoundError:
                bad.append(rel)
        for rel in bad:
            print("stale: " + rel, file=sys.stderr)
        return 1 if bad else 0
    os.makedirs(path(OUT_DIR), exist_ok=True)
    for rel, text in outputs.items():
        with open(path(rel), "w", encoding="utf-8") as f:
            f.write(text)
        print("%s  %d bytes" % (rel, len(text.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

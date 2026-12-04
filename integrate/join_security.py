"""Join link times (results/link_model.csv) with security bits. Brief J1. Stdlib only.

Rule. A protocol is as strong as its weakest component (min over components), and the
binding component is recorded. Headline scale: Core-SVP classical, min of primal and dual.
sec_binding names the component of core_svp_c (and of core_svp_c_primal, core_svp_c_dual);
sec_binding_q names the component of core_svp_q (they can differ, since each column takes its own
min). le_adps16_min, le_band_lo, le_band_hi: min over components per column, so they may come
from a component other than sec_binding.
Failure. One component: its rate, label and source. Two components (Maul+ML-KEM, DAKE): the
handshake fails if either KEM fails, so failure = max of the component rates (the larger
probability), label estimated, same rule as handshake/messages.py _fail_two_kem / _DELTA_RULE.
It is not the rate of the security-binding component.

Sources of published numbers that must come through the join (tested):
  ML-KEM-512 primal 118: Kyber spec / security-estimates 75c2694 (results/core_svp_mlkem.csv)
  AFS-MLKEM primal 112/179/243: AFS-KEM 2026/1581 Table 2, p.25
  Maul dual 98 at L1 (beta 337): DAKE 2025/1755 Table 5, p.20
  pMAKE with ML-KEM params, failure 2^-71/-84/-88: AFS-KEM 2026/1581 Table 2, p.25
  FrodoKEM failure 2^-138.7/-199.6/-252.5: FrodoKEM (Glabush et al., 2025-10-07) Table 4, p.20

FrodoKEM (brief F1). Component "FrodoKEM", read from results/frodo_security.csv with the same
rules as AFS and Maul (scheme_security). Column lattice_structure: "module" for ML-KEM,
AFS-MLKEM and Maul; "unstructured" for FrodoKEM. It carries no number. A possible attack that
needs algebraic structure would not apply to FrodoKEM by construction. Its cost on the
structured schemes is unknown (rule 8), so no column quantifies it.

Every input path is a parameter. Defaults point to results/.
"""
from handshake.messages import _FIPS_FAIL, _FIPS_FAIL_SRC
import argparse
import csv
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
DEFAULTS = {
    "link": os.path.join(RES, "link_model.csv"),
    "mlkem": os.path.join(RES, "core_svp_mlkem.csv"),
    "afs": os.path.join(RES, "afs_security.csv"),
    "maul": os.path.join(RES, "maul_security.csv"),
    "estimates": os.path.join(RES, "estimates.csv"),
    "frodo": os.path.join(RES, "frodo_security.csv"),
}

QUANTUM_TEXT = ("Core-SVP 0.265·β, logical cost, asymptotic, QRAM access at unit cost, "
                "no error correction, not physical cost")

SEC_COLS = ["sec_components", "sec_binding", "sec_binding_q", "core_svp_c", "core_svp_c_primal", "core_svp_c_dual",
            "core_svp_q", "core_svp_q_text", "le_adps16_min", "le_band_lo", "le_band_hi",
            "failure_log2", "failure_label", "failure_source", "caveat", "sec_label", "sec_source",
            "lattice_structure"]

# AFS-KEM 2026/1581 Table 2, p.25: failure of the ML-KEM parameters inside AFS-KEM (composite key).
AFS_MLKEM_PARAM_FAILURE = {"1": "-71", "3": "-84", "5": "-88"}
AFS_FAIL_SOURCE = ("AFS-KEM 2026/1581 Table 2, p.25: ML-KEM parameters inside AFS-KEM, "
                   "composite key (Thm 7.1)")
STATIC_CAVEAT = "static keys: failure boosting risk, 2021/193"
BAND_MODELS = ("MATZOV", "BDGL16", "GJ21")
COMPONENT_NAME = {"ML-KEM": ["ML-KEM"], "AFS-MLKEM": ["AFS-MLKEM"], "Maul": ["Maul"],
                  "Maul+ML-KEM": ["Maul", "ML-KEM"], "FrodoKEM": ["FrodoKEM"]}
# Algebraic structure of the lattice problem behind each params value. Text only, no number.
# FrodoKEM Table 6, p.25 (sourced): minimum over the four attacks, C-LSF-Sieve. Shown next to our
# plain Core-SVP on every FrodoKEM row, so the row itself says that the two formulas differ
# (results-reviewer, 2026-12-01; known issue 28). Text only, no column holds it as a number.
FRODO_TABLE6_MIN_C = {"1": "138.5", "3": "199.8", "5": "254.8"}
FRODO_NOTE = ("note: core_svp_c is plain Core-SVP (security-estimates, same scale as ML-KEM and AFS); "
              "FrodoKEM Table 6 minimum (C-LSF-Sieve, p.25) is %s, a different formula (d4f and "
              "log2 beta' term, p.24)")
LATTICE_STRUCTURE = {"ML-KEM": "module", "AFS-MLKEM": "module", "Maul": "module",
                     "Maul+ML-KEM": "module", "FrodoKEM": "unstructured"}


def _fmt_fail(v):
    return ("%g" % v)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    return v if v == v and abs(v) != float("inf") else None


def _min_str(pairs):
    """pairs: (float, original string). Return the string of the smallest, or ''."""
    pairs = [p for p in pairs if p[0] is not None]
    return min(pairs, key=lambda p: p[0])[1] if pairs else ""


def _short(c):
    return (c or "")[:7]


# ---- per component security records -------------------------------------------------------

def _lattice_cols(pick_adps, pick_band):
    """ADPS16 default_min and the band (min, max over MATZOV, BDGL16, GJ21), as strings."""
    adps = _min_str([(_num(r), r) for r in pick_adps])
    per = []
    for m in BAND_MODELS:
        v = [(_num(r), r) for r in pick_band[m]]
        per.append(_min_str(v))
    vals = [(float(x), x) for x in per if x != ""]
    lo = min(vals)[1] if vals else ""
    hi = max(vals)[1] if vals else ""
    return adps, lo, hi


def mlkem_security(mlkem_rows, est_rows):
    """Component records for ML-KEM-512/768/1024, keyed by level string.

    core_svp_mlkem.csv has no min_of_two row: compute it from primal and dual.
    estimates.csv has no default_min row: take the min over attacks per model (finite only).
    """
    out = {}
    est_commit = ",".join(sorted({_short(r["estimator_commit"]) for r in est_rows}))
    for lvl, name in (("1", "ML-KEM-512"), ("3", "ML-KEM-768"), ("5", "ML-KEM-1024")):
        rows = [r for r in mlkem_rows if r["level"] == lvl]
        if not rows:
            continue
        cl = {r["attack"]: r for r in rows if r["cost_model"].startswith("Core-SVP 0.292")}
        qu = {r["attack"]: r for r in rows if r["cost_model"].startswith("Core-SVP 0.265")}
        c = {a: cl[a]["bits"] for a in ("primal", "dual")}
        q = {a: qu[a]["bits"] for a in ("primal", "dual")}
        er = [r for r in est_rows if r["variant"] == name]
        adps = [r["log2_operations"] for r in er if r["model"] == "ADPS16"]
        band = {m: [r["log2_operations"] for r in er if r["model"] == m] for m in BAND_MODELS}
        a, lo, hi = _lattice_cols(adps, band)
        fail_row = cl["primal"]
        out[lvl] = {
            "name": name, "c_primal": c["primal"], "c_dual": c["dual"],
            "c": _min_str([(_num(c[k]), c[k]) for k in c]),
            "q": _min_str([(_num(q[k]), q[k]) for k in q]),
            "q_mode": qu["primal"]["cost_model"],
            "adps": a, "lo": lo, "hi": hi,
            # failure rate as printed in FIPS 203 Table 1 (sourced), the same value as
            # handshake/messages.py and the dashboard; security-estimates' own computation
            # (fail_row) differs in the first decimal and is not used
            "failure_log2": _fmt_fail(_FIPS_FAIL[int(lvl)]), "failure_label": "sourced",
            "failure_source": _FIPS_FAIL_SRC,
            "source": "core_svp_mlkem.csv: security-estimates %s; estimates.csv: lattice-estimator %s"
                      % (_short(fail_row["tool_commit"]), est_commit),
        }
    return out


def scheme_security(rows, scheme_prefix, file_name):
    """Component records for AFS-MLKEM-n or Maul<n> rows (afs_security.csv / maul_security.csv).

    Core-SVP rows come from min_of_two (attack_min says primal or dual). The lattice-estimator
    rows use the default noise shape (noise_role == assumed_default).
    """
    out = {}
    for lvl in ("1", "3", "5"):
        rs = [r for r in rows if r["level"] == lvl and r["scheme"].startswith(scheme_prefix)]
        if not rs:
            continue
        core = [r for r in rs if r["role"] == "core_svp"]

        def cs(model, attack):
            m = [r for r in core if r["cost_model"] == model and r["attack"] == attack]
            return m[0] if m else None
        cp, cd, cm = (cs("Core-SVP classical", a) for a in ("primal", "dual", "min_of_two"))
        qm = cs("Core-SVP quantum", "min_of_two")
        qp, qd = cs("Core-SVP quantum", "primal"), cs("Core-SVP quantum", "dual")
        lat = [r for r in rs if r["tool"] == "lattice-estimator" and r["noise_role"] == "assumed_default"
               and r["attack"] == "default_min"]
        adps = [r["log2_rop"] for r in lat if r["role"] == "default" and r["cost_model"] == "ADPS16"]
        band = {m: [r["log2_rop"] for r in lat if r["role"] == "band" and r["cost_model"] == m]
                for m in BAND_MODELS}
        a, lo, hi = _lattice_cols(adps, band)
        # The quantum min_of_two row must equal the min of the quantum primal and dual rows.
        q_check = _min_str([(_num(qp["log2_rop"]), qp["log2_rop"]),
                            (_num(qd["log2_rop"]), qd["log2_rop"])])
        if q_check != qm["log2_rop"]:
            raise ValueError("%s L%s: quantum min_of_two %s differs from min(primal, dual) %s"
                             % (file_name, lvl, qm["log2_rop"], q_check))
        out[lvl] = {
            "name": cm["scheme"], "c_primal": cp["log2_rop"], "c_dual": cd["log2_rop"],
            "c": cm["log2_rop"], "q": qm["log2_rop"],
            "q_mode": qm["cost_model_mode"], "q_check": q_check,
            "adps": a, "lo": lo, "hi": hi,
            "failure_log2": cm["failure_log2"], "failure_label": cm["failure_label"],
            "failure_source": cm["failure_source"],
            "source": "%s: %s %s; lattice-estimator %s" % (
                file_name, cm["tool"], _short(cm["tool_commit"]),
                ",".join(sorted({_short(r["tool_commit"]) for r in lat}))),
        }
    return out


# ---- join ---------------------------------------------------------------------------------

# handshake/messages.py _DELTA_RULE (max of the two KEM failure rates), restated for the join.
DELTA_RULE = ("max of the component KEM failure rates (larger probability, larger log2); "
              "a union bound would give at most 2x, i.e. +1 bit; rule chosen, not from the paper "
              "(same rule as handshake/messages.py)")


def _tie_binding(comps, key="c"):
    """comps: list of (name, record). Binding = lowest value of key; a tie lists both names."""
    vals = [(float(r[key]), n, r) for n, r in comps]
    m = min(v[0] for v in vals)
    tied = [v for v in vals if v[0] == m]
    return "=".join(v[1] for v in tied), tied[0][2]


def security_for(params, level, tables):
    """Return the SEC_COLS dict for one (params, level). tables: {'ML-KEM','AFS-MLKEM','Maul'}."""
    names = COMPONENT_NAME[params]
    comps = []
    for n in names:
        rec = tables.get(n, {}).get(level)
        if rec is None:
            return {c: "" for c in SEC_COLS} | {"sec_label": "unknown", "sec_components": "+".join(names),
                                                "lattice_structure": LATTICE_STRUCTURE[params]}
        comps.append((n, rec))
    bind_name, bind = _tie_binding(comps)
    bind_q_name, _ = _tie_binding(comps, "q")

    def weakest(key):
        return _min_str([(_num(r[key]), r[key]) for _, r in comps])
    sec = {
        "sec_components": "+".join("%s-L%s" % (n, level) for n in names),
        "sec_binding": bind_name, "sec_binding_q": bind_q_name,
        "core_svp_c": bind["c"], "core_svp_c_primal": bind["c_primal"], "core_svp_c_dual": bind["c_dual"],
        "core_svp_q": weakest("q"), "core_svp_q_text": QUANTUM_TEXT,
        "le_adps16_min": weakest("adps"), "le_band_lo": weakest("lo"), "le_band_hi": weakest("hi"),
        **_failure(comps),
        "caveat": "",
        "sec_label": "estimated",
        "sec_source": " | ".join(sorted({r["source"] for _, r in comps})),
        "lattice_structure": LATTICE_STRUCTURE[params],
    }
    if params == "FrodoKEM":
        sec["sec_source"] += " | " + FRODO_NOTE % FRODO_TABLE6_MIN_C[level]
    return sec


def _failure(comps):
    """One component: its failure as in the input. Several: max rule (DELTA_RULE), estimated."""
    if len(comps) == 1:
        r = comps[0][1]
        return {"failure_log2": r["failure_log2"], "failure_label": r["failure_label"],
                "failure_source": r["failure_source"]}
    vals = [(float(r["failure_log2"]), n, r) for n, r in comps]
    top = max(v[0] for v in vals)
    parts = ["%s 2^%s (%s, %s)" % (n, r["failure_log2"], r["failure_label"], r["failure_source"])
             for _, n, r in vals]
    winner = [v for v in vals if v[0] == top][0][2]
    return {"failure_log2": winner["failure_log2"], "failure_label": "estimated",
            "failure_source": DELTA_RULE + "; components: " + "; ".join(parts)}


def _apply_pmake_override(sec, protocol, params, level):
    """pMAKE/pUAKE with ML-KEM params: composite-key failure (AFS Table 2 p.25) and caveat."""
    if protocol in ("pMAKE", "pUAKE") and params == "ML-KEM":
        sec["failure_log2"] = AFS_MLKEM_PARAM_FAILURE[level]
        sec["failure_label"] = "sourced"
        sec["failure_source"] = AFS_FAIL_SOURCE
        sec["caveat"] = STATIC_CAVEAT
    return sec


def build_tables(mlkem_rows, afs_rows, maul_rows, est_rows, frodo_rows=None):
    """frodo_rows None: no FrodoKEM table, so FrodoKEM link rows get sec_label "unknown"."""
    t = {"ML-KEM": mlkem_security(mlkem_rows, est_rows),
         "AFS-MLKEM": scheme_security(afs_rows, "AFS-MLKEM", "afs_security.csv"),
         "Maul": scheme_security(maul_rows, "Maul", "maul_security.csv")}
    if frodo_rows is not None:
        t["FrodoKEM"] = scheme_security(frodo_rows, "FrodoKEM", "frodo_security.csv")
    return t


def join(link_rows, tables):
    """Return (fieldnames, rows). Link columns are copied unchanged, security columns appended."""
    cache = {}
    out = []
    for r in link_rows:
        key = (r["protocol"], r["params"], r["level"])
        if key not in cache:
            s = security_for(r["params"], r["level"], tables)
            cache[key] = _apply_pmake_override(s, r["protocol"], r["params"], r["level"])
        out.append({**r, **cache[key]})
    fields = (list(link_rows[0].keys()) if link_rows else []) + SEC_COLS
    return fields, out


HEADLINE = dict(orbit="GEO", R_bps="2400", p="0", P="1000", h="28", framing="variable",
                resend_unit="packet", include_optional="False", r_per_day="24")


def headline(rows):
    """Default profile only (brief J1). r_per_day = 24 (the profile default; it does not change
    T_hs). One row per protocol, setting, auth, level, params, variant."""
    return [r for r in rows if all(r[k] == v for k, v in HEADLINE.items())]


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def load_all(paths):
    p = {**DEFAULTS, **{k: v for k, v in paths.items() if v}}
    return (read_csv(p["link"]), build_tables(read_csv(p["mlkem"]), read_csv(p["afs"]),
                                              read_csv(p["maul"]), read_csv(p["estimates"]),
                                              read_csv(p["frodo"])))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k, v in DEFAULTS.items():
        ap.add_argument("--" + k, default=v)
    ap.add_argument("--out", default=os.path.join(RES, "link_security.csv"))
    ap.add_argument("--headline-out", default=os.path.join(RES, "headline.csv"))
    ap.add_argument("--skip-full", action="store_true",
                    help="write only the headline file, not the full join (--out)")
    a = ap.parse_args(argv)
    link, tables = load_all(vars(a))
    fields, rows = join(link, tables)
    if not a.skip_full:
        write_csv(a.out, fields, rows)
        print("wrote %d rows to %s" % (len(rows), a.out))
    write_csv(a.headline_out, fields, headline(rows))
    print("wrote %d rows to %s" % (len(headline(rows)), a.headline_out))


if __name__ == "__main__":
    main()

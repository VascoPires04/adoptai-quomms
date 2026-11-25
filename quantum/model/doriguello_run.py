"""Part B runner: Doriguello et al. (2024/1692) plain-sieve tables.

Run:  python -m quantum.model.doriguello_run [--out PATH] [--cl-csv PATH]
Default output: results/quantum_doriguello.csv.

Scope
-----
- Plain NVSieve and plain GaussSieve, no hashing (no LSH, no LSF). The
  paper's best quantum case (GaussSieve with spherical LSF) is not
  modelled, so these rows are not the paper's best case for the quantum
  side.
- One SVP sieve in dimension D. Not the BKZ loop: the number of SVP calls
  and the progressive-sieving overhead are not counted.
- Never uses the Chailloux-Loyer exponent. The only thing read from Part A
  is the sieving dimension d per ML-KEM row (results/quantum_ceiling_cl.csv,
  column d = beta - d4f(beta)). CL walk, Doriguello sieves and the G6K sieve
  are three different algorithms.
- "QRAM access at unit cost" means the QRAM brace is zeroed (decision 6,
  constants_doriguello.QRAM_MODEL_TEXT).

Our derivation (not in the paper)
---------------------------------
- Whole run: time = sum of sequential Grover searches, physical qubits =
  max over searches (stated in words, Sec 1.2 p.6-7, Sec 8.4 p.46; the
  closed form is ours, see doriguello.whole_run). label assumed.
- Crossover: smallest integer D in [50, 1000] with
  T_quantum(D) < T_classical(D), same sieve, same fit, whole run.
- Net bits: net_bits = log2(T_classical / T_quantum). Negative means the
  quantum sieve is slower. The classical reference is the SAME plain sieve
  on one 6 GHz core (Table 5 p.42), not the best classical sieve.
- ML-KEM rows: D = round(d) (assumed: the circuits need an integer D).

Row kinds
---------
  per_search_D400  one Grover search on the max list, D = 400 (Tables 3, 4)
  crossover        one row per sieve x qram_mode x architecture x variant,
                   plus one sourced context row (Sec 8.2 p.43)
  whole_run_mlkem  12 sieving dimensions x the same grid

Fit ranges and the classical label
----------------------------------
FIT_RANGES records the D range over which each size fit was obtained, as
stated in the paper. Rule (Joao): a classical row is "sourced" only if D
lies inside the stated range of every fit it uses. Otherwise it is
"estimated (extrapolated fit)". A fit with no stated range counts as
outside. The quantum rows use the same fits.

Pure stdlib (argparse, csv, math, pathlib, functools).
"""
import argparse
import csv
import functools
import math
from pathlib import Path

from . import constants_doriguello as K
from . import doriguello as G

PAPER = "2024/1692"
REPO = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO / "results" / "quantum_doriguello.csv"
DEFAULT_CL_CSV = REPO / "results" / "quantum_ceiling_cl.csv"

SCAN_LO, SCAN_HI = 50, 1000

COLUMNS = [
    "row_kind", "sieve", "loop", "qram_mode", "architecture", "variant",
    "level", "param_set", "attack", "d4f_edge", "d_ceiling", "D",
    "logical_qubits", "toffoli", "code_distance",
    "physical_qubits", "physical_qubits_note", "net_bits",
    "time_s", "log2_time_s", "classical_time_s", "log2_classical_time_s",
    "classical_label", "classical_source",
    "cost_kind", "qram_model", "ec_model", "label", "source",
]

# ==========================================================================
# Fit ranges, read from the PDF with pdftotext -layout, page by page
# (printed page = PDF page). range None = the paper states no D range.
# ==========================================================================
FIT_RANGES = {
    # Sec 7.1.1 item 1 p.25: Nguyen and Vidick observed
    # ln|S| <= aD + b ln D + c (gamma = 0.97), "in other words
    # |S| <= 2^{0.2352D+0.102 log2 D+2.45}". No dimension range is given
    # (also not on p.6, where the fit is quoted again).
    "nv_S": {"fit": "NVSieve |S| = 2^{0.2352D+0.102 log2 D+2.45} "
                    "(Nguyen-Vidick, gamma=0.97)",
             "range": None, "page": "Sec 7.1.1 item 1 p.25",
             "note": "not stated"},
    # Sec 7.2.1 item 2 p.31: "We independently report a maximum list size
    # of 2^{0.193D+2.325}". No range given there. Appendix A p.62 calls it
    # "a fitting of actual numerical data" but does not say which D.
    "gauss_L": {"fit": "GaussSieve max |L| = 2^{0.193D+2.325} (authors)",
                "range": None, "page": "Sec 7.2.1 item 2 p.31",
                "note": "not stated"},
    # Sec 7.2.1 item 4 p.32: "Mariano et al. [151] numerically reported the
    # number of iterations I to grow as 2^{0.283D+0.335}". No range given.
    "gauss_I_0.335": {"fit": "GaussSieve I = 2^{0.283D+0.335} "
                             "(Mariano et al.)",
                      "range": None, "page": "Sec 7.2.1 item 4 p.32",
                      "note": "not stated"},
    # Same item: "while we obtained a growth of 2^{0.283D+0.491}". No range.
    "gauss_I_0.491": {"fit": "GaussSieve I = 2^{0.283D+0.491} (authors)",
                      "range": None, "page": "Sec 7.2.1 item 4 p.32",
                      "note": "not stated"},
    # Appendix A p.61: "we solved SVP on a random lattice of dimension
    # 40 <= D <= 71 using GaussSieve (without LSH/LSF)" (footnote 3 p.62:
    # 10 repeats for 40..70, 3 for 71). These are simulations compared with
    # the Sec 8.2 heuristics. The paper does not say the fits above were
    # obtained on these runs, so the rule does not use this range.
    "appendix_A_gauss_runs": {"fit": "GaussSieve numerical runs (context, "
                                     "not a fit)",
                              "range": (40, 71),
                              "page": "Appendix A p.61; footnote 3 p.62",
                              "note": "simulation range, not stated to be "
                                      "the range of any fit; not used by "
                                      "the label rule"},
}


def fits_used(sieve, gauss_fit="0.335"):
    """Keys of FIT_RANGES that a classical (or quantum) row uses."""
    if sieve == G.NV:
        return ["nv_S"]
    return ["gauss_L", f"gauss_I_{gauss_fit}"]


def inside_fit_ranges(sieve, D, gauss_fit="0.335", ranges=None):
    ranges = FIT_RANGES if ranges is None else ranges
    for key in fits_used(sieve, gauss_fit):
        r = ranges[key]["range"]
        if r is None or not (r[0] <= D <= r[1]):
            return False
    return True


def classical_label(sieve, D, base_label, gauss_fit="0.335", ranges=None):
    """Joao's rule. base_label is the label of the classical formula
    (doriguello.classical_time): sourced (as printed) or estimated (our
    NV multiplication count)."""
    if not inside_fit_ranges(sieve, D, gauss_fit, ranges):
        return "estimated (extrapolated fit)"
    return "sourced" if base_label == "sourced" else "estimated"


def _fit_range_text(sieve, gauss_fit="0.335"):
    parts = []
    for key in fits_used(sieve, gauss_fit):
        f = FIT_RANGES[key]
        r = f["range"]
        rng = f"{r[0]}..{r[1]}" if r else f["note"]
        parts.append(f"{f['fit']}: fit range {rng} ({PAPER} {f['page']})")
    return "; ".join(parts)


# ==========================================================================
# Formatting
# ==========================================================================

def _sci(x):
    return "" if x is None else f"{float(x):.6e}"


def _f4(x):
    return "" if x is None else f"{x:.4f}"


def _blank_row(**kw):
    row = {c: "" for c in COLUMNS}
    row.update({k: ("" if v is None else v) for k, v in kw.items()})
    return row


ARCH_EC = {G.BASELINE: K.EC_BASELINE, G.AV: K.EC_AV}

COST_KIND_PER_SEARCH = (
    "one Grover search on the max list, M=1; "
    "logical: logical_qubits, toffoli; "
    "physical: code_distance, physical_qubits, time_s (final time)")
COST_KIND_WHOLE = (
    "whole run, one SVP sieve in dimension D (not the BKZ loop); "
    "logical: logical_qubits (max over searches), toffoli (sum over all "
    "searches, linear value, not log2); "
    "physical: code_distance (max over search kinds), physical_qubits (max "
    "over searches), time_s (final time, sum over searches); "
    "classical: classical_time_s (one 6 GHz core, Table 5); "
    "net_bits = log2(classical_time_s / time_s), our derivation")

AV_NOTE = "AV architecture, lower bound on qubits"
NET_BITS_SRC = ("net_bits = log2(T_classical/T_quantum), our derivation, "
                "same plain sieve on one 6 GHz core, not the best "
                "classical sieve")


def _baseline_note(notes, complete, distances):
    """Physical-qubit note for baseline rows from the per-search notes of
    doriguello.physical()."""
    ds = ",".join(str(d) for d in sorted(set(distances)))
    if complete:
        return (f"baseline, complete: data + factories (footprint sourced "
                f"at d={ds}, {PAPER} p.37, p.39)")
    reasons = []
    for n in notes:
        if "Toffoli width" in n:
            r = ("baseline, lower bound: data qubits only; the paper "
                 "defines no Toffoli width without QRAM, so the factory "
                 "count is unknown")
        elif "footprint unknown" in n:
            r = (f"baseline, lower bound: factory footprint unknown at "
                 f"this d (d={ds}; sourced only at d=34, 29)")
        elif "does not meet" in n:
            r = ("baseline, lower bound: the sourced factory does not meet "
                 "the per-CCZ error 0.001/Toffoli (p.37)")
        else:
            continue
        if r not in reasons:
            reasons.append(r)
    return "; ".join(reasons)


# ==========================================================================
# Cached model calls
# ==========================================================================

@functools.lru_cache(maxsize=None)
def _whole(sieve, D, qram_mode, gauss_fit):
    return G.whole_run(sieve, D, qram_mode=qram_mode, gauss_fit=gauss_fit)


@functools.lru_cache(maxsize=None)
def _classical(sieve, D, nv_mult, gauss_fit):
    return G.classical_time(sieve, D, nv_mult=nv_mult, gauss_fit=gauss_fit)


def quantum_log2_time(w, arch, av_time="printed"):
    """log2 seconds, whole-run final time (doriguello.whole_run)."""
    if arch == G.BASELINE:
        return w["baseline_log2_final_time_s"]
    if av_time == "printed":
        return w["av_log2_final_time_s"]
    if av_time == "x1/4":
        return w["av_log2_final_time_quarter_s"]
    raise ValueError("av_time must be 'printed' or 'x1/4'")


def variants(sieve, arch):
    """Yield (variant string, nv_mult, gauss_fit, av_time). First is
    primary."""
    side = ([("nv_mult=ours", "ours", "0.335"),
             ("nv_mult=printed", "printed", "0.335")] if sieve == G.NV else
            [("gauss_fit=0.335", "ours", "0.335"),
             ("gauss_fit=0.491", "ours", "0.491")])
    avs = ["printed", "x1/4"] if arch == G.AV else [None]
    for v, nm, gf in side:
        for at in avs:
            s = v if at is None else f"{v};av_time={at}"
            yield s, nm, gf, (at or "printed")


GRID = [(s, q, a) for s in (G.NV, G.GAUSS)
        for q in (K.QRAM_PRICED, K.QRAM_UNIT)
        for a in (G.BASELINE, G.AV)]


# ==========================================================================
# Rows
# ==========================================================================

def _whole_fields(sieve, D, qram_mode, arch, nv_mult, gauss_fit, av_time):
    """Columns shared by crossover and ML-KEM rows at integer D."""
    w = _whole(sieve, D, qram_mode, gauss_fit)
    c = _classical(sieve, D, nv_mult, gauss_fit)
    lq = quantum_log2_time(w, arch, av_time)
    lc = c["log2_time_s"]
    if arch == G.AV:
        pq = w["av_phys_qubits"]
        note = AV_NOTE
    else:
        pq = w["baseline_phys_qubits"]
        srch = w["searches"].values()
        note = _baseline_note([s[G.BASELINE]["phys_qubits_note"]
                               for s in srch],
                              w["baseline_phys_qubits_complete"],
                              w["baseline_distances"].values())
    return {
        "logical_qubits": _sci(w["logical_qubits"]),
        "toffoli": _sci(2.0 ** w["log2_toffoli"]),
        "code_distance": max(w[f"{arch}_distances"].values()),
        "physical_qubits": _sci(pq),
        "physical_qubits_note": note,
        "net_bits": _f4(lc - lq),
        "time_s": _sci(2.0 ** lq),
        "log2_time_s": _f4(lq),
        "classical_time_s": _sci(2.0 ** lc),
        "log2_classical_time_s": _f4(lc),
        "classical_label": classical_label(sieve, D, c["label"], gauss_fit),
        "classical_source": f"{c['source']}; {_fit_range_text(sieve, gauss_fit)}",
        "cost_kind": COST_KIND_WHOLE,
        "qram_model": K.QRAM_MODEL_TEXT[qram_mode],
        "ec_model": ARCH_EC[arch],
        "label": "assumed",
        "source": (f"{w['source']}; {K.EC_SOURCE}; quantum uses "
                   f"{_fit_range_text(sieve, gauss_fit)}; {NET_BITS_SRC}"),
        "_log2_q": lq, "_log2_c": lc,
    }


def _strip(d):
    return {k: v for k, v in d.items() if not k.startswith("_")}


def per_search_rows():
    rows = []
    for sieve, qram, arch in GRID:
        if sieve == G.NV:
            ps = G.per_search(G.NV, 400, N=K.TABLE3_NV_S, M=1, loop=1,
                              qram_mode=qram)
            n_src = (f"N = |S| = 2.15e29 as used in Table 3 ({PAPER} p.38, "
                     f"sourced input, decision 1)")
        else:
            ps = G.per_search(G.GAUSS, 400, M=1, loop=1, qram_mode=qram)
            n_src = f"N = |L| formula, {K.GAUSS_SIZE_SOURCE}"
        ph = G.physical(ps, arch)
        if arch == G.AV:
            note = f"{AV_NOTE}; {ph['phys_qubits_note']}"
            times = [("av_time=printed", ph["final_time_s"]),
                     ("av_time=x1/4", ph["final_time_quarter_s"])]
        else:
            note = _baseline_note([ph["phys_qubits_note"]],
                                  ph["phys_qubits_complete"],
                                  [ph["distance"]])
            times = [("", ph["final_time_s"])]
        for variant, t in times:
            rows.append(_blank_row(
                row_kind="per_search_D400", sieve=sieve, loop=1,
                qram_mode=qram, architecture=arch, variant=variant, D=400,
                logical_qubits=_sci(ps["logical_qubits"]),
                toffoli=_sci(ps["toffoli"]),
                code_distance=ph["distance"],
                physical_qubits=_sci(ph["phys_qubits"]),
                physical_qubits_note=note,
                time_s=_sci(t), log2_time_s=_f4(math.log2(t)),
                cost_kind=COST_KIND_PER_SEARCH,
                qram_model=K.QRAM_MODEL_TEXT[qram],
                ec_model=ARCH_EC[arch],
                label=ps["label"],
                source=f"{ps['source']}; {ph['source']}; {n_src}"))
    # Sourced table rows, one per sieve and architecture.
    tabs = [(G.NV, K.TABLE3_NV, K.TABLE3_SOURCE),
            (G.GAUSS, K.TABLE4_GAUSS, K.TABLE4_SOURCE)]
    for sieve, t, src in tabs:
        for arch in (G.BASELINE, G.AV):
            if arch == G.BASELINE:
                d, pq, th = (t["baseline_distance"],
                             t["baseline_phys_qubits"],
                             t["baseline_final_time_h"])
                note = "baseline, complete: data + factories, as printed"
            else:
                d, pq, th = t["av_distance"], t["av_phys_qubits"], \
                    t["av_final_time_h"]
                note = f"{AV_NOTE}; as printed"
                if sieve == G.NV:
                    d = K.TABLE3_NV_AV_DISTANCE
                    pq = K.TABLE3_NV_AV_PHYS_QUBITS
                    note += ("; expected deviation: rule gives 33, sourced "
                             "value kept")
            ts = th * K.SECONDS_PER_HOUR
            rows.append(_blank_row(
                row_kind="per_search_D400", sieve=sieve, loop=1,
                qram_mode=K.QRAM_PRICED, architecture=arch,
                variant="table as printed", D=400,
                logical_qubits=_sci(t["logical_qubits"]),
                toffoli=_sci(t["toffoli"]), code_distance=d,
                physical_qubits=_sci(pq), physical_qubits_note=note,
                time_s=_sci(ts), log2_time_s=_f4(math.log2(ts)),
                cost_kind=COST_KIND_PER_SEARCH + "; final time from hours",
                qram_model=K.QRAM_MODEL_TEXT[K.QRAM_PRICED],
                ec_model=ARCH_EC[arch], label="sourced", source=src))
    return rows


def crossover(sieve, qram_mode, arch, nv_mult="ours", gauss_fit="0.335",
              av_time="printed", lo=SCAN_LO, hi=SCAN_HI):
    """Smallest integer D in [lo, hi] with T_quantum < T_classical (whole
    run, same sieve). Returns (D or None, note). Our derivation."""
    for D in range(lo, hi + 1):
        w = _whole(sieve, D, qram_mode, gauss_fit)
        lq = quantum_log2_time(w, arch, av_time)
        lc = _classical(sieve, D, nv_mult, gauss_fit)["log2_time_s"]
        if lq < lc:
            return D, ("quantum faster at lower bound of scan"
                       if D == lo else "")
    return None, f"no crossover in [{lo}, {hi}]"


def crossover_rows():
    rows = []
    for sieve, qram, arch in GRID:
        for variant, nm, gf, at in variants(sieve, arch):
            D, note = crossover(sieve, qram, arch, nm, gf, at)
            base = dict(row_kind="crossover", sieve=sieve,
                        loop="" if sieve == G.NV else "1+2",
                        qram_mode=qram, architecture=arch, variant=variant)
            if D is None:
                c = _classical(sieve, SCAN_LO, nm, gf)
                rows.append(_blank_row(
                    **base, physical_qubits_note=note,
                    classical_source=(f"{c['source']}; "
                                      f"{_fit_range_text(sieve, gf)}"),
                    cost_kind=COST_KIND_WHOLE,
                    qram_model=K.QRAM_MODEL_TEXT[qram],
                    ec_model=ARCH_EC[arch], label="assumed",
                    source=(f"{_whole(sieve, SCAN_LO, qram, gf)['source']}; "
                            f"crossover scan [{SCAN_LO}, {SCAN_HI}] our "
                            f"derivation; {NET_BITS_SRC}")))
                continue
            f = _strip(_whole_fields(sieve, D, qram, arch, nm, gf, at))
            if note:
                f["physical_qubits_note"] += f"; {note}"
            f["source"] += (f"; crossover = smallest integer D in "
                            f"[{SCAN_LO}, {SCAN_HI}] with T_quantum < "
                            f"T_classical, our derivation")
            rows.append(_blank_row(**base, D=D, **f))
    rows.append(_blank_row(
        row_kind="crossover", sieve="both", qram_mode=K.QRAM_PRICED,
        architecture=G.AV,
        cost_kind=("context: paper statement read off Fig 6, not a test; "
                   "includes classical hashing, which our rows do not"),
        qram_model=K.QRAM_MODEL_TEXT[K.QRAM_PRICED], ec_model=K.EC_AV,
        label="sourced",
        source=(f"{PAPER} Sec 8.2 p.43, Fig 6: 'most crossovers ... happen "
                f"after dimension 200, or dimension 300 for GaussSieve'; AV, "
                f"QRAM priced, classical hashing included; context, not a "
                f"test")))
    return rows


def read_mlkem_dims(cl_csv=DEFAULT_CL_CSV):
    """Unique (level, param_set, attack, d4f_edge, d) from the Part A CSV.
    Only d is used; no CL exponent is read."""
    with open(cl_csv, newline="") as fh:
        keys = {(r["level"], r["param_set"], r["attack"], r["d4f_edge"],
                 r["d"]) for r in csv.DictReader(fh)}
    return sorted(keys, key=lambda k: (int(k[0]), k[2], k[3]))


def mlkem_rows(cl_csv=DEFAULT_CL_CSV):
    rows = []
    for level, pset, attack, edge, d in read_mlkem_dims(cl_csv):
        D = round(float(d))     # assumed: the circuits need an integer D
        for sieve, qram, arch in GRID:
            for variant, nm, gf, at in variants(sieve, arch):
                f = _strip(_whole_fields(sieve, D, qram, arch, nm, gf, at))
                f["source"] += (f"; D = round(d) assumed (integer D needed); "
                                f"d = beta - d4f from "
                                f"results/quantum_ceiling_cl.csv (dimension "
                                f"only, no CL exponent)")
                rows.append(_blank_row(
                    row_kind="whole_run_mlkem", sieve=sieve,
                    loop="" if sieve == G.NV else "1+2", qram_mode=qram,
                    architecture=arch, variant=variant, level=level,
                    param_set=pset, attack=attack, d4f_edge=edge,
                    d_ceiling=d, D=D, **f))
    return rows


def build_rows(cl_csv=DEFAULT_CL_CSV):
    return per_search_rows() + crossover_rows() + mlkem_rows(cl_csv)


def write_csv(rows, out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT),
                    help="output CSV (default results/quantum_doriguello.csv)")
    ap.add_argument("--cl-csv", default=str(DEFAULT_CL_CSV),
                    help="Part A CSV, read for the dimension d only")
    a = ap.parse_args(argv)
    rows = build_rows(a.cl_csv)
    out = write_csv(rows, a.out)
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()

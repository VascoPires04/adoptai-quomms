"""Tests for the Part B runner (quantum/model/doriguello_run.py).

The runner tabulates the Doriguello et al. (2024/1692) plain-sieve model:
per search at D = 400, crossovers, and whole runs at the 12 ML-KEM sieving
dimensions. Net bits and crossovers are our derivation.
"""
import ast
import csv
import math
import re
from pathlib import Path

import pytest

from quantum.model import constants_doriguello as K
from quantum.model import doriguello as G
from quantum.model import doriguello_run as R

LABELS = {"sourced", "estimated", "assumed"}


@pytest.fixture(scope="module")
def rows():
    return R.build_rows()


def _kind(rows, kind):
    return [r for r in rows if r["row_kind"] == kind]


def _av_split(variant):
    """('nv_mult=ours', 'printed') from 'nv_mult=ours;av_time=printed'."""
    parts = variant.split(";")
    at = [p for p in parts if p.startswith("av_time=")]
    rest = ";".join(p for p in parts if not p.startswith("av_time="))
    return rest, (at[0].split("=", 1)[1] if at else None)


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------

def test_column_order(tmp_path):
    c = R.COLUMNS
    i = c.index("physical_qubits")
    assert c[i + 1] == "physical_qubits_note"
    assert c[i + 2] == "net_bits_vs_same_plain_sieve"
    assert "net_bits" not in c
    assert c.index("note") + 1 == c.index("label")
    assert c.index("label") + 1 == c.index("inputs")
    assert c.index("inputs") + 1 == c.index("source")
    assert c.index("D") + 1 == c.index("extrapolated")
    for col in ("core_svp_classical_log2_s_context", "core_svp_context_note"):
        assert col in c
    assert len(set(c)) == len(c)
    out = R.write_csv(R.build_rows(), tmp_path / "q.csv")
    with open(out, newline="") as fh:
        assert next(csv.reader(fh)) == c


def test_main_writes_only_to_out(tmp_path):
    target = R.DEFAULT_OUT
    existed = target.exists()
    out = tmp_path / "sub" / "q.csv"
    R.main(["--out", str(out)])
    assert out.exists()
    assert target.exists() == existed


def test_row_counts(rows):
    assert len(_kind(rows, "per_search_D400")) == 12 + 4
    # 2 sieves x 2 qram x (baseline 2 + AV 4 variants) + 1 context row
    assert len(_kind(rows, "crossover")) == 24 + 1
    assert len(_kind(rows, "whole_run_mlkem")) == 12 * 24


# --------------------------------------------------------------------------
# ML-KEM dimensions
# --------------------------------------------------------------------------

def test_mlkem_dims_read():
    dims = R.read_mlkem_dims()
    assert len(dims) == 12
    assert {k[0] for k in dims} == {"1", "3", "5"}
    assert {k[2] for k in dims} == {"primal", "dual"}
    assert {k[3] for k in dims} == {"none", "ducas18"}


def test_mlkem_D_is_round_d(rows):
    ml = _kind(rows, "whole_run_mlkem")
    for r in ml:
        assert r["D"] == round(float(r["d_ceiling"]))
    assert len({(r["level"], r["attack"], r["d4f_edge"]) for r in ml}) == 12
    # d4f none edge: d = beta exactly (406 / 626 / 878 primal).
    prim = {r["D"] for r in ml if r["attack"] == "primal"
            and r["d4f_edge"] == "none"}
    assert prim == {406, 626, 878}


# --------------------------------------------------------------------------
# Labels, sources, wording
# --------------------------------------------------------------------------

def test_labels_and_sources(rows):
    for r in rows:
        assert r["label"] in LABELS, r
        assert r["source"] and "2024/1692" in r["source"], r
        for v in r.values():
            assert "qram free" not in str(v).lower(), r
        if r["row_kind"] in ("crossover", "whole_run_mlkem") \
                and r["label"] == "estimated":
            assert "our derivation" in r["source"], r
            assert "whole run assumed" in r["inputs"], r
        if r["qram_mode"] == K.QRAM_UNIT and r["sieve"] != "both":
            assert r["qram_model"].startswith("QRAM access at unit cost")
            assert r["label"] == "estimated"
            assert G.UNIT_QRAM_ASSUMED in r["inputs"], r
            assert G.UNIT_QRAM_ASSUMED in r["source"], r


def test_logical_physical_separated(rows):
    for r in rows:
        if r["sieve"] == "both":
            continue
        assert "logical:" in r["cost_kind"] and "physical:" in r["cost_kind"]
        assert r["qram_model"] and r["ec_model"]
        assert r["physical_qubits_note"]


def test_physical_qubit_notes(rows):
    for r in _kind(rows, "whole_run_mlkem"):
        if r["architecture"] == G.AV:
            expect = R.AV_NOTE
            if r["qram_mode"] == K.QRAM_UNIT:
                expect += "; " + R.UNIT_QUBIT_NOTE
            assert r["physical_qubits_note"] == expect
        elif r["qram_mode"] == K.QRAM_UNIT:
            assert "no Toffoli width without QRAM" in r["physical_qubits_note"]
        else:
            # Factories are sourced only at d = 34 and 29.
            n = r["physical_qubits_note"]
            assert n.startswith("baseline, complete") or \
                n.startswith("baseline, lower bound")


# --------------------------------------------------------------------------
# Per search at D = 400
# --------------------------------------------------------------------------

def test_per_search_against_tables(rows):
    ps = _kind(rows, "per_search_D400")
    tab = {(r["sieve"], r["architecture"]): r for r in ps
           if r["label"] == "sourced"}
    assert len(tab) == 4
    nv_av = tab[(G.NV, G.AV)]
    assert nv_av["code_distance"] == K.TABLE3_NV_AV_DISTANCE == 34
    assert float(nv_av["physical_qubits"]) == K.TABLE3_NV_AV_PHYS_QUBITS
    assert "expected deviation: rule gives 33, sourced value kept" in \
        nv_av["physical_qubits_note"]
    for r in ps:
        if r["label"] == "sourced" or r["qram_mode"] != K.QRAM_PRICED:
            continue
        t = tab[(r["sieve"], r["architecture"])]
        assert r["label"] == "estimated"
        for col in ("toffoli", "logical_qubits", "time_s"):
            assert math.isclose(float(r[col]), float(t[col]), rel_tol=0.01)
        assert r["classical_time_s"] == ""
        assert r["net_bits_vs_same_plain_sieve"] == ""


# --------------------------------------------------------------------------
# Crossover
# --------------------------------------------------------------------------

def _q_c(sieve, D, qram, arch, nm, gf, at):
    w = G.whole_run(sieve, D, qram_mode=qram, gauss_fit=gf)
    q = R.quantum_log2_time(w, arch, at)
    c = G.classical_time(sieve, D, nv_mult=nm, gauss_fit=gf)["log2_time_s"]
    return q, c


def _params(r):
    rest, at = _av_split(r["variant"])
    key, val = rest.split("=", 1)
    nm = val if key == "nv_mult" else "ours"
    gf = val if key == "gauss_fit" else "0.335"
    return nm, gf, at or "printed"


def test_crossover_definition(rows):
    for r in _kind(rows, "crossover"):
        if r["sieve"] == "both":
            continue
        nm, gf, at = _params(r)
        args = (r["qram_mode"], r["architecture"], nm, gf, at)
        if r["D"] == "":
            assert r["physical_qubits_note"].startswith(
                "no crossover in [50, 1000]")
            for D in range(R.SCAN_LO, R.SCAN_HI + 1):
                q, c = _q_c(r["sieve"], D, *args)
                assert q >= c
            continue
        D = r["D"]
        q, c = _q_c(r["sieve"], D, *args)
        assert q < c
        assert math.isclose(float(r["net_bits_vs_same_plain_sieve"]), c - q,
                            abs_tol=1e-4)
        if D > R.SCAN_LO:
            q1, c1 = _q_c(r["sieve"], D - 1, *args)
            assert q1 >= c1
        else:
            assert "quantum faster at lower bound of scan" in \
                r["physical_qubits_note"]


def test_crossover_context_row(rows):
    ctx = [r for r in _kind(rows, "crossover") if r["sieve"] == "both"]
    assert len(ctx) == 1
    c = ctx[0]
    assert c["label"] == "sourced" and c["D"] == ""
    assert c["extrapolated"] == ""
    assert "Sec 8.2 p.43" in c["source"] and "not a test" in c["source"]
    assert R.CTX_QUOTE in c["source"]
    text = " ".join(str(v) for v in c.values())
    assert "unexplained" in c["note"]
    assert c["physical_qubits_note"] == ""
    assert "reaction limits, not final times" in c["note"]
    assert "with and without LSH/LSF" in c["note"]
    assert "hashing" not in text.lower()
    assert "read off" not in text


def test_context_row_ranges_match_crossovers(rows):
    """The D ranges quoted in the context note are the min and max of the
    primary-variant crossover rows (all QRAM modes and architectures)."""
    cx = [r for r in _kind(rows, "crossover") if r["sieve"] != "both"]
    note = [r for r in _kind(rows, "crossover")
            if r["sieve"] == "both"][0]["note"]
    for sieve, name in ((G.NV, "NV"), (G.GAUSS, "Gauss")):
        Ds = [r["D"] for r in cx if r["sieve"] == sieve
              and r["variant"] in R.PRIMARY_VARIANTS and r["D"] != ""]
        assert f"{name} D = {min(Ds)} to {max(Ds)}" in note


# --------------------------------------------------------------------------
# Net bits
# --------------------------------------------------------------------------

def test_net_bits_sample(rows):
    ml = _kind(rows, "whole_run_mlkem")
    r = next(x for x in ml if x["level"] == "1" and x["attack"] == "primal"
             and x["d4f_edge"] == "none" and x["sieve"] == G.GAUSS
             and x["qram_mode"] == K.QRAM_PRICED
             and x["architecture"] == G.AV
             and x["variant"] == "gauss_fit=0.335;av_time=printed")
    nb = float(r["net_bits_vs_same_plain_sieve"])
    assert math.isclose(nb, math.log2(float(r["classical_time_s"])
                                      / float(r["time_s"])), abs_tol=1e-4)
    assert math.isclose(nb, float(r["log2_classical_time_s"])
                        - float(r["log2_time_s"]), abs_tol=2e-4)
    q, c = _q_c(G.GAUSS, 406, K.QRAM_PRICED, G.AV, "ours", "0.335",
                "printed")
    assert math.isclose(nb, c - q, abs_tol=1e-4)


# --------------------------------------------------------------------------
# AV time variants (printed formula and x1/4 sensitivity, 2024/1692 p.37,
# p.39: the printed AV circuit times are 1/4 of the printed formula)
# --------------------------------------------------------------------------

def _pairs(rows):
    by = {}
    for r in rows:
        if r["architecture"] != G.AV or r["label"] == "sourced":
            continue
        rest, at = _av_split(r["variant"])
        k = (r["row_kind"], r["sieve"], r["qram_mode"], rest, r["level"],
             r["attack"], r["d4f_edge"])
        by.setdefault(k, {})[at] = r
    return by


def test_av_quarter_not_slower(rows):
    for k, p in _pairs(rows).items():
        if "printed" not in p:
            continue                     # crossover rows with D = ""
        a, b = p["printed"], p["x1/4"]
        if a["time_s"] == "":
            assert b["time_s"] == ""
            continue
        assert float(b["time_s"]) <= float(a["time_s"])


def test_av_quarter_changes_nothing(rows):
    """Joao asked whether the x1/4 AV circuit-time variant changes any
    crossover or ML-KEM net bits. Finding (this model, scan [50, 1000]):
    it changes none. Every AV whole run is reaction-limited, so the final
    time max(circuit, reaction limit) is the reaction limit in both
    variants. If this test fails, the factor 1/4 now matters: report it."""
    for k, p in _pairs(rows).items():
        if k[0] == "per_search_D400":
            continue
        a, b = p["printed"], p["x1/4"]
        assert a["D"] == b["D"], k
        assert a["net_bits_vs_same_plain_sieve"] == \
            b["net_bits_vs_same_plain_sieve"], k
        assert a["time_s"] == b["time_s"], k


# --------------------------------------------------------------------------
# Fit ranges and the classical label
# --------------------------------------------------------------------------

def test_fit_ranges_recorded():
    for key in ("nv_S", "gauss_L", "gauss_I_0.335", "gauss_I_0.491",
                "appendix_A_gauss_runs"):
        f = R.FIT_RANGES[key]
        assert "p." in f["page"]
        assert f["range"] is None or len(f["range"]) == 2
    assert R.FIT_RANGES["appendix_A_gauss_runs"]["range"] == (40, 71)
    for key in ("nv_S", "gauss_L", "gauss_I_0.335", "gauss_I_0.491"):
        assert R.FIT_RANGES[key]["note"] == "not stated"


def test_labels_only_three(rows):
    for r in rows:
        assert r["label"] in LABELS, r
        assert r["classical_label"] in LABELS | {""}, r
        for v in (r["label"], r["classical_label"]):
            assert "extrapolated" not in v


def test_classical_label_estimated(rows):
    for r in rows:
        if not r["classical_time_s"]:
            continue
        assert r["classical_label"] == "estimated"
        src = r["classical_source"]
        assert "Table 5 p.42 as printed" in src or "our count" in src
        assert "fit range" in src
        assert ("extrapolated fit" in src) == (int(r["D"]) > 71)


def test_extrapolated_column(rows):
    for r in rows:
        if r["D"] == "":
            assert r["extrapolated"] == ""
            continue
        assert r["extrapolated"] == ("yes" if int(r["D"]) > 71 else "no"), r
        assert ("extrapolated fit" in r["inputs"]) == (int(r["D"]) > 71), r
    # NV with the printed multiplication count crosses over at D = 70.
    assert any(r["extrapolated"] == "no" for r in rows)
    assert R.extrapolated(71) == "no" and R.extrapolated(72) == "yes"


def test_inputs_column(rows):
    for r in rows:
        assert r["inputs"], r
        assert any(lab in r["inputs"] for lab in LABELS), r
    for r in _kind(rows, "whole_run_mlkem"):
        assert "D = round(d) assumed" in r["inputs"]
        assert "whole run assumed" in r["inputs"]


def test_core_svp_context(rows):
    ml = _kind(rows, "whole_run_mlkem")
    want = 118 - math.log2(6e9)
    l1p = [r for r in ml if r["level"] == "1" and r["attack"] == "primal"]
    assert l1p
    for r in l1p:
        assert abs(float(r["core_svp_classical_log2_s_context"]) - want) \
            <= 1e-9
        assert r["core_svp_context_note"] == \
            R.core_svp_note(R.read_core_svp_commit())
    assert round(want, 2) == 85.52     # log2(6e9) = 32.4823
    core = R.read_core_svp()
    for r in ml:
        bits = core[(r["level"], r["attack"])]
        assert float(r["core_svp_classical_log2_s_context"]) == \
            pytest.approx(bits - math.log2(6e9), abs=1e-9)
    for r in rows:
        if r["row_kind"] != "whole_run_mlkem":
            assert r["core_svp_classical_log2_s_context"] == ""
            assert r["core_svp_context_note"] == ""


def test_unit_cost_notes(rows):
    for r in rows:
        if r["qram_mode"] == K.QRAM_UNIT:
            assert "excludes QRAM memory qubits" in r["physical_qubits_note"]
            assert "excludes QRAM memory qubits" in r["qram_model"]
    assert "excludes QRAM memory qubits" in K.QRAM_MODEL_TEXT[K.QRAM_UNIT]


FIVE_FILES = [Path(K.__file__), Path(G.__file__), Path(R.__file__),
              Path(__file__).with_name("test_doriguello.py"), Path(__file__)]


def test_no_local_references():
    bad = ["Ambig" + "uity", "docs/" + "context", "doriguello-" + "expressions"]
    for path in FIVE_FILES:
        text = path.read_text()
        for b in bad:
            assert b not in text, (path, b)


def test_sec83_pages():
    """Sec 8.3 zeroing text is on p.43; the D = 1000 terms 390 and 932 are
    on p.45 only (2024/1692)."""
    for path in FIVE_FILES:
        text = path.read_text()
        assert "p.44" + "-45" not in text, path
        assert not re.search(r"Sec 8\.3[^;\n]{0,40}p\.44", text), path
        assert not re.search(r"p\.44[^;\n]{0,80}zeroing", text), path
    assert "Sec 8.3 p.43" in K.QRAM_MODEL_TEXT[K.QRAM_UNIT]
    assert K.SEC83_SOURCE == "2024/1692 Sec 8.3 p.45"


# --------------------------------------------------------------------------
# No Chailloux-Loyer constants
# --------------------------------------------------------------------------

def _imports(path):
    tree = ast.parse(Path(path).read_text())
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            mod = n.module or ""
            for a in n.names:
                names.add(f"{mod}.{a.name}" if mod else a.name)
        elif isinstance(n, ast.Import):
            for a in n.names:
                names.add(a.name)
    return names


def test_no_cl_constants():
    for path in (R.__file__, G.__file__):
        for name in _imports(path):
            last = name.split(".")[-1]
            assert last not in ("constants", "ceiling_cl", "d4f"), name
            assert "ceiling_cl" not in name
    src = Path(R.__file__).read_text()
    # The Part A CSV is read for d only; no CL exponent column is used.
    for col in ("tau", "mu", "M_prime", "delta_ceiling_bits"):
        assert f'r["{col}"]' not in src and f"r['{col}']" not in src


# --------------------------------------------------------------------------
# Relabelling (model outputs are estimated; assumed only for inputs)
# --------------------------------------------------------------------------

def test_no_assumed_label_on_model_outputs(rows):
    for r in rows:
        assert r["label"] in LABELS, r
        if r["row_kind"] in ("whole_run_mlkem", "crossover"):
            assert r["label"] != "assumed", r
        if r["label"] == "sourced":
            assert r["variant"] == "table as printed" or r["sieve"] == "both"
        else:
            assert r["label"] == "estimated", r


def test_note_column(rows):
    c = R.COLUMNS
    assert c.index("note") + 1 == c.index("label")
    ctx = [r for r in rows if r["sieve"] == "both"]
    assert len(ctx) == 1
    assert "unexplained" in ctx[0]["note"]
    assert ctx[0]["physical_qubits_note"] == ""
    for r in rows:
        if r["sieve"] != "both":
            assert r["note"] == "", r
        assert "unexplained:" not in r["physical_qubits_note"], r


def test_no_fit_source_wording():
    for path in (K.__file__, G.__file__, R.__file__):
        text = Path(path).read_text()
        for bad in ("come from D", "fits come from", "taken from D",
                    "our count assumed"):
            assert bad not in text, (path, bad)


def test_core_svp_commit_from_csv(rows):
    with open(R.DEFAULT_CORE_SVP_CSV, newline="") as fh:
        commits = {r["tool_commit"] for r in csv.DictReader(fh)}
    assert len(commits) == 1
    short = next(iter(commits))[:7]
    assert R.read_core_svp_commit() == short
    for r in _kind(rows, "whole_run_mlkem"):
        assert f"security-estimates {short} " in r["core_svp_context_note"]
        assert f"security-estimates {short})" in r["inputs"]


def test_core_svp_commit_disagreement_fails(tmp_path):
    with open(R.DEFAULT_CORE_SVP_CSV, newline="") as fh:
        rd = csv.DictReader(fh)
        fields, data = rd.fieldnames, list(rd)
    data[-1]["tool_commit"] = "0" * 40
    bad = tmp_path / "core.csv"
    with open(bad, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(data)
    with pytest.raises(ValueError):
        R.read_core_svp_commit(bad)


def test_classical_source_fit_text_once(rows):
    for r in rows:
        src = r["classical_source"]
        if not src:
            continue
        assert src.count("no fit range stated") <= 1, r
        assert src.count(K.FIT_RANGE_TEXT) == 1, r
        assert src.count("the paper states no fit range") == 1, r

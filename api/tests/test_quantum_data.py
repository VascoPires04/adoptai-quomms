"""Tests for api/build_quantum_data.py (brief D2, docs/context/briefs-2026-12-02.md).

Published numbers checked (docs/context/key-numbers.md, M11; source-checker D1):
  ML-KEM-512, NV, plain, unit QRAM: 4.63e7 physical qubits, 84.4 s per iteration, log2 53.1.
  FrodoKEM-640, NV, plain, unit QRAM: 55,692,941 physical qubits, log2 62.19.
"""
import csv
import json
import math

import pytest

from api import build_quantum_data as bq

LABELS = {"measured", "sourced", "estimated", "assumed", "unknown"}


@pytest.fixture(scope="module")
def m11():
    return bq.build_m11()


@pytest.fixture(scope="module")
def m10():
    return bq.build_m10()


def csv_rows(rel):
    with open(bq.path(rel), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def expand_row(data, row):
    """Undo the encoding: constants, interned text, split inputs."""
    out = {}
    for c in data["columns"]:
        if c in data["constants"]:
            out[c] = data["constants"][c]
        elif c == "inputs":
            out[c] = bq.INPUTS_SEP.join(data["texts"]["inputs"][i] for i in row[c])
        elif c in data["encoding"]["interned"]:
            out[c] = data["texts"][c][row[c]]
        else:
            out[c] = row[c]
    return out


def same_cell(value, cell):
    if value is None:
        return cell == ""
    if isinstance(value, bool):
        return cell == str(value)
    if isinstance(value, (int, float)):
        return float(cell) == value
    return value == cell


def headline(data, param_set, sieve="NV", hashing="plain", qram="unit"):
    rows = [r for r in data["rows"] if r["param_set"] == param_set and r["sieve"] == sieve
            and r["hashing"] == hashing and r["qram_mode"] == qram and r["headline"] == "yes"]
    assert len(rows) == 1
    return rows[0]


# done means 1
def test_m11_counts(m11):
    assert m11["row_count"] == len(m11["rows"]) == 768
    assert m11["headline_count"] == sum(r["headline"] == "yes" for r in m11["rows"]) == 144


def test_m11_no_row_or_cell_lost(m11):
    raw = csv_rows(bq.M11_CSV)
    assert len(raw) == len(m11["rows"])
    for r_csv, r_json in zip(raw, m11["rows"]):
        full = expand_row(m11, r_json)
        assert list(full) == list(r_csv)
        for c, cell in r_csv.items():
            assert same_cell(full[c], cell), (r_csv["row_id"], c)


# done means 2
def test_mlkem512_published(m11):
    r = headline(m11, "ML-KEM-512")
    assert r["physical_qubits"] == 46286141
    assert float("%.3g" % r["physical_qubits"]) == 4.63e7
    assert round(r["physical_serial_runtime_anb_s_per_iteration"], 1) == 84.4
    assert round(r["log2_physical_serial_runtime_anb_s_per_search_scaled_lower_bound"], 1) == 53.1
    assert r["derived"]["qram_header"] == "QRAM: free"


# done means 3
def test_frodo640_published(m11):
    r = headline(m11, "FrodoKEM-640")
    assert r["physical_qubits"] == 55692941
    assert round(r["log2_physical_serial_runtime_anb_s_per_search_scaled_lower_bound"], 2) == 62.19


# done means 4 (decision 2026-12-02: "every priced headline row")
def test_priced_headline_unknown_with_reason(m11):
    priced = [r for r in m11["rows"] if r["qram_mode"] == "priced" and r["headline"] == "yes"]
    assert len(priced) == 72
    for r in priced:
        base = r["derived"]["cx_variants"]["base"]
        assert r["physical_qubits"] is None
        assert base["label"] == "unknown"
        assert base["unknown_reason"]
        assert r["derived"]["unknown_reason"] == base["unknown_reason"]


def test_priced_rows_with_values_are_lsf_sensitivity_only(m11):
    ok = [r for r in m11["rows"] if r["qram_mode"] == "priced" and r["physical_qubits"] is not None]
    assert len(ok) == 17
    assert {r["hashing"] for r in ok} == {"spherical_lsf"}
    assert {r["headline"] for r in ok} == {"no"}


def test_every_unknown_has_a_reason(m11):
    for r in m11["rows"]:
        for v in r["derived"]["cx_variants"].values():
            assert (v["status"] == "ok") == (v["unknown_reason"] is None)
            if v["unknown_reason"]:
                assert v["physical_qubits"] is None and v["label"] == "unknown"


# done means 5
def test_no_row_without_label(m11, m10):
    texts = m11["texts"]
    for r in m11["rows"]:
        for col in ("physical_label", "physical_scaled_label", "D_label", "list_label"):
            assert texts[col][r[col]].split(" ")[0].strip(",") in LABELS, (r["row_id"], col)
        for v in r["derived"]["cx_variants"].values():
            assert v["label"] in LABELS
    for col in ("beta_label", "logical_label", "logical_per_search_label"):
        assert m11["constants"][col] in LABELS
    for r in m10["rows"]:
        assert r["label"].split(" ")[0] in LABELS
        assert r["derived"]["physical_label"].split(",")[0] in LABELS


def test_rows_by_scheme(m11):
    by = {}
    for r in m11["rows"]:
        by[r["scheme"]] = by.get(r["scheme"], 0) + 1
    assert by == {"ML-KEM": 192, "Maul": 192, "AFS-MLKEM": 192, "FrodoKEM": 192}
    assert len({r["param_set"] for r in m11["rows"]}) == 12


def test_hashing_almost_unchanged(m11):
    h = m11["notes"]["hashing"]
    assert h["text"] == "almost unchanged (under 0.02 %)"
    assert all(s < bq.HASHING_TOLERANCE for s in h["max_relative_spread_unit_qram"].values())


def test_efrodo_note(m11):
    for r in m11["rows"]:
        note = r["derived"]["scheme_display_note"]
        assert (note == bq.EFRODO_NOTE) == (r["scheme"] == "FrodoKEM")
    assert bq.EFRODO_NOTE == "covers eFrodoKEM (lattice parameters; byte counts differ)"


def test_beta_inputs_kept(m11):
    assert len(m11["beta_inputs"]) == 12
    assert all(b["beta_dual"] is not None for b in m11["beta_inputs"])


def test_m10(m10):
    assert m10["row_count"] == len(m10["rows"]) == 9
    assert m10["provenance"]["status"] == "incomplete"
    assert m10["notes"]["label"] == "estimated, extrapolated from d <= 56, not evidence"
    raw = csv_rows(bq.M10_CSV)
    for r_csv, r in zip(raw, m10["rows"]):
        for c, cell in r_csv.items():
            assert same_cell(r[c], cell), c
    r = m10["rows"][0]
    assert (r["variant"], r["enumeration_fit"]) == ("ML-KEM-512", "ABLR21")
    # 10^25.8 years in seconds, log2
    want = math.log2(10 ** 25.8 * 3.156e7)
    assert r["derived"]["log2_runtime_s_per_search_no_depth"] == pytest.approx(want, abs=1e-9)
    assert r["derived"]["runtime_s_per_iteration"] == pytest.approx(r["runtime_hours_per_iteration"] * 3600)


def test_committed_json_is_fresh():
    assert bq.main(["--check"]) == 0


def test_json_is_strict():
    for rel in (bq.OUT_M11, bq.OUT_M10):
        with open(bq.path(rel), encoding="utf-8") as f:
            json.loads(f.read(), parse_constant=lambda s: pytest.fail("non-finite " + s))

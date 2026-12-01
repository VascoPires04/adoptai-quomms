"""Fast tests for estimator/frodo_merge.py (stdlib only, no Sage). Fixtures in tmp_path."""
import csv
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "estimator"))
import frodo_params as FP  # noqa: E402
import frodo_merge as FM  # noqa: E402


@pytest.fixture(autouse=True)
def core(monkeypatch):
    monkeypatch.setattr(FP, "CORE_SVP_BETA", {"FrodoKEM-640": (400, 405), "FrodoKEM-976": (600, 590),
                                              "FrodoKEM-1344": (800, 810)})
    monkeypatch.setattr(FP, "CORE_TOOL", "test tool")
    monkeypatch.setattr(FP, "CORE_TOOL_COMMIT", "abc")


def _le_row(cost_model="ADPS16"):
    r = {c: "" for c in FP.CSV_COLUMNS}
    r.update(tool="lattice-estimator", tool_commit="7d59f86", scheme="FrodoKEM-640",
             attack="usvp", cost_model=cost_model, label="estimated")
    return r


def _write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FP.CSV_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def _authors(path, shift=0.0):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FM.AUTHORS_COLUMNS)
        for (name, mkey, att), v in FP.TABLE6.items():
            w.writerow([name, mkey, att, v + shift, "$(409, 1500)$", "authors", "c"])


def test_expected_rows_constant():
    assert FM.EXPECTED_LE_ROWS == 162 == 3 * 1 * 6 * 9


def test_merge_writes_both_blocks(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    nc, nl, na = FM.merge(str(le), str(out), expected_rows=None)
    rows = list(csv.DictReader(open(out, newline="")))
    assert (nc, nl, na) == (27, 1, 0) and len(rows) == 28
    assert rows[-1]["tool"] == "lattice-estimator"
    assert {r["failure_label"] for r in rows} == {"sourced"}


def test_authors_rows_have_own_role(tmp_path):
    le, out, au = tmp_path / "le.csv", tmp_path / "out.csv", tmp_path / "au.csv"
    _write(le, [_le_row()])
    _authors(au)
    nc, nl, na = FM.merge(str(le), str(out), expected_rows=None, authors_path=str(au))
    assert na == 36
    rows = list(csv.DictReader(open(out, newline="")))
    a = [r for r in rows if r["role"] == FM.AUTHORS_ROLE]
    assert len(a) == 36
    assert {r["role"] for r in rows} == {"core_svp", "authors_reproduction", ""}
    assert all(r["role"] not in ("default", "band") for r in a)
    r0 = next(r for r in a if r["scheme"] == "FrodoKEM-640" and r["cost_model"] == "C-LSF-Sieve"
              and r["attack"] == "usvp")
    assert r0["log2_rop"] == "138.5" and r0["beta"] == "409" and r0["dim_d"] == "1500"
    assert "138.5" in r0["notes"] and "Table 6" in r0["notes"]


def test_authors_row_count_checked(tmp_path):
    au = tmp_path / "au.csv"
    _authors(au)
    with pytest.raises(ValueError, match="expected 35"):
        FM.authors_rows(str(au), expected_rows=35)


def test_tool_blocks_share_no_cost_model(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row(cost_model="Core-SVP classical")])
    with pytest.raises(ValueError, match="share cost models"):
        FM.merge(str(le), str(out), expected_rows=None)
    assert not out.exists()


def test_refuses_to_overwrite(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    out.write_text("keep me")
    with pytest.raises(FileExistsError):
        FM.merge(str(le), str(out), expected_rows=None)
    assert out.read_text() == "keep me"


def test_row_count_checked(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    with pytest.raises(ValueError, match="expected 162"):
        FM.merge(str(le), str(out))


def test_merge_without_core_tool_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(FP, "CORE_SVP_BETA", None)
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    with pytest.raises(RuntimeError, match="Evidence insufficient"):
        FM.merge(str(le), str(out), expected_rows=None)
    assert not out.exists()


def test_authors_quantum_modes_say_logical_cost():
    for k in ("q_rw", "q_grover"):
        t = FM.AUTHORS_MODE[k]
        assert "logical cost" in t and "QRAM access at unit cost" in t and "not physical cost" in t
    assert "not a quantum column" in FM.AUTHORS_MODE["q_rw"]
    assert "logical" not in FM.AUTHORS_MODE["c_lsf"]

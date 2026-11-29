"""Fast tests for estimator/afs_merge.py (stdlib only, no Sage)."""
import csv
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "estimator"))
import afs_params as AP  # noqa: E402
import afs_merge as AM  # noqa: E402


def _le_row(cost_model="ADPS16"):
    r = {c: "" for c in AP.CSV_COLUMNS}
    r.update(tool="lattice-estimator", tool_commit="7d59f86", scheme="AFS-MLKEM-1",
             attack="usvp", cost_model=cost_model, label="estimated")
    return r


def _write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=AP.CSV_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def test_merge_writes_both_blocks(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    nc, nl = AM.merge(str(le), str(out), expected_rows=None)
    rows = list(csv.DictReader(open(out, newline="")))
    assert (nc, nl) == (len(AP.core_svp_rows()), 1) and len(rows) == nc + 1
    assert rows[-1]["tool"] == "lattice-estimator"
    assert set(r["failure_label"] for r in rows) == {"sourced"}


def test_tool_blocks_share_no_cost_model(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row(cost_model=AP.core_svp_rows()[0]["cost_model"])])
    with pytest.raises(ValueError, match="share cost models"):
        AM.merge(str(le), str(out), expected_rows=None)
    assert not out.exists()


def test_refuses_to_overwrite(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    out.write_text("keep me")
    with pytest.raises(FileExistsError):
        AM.merge(str(le), str(out), expected_rows=None)
    assert out.read_text() == "keep me"


def test_row_count_checked(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    with pytest.raises(ValueError, match="expected 324"):
        AM.merge(str(le), str(out))

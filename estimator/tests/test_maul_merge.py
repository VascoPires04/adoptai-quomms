"""Fast tests for estimator/maul_merge.py (stdlib only, no Sage)."""
import csv
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "estimator"))
import maul_params as MP  # noqa: E402
import maul_merge as MM  # noqa: E402


def _le_row(cost_model="ADPS16"):
    r = {c: "" for c in MP.CSV_COLUMNS}
    r.update(tool="lattice-estimator", tool_commit="7d59f86", scheme="Maul512",
             attack="usvp", cost_model=cost_model, label="estimated")
    return r


def _write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MP.CSV_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def test_merge_writes_both_blocks(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    nc, nl = MM.merge(str(le), str(out))
    with open(out, newline="") as f:
        rows = list(csv.DictReader(f))
    assert (nc, nl) == (len(MP.core_svp_rows()), 1)
    assert len(rows) == nc + nl
    assert [r["tool"] for r in rows[:nc]] == [MP.core_svp_rows()[0]["tool"]] * nc
    assert rows[-1]["tool"] == "lattice-estimator"


def test_tool_blocks_share_no_cost_model(tmp_path):
    shared = MP.core_svp_rows()[0]["cost_model"]
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row(cost_model=shared)])
    with pytest.raises(ValueError, match="share cost models"):
        MM.merge(str(le), str(out))
    assert not out.exists()


def test_refuses_to_overwrite(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    out.write_text("keep me")
    with pytest.raises(FileExistsError):
        MM.merge(str(le), str(out))
    assert out.read_text() == "keep me"


def test_header_mismatch_rejected(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    le.write_text("tool,cost_model\nlattice-estimator,ADPS16\n")
    with pytest.raises(ValueError, match="header mismatch"):
        MM.merge(str(le), str(out))

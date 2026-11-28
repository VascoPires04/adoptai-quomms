"""Fast tests for estimator/afs_meta.py (stdlib only), on synthetic files in tmp_path.

  bash scripts/in-docker.sh python -m pytest estimator/tests/test_afs_meta.py -q
"""
import csv
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "estimator"))
import afs_params as AP  # noqa: E402
import afs_meta as AM  # noqa: E402

KW = dict(sage_run_commit="26b0313", run_start="2026-11-28T12:51:36Z",
          run_end="2026-11-28T13:03:54Z", exit_code=0, threads=1,
          core_svp_test_commit="abc1234", core_svp_test_date="2026-11-28")


def _rows_with_quoted():
    """One merged row per QUOTED key, with the quoted value in its field."""
    rows = {}
    for (block, scheme, model, attack, field), want in AM.QUOTED.items():
        key = (block, scheme, model, attack)
        r = rows.setdefault(key, {c: "" for c in AP.MERGED_COLUMNS})
        r.update(scheme=scheme, cost_model=model, attack=attack,
                 tool="lattice-estimator" if block == "le" else AP.CORE_TOOL,
                 noise_role="assumed_default" if block == "le" else "")
        r[field] = want
    return list(rows.values())


def _write(tmp_path, rows, prov=None):
    p = tmp_path / "prov.json"
    p.write_text(json.dumps(prov or {"label": "estimated",
                                     "lattice_estimator_commit": "7d59f86",
                                     "security_estimates_commit": AP.SECURITY_ESTIMATES_COMMIT}))
    m = tmp_path / "merged.csv"
    with open(m, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=AP.MERGED_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return p, m, tmp_path / "out.meta.json"


def test_meta_fields_and_description(tmp_path):
    prov, merged, out = _write(tmp_path, _rows_with_quoted())
    meta = AM.make_meta(str(prov), str(merged), str(out), **KW)
    assert meta["run_seconds"] == 738 and meta["threads"] == 1 and meta["exit_code"] == 0
    assert meta["core_svp_test"] == list(AM.CORE_SVP_TESTS) and len(AM.CORE_SVP_TESTS) == 3
    d = meta["description"]
    assert "Table 2, p.25" in d and "112/102, 179/162, 243/220" in d
    assert "Maul" not in d.replace("as Maul", "").replace("Maul at level 5", "")
    assert "DiscreteGaussian" not in d  # the Maul noise-shape text does not apply to AFS
    assert "QRAM access at unit cost" in d and "not physical cost" in d
    assert json.loads(out.read_text())["description"] == d


def test_meta_refuses_overwrite(tmp_path):
    prov, merged, out = _write(tmp_path, _rows_with_quoted())
    AM.make_meta(str(prov), str(merged), str(out), **KW)
    with pytest.raises(FileExistsError):
        AM.make_meta(str(prov), str(merged), str(out), **KW)


def test_meta_refuses_wrong_quoted_number(tmp_path):
    rows = _rows_with_quoted()
    for r in rows:
        if r["scheme"] == "AFS-MLKEM-5" and r["attack"] == "default_min":
            r["log2_rop"] = "231.8"
    prov, merged, out = _write(tmp_path, rows)
    with pytest.raises(ValueError, match="quoted number differs"):
        AM.make_meta(str(prov), str(merged), str(out), **KW)
    assert not out.exists()


def test_meta_refuses_missing_fields_and_wrong_tool_commit(tmp_path):
    prov, merged, out = _write(tmp_path, _rows_with_quoted())
    with pytest.raises(ValueError, match="core_svp_test_commit"):
        AM.make_meta(str(prov), str(merged), str(out), **{**KW, "core_svp_test_commit": ""})
    prov2, _, _ = _write(tmp_path, _rows_with_quoted(),
                         prov={"lattice_estimator_commit": "7d59f86", "security_estimates_commit": "x"})
    with pytest.raises(ValueError, match="security_estimates_commit"):
        AM.make_meta(str(prov2), str(merged), str(out), **KW)

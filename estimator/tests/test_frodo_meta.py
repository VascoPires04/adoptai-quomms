"""Fast tests for estimator/frodo_meta.py (stdlib only), on synthetic files in tmp_path."""
import csv
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "estimator"))
import frodo_params as FP  # noqa: E402
import frodo_merge as FM  # noqa: E402
import frodo_meta as FMETA  # noqa: E402

KW = dict(sage_run_commit="abc1234", run_start="2026-12-01T10:00:00Z", run_end="2026-12-01T10:10:00Z",
          exit_code=0, threads=1, core_svp_test_commit="def5678", core_svp_test_date="2026-12-01",
          authors_run_date="2026-12-01", authors_command="docker run ... -v le:/le:ro ...")
KW_NOAUTH = {k: v for k, v in KW.items() if k not in ("authors_run_date", "authors_command")}


@pytest.fixture(autouse=True)
def core(monkeypatch):
    monkeypatch.setattr(FP, "CORE_TOOL", "test tool")


def _prov(**over):
    d = {"label": "estimated", "repo_dirty": False, "lattice_estimator_commit": "7d59f866655362ea",
         "security_estimates_commit": FP.SECURITY_ESTIMATES_COMMIT}
    d.update(over)
    return d


def _rows(shift=0.0, authors=True):
    rows = []
    if authors:
        for (name, mkey, att), v in FP.TABLE6.items():
            r = {c: "" for c in FP.MERGED_COLUMNS}
            r.update(scheme=name, role=FM.AUTHORS_ROLE, attack=att,
                     cost_model=FM.AUTHORS_COST_MODEL[mkey], log2_rop=str(v + shift))
            rows.append(r)
    else:
        r = {c: "" for c in FP.MERGED_COLUMNS}
        r.update(scheme="FrodoKEM-640", role="default", cost_model="ADPS16")
        rows.append(r)
    return rows


def _write(tmp_path, rows, prov=None, header=None):
    p = tmp_path / "prov.json"
    p.write_text(json.dumps(prov or _prov()))
    m = tmp_path / "merged.csv"
    with open(m, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header or FP.MERGED_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return str(p), str(m), str(tmp_path / "out.meta.json")


def test_meta_fields_and_description(tmp_path):
    p, m, o = _write(tmp_path, _rows())
    meta = FMETA.make_meta(p, m, o, **KW)
    assert meta["run_seconds"] == 600 and meta["core_svp_tool"] == "test tool"
    assert meta["pqcrypto_lweke_commit"] == FP.PQCRYPTO_LWEKE_COMMIT
    assert meta["paper_lattice_estimator_commit"].startswith("5ba00f5")
    d = meta["description"]
    assert "5ba00f5" in d and "7d59f86" in d and "e1edeb3" in d
    assert "approximated by" in d or "DiscreteGaussian(sigma)" in d
    assert "m = n + 8" in d and "Table 4, p.20" in d
    assert "Q-RW is never in the quantum column" in d
    assert "QRAM access at unit cost" in d and "not physical cost" in d
    assert "reproduce Table 6 primal uSVP C-LSF and Q-Grover within 1 bit (largest deviation 0.00" in d
    assert meta["authors_command"].startswith("docker run") and "/le:ro" in d
    assert "Decision (João, 2026-11-30)" in d and "no published-number test" in d
    assert json.loads(open(o).read())["description"] == d


def test_meta_records_failed_reproduction(tmp_path):
    p, m, o = _write(tmp_path, _rows(shift=1.5))
    d = FMETA.make_meta(p, m, o, **KW)["description"]
    assert "do NOT reproduce" in d and "Evidence insufficient" in d


def test_meta_half_bit_off_still_reproduces_within_one_bit(tmp_path):
    p, m, o = _write(tmp_path, _rows(shift=0.5))
    d = FMETA.make_meta(p, m, o, **KW)["description"]
    assert "within 1 bit (largest deviation 0.50" in d and "all 36 cells 0.50" in d


def test_meta_requires_authors_command_when_authors_rows(tmp_path):
    p, m, o = _write(tmp_path, _rows())
    with pytest.raises(ValueError, match="authors_command"):
        FMETA.make_meta(p, m, o, **{**KW, "authors_command": ""})


def test_core_gap_text(tmp_path):
    rows = _rows(authors=False)
    for name in FP.FRODO:
        for model, v in (("Core-SVP classical", 137), ("Core-SVP quantum", 124)):
            r = {c: "" for c in FP.MERGED_COLUMNS}
            r.update(scheme=name, role="core_svp", attack="primal", cost_model=model, log2_rop=str(v))
            rows.append(r)
    p, m, o = _write(tmp_path, rows)
    meta = FMETA.make_meta(p, m, o, **KW_NOAUTH)
    g = meta["core_svp_gap_to_table6"]["FrodoKEM-640"]
    assert g == {"ours_c": 137, "table6_c_lsf": 138.5, "ours_q": 124, "table6_q_grover": 126.5}
    assert "FrodoKEM-640: classical 137 vs 138.5 (-1.5), quantum 124 vs 126.5 (-2.5)" in meta["description"]


def test_core_min_gap_uses_table6_minimum(tmp_path):
    rows = _rows(authors=False)
    for name in FP.FRODO:
        for model, v in (("Core-SVP classical", 270), ("Core-SVP quantum", 245)):
            r = {c: "" for c in FP.MERGED_COLUMNS}
            r.update(scheme=name, role="core_svp", attack="min_of_two", cost_model=model, log2_rop=str(v))
            rows.append(r)
    p, m, o = _write(tmp_path, rows)
    meta = FMETA.make_meta(p, m, o, **KW_NOAUTH)
    # Frodo-1344: Table 6 minimum is the dual-sieve-FFT, 254.8 (C-LSF) and 233.3 (Q-Grover), p.25.
    assert meta["core_svp_min_gap_to_table6_min"]["FrodoKEM-1344"] == {
        "ours_c": 270, "table6_min_c_lsf": 254.8, "ours_q": 245, "table6_min_q_grover": 233.3}
    assert "FrodoKEM-1344: classical 270 vs 254.8 (+15.2), quantum 245 vs 233.3 (+11.7)" in meta["description"]
    assert "dual-sieve-FFT" in meta["description"]


def test_slow_test_command_is_complete():
    assert FMETA.SLOW_TEST_CMD.startswith("bash scripts/in-docker.sh -d frodo_slow")
    assert "..." not in FMETA.SLOW_TEST_CMD


def test_meta_without_authors_rows(tmp_path):
    p, m, o = _write(tmp_path, _rows(authors=False))
    d = FMETA.make_meta(p, m, o, **KW_NOAUTH)["description"]
    assert "no reproduction rows" in d


def test_meta_refuses_overwrite(tmp_path):
    p, m, o = _write(tmp_path, _rows())
    FMETA.make_meta(p, m, o, **KW)
    with pytest.raises(FileExistsError):
        FMETA.make_meta(p, m, o, **KW)


def test_meta_refuses_dirty_repo(tmp_path):
    p, m, o = _write(tmp_path, _rows(), prov=_prov(repo_dirty=True))
    with pytest.raises(ValueError, match="repo_dirty"):
        FMETA.make_meta(p, m, o, **KW)
    assert not os.path.exists(o)


def test_meta_refuses_unset_core_tool(tmp_path, monkeypatch):
    monkeypatch.setattr(FP, "CORE_TOOL", None)
    p, m, o = _write(tmp_path, _rows())
    with pytest.raises(ValueError, match="CORE_TOOL"):
        FMETA.make_meta(p, m, o, **KW)


def test_meta_refuses_wrong_commits_and_missing_fields(tmp_path):
    p, m, o = _write(tmp_path, _rows(), prov=_prov(lattice_estimator_commit="5ba00f5"))
    with pytest.raises(ValueError, match="lattice_estimator_commit"):
        FMETA.make_meta(p, m, o, **KW)
    p, m, o = _write(tmp_path, _rows(), prov=_prov(security_estimates_commit="x"))
    with pytest.raises(ValueError, match="security_estimates_commit"):
        FMETA.make_meta(p, m, o, **KW)
    p, m, o = _write(tmp_path, _rows())
    with pytest.raises(ValueError, match="core_svp_test_commit"):
        FMETA.make_meta(p, m, o, **{**KW, "core_svp_test_commit": ""})


def test_meta_refuses_wrong_header(tmp_path):
    p, m, o = _write(tmp_path, [], header=FP.CSV_COLUMNS)
    with pytest.raises(ValueError, match="header"):
        FMETA.make_meta(p, m, o, **KW)

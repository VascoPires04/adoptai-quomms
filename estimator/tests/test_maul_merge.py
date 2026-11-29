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
import maul_meta as MT  # noqa: E402
import json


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
    nc, nl = MM.merge(str(le), str(out), expected_rows=None)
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
        MM.merge(str(le), str(out), expected_rows=None)
    assert not out.exists()


def test_refuses_to_overwrite(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    out.write_text("keep me")
    with pytest.raises(FileExistsError):
        MM.merge(str(le), str(out), expected_rows=None)
    assert out.read_text() == "keep me"


def test_header_mismatch_rejected(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    le.write_text("tool,cost_model\nlattice-estimator,ADPS16\n")
    with pytest.raises(ValueError, match="header mismatch"):
        MM.merge(str(le), str(out), expected_rows=None)


def test_raw_file_row_count_checked_and_not_modified(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    before = le.read_bytes()
    with pytest.raises(ValueError, match="expected 324"):
        MM.merge(str(le), str(out))  # default expects 324 rows
    MM.merge(str(le), str(out), expected_rows=None)
    assert le.read_bytes() == before


def test_new_columns_in_header_and_rows():
    assert {"failure_log2", "failure_source"} <= set(MP.CSV_COLUMNS)
    for r in MP.core_svp_rows():
        assert r["failure_log2"] == MP.MAUL[r["scheme"]]["failure_log2"]
        assert r["failure_source"] == MP.FAILURE_SOURCE
        assert r["instance"] == MP.INSTANCE_TEXT and MP.INSTANCE_TEXT.endswith(MP.INSTANCE_CAVEAT)
        assert r["noise_label"] == "assumed"


def test_merged_header_and_failure_label(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    _write(le, [_le_row()])
    MM.merge(str(le), str(out), expected_rows=None)
    with open(out, newline="") as f:
        r = csv.DictReader(f)
        rows = list(r)
    assert r.fieldnames == MP.MERGED_COLUMNS
    assert len(MP.CSV_COLUMNS) == 27 and len(MP.MERGED_COLUMNS) == 28
    i = MP.MERGED_COLUMNS.index("failure_label")
    assert MP.MERGED_COLUMNS[i - 1] == "failure_source"
    assert [c for c in MP.MERGED_COLUMNS if c != "failure_label"] == MP.CSV_COLUMNS
    assert {x["failure_label"] for x in rows} == {"sourced"}  # both blocks


def test_merged_le_rows_equal_raw_rows(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    raw = [_le_row(), _le_row("MATZOV")]
    raw[1]["log2_rop"] = "121.9"
    _write(le, raw)
    MM.merge(str(le), str(out), expected_rows=None)
    with open(out, newline="") as f:
        rows = list(csv.DictReader(f))
    nc = len(MP.core_svp_rows())
    for a, b in zip(raw, rows[nc:]):
        assert [a[c] for c in MP.CSV_COLUMNS] == [b[c] for c in MP.CSV_COLUMNS]
    assert len(rows[nc:]) == len(raw)


def test_merged_header_is_not_accepted_as_raw(tmp_path):
    le, out = tmp_path / "le.csv", tmp_path / "out.csv"
    with open(le, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MP.MERGED_COLUMNS)
        w.writeheader()
    with pytest.raises(ValueError, match="header mismatch"):
        MM.merge(str(le), str(out), expected_rows=None)


def test_constants_per_block():
    core = MP.core_svp_rows()
    modes = {r["cost_model"]: r["cost_model_mode"] for r in core}
    assert "0.2925" in modes["Core-SVP classical"] and "log2 sqrt(3/2)" in modes["Core-SVP classical"]
    assert "0.2653" in modes["Core-SVP quantum"] and "log2 sqrt(13/9)" in modes["Core-SVP quantum"]
    assert "0.2075" in modes["Core-SVP paranoid"] and "log2 sqrt(4/3)" in modes["Core-SVP paranoid"]
    assert "0.292\u00b7" in MP.LE_MODE_CLASSICAL and "0.265\u00b7" in MP.LE_MODE_QUANTUM
    assert MP.LE_MODE_CLASSICAL != MP.CORE_MODE_CLASSICAL and MP.LE_MODE_QUANTUM != MP.CORE_MODE_QUANTUM
    assert "QRAM access at unit cost, no error correction, not physical cost" in MP.CORE_MODE_QUANTUM
    assert "QRAM access at unit cost, no error correction, not physical cost" in MP.LE_MODE_QUANTUM


def _noise_rows(change_default_min=False):
    rows = []
    for role, bits in (("assumed_default", "100.0"), ("assumed_alt", "100.0")):
        for attack, b in (("usvp", bits), ("bkw", "150.0" if role == "assumed_default" else "151.0"),
                          ("default_min", "99.0" if not (change_default_min and role == "assumed_alt") else "98.0")):
            r = _le_row()
            r.update(noise_role=role, attack=attack, log2_rop=b)
            rows.append(r)
    return rows


def test_noise_shape_result_is_computed():
    t = MM.noise_shape_result(_noise_rows())
    assert "default_min is unchanged" in t and "bkw (1 pairs)" in t and "usvp" not in t.split("change:")[1]
    t2 = MM.noise_shape_result(_noise_rows(change_default_min=True))
    assert "default_min CHANGES" in t2 and "default_min (1 pairs)" in t2
    assert not hasattr(MP, "NOISE_SHAPE_RESULT")


def test_noise_shape_result_on_real_raw_file():
    raw = os.path.join(ROOT, "results", "maul_security.sage_stdout.csv")
    if not os.path.exists(raw):
        pytest.skip("raw file absent")
    t = MM.noise_shape_result(MM.read_le_rows(raw))
    assert "default_min is unchanged" in t
    assert "bdd_mitm_hybrid (16 pairs)" in t and "bkw (12 pairs)" in t


KW = dict(sage_run_commit="e2f4b5e", run_start="2026-11-27T12:01:31Z", run_end="2026-11-27T12:19:18Z",
          exit_code=0, threads=1, core_svp_test_commit="abc1234", core_svp_test_date="2026-11-28",
          check_numbers=False)  # synthetic rows: the quoted-number check is tested separately


def _meta_inputs(tmp_path):
    prov, merged = tmp_path / "p.json", tmp_path / "merged.csv"
    prov.write_text(json.dumps({"label": "estimated", "description": "x", "repo_commit": "abc",
                                "lattice_estimator_commit": "7d59f866655362ea8eab803dbc833710c2bc362a",
                                "dake_estimator_commit": MP.DAKE_ESTIMATOR_COMMIT}))
    le = tmp_path / "le.csv"
    _write(le, _noise_rows())
    MM.merge(str(le), str(merged), expected_rows=None)
    return prov, merged


def test_meta_helper(tmp_path):
    prov, merged = _meta_inputs(tmp_path)
    out = tmp_path / "m.json"
    meta = MT.make_meta(str(prov), str(merged), str(out), **KW)
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got == meta and got["sage_run_commit"] == "e2f4b5e" and got["label"] == "estimated"
    assert (got["threads"], got["run_seconds"], got["exit_code"]) == (1, 1067, 0)
    assert got["run_start"] == KW["run_start"] and got["run_end"] == KW["run_end"]
    assert got["core_svp_test_commit"] == "abc1234" and got["core_svp_test_date"] == "2026-11-28"
    d = got["description"]
    for s in (MP.INSTANCE_TEXT, MP.LE_MODE_QUANTUM, MP.CORE_MODE_QUANTUM, MP.DAKE_ESTIMATOR_COMMIT,
              "7d59f866655362ea8eab803dbc833710c2bc362a", "known issue 25".capitalize(), "no dual_hybrid",
              "214.1", MP.SCOPE_TEXT, "different constants", "1-bit", "reduction.py lines 668-672",
              "test_maul_py_primal_and_dual_beta", "abc1234", "2026-11-28", MM.noise_shape_result(
                  list(csv.DictReader(open(merged, newline="")))), "failure_label sourced"):
        assert s in d, s
    assert d.count("Kyber cost model excluded:") == 1
    assert "7d59f86 " not in d  # commit comes from prov.json, not a literal
    # Round 3 finding 1: both slow tests named, betas and bits confirmed.
    assert got["core_svp_test"] == list(MT.CORE_SVP_TESTS) and len(got["core_svp_test"]) == 2
    assert "test_maul_py_core_svp_bits_match_core_svp_rows" in d and "Betas and bits confirmed" in d
    # Round 3 finding 2: full commands, no placeholders, slow-test command included.
    for s in ("<args>", "<commit>", "<YYYY", " x > prov.json"):
        assert s not in d, s
    for s in ("--sage-run-commit e2f4b5e", "--run-start 2026-11-27T12:01:31Z", "--threads 1",
              "--core-svp-test-commit abc1234", "--core-svp-test-date 2026-11-28", "MAUL_SLOW=1",
              f'provenance.sh estimated "{MT.PROV_DESC}"'):
        assert s in d, s
    # Round 3 finding 4: the plain dual is above Core-SVP; the drop is dual_hybrid alone.
    assert "232.4" in d and "above Core-SVP 224" in d and "dual_hybrid alone" in d
    with pytest.raises(FileExistsError):
        MT.make_meta(str(prov), str(merged), str(out), **KW)


def test_check_quoted_on_real_merged_file():
    # Round 3 finding 3: every number quoted in the description matches the real merged rows.
    merged = os.path.join(ROOT, "results", "maul_security.csv")
    if not os.path.exists(merged):
        pytest.skip("merged result absent")
    with open(merged, newline="", encoding="utf-8") as f:
        MT.check_quoted(list(csv.DictReader(f)))


def test_check_quoted_fails_on_changed_number():
    merged = os.path.join(ROOT, "results", "maul_security.csv")
    if not os.path.exists(merged):
        pytest.skip("merged result absent")
    with open(merged, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if (r["tool"] == "lattice-estimator" and r["scheme"] == "Maul1024" and r["cost_model"] == "ADPS16"
                and r["attack"] == "default_min" and r["noise_role"] == "assumed_default"):
            r["log2_rop"] = "214.2"
    with pytest.raises(ValueError, match="quoted number differs"):
        MT.check_quoted(rows)


def test_meta_checks_numbers_by_default(tmp_path):
    # Synthetic rows do not contain the quoted numbers, so the default (checked) path refuses.
    prov, merged = _meta_inputs(tmp_path)
    out = tmp_path / "m.json"
    kw = {k: v for k, v in KW.items() if k != "check_numbers"}
    with pytest.raises(ValueError, match="quoted number"):
        MT.make_meta(str(prov), str(merged), str(out), **kw)
    assert not out.exists()


@pytest.mark.parametrize("missing", ["core_svp_test_commit", "core_svp_test_date", "sage_run_commit", "run_start"])
def test_meta_refuses_without_required_fields(tmp_path, missing):
    prov, merged = _meta_inputs(tmp_path)
    out = tmp_path / "m.json"
    kw = dict(KW, **{missing: ""})
    with pytest.raises(ValueError, match=missing):
        MT.make_meta(str(prov), str(merged), str(out), **kw)
    assert not out.exists()
    kw = {k: v for k, v in KW.items() if k != missing}
    with pytest.raises(TypeError):
        MT.make_meta(str(prov), str(merged), str(out), **kw)


def test_meta_cli_requires_test_args(tmp_path):
    prov, merged = _meta_inputs(tmp_path)
    with pytest.raises(SystemExit):
        MT.main([str(prov), str(merged), str(tmp_path / "m.json"), "--sage-run-commit", "e2f4b5e",
                 "--run-start", KW["run_start"], "--run-end", KW["run_end"], "--exit-code", "0",
                 "--threads", "1"])


def test_meta_lattice_commit_from_prov(tmp_path):
    prov, merged = _meta_inputs(tmp_path)
    d = json.loads(prov.read_text())
    d["lattice_estimator_commit"] = "missing"
    prov.write_text(json.dumps(d))
    with pytest.raises(ValueError, match="lattice_estimator_commit"):
        MT.make_meta(str(prov), str(merged), str(tmp_path / "m.json"), **KW)

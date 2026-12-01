"""Tests for integrate/join_security.py. Stdlib only, brief J1 tests 1 to 6.

The AFS input defaults to results/afs_security.csv. Set QUOMMS_AFS_CSV to point to another file
(phase 1 used a scratchpad copy). If no AFS file exists, the AFS tests skip.
Noise labels of AFS are not tested (they differ between the old and the new run).

Host run (no pytest installed):
    python3 -c "import integrate.tests.test_join as m; [getattr(m, n)() for n in dir(m) if n.startswith('test_')]"
"""
import os

from integrate import join_security as J

AFS = os.environ.get("QUOMMS_AFS_CSV") or J.DEFAULTS["afs"]
_HAVE_AFS = os.path.exists(AFS)
# FrodoKEM security (brief F1). Until results/frodo_security.csv exists (phase 2), these tests
# skip. The FrodoKEM join logic is tested on a fixture in test_join_frodo.py.
_HAVE_FRODO = os.path.exists(J.DEFAULTS["frodo"])
_HAVE_LINK = os.path.exists(J.DEFAULTS["link"])
# 30 older headline rows + 12 FrodoKEM rows (FRODO-AKE, FRODO-UAKE, mixed and salted, 3 levels).
N_HEAD = 42
_STATE = {}


def _skip(reason):
    try:
        import pytest
    except ImportError:
        raise RuntimeError("SKIP: " + reason)
    pytest.skip(reason)


def _load():
    if not _STATE:
        if not _HAVE_AFS:
            _skip("no AFS CSV: results/afs_security.csv missing and QUOMMS_AFS_CSV unset")
        if not _HAVE_FRODO:
            _skip("no results/frodo_security.csv (brief F1 phase 2 builds it)")
        if not _HAVE_LINK:
            _skip("no results/link_model.csv: rebuild with python3 link/run.py results/link_model.csv")
        link, tables = J.load_all({"afs": AFS})
        fields, rows = J.join(link, tables)
        _STATE.update(link=link, tables=tables, fields=fields, rows=rows, head=J.headline(rows))
    return _STATE


def row(rows, **kw):
    m = [r for r in rows if all(r[k] == v for k, v in kw.items())]
    assert len(m) == 1, (kw, len(m))
    return m[0]


def test_published_numbers_come_through():
    t = _load()["tables"]
    assert t["ML-KEM"]["1"]["c_primal"] == "118"          # Kyber spec, security-estimates 75c2694
    assert [t["AFS-MLKEM"][l]["c_primal"] for l in "135"] == ["112", "179", "243"]  # AFS Table 2 p.25
    assert t["Maul"]["1"]["c_dual"] == "98"                # DAKE Table 5 p.20, beta 337
    rows = _load()["head"]
    assert row(rows, protocol="MLKEM-AKE", level="1", auth="mutual", setting="post-id")["core_svp_c_primal"] == "118"
    assert row(rows, protocol="pMAKE", params="AFS-MLKEM", level="3", auth="mutual", setting="post-id")["core_svp_c_primal"] == "179"
    assert row(rows, protocol="DAKE", level="1", auth="mutual", setting="predistributed", variant="base")["core_svp_c_dual"] == "98"


def test_dake_binds_on_maul():
    rows = _load()["rows"]
    d = [r for r in rows if r["protocol"] == "DAKE"]
    assert d
    assert {r["sec_binding"] for r in d} == {"Maul"}
    for lvl in "135":
        t = _load()["tables"]
        assert float(t["Maul"][lvl]["c"]) < float(t["ML-KEM"][lvl]["c"])


def test_headline_pmake_l3_mlkem_params():
    r = row(_load()["head"], protocol="pMAKE", params="ML-KEM", level="3", auth="mutual", setting="post-id")
    assert abs(float(r["t_hs_s"]) - 17.19) < 0.005
    t = _load()["tables"]["ML-KEM"]["3"]
    assert r["core_svp_c"] == str(min(int(t["c_primal"]), int(t["c_dual"]))) == "181"
    assert r["failure_log2"] == "-84" and r["failure_label"] == "sourced"
    assert "2021/193" in r["caveat"]


def test_row_count_and_no_empty_security():
    s = _load()
    assert len(s["rows"]) == len(s["link"]) == 51840  # 45 rows per profile x 1152 profiles
    for r in s["rows"]:
        assert r["core_svp_c"] != "" and r["sec_label"] != "unknown"
        assert r["core_svp_q"] != "" and r["core_svp_q_text"] == J.QUANTUM_TEXT
        assert r["le_adps16_min"] != "" and r["le_band_lo"] != "" and r["le_band_hi"] != ""
        assert r["failure_log2"] != "" and r["sec_source"] != ""
    assert len(s["head"]) == N_HEAD


def test_link_columns_unchanged():
    s = _load()
    n = len(s["link"][0])
    assert s["fields"][:n] == list(s["link"][0].keys())
    assert s["fields"][n:] == J.SEC_COLS
    for a, b in zip(s["link"], s["rows"]):
        assert all(a[k] == b[k] for k in a)


def test_quantum_min_rule_matches_input_min_of_two():
    # Core-SVP quantum min over primal and dual must equal the min_of_two row of Maul and AFS.
    t = _load()["tables"]
    for name in ("AFS-MLKEM", "Maul"):
        for lvl in "135":
            assert t[name][lvl]["q"] == t[name][lvl]["q_check"]


def test_band_ordered():
    for r in _load()["rows"][::997]:
        assert float(r["le_band_lo"]) <= float(r["le_band_hi"])


def test_two_kem_failure_is_max_rule():
    # Decision 2026-11-28: DAKE (Maul+ML-KEM) failure = max of the component rates, as in
    # handshake/messages.py, not the rate of the security-binding component (Maul).
    t = _load()["tables"]
    rows = _load()["rows"]
    d = [r for r in rows if r["params"] == "Maul+ML-KEM"]
    assert d
    for r in d:
        lvl = r["level"]
        want = max(float(t["Maul"][lvl]["failure_log2"]), float(t["ML-KEM"][lvl]["failure_log2"]))
        assert float(r["failure_log2"]) == want
        assert r["failure_label"] == "estimated" and r["failure_source"].startswith("max of the component")
        assert "Maul 2^" in r["failure_source"] and "ML-KEM 2^" in r["failure_source"]
    # ML-KEM fails more often than Maul at every level, so the ML-KEM rate wins (-138.8 at L1, FIPS 203 Table 1).
    assert {row(_load()["head"], protocol="DAKE", level="1", auth="mutual",
                setting="predistributed", variant="base")["failure_log2"]} == {t["ML-KEM"]["1"]["failure_log2"]}
    # Single-component rows keep the input rate and label (DUAKE runs Maul only).
    for r in rows:
        if r["params"] == "Maul":
            assert r["failure_label"] == t["Maul"][r["level"]]["failure_label"]


def test_puake_mlkem_params_composite_failure_and_caveat():
    rows = _load()["rows"]
    for proto in ("pMAKE", "pUAKE"):
        rs = [r for r in rows if r["protocol"] == proto and r["params"] == "ML-KEM"]
        assert rs
        for r in rs:
            assert r["failure_log2"] == J.AFS_MLKEM_PARAM_FAILURE[r["level"]]
            assert r["failure_label"] == "sourced" and r["caveat"] == J.STATIC_CAVEAT


def test_sec_binding_q_names_the_component_of_core_svp_q():
    t = _load()["tables"]
    for r in _load()["rows"]:
        names = r["sec_binding_q"].split("=")
        assert names and all(n in t for n in names)
        assert all(t[n][r["level"]]["q"] == r["core_svp_q"] for n in names)


def test_committed_headline_rows_unchanged():
    """Every row of the committed results/headline.csv equals the rebuilt row on the file's own
    columns. Before the phase 2 rebuild the file has the 30 older rows and no lattice_structure;
    after it, all 42 rows. Either way the old rows must not change."""
    import csv
    path = os.path.join(J.RES, "headline.csv")
    with open(path, newline="", encoding="utf-8") as f:
        old = list(csv.DictReader(f))
    head = _load()["head"]
    key = ("protocol", "setting", "auth", "level", "params", "variant")
    new = {tuple(r[k] for k in key): r for r in head}
    assert len(new) == len(head) == N_HEAD
    for r in old:
        n = new[tuple(r[k] for k in key)]
        assert all(n[c] == r[c] for c in r), {c: (r[c], n[c]) for c in r if n[c] != r[c]}
    assert len(old) in (30, N_HEAD)


def test_lattice_structure_column():
    for r in _load()["rows"][::101]:
        want = "unstructured" if r["params"] == "FrodoKEM" else "module"
        assert r["lattice_structure"] == want

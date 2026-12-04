"""Tests for link/run.py and link/meta.py. Fast: the sweep is cut to a few protocols where noted.

Host run (no pytest installed): host python3 3.12.3, plain function calls:
    python3 -c "import link.tests.test_run as m; [getattr(m, n)() for n in dir(m) if n.startswith('test_')]"
"""
import csv
import json
import os

import functools
import hashlib
import pathlib
import tempfile

from handshake.messages import all_protocols
from link.model import Profile, forward, link_rows
from link import meta, run

REQUIRED = ["protocol", "setting", "auth", "level", "params", "variant", "R_bps", "t_p_s",
            "P", "h", "p", "r_per_day", "resend_unit", "framing", "input_label",
            "resend_unit_applied", "split_known", "bound", "t_key_note", "packets",
            "airtime_s", "t_key_s", "t_hs_s", "label", "model"]
HERE = os.path.dirname(os.path.abspath(run.__file__))


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def n_combos():
    with open(os.path.join(HERE, "profiles.json")) as f:
        sw = json.load(f)["sweep"]
    n = 1
    for k in ("R", "t_p", "p", "P", "h", "r", "resend_unit", "framing"):
        n *= len(sw[k])
    return n


@functools.lru_cache(maxsize=None)
def _full():
    path = os.path.join(tempfile.mkdtemp(), "a.csv")
    return path, run.write_csv(path)


def test_row_count():
    full = _full()
    path, n = full
    prof = Profile("x", 2400, 0.27, 1000, 28, 0.01)
    per = len(link_rows(prof))
    assert n == per * n_combos() == len(read(path))


def test_required_columns_and_labels():
    full = _full()
    rows = read(full[0])
    for c in REQUIRED:
        assert c in rows[0]
    for r in rows:
        assert r["label"] == "estimated" and r["model"] == "link-model v1"
        assert r["input_label"] == "assumed"
        assert all(r[c] != "" for c in REQUIRED if c not in ("t_key_s", "params"))
    # empty t_key stays empty, with its note: split rows without key confirmation, and
    # unsplit rows (key confirmation index unknown)
    empty = [r for r in rows if r["t_key_s"] == ""]
    assert empty and all(r["t_key_note"] in ("no key confirmation",
                                             "key confirmation index unknown") for r in empty)
    assert all((r["bound"] == "lower bound") == (r["t_key_note"] == "key confirmation index unknown")
               for r in rows)
    assert all(r["t_key_s"] == "" for r in rows if r["bound"] == "lower bound")
    assert all(r["t_hs_s"] != "" for r in rows)
    assert "unpadded_bytes" in rows[0] and "wire_bytes" not in rows[0]


def test_no_security_columns():
    full = _full()
    for c in read(full[0])[0]:
        assert "security" not in c.lower() and "bits" not in c.lower()


def test_refuses_overwrite():
    tmp_path = pathlib.Path(tempfile.mkdtemp())
    p = tmp_path / "o.csv"
    p.write_text("keep")
    try:
        run.write_csv(str(p))
        raise AssertionError("overwrote an existing file")
    except FileExistsError:
        pass
    assert p.read_text() == "keep"
    assert run.main(["run.py", str(p)]) == 1


def test_deterministic():
    tmp_path = pathlib.Path(tempfile.mkdtemp())
    protos = all_protocols()[:4]
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    run.write_csv(str(a), protos)
    run.write_csv(str(b), protos)
    assert a.read_bytes() == b.read_bytes()


def test_spot_row_matches_forward():
    full = _full()
    rows = read(full[0])
    hit = [r for r in rows if r["protocol"].startswith("pMAKE") and r["level"] == "1"
           and r["R_bps"] in ("2400", "2400.0") and r["t_p_s"] == "0.27" and r["p"] == "0.01"
           and r["P"] == "1000" and r["h"] == "28" and r["r_per_day"] in ("24", "24.0")
           and r["resend_unit"] == "packet" and r["framing"] == "variable"]
    assert hit, "pMAKE L1 spot row missing"
    prof = Profile("sweep", 2400, 0.27, 1000, 28, 0.01, 24, "packet", "variable")
    for r in hit:
        proto = [q for q in all_protocols() if (q.name, q.level, q.setting, q.auth, q.params) ==
                 (r["protocol"], int(r["level"]), r["setting"], r["auth"], r["params"])][0]
        f = forward(proto, prof, r["variant"] == "with msg 3")
        assert float(r["t_key_s"]) == round(f["t_key_s"], 6)
        assert int(r["packets"]) == f["packets"]
    pm = [r for r in hit if r["params"] == "ML-KEM"]
    assert len(pm) == 1
    assert round(float(pm[0]["t_key_s"]), 2) == 12.33 and pm[0]["packets"] == "5"


def test_orbit_column():
    rows = read(_full()[0])
    assert all(r["orbit"] == ("GEO" if r["t_p_s"] == "0.27" else "LEO") for r in rows)
    assert {r["orbit"] for r in rows} == {"GEO", "LEO"}
    omap = run.orbit_map()
    assert omap == {0.27: "GEO", 0.02: "LEO"}
    try:
        run.orbit_of(0.5, omap)
        raise AssertionError("unknown t_p accepted")
    except ValueError:
        pass


def test_profile_match():
    rows = read(_full()[0])
    named = [r for r in rows if r["profile"] != "sweep"]
    per = len(link_rows(Profile("x", 2400, 0.27, 1000, 28, 0.01)))
    assert len(named) == 4 * per  # one sweep combination per named profile
    assert {r["profile"] for r in named} == {"2.4kbps-GEO", "9.6kbps-GEO",
                                             "2.4kbps-LEO", "9.6kbps-LEO"}
    hit = [r for r in named if r["profile"] == "9.6kbps-LEO"]
    assert all((r["R_bps"], r["t_p_s"], r["orbit"], r["P"], r["h"], r["p"], r["r_per_day"],
                r["resend_unit"], r["framing"]) ==
               ("9600", "0.02", "LEO", "1000", "28", "0.01", "24", "packet", "variable")
               for r in hit)
    # a row off the named inputs stays "sweep"
    assert all(r["profile"] == "sweep" for r in rows if r["P"] == "200")


def test_rounding_rules():
    f, g = run.fmt_fixed, run.fmt_sig
    assert f(1.23456789, 6) == "1.234568" and f(0.0000004, 6) == "0"
    assert f(0, 6) == "0" and f(-0.0, 6) == "0" and f(0.27, 6) == "0.27"
    assert f(2400, 3) == "2400" and f(2400.0004, 3) == "2400" and f(0.0004, 3) == "0"
    assert g(0.000123456789) == "0.000123457"
    assert g(0) == "0" and g(0.01) == "0.01" and g(24.0) == "24" and g(0.10) == "0.1"
    assert g(1.234567e-10) == "0.000000000123457"
    assert g(123456789.0) == "123457000"
    assert run.format_value("t_key_s", None) == ""
    assert run.format_value("packets", 5) == "5"
    try:
        run.format_value("new_col", 1.0)
        raise AssertionError("column without rule accepted")
    except ValueError:
        pass


def test_rounding_in_file_and_integers():
    path, _ = _full()
    rows = read(path)
    text = open(path).read()
    for r in rows:
        for c in run.INT_COLS:
            assert r[c].isdigit(), (c, r[c])
        for c in run.TIME_COLS + run.RATE_COLS + run.SIG_COLS:
            if r[c] != "":
                assert "e" not in r[c].lower() and float(r[c]) >= 0
        for c in run.TIME_COLS:
            if r[c] != "" and "." in r[c]:
                assert len(r[c].split(".")[1]) <= 6 and not r[c].endswith("0")
        if "." in r["duty_cycle"] and r["duty_cycle"].startswith("0."):
            assert len(r["duty_cycle"].lstrip("0.")) <= 6
    assert not any(c in text.splitlines()[0] for c in ("nan", "inf"))
    # every column has a rounding rule
    groups = run.TIME_COLS + run.RATE_COLS + run.SIG_COLS + run.INT_COLS + run.TEXT_COLS
    assert sorted(rows[0]) == sorted(groups)


def test_sig_figs_from_model_value():
    prof = Profile("x", 2400, 0.27, 1000, 28, 0.01)
    row = link_rows(prof)[0]
    got = run.format_value("duty_cycle", row["duty_cycle"])
    assert float(got) == float("%.6g" % row["duty_cycle"])


def _prov(tmp):
    p = tmp / "prov.json"
    p.write_text(json.dumps({"label": "estimated", "description": run.DESCRIPTION,
                             "repo_commit": "abc", "image_id": "sha256:feed"}))
    return p


def test_meta_adds_hash_and_refuses():
    tmp = pathlib.Path(tempfile.mkdtemp())
    csv_path = pathlib.Path(_full()[0])
    out = tmp / "m.json"
    m = meta.build_meta(str(_prov(tmp)), str(csv_path), str(out))
    d = json.loads(out.read_text())
    assert d == m
    assert d["csv_sha256"] == hashlib.sha256(csv_path.read_bytes()).hexdigest()
    assert d["row_count"] == len(read(str(csv_path)))
    assert d["columns"] == list(read(str(csv_path))[0].keys())
    assert d["label"] == "estimated" and d["repo_commit"] == "abc"
    assert d["description"] == run.DESCRIPTION
    assert d["threads"] == 1
    assert d["runner"].startswith("host python3 3.") or d["runner"] == "docker image sha256:feed"
    assert d["command"] == meta.phase2_commands(str(csv_path), str(out))
    assert d["command"][0] == f"python3 link/run.py {csv_path}"
    import shlex
    assert d["command"][2] == "scripts/provenance.sh estimated " + shlex.quote(run.DESCRIPTION) + ' > "$PROV"'
    assert d["command"][3].endswith(f"{csv_path} {out}")
    before = out.read_text()
    try:
        meta.build_meta(str(_prov(tmp)), str(csv_path), str(out))
        raise AssertionError("overwrote the meta file")
    except FileExistsError:
        pass
    assert out.read_text() == before
    assert meta.main(["meta.py", str(tmp / "prov.json"), str(csv_path), str(out)]) == 1


def test_meta_refuses_tampered_csv():
    tmp = pathlib.Path(tempfile.mkdtemp())
    good = pathlib.Path(_full()[0]).read_text()
    lines = good.split("\n")
    cases = {
        "header": "\n".join(["x" + lines[0]] + lines[1:]),
        "row_dropped": "\n".join(lines[:5] + lines[6:]),
        "cell": good.replace("GEO", "GEX", 1),
    }
    for name, text in cases.items():
        bad = tmp / (name + ".csv")
        bad.write_text(text)
        out = tmp / (name + ".json")
        try:
            meta.build_meta(str(_prov(tmp)), str(bad), str(out))
            raise AssertionError("accepted tampered CSV: " + name)
        except ValueError:
            pass
        assert not out.exists()


def test_meta_runner_detection_and_override():
    import platform
    tmp = pathlib.Path(tempfile.mkdtemp())
    csv_path = str(_full()[0])
    m = meta.build_meta(str(_prov(tmp)), csv_path, str(tmp / "a.json"), runner="somewhere 1")
    assert m["runner"] == "somewhere 1"
    if not os.path.exists("/.dockerenv"):
        assert meta.detect_runner({}) == "host python3 " + platform.python_version()
    else:
        assert meta.detect_runner({"image_id": "sha256:aa"}) == "docker image sha256:aa"
        for prov in ({}, {"image_id": "missing"}):
            try:
                meta.detect_runner(prov)
                raise AssertionError("unclear container runner accepted")
            except ValueError:
                pass
    assert meta.main(["meta.py", str(_prov(tmp)), csv_path, str(tmp / "b.json"),
                      "--runner", "r 2"]) == 0
    assert json.loads((tmp / "b.json").read_text())["runner"] == "r 2"


def test_meta_refuses_other_description():
    tmp = pathlib.Path(tempfile.mkdtemp())
    p = tmp / "prov.json"
    p.write_text(json.dumps({"label": "estimated", "description": "d"}))
    try:
        meta.build_meta(str(p), str(_full()[0]), str(tmp / "o.json"))
        raise AssertionError("accepted another description")
    except ValueError:
        pass
    assert not (tmp / "o.json").exists()


def test_description_no_double_quote_and_matches_docstring():
    # the provenance helper turns double quotes into single quotes: ours must have none.
    assert '"' not in run.DESCRIPTION
    norm = lambda s: " ".join(s.split())
    assert norm(run.DESCRIPTION) in norm(run.__doc__)
    assert "unpadded_bytes" in run.INT_COLS and "wire_bytes" not in run.INT_COLS


def test_csv_sha256_equals_recorded_meta_hash():
    """The sweep output is byte for byte what results/link_model.meta.json recorded."""
    root = pathlib.Path(__file__).resolve().parents[2]
    with open(root / "results" / "link_model.meta.json") as f:
        rec = json.load(f)
    text, n = run.csv_text()
    assert n == rec["row_count"]
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == rec["csv_sha256"]


def test_meta_docstring_notes_unused_host_fields():
    assert "image_id and nproc" in meta.detect_runner.__doc__

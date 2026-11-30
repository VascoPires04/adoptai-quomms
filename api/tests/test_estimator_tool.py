"""Lattice-estimator tool: validation, command, output, and (when Sage is available)
a real run checked against the saved table results/estimates.csv."""
import csv
import json
import os
import subprocess
import time

import pytest
from pydantic import ValidationError

from api import tools

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
T = tools.EstimatorTool()


def test_defaults_are_ml_kem_512():
    p = T.validate({})
    assert p["n"] == 512 and p["q"] == 3329 and p["secret"] == {"kind": "cbd", "eta": 3}


@pytest.mark.parametrize("bad", [
    {"n": 1}, {"q": 1}, {"secret": {"kind": "cbd"}}, {"secret": {"kind": "evil", "eta": 3}},
    {"error": {"kind": "uniform", "a": 2, "b": 1}}, {"models": []}, {"models": ["MATZOV", "MATZOV"]},
    {"models": ["__import__('os')"]}, {"mode": "everything"}, {"n": "512; rm"}, {"secret": {"kind": "cbd", "eta": 3, "x": 1}},
])
def test_rejects_bad_params(bad):
    with pytest.raises(ValidationError):
        T.validate(bad)


def test_accepts_other_schemes():
    p = T.validate({"n": 1024, "q": 12289, "secret": {"kind": "uniform", "a": -1, "b": 1},
                    "error": {"kind": "gaussian", "sigma": 3.19}, "models": ["GJ21", "ChaLoy21"]})
    assert p["error"] == {"kind": "gaussian", "sigma": 3.19}


def test_command_writes_params_file(tmp_path, monkeypatch):
    monkeypatch.setenv("QUOMMS_SAGE", "/opt/conda/bin/conda run --no-capture-output -n sage python")
    p = T.validate({"mode": "rough"})
    argv = T.command(p, str(tmp_path))
    assert argv[:7] == ["/opt/conda/bin/conda", "run", "--no-capture-output", "-n", "sage", "python",
                        "estimator/run_custom.py"]
    assert "-python" not in argv                     # Sage 10.10's sage CLI rejects it
    assert json.load(open(argv[7]))["mode"] == "rough"
    assert T.max_seconds(p) == 300


def test_parse_real_output_fixture(tmp_path):
    src = os.path.join(HERE, "fixtures", "estimator_mlkem512_out.json")
    (tmp_path / "out.json").write_text(open(src).read())
    r = T.parse({}, str(tmp_path), "", partial=False)
    assert r["label"] == "estimated"
    assert r["cheapest"]["MATZOV"] == {"attack": "dual_hybrid", "log2_rop": 139.66, "beta": 387, "model_kind": "classical"}
    assert r["cheapest"]["ChaLoy21"]["model_kind"] == "quantum"
    assert not any("gain" in k for row in r["results"] for k in row)


def test_fixture_matches_the_saved_table():
    """The output fixture (a real run) agrees with results/estimates.csv to the printed precision."""
    saved = {(r["model"], r["attack"]): float(r["log2_operations"])
             for r in csv.DictReader(open(os.path.join(ROOT, "results", "estimates.csv")))
             if r["variant"] == "ML-KEM-512" and r["log2_operations"] not in ("", "inf")}
    out = json.load(open(os.path.join(HERE, "fixtures", "estimator_mlkem512_out.json")))
    checked = 0
    for row in out["results"]:
        key = (row["model"], row["attack"])
        if key in saved and row["log2_rop"] is not None:
            assert row["log2_rop"] == pytest.approx(saved[key], abs=0.06), key
            checked += 1
    assert checked >= 8


def _sage_ok():
    sage = os.environ.get("QUOMMS_SAGE")
    if not sage:
        return False
    try:
        import shlex
        r = subprocess.run(shlex.split(sage) + ["-c", "import sys; sys.path.insert(0, %r); import estimator" %
                                  os.environ.get("QUOMMS_ESTIMATOR_PATH", os.path.join(ROOT, "external", "lattice-estimator"))],
                           capture_output=True, timeout=300)
        return r.returncode == 0
    except Exception:
        return False


@pytest.mark.skipif(not _sage_ok(), reason="needs Sage + lattice-estimator (QUOMMS_SAGE)")
def test_real_rough_run_through_the_engine():
    from fastapi.testclient import TestClient
    from api.main import app
    c = TestClient(app)
    r = c.post("/api/jobs", json={"tool": "estimator", "params": {"mode": "rough"}})
    assert r.status_code == 202
    jid = r.json()["id"]
    for _ in range(600):
        j = c.get(f"/api/jobs/{jid}").json()
        if j["status"] not in ("queued", "running"):
            break
        time.sleep(0.5)
    assert j["status"] == "done", c.get(f"/api/jobs/{jid}/log").json()["text"]
    usvp = next(x for x in j["result"]["results"] if x["attack"] == "usvp")
    assert usvp["log2_rop"] == pytest.approx(118.6, abs=0.06) and usvp["beta"] == 406

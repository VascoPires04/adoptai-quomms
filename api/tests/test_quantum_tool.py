"""Quantum toy tool: validation, command, output, and a real run when Qiskit is available."""
import json
import os
import subprocess
import time

import pytest
from pydantic import ValidationError

from api import tools

HERE = os.path.dirname(os.path.abspath(__file__))
T = tools.QuantumTool()


@pytest.mark.parametrize("bad", [{"d": 3}, {"d": 17}, {"N": 12}, {"N": 64}, {"b": 2}, {"q": 5},
                                 {"seed": -1}, {"simulate": "yes please"}, {"shots": 10}])
def test_rejects_bad_params(bad):
    with pytest.raises(ValidationError):
        T.validate(bad)


def test_command(tmp_path, monkeypatch):
    monkeypatch.setenv("QUOMMS_QPYTHON", "qpython")
    argv = T.command(T.validate({}), str(tmp_path))
    assert argv[:3] == ["qpython", "-m", "quantum.run_custom"]
    assert json.load(open(argv[3])) == {"d": 8, "q": 31, "b": 5, "N": 8, "seed": 0, "simulate": True, "extra_iterations": 2}
    assert T.expected_seconds(T.validate({})) == 9.0
    assert T.expected_seconds(T.validate({"d": 10})) is None


def test_parse_real_output_fixture(tmp_path):
    (tmp_path / "out.json").write_text(open(os.path.join(HERE, "fixtures", "quantum_d8_N8_out.json")).read())
    r = T.parse({}, str(tmp_path), "", partial=False)
    assert r["label"] == "measured"
    assert r["resources"]["qubits"] == 74 and r["resources"]["oracle_toffoli"] == 3036
    assert r["grover"]["max_deviation_from_ideal"] < 1e-4      # exact simulation follows ideal Grover
    assert r["instance"]["M"] == 3


def _qiskit_ok():
    qp = os.environ.get("QUOMMS_QPYTHON")
    if not qp:
        return False
    try:
        return subprocess.run([qp, "-c", "import qiskit_aer"], capture_output=True, timeout=120).returncode == 0
    except Exception:
        return False


@pytest.mark.skipif(not _qiskit_ok(), reason="needs Qiskit (QUOMMS_QPYTHON)")
def test_real_run_through_the_engine():
    from fastapi.testclient import TestClient
    from api.main import app
    c = TestClient(app)
    r = c.post("/api/jobs", json={"tool": "quantum", "params": {"d": 8, "q": 31, "b": 5, "N": 8}})
    jid = r.json()["id"]
    for _ in range(600):
        j = c.get(f"/api/jobs/{jid}").json()
        if j["status"] not in ("queued", "running"):
            break
        time.sleep(0.5)
    assert j["status"] == "done", c.get(f"/api/jobs/{jid}/log").json()["text"]
    assert j["result"]["resources"]["qubits"] == 74
    assert j["result"]["grover"]["best"]["p_success"] > 0.98

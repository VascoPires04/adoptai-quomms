"""Job engine: queue, live log, cancel, time cap, validation, access code, G6K parsing."""
import os
import time

import pytest
from fastapi.testclient import TestClient

from api import tools
from api.main import app

client = TestClient(app)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def submit(params, tool="selftest", **kw):
    return client.post("/api/jobs", json={"tool": tool, "params": params}, **kw)


def wait(job_id, timeout=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("done", "failed", "cancelled", "timeout"):
            return j
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish: {j}")


def test_tools_listed_with_schemas():
    body = client.get("/api/tools").json()
    names = [t["name"] for t in body["tools"]]
    assert "g6k" in names and "selftest" in names
    g = next(t for t in body["tools"] if t["name"] == "g6k")
    assert g["label"] == "measured"
    assert g["schema"]["properties"]["n"]["maximum"] == 160


def test_job_runs_and_returns_a_labelled_result():
    r = submit({"seconds": 0, "lines": 5})
    assert r.status_code == 202
    job = wait(r.json()["id"])
    assert job["status"] == "done" and job["exit_code"] == 0
    assert job["result"] == {"label": "measured", "lines": 5, "partial": False, "wrote": True}
    log = client.get(f"/api/jobs/{job['id']}/log").json()
    assert "line 4" in log["text"] and log["next_offset"] == len(log["text"].encode())
    tail = client.get(f"/api/jobs/{job['id']}/log", params={"offset": log["next_offset"]}).json()
    assert tail["text"] == ""


def test_failing_tool_is_reported():
    job = wait(submit({"seconds": 0, "fail": True}).json()["id"])
    assert job["status"] == "failed" and job["exit_code"] == 3 and "code 3" in job["error"]


def test_time_cap_stops_the_job():
    job = wait(submit({"seconds": 20, "lines": 1}).json()["id"])
    assert job["status"] == "timeout"
    assert job["result"]["partial"] is True and job["result"]["wrote"] is False
    assert job["elapsed_s"] < 8


def test_cancel_running_and_queued():
    a = submit({"seconds": 5, "lines": 1}).json()["id"]
    b = submit({"seconds": 0}).json()["id"]
    time.sleep(0.3)
    assert client.get(f"/api/jobs/{b}").json()["queue_position"] == 1
    assert client.delete(f"/api/jobs/{b}").json()["status"] == "cancelled"
    client.delete(f"/api/jobs/{a}")
    assert wait(a)["status"] == "cancelled"


def test_validation_rejects_bad_and_unknown_params():
    assert submit({"seconds": -1}).status_code == 422
    assert submit({"seconds": 0, "rm": "-rf /"}).status_code == 422
    assert submit({"n": 5}, tool="g6k").status_code == 422          # below the minimum
    assert submit({"n": "80; ls"}, tool="g6k").status_code == 422
    assert submit({}, tool="nope").status_code == 404


def test_unknown_job_ids_are_404():
    assert client.get("/api/jobs/" + "0" * 32).status_code == 404
    assert client.get("/api/jobs/..%2F..%2Fetc%2Fpasswd").status_code == 404
    assert client.get("/api/jobs/abc").status_code == 404


def test_access_code(monkeypatch):
    monkeypatch.setenv("QUOMMS_ACCESS_CODE", "s3cret")
    assert submit({"seconds": 0}).status_code == 401
    assert submit({"seconds": 0}, headers={"X-Access-Code": "wrong"}).status_code == 401
    r = submit({"seconds": 0}, headers={"X-Access-Code": "s3cret"})
    assert r.status_code == 202
    wait(r.json()["id"])
    assert client.get("/api/tools").json()["access_code_required"] is True


def test_queue_limit_per_client(monkeypatch):
    from api import jobs
    monkeypatch.setattr(jobs, "MAX_QUEUED_PER_CLIENT", 1)
    a = submit({"seconds": 1, "lines": 0})
    assert a.status_code == 202
    assert submit({"seconds": 0}).status_code == 429
    wait(a.json()["id"])


# ---------------------------------------------------------------- G6K tool (no G6K needed)
def test_g6k_command_is_an_argv_list_with_validated_numbers():
    t = tools.G6KTool()
    p = t.validate({"n": 90, "q": 7681, "eta": 2, "seed": 4, "threads": 1, "max_minutes": 10})
    argv = t.command(p, "/tmp/x")
    assert argv[1] == "kyberlike/g6k_kyberlike.py"
    assert argv[argv.index("--q") + 1] == "7681" and argv[argv.index("--eta") + 1] == "2"
    assert argv[argv.index("--beta-max") + 1] == "181"            # d = n + m + 1 with m = n
    assert float(argv[argv.index("--max-hours") + 1]) < 10 / 60   # script stops before the hard cap
    assert t.max_seconds(p) == 630


def test_g6k_expected_time_only_where_measured():
    t = tools.G6KTool()
    base = {"q": 3329, "eta": 3, "extra_dim4free": 12}      # dicts: the test machine may have few cores
    assert t.expected_seconds({**base, "n": 120, "threads": 16}) == pytest.approx(351.7)
    assert t.expected_seconds({**base, "n": 120, "threads": 8}) == pytest.approx(703.4)
    assert t.expected_seconds({**base, "n": 120, "threads": 16, "q": 7681}) is None
    assert t.expected_seconds({**base, "n": 155, "threads": 16}) is None


def test_g6k_parses_a_real_log():
    with open(os.path.join(ROOT, "results", "g6k_kyberlike_n120_s1.log")) as f:
        log = f.read()
    r = tools.G6KTool().parse({}, "/nonexistent", log, partial=False)
    assert r["success"] and r["measured_beta"] == 48 and r["time_s"] == 283.4
    assert r["secret_recovered"] is True and r["label"] == "measured"
    assert r["instance"] == {"n": 120, "m": 118, "d": 239, "q": 3329, "eta": 3, "seed": 1}
    assert r["steps"][-1]["beta"] == 48 and r["steps"][-1]["r00"] == 336.0


def test_g6k_dry_run_through_the_engine(monkeypatch):
    """The real script, with --dry-run appended, through the real engine (numpy only, no G6K)."""
    import sys
    pytest.importorskip("numpy")
    t = tools.G6KTool()
    real = t.command
    monkeypatch.setattr(tools.G6KTool, "python", lambda self: sys.executable)
    monkeypatch.setattr(tools.G6KTool, "command", lambda self, p, w: real(p, w) + ["--dry-run"])
    r = client.post("/api/jobs", json={"tool": "g6k", "params": {"n": 40, "q": 7681, "eta": 2, "threads": 1}})
    job = wait(r.json()["id"], timeout=30)
    log = client.get(f"/api/jobs/{job['id']}/log").json()["text"]
    assert job["status"] == "done", log
    assert "dry run OK: n=40 m=40 d=81" in log


def test_web_front_served_with_spa_fallback(tmp_path, monkeypatch):
    from api import main
    (tmp_path / "index.html").write_text("<!doctype html>app")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "a.js").write_text("js")
    monkeypatch.setattr(main, "WEB_DIST", str(tmp_path))
    assert client.get("/").text == "<!doctype html>app"
    assert client.get("/lab/g6k").text == "<!doctype html>app"          # client-side route
    assert client.get("/assets/a.js").text == "js"
    assert client.get("/assets/../../etc/passwd").text == "<!doctype html>app"
    assert client.get("/api/nope").status_code == 404


def test_log_shows_only_tool_output():
    import os
    from api import jobs
    job = wait(submit({"seconds": 0, "lines": 1}).json()["id"])
    text = client.get(f"/api/jobs/{job['id']}/log").json()["text"]
    assert text == "line 0\n"                      # no command line, no server paths
    with open(os.path.join(jobs.RUNS_DIR, job["id"], "command.txt")) as f:
        assert "-c" in f.read()                     # kept on the server for us

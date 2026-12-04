"""Lab data for the Lattice estimator and Classical attack tabs (api/build_estimator_data.py)."""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "web", "src", "lab", "data", "estimator_saved.json")


def test_committed_json_is_up_to_date():
    r = subprocess.run([sys.executable, "api/build_estimator_data.py", "--check"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_saved_adps16_minimum_is_the_calculators_figure():
    """The Lab note says the Calculator's ADPS16 figure is the cheapest ADPS16 attack: check it for every preset."""
    d = json.load(open(OUT))
    assert len(d["presets"]) == 12
    for name, p in d["presets"].items():
        best = min(r["log2_rop"] for r in p["rows"] if r["model"] == "ADPS16" and r["log2_rop"] is not None)
        assert abs(best - p["reference"]["adps16_min"]) < 0.051, name


def test_g6k_predicted_and_measured():
    g = json.load(open(OUT))["g6k"]
    pred = {x["n"]: x["beta"] for x in g["predicted"]}
    assert pred[120] == 42 and pred[150] == 72 and pred[110] == 40
    assert sorted(x["beta"] for x in g["measured"] if x["n"] == 150) == [61, 66, 70]

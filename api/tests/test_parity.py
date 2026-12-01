"""The parity fixture must match what link/model.py gives today.

If this fails after a change to link/model.py or handshake/messages.py, run
`python -m api.parity` and then the web test (`npm test` in web/) to see whether the
TypeScript port still agrees.
"""
import os

from api import parity


def test_parity_fixture_is_current():
    assert os.path.exists(parity.OUT), "run: python -m api.parity"
    with open(parity.OUT, encoding="utf-8") as f:
        committed = f.read()
    assert committed == parity.dumps(parity.build()), (
        "web/src/lib/link-parity.json is stale: run `python -m api.parity`")


def test_parity_grid_covers_the_hard_cases():
    b = parity.build()
    assert len(b["protocols"]) == 42
    assert len(b["cases"]) == 42 * len(b["profiles"])
    profs = b["profiles"]
    assert any(p["p"] > 0 and p["resend_unit"] == "message" for p in profs)
    assert any(p["framing"] == "fixed" for p in profs)
    assert any(p["P"] < 100 for p in profs)
    outs = [c["out"] for c in b["cases"]]
    assert any(o["bound"] == "lower bound" for o in outs)
    assert any(o["t_key_s"] is None for o in outs)
    reasons = {m["reason"] for o in outs for m in o["min_bitrate"]}
    assert {"", "delay floor", "no key confirmation", "key confirmation index unknown"} <= reasons

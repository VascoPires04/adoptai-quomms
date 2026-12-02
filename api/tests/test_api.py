"""Tests for the read-only dashboard API. Run from the repository root:

    python -m pytest api
"""
import json
import math
import os

import pytest
from fastapi.testclient import TestClient

from api import data
from api.main import app

client = TestClient(app)
HERE = os.path.dirname(os.path.abspath(__file__))
# sha256 of results/headline.csv named in docs/handoff and headline.meta.json. If the
# join is rerun on purpose, update it here together with the new meta.
HEADLINE_SHA256 = "1f1e4d70c34b012e55fdf3c229684433e25d18decc9675d886f92ad5c1005ac7"


def _prototype():
    with open(os.path.join(HERE, "fixtures", "prototype_data.json")) as f:
        return json.load(f)


# ------------------------------------------------------------------ health
def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# ------------------------------------------------------------------ protocols
def test_protocols_30_rows_from_pinned_headline():
    body = client.get("/api/protocols").json()
    assert len(body["rows"]) == 42
    assert body["source"]["file"] == "results/headline.csv"
    assert body["source"]["sha256"] == HEADLINE_SHA256


def test_protocols_match_the_static_prototype():
    """Contract: the React port must see the same numbers the static Calculator embedded
    (claude/site/calculator.html, DATA). Every key the prototype had, same value, same order."""
    rows = client.get("/api/protocols").json()["rows"]
    proto = _prototype()
    # the 30 rows of the prototype come first and are unchanged; FrodoKEM rows follow
    assert [r["id"] for r in rows[:30]] == [p["id"] for p in proto]
    for got, want in zip(rows, proto):
        for k, v in want.items():
            if k in ("fail", "fail_label"):
                continue
            if got.get("split_assumed") and k in ("split", "msgs"):
                continue  # since 2026-12-01 the ML-KEM AKE has an assumed message order, see below  # since 2026-11-30 the failure rate comes from messages.py (FIPS 203), see below
            if k == "msgs":
                assert [{x: m[x] for x in ("b", "opt", "conf")} for m in got["msgs"]] == v, got["id"]
            elif isinstance(v, float):
                assert got[k] == pytest.approx(v, abs=1e-9), (got["id"], k)
            else:
                assert got[k] == v, (got["id"], k)


def test_every_protocol_number_has_a_label():
    for r in client.get("/api/protocols").json()["rows"]:
        for k in ("total", "n", "svp", "svp_p", "svp_d", "svp_q", "adps", "lo", "hi", "fail"):
            assert r["labels"][k] in data.LABELS, (r["id"], k)
        for m in r["msgs"]:
            assert m["label"] in data.LABELS, r["id"]


def test_published_anchor_numbers():
    """Numbers the team quotes, read through the API (sources in integrate/join_security.py)."""
    rows = {r["id"]: r for r in client.get("/api/protocols").json()["rows"]}
    assert rows["MLKEM-AKE|post-id|mutual|1|ML-KEM"]["svp_p"] == 118      # Kyber spec, primal
    assert rows["MLKEM-AKE|post-id|mutual|1|ML-KEM"]["svp"] == 117        # min of primal and dual
    assert rows["pMAKE|post-id|mutual|1|AFS-MLKEM"]["svp_p"] == 112       # AFS-KEM Table 2
    assert rows["DUAKE|post-id|unilateral|1|Maul"]["svp_d"] == 98         # DAKE Table 5
    assert rows["pMAKE|post-id|mutual|3|ML-KEM"]["fail"] == -84           # AFS-KEM Table 2
    assert rows["pMAKE|post-id|mutual|3|ML-KEM"]["fail_label"] == "sourced"
    assert rows["MLKEM-AKE|post-id|mutual|1|ML-KEM"]["fail"] == -138.8    # FIPS 203 Table 1
    assert rows["MLKEM-AKE|post-id|mutual|1|ML-KEM"]["fail_label"] == "sourced"
    assert "failure boosting" in rows["pMAKE|post-id|mutual|1|ML-KEM"]["fail_caveat"]


def test_no_classical_minus_quantum_number_is_served():
    """headline.meta.json forbids presenting core_svp_c - core_svp_q as a quantum gain."""
    body = client.get("/api/protocols").json()
    for r in body["rows"]:
        for k in r:
            assert "gain" not in k.lower() and "diff" not in k.lower(), k


def test_unsplit_rows_have_no_messages():
    for r in client.get("/api/protocols").json()["rows"]:
        if not r["split"]:
            assert r["msgs"] == []
        else:
            assert sum(m["b"] for m in r["msgs"] if not m["opt"]) == r["total"]


# ------------------------------------------------------------------ results
def test_message_parts_add_up_and_have_a_kind():
    # the Lab's link animation shows what each message carries; the parts must sum to the bytes
    for r in client.get("/api/protocols").json()["rows"]:
        for m in r["msgs"]:
            assert sum(x["b"] for x in m["parts"]) == m["b"], r["id"]
            assert all(x["k"] in ("pk", "ct", "tag", "id", "hash") for x in m["parts"]), r["id"]


def test_results_index_lists_modules():
    mods = [m["module"] for m in client.get("/api/results").json()["modules"]]
    assert mods == ["join", "link", "estimator", "g6k", "quantum"]


def test_unknown_module_is_404():
    assert client.get("/api/results/nope").status_code == 404
    assert client.get("/api/results/..%2Fetc").status_code == 404


@pytest.mark.parametrize("module", list(data.RESULTS))
def test_every_result_file_is_labelled_and_hashed(module):
    body = client.get(f"/api/results/{module}").json()
    assert body["files"], module
    for f in body["files"]:
        assert len(f["sha256"]) == 64
        assert f["sha256"] == data.sha256(f["path"])
        if f["kind"] == "csv":
            assert f["rows"], f["path"]
            if f["label"] is None:
                col = f["label_column"]
                assert col, f"{f['path']}: no file label and no label column"
                for row in f["rows"]:
                    assert str(row[col]).split(" ")[0] in data.LABELS, (f["path"], row[col])
            else:
                assert f["label"] in data.LABELS
        else:
            assert f["label"] in data.LABELS, f["path"]


def test_results_are_valid_json_numbers():
    """inf and nan in the CSVs come out as null, never as invalid JSON."""
    body = client.get("/api/results/estimator").json()
    est = next(f for f in body["files"] if f["path"] == "results/estimates.csv")
    arora = [r for r in est["rows"] if r["attack"] == "arora-gb"]
    assert arora and all(r["log2_operations"] is None for r in arora)
    for f in body["files"]:
        for r in f.get("rows", []):
            for v in r.values():
                assert not (isinstance(v, float) and not math.isfinite(v))


def test_join_serves_headline_with_meta():
    body = client.get("/api/results/join").json()
    (f,) = body["files"]
    assert f["sha256"] == HEADLINE_SHA256
    assert f["label"] == "estimated"
    assert len(f["rows"]) == 42
    assert f["meta"]["repo_commit"] == "020a8707348ceb12513c1b2393f5249486f7aedb"


def test_g6k_measured_rows_and_logs():
    body = client.get("/api/results/g6k").json()
    summary = next(f for f in body["files"] if f["path"] == "results/g6k_kyberlike_summary.csv")
    assert summary["label"] == "measured"
    r = next(x for x in summary["rows"] if x["n"] == 120 and x["seed"] == 1)
    assert r["measured_beta"] == 48 and r["time_s"] == 283.4 and r["secret_recovered"] is True
    logs = [f for f in body["files"] if f["kind"] == "text"]
    assert len(logs) == 18
    n120 = next(f for f in logs if f["path"] == "results/g6k_kyberlike_n120_s1.log")
    assert "measured beta = 48" in n120["text"]


def test_cell_parsing():
    assert data.cell("12") == 12 and data.cell("-139.1") == -139.1
    assert data.cell("inf") is None and data.cell("") is None and data.cell("nan") is None
    assert data.cell("True") is True and data.cell("2^5") == "2^5"
    assert data.cell("7d59f866655362ea8eab803dbc833710c2bc362a").startswith("7d59")


def test_quantum_band_matches_the_cl_ceiling_csv():
    """The band shown in the Calculator comes from the API (not a constant in the browser).
    For ML-KEM it must agree with results/quantum_ceiling_cl.csv, no-d4f edge, within the
    spread between the primal and dual block sizes."""
    import csv
    want = {}
    with open(data._abs("results/quantum_ceiling_cl.csv")) as f:
        for x in csv.DictReader(f):
            if x["d4f_edge"] == "none" and x["tau"] in ("0.257", "0.2826"):
                want.setdefault((int(x["level"]), x["tau"]), []).append(float(x["delta_ceiling_bits"]))
    for r in client.get("/api/protocols").json()["rows"]:
        q = r["qband"]
        assert q["label"] == "estimated" and "2021/570" in q["source"]
        assert 0 < q["qram"] < q["hi"] < r["svp"]
        if r["params"] == "ML-KEM":
            for tau, got in (("0.257", q["hi"]), ("0.2826", q["qram"])):
                lo, hi = min(want[(r["level"], tau)]), max(want[(r["level"], tau)])
                assert lo - 0.6 <= got <= hi + 0.6, (r["id"], tau, got, lo, hi)


def test_frodokem_rows():
    """FrodoKEM AKE/UAKE (branch joao/frodo): sizes FrodoKEM Table 5, failure Table 4, the
    authors' own Table 6 minimum next to our Core-SVP, total our composition (estimated)."""
    rows = {r["id"]: r for r in client.get("/api/protocols").json()["rows"]}
    r = rows["FRODO-AKE|post-id|mutual|1|FrodoKEM"]
    assert r["total"] == 3 * 9616 + 2 * 9752 + 9720 + 2 * 32
    assert r["labels"]["total"] == "estimated" and r["split"] and r["split_assumed"]
    assert r["fail"] == -138.7 and r["fail_label"] == "sourced"
    assert r["structure"] == "unstructured" and r["svp_paper"] == 138.5
    assert rows["FRODO-AKE-salted|post-id|mutual|1|FrodoKEM"]["total"] - r["total"] == 32
    assert rows["MLKEM-AKE|post-id|mutual|1|ML-KEM"]["structure"] == "module"
    assert rows["MLKEM-AKE|post-id|mutual|1|ML-KEM"]["svp_paper"] is None
    assert not any("FRODO" in k and "predistributed" in k for k in rows)


def test_baseline_has_an_assumed_message_order():
    rows = {r["id"]: r for r in client.get("/api/protocols").json()["rows"]}
    for k, want in (("MLKEM-AKE|post-id|mutual|1|ML-KEM", [1600, 2336, 800, 32]),
                    ("FRODO-AKE|post-id|mutual|1|FrodoKEM", [19232, 9720 + 9752 + 9616, 9752 + 32, 32])):
        r = rows[k]
        assert r["split"] and r["split_assumed"]
        assert [m["b"] for m in r["msgs"]] == want and sum(want) == r["total"]
        assert [m["conf"] for m in r["msgs"]] == [None, None, "responder", "initiator"]
        assert all(m["label"] == "estimated" for m in r["msgs"])
    assert rows["MLKEM-AKE|post-id|mutual|1|ML-KEM"]["fail"] == -138.8
    assert not rows["DAKE|post-id|mutual|1|Maul+ML-KEM"]["split_assumed"]

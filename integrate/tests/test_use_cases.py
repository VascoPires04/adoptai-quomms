"""Tests for integrate/use_cases.py (use-case scenarios)."""
import csv
import os

from integrate import use_cases as uc
from link import run

ROOT = uc.ROOT
HEADLINE = os.path.join(ROOT, "results", "headline.csv")
SEC_ONLY = ["core_svp_c", "core_svp_q", "le_adps16_min", "failure_log2", "sec_binding",
            "lattice_structure"]


def _rows():
    return uc.build()[1]


def test_six_profiles_with_reading_guides():
    es = uc.use_case_entries()
    assert len(es) == 6
    for e in es:
        assert e["orbit"] in ("GEO", "LEO")
        assert e["key_mode"] and e["auth"] and e["use_case"] and e["source_rows"]


def test_use_cases_do_not_touch_the_sweep():
    # No use-case profile equals a sweep combination, so link_model.csv keeps its sha256.
    names = {p.name for p in run.sweep_profiles()}
    assert not any(n.startswith(uc.PREFIX) for n in names)


def test_published_size_reaches_the_rows():
    # AFS-KEM 2026/1581 Table 1: standard ML-KEM AKE, post-id, mutual, L1 = 4,768 B.
    rows = [r for r in _rows() if r["protocol"] == "MLKEM-AKE" and r["setting"] == "post-id"
            and r["auth"] == "mutual" and r["level"] == "1" and r["variant"] == "base"]
    assert len(rows) == 6 and all(r["payload_bytes"] == "4768" for r in rows)


def test_airtime_is_bytes_over_rate_without_loss():
    # p = 0: a = 8 W / R (link/model.py airtime), W = framed_bytes.
    for r in _rows():
        if r["p"] == "0":
            assert abs(float(r["airtime_s"]) - 8 * int(r["framed_bytes"]) / float(r["R_bps"])) < 2e-6


def test_security_columns_equal_headline():
    with open(HEADLINE, newline="") as f:
        head = {(r["protocol"], r["setting"], r["auth"], r["level"], r["params"], r["variant"]): r
                for r in csv.DictReader(f)}
    n = 0
    for r in _rows():
        k = (r["protocol"], r["setting"], r["auth"], r["level"], r["params"], r["variant"])
        if k in head:
            n += 1
            assert all(r[c] == head[k][c] for c in SEC_ONLY), k
    assert n == 6 * len(head)


def test_write(tmp_path):
    out = tmp_path / "uc.csv"
    uc.main(["--out", str(out)])
    with open(out, newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and list(rows[0])[-2:] == uc.EXTRA_COLS

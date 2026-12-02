"""Tests for the M11 runner: quantum/m11_anb_sieve.py.

The beta and logical-row tests are pure Python and run anywhere (host and
container). The anb tests need anb-estimator (quantum/requirements-anb.txt,
Python 3.11) and are skipped when it is absent.
"""
import importlib.util

import pytest

from quantum import m11_anb_sieve as M
from quantum.model import d4f as F
from quantum.model import doriguello as G
from quantum.model import doriguello_hashing as H

HAS_ANB = importlib.util.find_spec("anb_estimator") is not None
needs_anb = pytest.mark.skipif(not HAS_ANB, reason="anb-estimator not installed")


@pytest.fixture(scope="module")
def betas():
    return M.read_betas()


def test_betas_read_from_committed_csvs(betas):
    got = {(b["scheme"], b["level"]): b["beta"] for b in betas}
    assert got == {
        ("ML-KEM", 1): 406, ("ML-KEM", 3): 626, ("ML-KEM", 5): 878,
        ("Maul", 1): 339, ("Maul", 3): 561, ("Maul", 5): 773,
        ("AFS-MLKEM", 1): 386, ("AFS-MLKEM", 3): 614, ("AFS-MLKEM", 5): 832,
    }
    for b in betas:
        assert b["attack"] == "primal"
        assert b["file"] in b["beta_source"]
        assert b["tool_commit"][:7] in b["beta_source"]
        assert "rule" in b["beta_source"]
    commits = {b["scheme"]: b["tool_commit"][:7] for b in betas}
    assert commits == {"ML-KEM": "75c2694", "AFS-MLKEM": "75c2694",
                       "Maul": "883bf0f"}


def test_sieve_dimension_as_part_b(betas):
    for b in betas:
        assert b["D_d4f"] == round(b["beta"] - F.d4f_ducas18(b["beta"]))
        assert b["D_beta"] == b["beta"]
    mlkem = [b["D_d4f"] for b in betas if b["scheme"] == "ML-KEM"]
    assert mlkem == [369, 576, 814]


def test_logical_row_labels_and_headline(betas):
    b = betas[0]
    r = M.logical_row(b, "d4f", G.GAUSS, H.SPHERICAL, "unit", H.LIST_FIT)
    assert r["headline"] == "yes"
    assert r["extrapolated"] == "yes"
    assert r["logical_label"] == "estimated"
    assert "QRAM access at unit cost" in r["qram_model"]
    assert "not the BKZ tour" in r["scope"]
    r2 = M.logical_row(b, "d4f", G.GAUSS, H.LSF, "unit", H.LIST_FIT)
    assert r2["headline"] == "no"
    assert r2["hash_label"] == H.LSF_ALPHA_LABEL
    r3 = M.logical_row(b, "beta", G.NV, H.PLAIN, "priced", H.LIST_HEUR)
    assert r3["headline"] == "no"
    assert r3["extrapolated"] == "not a fit"


def test_column_names_say_logical_or_physical():
    for c in M.SIEVE_COLUMNS:
        if any(w in c for w in ("qubits", "toffoli", "cx_", "runtime",
                                "code_distance", "factories")):
            assert ("logical" in c or "physical" in c or c.startswith("anb_")), c


def test_classical_cycles():
    assert M.classical_cycles_per_candidate(G.NV, 400) == 6 * 400
    assert M.classical_cycles_per_candidate(G.GAUSS, 400) == 12 * 400 - 2


def test_anb_guard_refuses_u64_and_wrap_without_calling_anb():
    assert "2^64" in M.anb_run(2.0**64, 10, 10, 1e-3)["status"]
    assert "2^64" in M.anb_run(10, 10, 2.0**70, 1e-3)["status"]
    assert "guard" in M.anb_run(1e17, 10, 10, 1e-3)["status"]


@needs_anb
def test_anb_small_counts_ok():
    r = M.anb_run(1000, 10**6, 10**6, 1e-3)
    assert r["status"] == "ok"
    assert r["physical_qubits"] > 1000


@needs_anb
def test_anb_band_moves_runtime_up_with_cx():
    lo = M.anb_run(1000, 10**6, 10**5, 1e-3)
    hi = M.anb_run(1000, 4 * 10**6, 10**5, 1e-3)
    assert hi["runtime_seconds"] > lo["runtime_seconds"]


@needs_anb
def test_physical_fields_unit_cost_row(betas):
    r = M.logical_row(betas[0], "d4f", G.GAUSS, H.SPHERICAL, "unit",
                      H.LIST_FIT)
    p = M.physical_fields(r)
    assert p["physical_status"] == "ok"
    assert p["physical_qubits"] > 0
    assert float(p["physical_runtime_s_per_search_scaled_lower_bound"]) > 0
    assert p["physical_band_status"] == "x0.5: ok; x2: ok"

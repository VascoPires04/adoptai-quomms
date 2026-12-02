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
        ("FrodoKEM", 1): 486, ("FrodoKEM", 3): 707, ("FrodoKEM", 5): 931,
    }
    for b in betas:
        assert b["attack"] == "primal"
        assert b["file"] in b["beta_source"]
        assert b["tool_commit"][:7] in b["beta_source"]
        assert "rule" in b["beta_source"]
    commits = {b["scheme"]: b["tool_commit"][:7] for b in betas}
    assert commits == {"ML-KEM": "75c2694", "AFS-MLKEM": "75c2694",
                       "Maul": "883bf0f", "FrodoKEM": "75c2694"}


def test_betas_order_and_frodo_note(betas):
    # FrodoKEM is appended last, so the row ids of the other schemes stay.
    assert [b["scheme"] for b in betas] == (
        ["ML-KEM"] * 3 + ["Maul"] * 3 + ["AFS-MLKEM"] * 3 + ["FrodoKEM"] * 3)
    for b in betas:
        if b["scheme"] == "FrodoKEM":
            assert "eFrodoKEM" in b["scheme_note"]
        else:
            assert b["scheme_note"] == ""


def test_dual_beta_information_only(betas):
    got = {(b["scheme"], b["level"]): b["beta_dual"] for b in betas}
    assert got == {
        ("ML-KEM", 1): 403, ("ML-KEM", 3): 620, ("ML-KEM", 5): 868,
        ("Maul", 1): 337, ("Maul", 3): 557, ("Maul", 5): 766,
        ("AFS-MLKEM", 1): 384, ("AFS-MLKEM", 3): 610, ("AFS-MLKEM", 5): 825,
        ("FrodoKEM", 1): 483, ("FrodoKEM", 3): 703, ("FrodoKEM", 5): 925,
    }
    for b in betas:
        assert "information only" in b["beta_dual_label"]
        # within a few dimensions of the primal beta
        assert 0 <= b["beta"] - b["beta_dual"] <= 10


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
    assert r["list_label"] == ("estimated (sourced formula, evaluated at D, "
                               "extrapolated)")
    r4 = M.logical_row(b, "d4f", G.NV, H.ANGULAR, "unit", H.LIST_HEUR)
    assert "heuristic edge: the NV balance keeps |L| = D|S|" in r4["hash_method"]


def test_column_names_say_logical_or_physical():
    for c in M.SIEVE_COLUMNS:
        if any(w in c for w in ("qubits", "toffoli", "cx_", "runtime",
                                "code_distance", "factories")):
            assert ("logical" in c or "physical" in c or c.startswith("anb_")), c


def test_no_net_bits_in_m11():
    """Decision 2026-12-02: no net bits in M11 (Part B only)."""
    for c in M.SIEVE_COLUMNS:
        assert "net_bits" not in c and "classical" not in c, c
    assert not hasattr(M, "classical_cycles_per_candidate")
    assert not hasattr(M, "NET_BITS_NOTE")


def test_runtime_columns_say_serial_runtime_anb():
    rt = [c for c in M.SIEVE_COLUMNS if "runtime" in c and "note" not in c]
    assert rt
    for c in rt:
        assert "serial_runtime_anb" in c, c
    assert "physical_serial_runtime_anb_s_per_iteration" in M.SIEVE_COLUMNS
    assert ("physical_serial_runtime_anb_s_per_search_scaled_lower_bound"
            in M.SIEVE_COLUMNS)
    assert "parallel reaction depth" in M.SERIAL_NOTE


def test_prelayout_qubits_are_paper_count_over_2(betas):
    r = M.logical_row(betas[0], "d4f", G.GAUSS, H.SPHERICAL, "unit",
                      H.LIST_FIT)
    paper = float(r["logical_qubits_incl_layout_factor_2"])
    pre = float(r["logical_qubits_prelayout"])
    assert pre == pytest.approx(paper / 2, rel=1e-6)
    assert float(r["anb_input_logical_qubits_prelayout"]) == pre
    assert "logical_qubits" not in M.SIEVE_COLUMNS
    assert "anb_input_logical_qubits" not in M.SIEVE_COLUMNS
    assert "(kappa-1)(5 kappa-6)" in r["inputs"]
    assert "Decisions (2026-12-02)" in r["beta_source"]


def test_d400_check_uses_paper_qubits_with_layout_factor():
    rows = M.d400_rows()
    q = [r for r in rows
         if r["quantity"] == "logical_qubits_incl_layout_factor_2"]
    assert len(q) == 6
    for r in q:
        if r["hashing"] != H.LSF:
            assert abs(float(r["rel_err_from_printed_C"])) < 0.01


def test_anb_pin_matches_submodule():
    assert M._cargo_version(
        f"{M.REPO}/external/anb-estimator/Cargo.toml") == "0.4.0"
    pin = {"path": M.ANB_SUBMODULE, "tag": M.ANB_TAG,
           "commit": M.ANB_COMMIT, "cargo_version": "0.4.0"}
    M.check_anb_pin("0.4.0", pin)
    with pytest.raises(RuntimeError):
        M.check_anb_pin("0.3.0", pin)
    with pytest.raises(RuntimeError):
        M.check_anb_pin("0.4.0", dict(pin, commit="0" * 40))
    try:
        live = M.anb_pin()
    except Exception as exc:  # git may be unavailable in the container
        pytest.skip(f"git rev-parse failed: {exc}")
    assert live["commit"] == M.ANB_COMMIT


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
    assert float(
        p["physical_serial_runtime_anb_s_per_search_scaled_lower_bound"]) > 0
    assert "net_bits_per_search_vs_same_classical_search_one_core" not in p
    assert p["physical_band_status"] == "x0.5: ok; x2: ok"
    assert p["physical_label"] == "estimated"
    assert p["physical_no_mult_adders_status"] == "ok"
    assert float(p["logical_cx_per_iteration_no_mult_adders"]) < float(
        r["logical_cx_per_iteration"])
    assert p["physical_no_mult_adders_label"].startswith("assumed")


@needs_anb
def test_unknown_rows_never_labelled_estimated(betas):
    r = M.logical_row(betas[0], "d4f", G.GAUSS, H.SPHERICAL, "priced",
                      H.LIST_FIT)
    p = M.physical_fields(r)
    assert p["physical_status"] != "ok"
    assert p["physical_label"].startswith("unknown (")
    assert p["physical_scaled_label"].startswith("unknown (")


@needs_anb
def test_installed_wheel_matches_pinned_submodule():
    from quantum import anb_estimate as A
    M.check_anb_pin(A.estimator_version(), M.anb_pin())


def test_priced_qram_summary_refuses_headline_estimate():
    ok = {"qram_mode": "priced", "headline": "no", "physical_status": "ok",
          "hashing": H.LSF}
    txt = M.priced_qram_summary([ok, dict(ok, headline="yes",
                                          physical_status="unknown: x")])
    assert "unknown for every headline row" in txt and "1 non-headline" in txt
    with pytest.raises(RuntimeError):
        M.priced_qram_summary([dict(ok, headline="yes")])

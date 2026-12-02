"""Tests for M12 (the sieve search's partner search on the Alice & Bob roadmap).

The count, M4-reproduction and summary tests run anywhere (no Qiskit, no anb-estimator).
The estimator tests need ``anb-estimator`` (quantum/requirements-anb.txt) and are skipped
without it.
"""
import csv
import importlib.util
import math
import os

import pytest

from quantum import anb_estimate as A
from quantum import m12_anb_partner_search as M
from quantum.oracle_counts import formula, select_swap

RESULTS = os.path.join(os.path.dirname(__file__), "..", "..", "results", "quantum")
HAS_ANB = importlib.util.find_spec("anb_estimator") is not None
needs_anb = pytest.mark.skipif(not HAS_ANB, reason="anb-estimator not installed")

M4_KEYS = {"qrom_naive": "log2_toffoli_quantum_qrom_naive",
           "qrom_unary": "log2_toffoli_quantum_qrom_unary",
           "qrom_select_swap": "log2_toffoli_quantum_qrom_select_swap",
           "qram_unit_cost": "log2_toffoli_quantum_qram_free"}


def _csv(name):
    with open(os.path.join(RESULTS, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_toffolis_reproduce_m4():
    """Per-iteration Toffolis of the four M4 memory models give M4's cost per search."""
    rows = _csv("m4_compare.csv")
    assert len(rows) == 2 * 38
    for r in rows:
        N, d, b = int(r["N"]), int(r["d"]), int(r["b"])
        k, p = M.grover(N)
        assert k == int(r["grover_iterations"])
        assert abs(p - float(r["p_success"])) < 1e-4
        check = formula(N, d, b)["arith_pass_toffoli"]
        for model, key in M4_KEYS.items():
            it = M.per_iteration(N, d, b, model)["toffoli"]
            assert abs(math.log2((k * it + check) / p) - float(r[key])) < 0.006, (r, model)


def test_unit_cost_reads_nothing_and_leaves_the_list_outside():
    N, d, b = 2 ** 20, 64, 8
    f = formula(N, d, b)
    unit = M.per_iteration(N, d, b, "qram_unit_cost")
    assert unit["toffoli"] == f["arith_toffoli"] + f["diffusion_toffoli"]
    assert unit["qubits"] == f["qubits"]
    assert unit["external_qram_bits"] == N * (d * b + f["W"])
    for model in M.MODELS[:-1]:
        assert M.per_iteration(N, d, b, model)["external_qram_bits"] == 0
        assert M.per_iteration(N, d, b, model)["cx"] > unit["cx"]


def test_bucket_brigade_is_lemma_9_twice_per_iteration():
    N, d, b = 2 ** 12, 8, 5
    f = formula(N, d, b)
    bb = M.per_iteration(N, d, b, "qram_bucket_brigade")
    unit = M.per_iteration(N, d, b, "qram_unit_cost")
    assert bb["toffoli"] - unit["toffoli"] == 2 * (N - 2)          # Lemma 9: N - 2 per access
    assert bb["qubits"] - f["qubits"] == 2 * N - 1                  # 2N + Dk - 1, output in f


def test_select_swap_qubits_include_m4s_extra_qubits():
    for r in _csv("m4_compare.csv"):
        N, d, b = int(r["N"]), int(r["d"]), int(r["b"])
        ss = select_swap(N, d * b + formula(N, d, b)["W"])
        extra = M.per_iteration(N, d, b, "qrom_select_swap")["qubits"] - formula(N, d, b)["qubits"]
        assert extra >= int(r["select_swap_extra_qubits"])
        if ss["extra_qubits"] >= ss["k_uncompute"] - 1:
            assert extra == int(r["select_swap_extra_qubits"])


def test_guard_refuses_u64_counts_without_calling_anb():
    r = M.anb_guarded((100, 2 ** 64, 10), 1 / 3)
    assert r["status"].startswith("unknown") and "2^64" in r["status"]
    r = M.anb_guarded((M.M11.SAFE_LOGICAL_QUBITS + 1, 10, 10), 1 / 3)
    assert r["status"].startswith("unknown")


def test_roadmap_summary_on_synthetic_rows():
    rows = []
    for log_n in M.LOG_NS:
        row = {"d": 8, "b": 5, "memory_model": "qrom_unary", "error_total": M.DEFAULT_BUDGET,
               "log2_N": log_n, "logical_qubits_prelayout": 100, "physical_qubits": 5000,
               "runtime_hours": 1.0, "fit_condition": ""}
        for g in A.ROADMAP:
            key = g.name.lower()
            row["fits_" + key] = g.name in ("Oxygen", "Neon") and log_n <= 20
            row["miss_" + key] = "" if row["fits_" + key] else (
                "anb limit" if g.name in ("Oxygen", "Neon") else "logical")
        rows.append(row)
    out = [r for r in M.roadmap_summary(rows) if r["d"] == 8 and r["memory_model"] == "qrom_unary"]
    neon = next(r for r in out if r["generation"] == "Neon")
    assert neon["largest_log2_N_fitting"] == 20 and neon["smallest_log2_N_fitting"] == 3
    assert neon["stops_because"] == "anb limit" and neon["contiguous_from_smallest"]
    carbon = next(r for r in out if r["generation"] == "Carbon")
    assert carbon["n_fitting"] == 0 and carbon["stops_because"] == "logical"


def test_m11_rows_against_the_roadmap():
    rows = M.m11_roadmap(with_qrom=False)
    # every headline row of M11's committed results, whatever schemes M11 covers
    with open(os.path.join(RESULTS, "m11_sieve_rows.csv"), newline="", encoding="utf-8") as f:
        headline = sum(1 for r in csv.DictReader(f) if r["headline"] == "yes")
    assert headline and len(rows) == headline
    assert all(r["first_generation"] == "none" for r in rows)
    unit = [r for r in rows if r["qram_mode"] == "unit"]
    assert unit and min(r["logical_over_neon"] for r in unit) > 100


def test_committed_tables_are_consistent():
    summary = _csv("m12_anb_roadmap.csv")
    assert len(summary) == len(M.PANELS) * len(M.MODELS) * len(A.ROADMAP)
    for r in summary:
        if r["memory_model"] == "qram_unit_cost" and int(r["n_fitting"]):
            assert r["fit_condition"].startswith("fits only with an external QRAM")
        if r["memory_model"] != "qram_unit_cost":
            assert r["fit_condition"] == ""
    searches = _csv("m12_anb_searches.csv")
    assert len(searches) == len(M.BUDGETS) * len(M.PANELS) * len(M.MODELS) * len(M.LOG_NS)


@needs_anb
def test_fit_reasons_against_the_estimator():
    carbon = next(g for g in A.ROADMAP if g.name == "Carbon")
    oxygen = next(g for g in A.ROADMAP if g.name == "Oxygen")
    # d = 8 unary QROM at N = 2^10 fits Carbon; at 2^13 it misses on physical qubits
    row = M.search_row(8, 5, "qrom_unary", 10, 1 / 3)
    assert row["fits_carbon"] and row["first_generation"] == "Carbon"
    s = M.search_counts(2 ** 13, 8, 5, "qrom_unary")
    counts = (s["qubits"], s["cx_total"], s["toffoli_total"])
    assert M.fit(counts, 1 / 3, carbon, M.anb_guarded(counts, 1 / 3)["status"]) == (False, "physical")
    # beyond the estimator's range: unary QROM at 2^30 is "unknown", not a fit
    big = M.search_row(8, 5, "qrom_unary", 30, 1 / 3)
    assert big["anb_status"].startswith("unknown") and big["first_generation"] == "none"
    # unit cost fits Oxygen at 2^40, but only with the list held outside the machine
    unit = M.search_row(64, 8, "qram_unit_cost", 40, 1 / 3)
    assert unit["fits_oxygen"] and unit["fit_condition"].startswith("fits only with an external")
    assert not M.fit((oxygen.logical_qubits + 1, 10, 10), 1 / 3, oxygen, "ok")[0]

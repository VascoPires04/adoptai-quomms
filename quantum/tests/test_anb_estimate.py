"""Tests for the M10 Alice & Bob roadmap estimate.

The pure mapping/roadmap tests run anywhere.  The gate-set test needs Qiskit (the
repository's ``qpython`` environment), and the estimator tests need ``anb-estimator``
(``quantum/requirements-anb.txt``); both are skipped when the package is absent.
"""
from __future__ import annotations

import pytest

from quantum import anb_estimate
from quantum.anb_estimate import (
    MAX_LOGICAL,
    MAX_PHYSICAL,
    ROADMAP,
    Instance,
    estimate,
    fit_generations,
    instance_from_key,
    load_instances,
    mlkem_rows,
)


def test_counts_mapping_and_oneq_formula():
    inst = Instance(key="synthetic", d=28, seed=0, coins=10, logical_qubits=100,
                    iterations=3, cx_per_iteration=1000, ccx_per_iteration=50,
                    x_per_iteration=40)
    # x + 4n + 3 per iteration, plus the initial H layer once
    assert inst.oneq_per_iteration == 40 + 40 + 3
    assert inst.oneq_total == 3 * 83 + 10
    assert inst.counts() == (100, 3000, 150)
    assert inst.counts(oneq_as_cx=True) == (100, 3000 + 259, 150)


def test_roadmap_is_the_six_generations():
    assert [g.name for g in ROADMAP] == [
        "Helium", "Lithium", "Beryllium", "Carbon", "Oxygen", "Neon"]
    assert MAX_LOGICAL == 2048
    assert MAX_PHYSICAL == 89600
    assert all(g.year >= 2026 for g in ROADMAP)


def test_fit_generations_logical_limit(monkeypatch):
    inst = Instance(key="synthetic", d=28, seed=0, coins=10, logical_qubits=1500,
                    iterations=1, cx_per_iteration=1000, ccx_per_iteration=50,
                    x_per_iteration=40)

    def fake_estimate(counts, error_total=1 / 3, max_physical_qubits=None):
        return {"physical_qubits": 10_000, "runtime_hours": 1.0}

    monkeypatch.setattr(anb_estimate, "estimate", fake_estimate)
    base, fits, first = fit_generations(inst)
    assert base["physical_qubits"] == 10_000
    by_name = {f["generation"]: f for f in fits}
    # only Neon has at least 1500 logical qubits (Oxygen has 1024)
    assert by_name["Oxygen"]["fits"] is False
    assert by_name["Oxygen"]["reason"] == "logical"
    assert by_name["Neon"]["fits"] is True
    assert first["generation"] == "Neon"


def test_fit_generations_physical_limit(monkeypatch):
    inst = Instance(key="synthetic", d=28, seed=0, coins=10, logical_qubits=4,
                    iterations=1, cx_per_iteration=1000, ccx_per_iteration=50,
                    x_per_iteration=40)

    def fake_estimate(counts, error_total=1 / 3, max_physical_qubits=None):
        physical = 80_000 if max_physical_qubits is None else max_physical_qubits
        if max_physical_qubits is not None and max_physical_qubits < 80_000:
            raise ValueError("too small")
        return {"physical_qubits": physical, "runtime_hours": 1.0}

    monkeypatch.setattr(anb_estimate, "estimate", fake_estimate)
    _, fits, first = fit_generations(inst)
    by_name = {f["generation"]: f for f in fits}
    assert by_name["Beryllium"]["fits"] is False
    assert by_name["Beryllium"]["reason"] == "physical"
    assert by_name["Carbon"]["reason"] == "physical"
    assert by_name["Neon"]["fits"] is True
    assert first["generation"] == "Neon"


def test_physical_shortfall(monkeypatch):
    inst = Instance(key="synthetic", d=28, seed=0, coins=10, logical_qubits=4,
                    iterations=1, cx_per_iteration=1000, ccx_per_iteration=50,
                    x_per_iteration=40)

    def fake_estimate(counts, error_total=1 / 3, max_physical_qubits=None):
        return {"physical_qubits": 90_000, "runtime_hours": 1.0}

    monkeypatch.setattr(anb_estimate, "estimate", fake_estimate)
    _, fits, _ = fit_generations(inst)
    neon = next(f for f in fits if f["generation"] == "Neon")
    assert neon["physical_shortfall"] == 400
    assert neon["fits"] is True


def test_measured_inputs_join():
    instances = load_instances()
    assert len(instances) == 30
    assert min(i.d for i in instances) == 28
    assert max(i.d for i in instances) == 56
    assert all(i.iterations > 0 and i.oneq_total > 0 for i in instances)


def test_instance_from_key_uses_measured_counts():
    inst = instance_from_key("d8_s0_b20", iterations=1)
    assert inst.coins > 0 and inst.logical_qubits > 0
    assert inst.counts()[1] == inst.cx_per_iteration
    assert inst.counts()[2] == inst.ccx_per_iteration


def test_gate_set_is_supported_by_the_estimator():
    pytest.importorskip("numpy")
    pytest.importorskip("qiskit")
    check = anb_estimate.gate_compatibility("d8_s0_b20")
    assert check["compatible"] is True
    assert check["unsupported_gates"] == []
    assert check["oneq_matches_formula"] is True
    assert check["oneq_over_twoq"] < 0.2


def test_estimator_smoke():
    pytest.importorskip("anb_estimator")
    result = estimate((20, 1000, 100), error_total=0.1)
    assert result["physical_qubits"] > 0
    assert result["runtime_hours"] > 0
    assert result["code_distance"] > 0


def test_mlkem_extrapolation_is_beyond_the_roadmap():
    pytest.importorskip("numpy")
    pytest.importorskip("anb_estimator")
    rows, fits = mlkem_rows()
    assert len(rows) == 9
    assert fits["oneq_ratio_max_measured"] > 0
    ablr = [r for r in rows if r["enumeration_fit"] == "ABLR21"]
    assert len(ablr) == 3
    assert all(r["logical_qubits"] > MAX_LOGICAL for r in ablr)
    assert all(r["physical_qubits"] > MAX_PHYSICAL for r in ablr)
    assert all(r["earliest_generation"] == "none" for r in ablr)
    assert all(r["full_counts_fit_u64"] is False for r in ablr)
    assert all(r["log10_years_no_depth"] > 20 for r in ablr)

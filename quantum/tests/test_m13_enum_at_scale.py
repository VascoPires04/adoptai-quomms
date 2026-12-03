"""Tests for M13: quantum/m13_enum_at_scale.py.

Pure-Python tests run anywhere (host .venv-anb and the container's `python`, which has
no Qiskit: m13 imports tag_oracle through a stub). The anb test needs anb-estimator and
is skipped without it; the built-circuit CX test needs Qiskit (container `qpython`).
"""
import csv
import importlib.util
import json
import math
import os

import numpy as np
import pytest

from quantum import m13_enum_at_scale as M
from quantum import tags

HAS_ANB = importlib.util.find_spec("anb_estimator") is not None
HAS_QISKIT = importlib.util.find_spec("qiskit") is not None
needs_anb = pytest.mark.skipif(not HAS_ANB, reason="anb-estimator not installed")
needs_qiskit = pytest.mark.skipif(not HAS_QISKIT, reason="qiskit not installed")

M8_CSV = os.path.join(M.REPO, "results", "quantum", "m8_tag_resources.csv")
ENUM_JSON = os.path.join(M.REPO, "results", "quantum", "enum_instances.json")


@pytest.fixture(scope="module")
def m8_instances():
    with open(ENUM_JSON) as f:
        db = {e["key"]: e for e in json.load(f)}
    with open(M8_CSV, newline="") as f:
        rows = list(csv.DictReader(f))
    return [(r, tags.make_instance(np.array(db[r["key"]]["basis"]), db[r["key"]]["R2"]))
            for r in rows]


def test_formula_reproduces_built_m8_circuits(m8_instances):
    """tag_oracle.formula (through m13's Qiskit-free import) gives the Toffolis of the
    built M8 circuits (results/quantum/m8_tag_resources.csv, measured)."""
    assert len(m8_instances) == 104
    for r, inst in m8_instances:
        f = M.T.formula(inst)
        assert f["oracle_toffoli"] == int(r["oracle_toffoli"]), r["key"]
        assert f["iteration_toffoli"] == int(r["iteration_toffoli"]), r["key"]
    r, inst = next((r, i) for r, i in m8_instances if r["key"] == "d8_s0_b20")
    assert M.T.formula(inst)["oracle_toffoli"] == 11612


def test_qubits_and_cx_match_built_m8_circuits(m8_instances):
    """Register sum and forward_cx equal qubits and oracle CX of all 104 built circuits."""
    for r, inst in m8_instances:
        assert M.logical_qubits(inst) == int(r["qubits"]), r["key"]
        assert M.iteration_cx(inst)["oracle_cx"] == int(r["cx"]), r["key"]


@needs_qiskit
def test_iteration_cx_matches_built_grover_iteration(m8_instances):
    """Oracle + diffusion CX equal one built Grover iteration (the initial H layer has no CX)."""
    for r, inst in m8_instances[:6]:
        qc, _ = M.T.grover_circuit(inst, 1, measure=False)
        ops = qc.count_ops()
        assert int(ops.get("cx", 0)) == M.iteration_cx(inst)["iteration_cx"]
        assert int(ops.get("ccx", 0)) == M.T.formula(inst)["iteration_toffoli"]
        assert qc.num_qubits == M.logical_qubits(inst)


@needs_qiskit
def test_iteration_counts_match_built_circuit_wx10():
    """wx = 10 (the x2_wx sensitivity): 2^10-entry centre lookups, built at small d."""
    with open(ENUM_JSON) as f:
        db = {e["key"]: e for e in json.load(f)}
    for key in ("d8_s0_b20", "d10_s0_b20"):
        e = db[key]
        inst = tags.make_instance(np.array(e["basis"]), e["R2"], wx=10)
        qc, _ = M.T.grover_circuit(inst, 1, measure=False)
        ops = qc.count_ops()
        assert int(ops.get("cx", 0)) == M.iteration_cx(inst)["iteration_cx"]
        assert int(ops.get("ccx", 0)) == M.T.formula(inst)["iteration_toffoli"]
        assert qc.num_qubits == M.logical_qubits(inst)


# Values printed by lattice-estimator 7d59f866655362ea8eab803dbc833710c2bc362a in the
# container (2026-12-03):
#   bash scripts/in-docker.sh sage -c "import sys; sys.path.insert(0,
#     '/work/external/lattice-estimator'); from estimator.reduction import ReductionCost
#     as RC; from estimator import simulator as S; [print(b, repr(float(RC.delta(b))))
#     for b in (100,406,626,878)]; r=S.GSA(50,25,3329,40); print(repr(float(r[0])),
#     repr(float(r[-1])))"
ESTIMATOR_DELTA = {100: 1.0092587210363348, 406: 1.003941190092091,
                   626: 1.0028950533554473, 878: 1.0022538432413102}
ESTIMATOR_GSA_50_25_3329_40 = (8492.706262450949, 682.0188582153394)


def test_delta_matches_lattice_estimator():
    for beta, v in ESTIMATOR_DELTA.items():
        assert M.delta_bkz(beta) == pytest.approx(v, rel=1e-13)
    r = M.gsa_estimator(50, 25, 3329, 40)
    assert r[0] == pytest.approx(ESTIMATOR_GSA_50_25_3329_40[0], rel=1e-12)
    assert r[-1] == pytest.approx(ESTIMATOR_GSA_50_25_3329_40[1], rel=1e-12)


def test_gsa_block_shape():
    r = M.gsa_block(406)
    assert len(r) == 406
    assert math.isclose(float(np.sum(np.log2(r))), 0.0, abs_tol=1e-8)     # unit volume
    assert r[0] / r[1] == pytest.approx(M.delta_bkz(406) ** 4)


def test_seed_determinism():
    a = M.modelled_instance(120, 0)
    b = M.modelled_instance(120, 0)
    c = M.modelled_instance(120, 1)
    assert np.array_equal(a.mu, b.mu) and np.array_equal(a.M, b.M)
    assert not np.array_equal(a.mu, c.mu)
    assert np.allclose(np.diag(a.mu), 1) and np.allclose(np.triu(a.mu, 1), 0)
    off = a.mu[np.tril_indices(120, -1)]
    assert off.min() >= -0.5 and off.max() <= 0.5
    assert M.instance_counts(120, 0) | {"seconds": 0} == M.instance_counts(120, 0) | {"seconds": 0}


def test_node_fits_as_coded_in_estimator():
    b = 500.0
    assert M.log2_enum_nodes("ABLR21", b) == pytest.approx(
        0.1250 * b * math.log2(b) - 0.654 * b + 25.84)
    assert M.log2_enum_nodes("ABFKSW20", b) == pytest.approx(
        0.125 * b * math.log2(b) - 0.547 * b + 10.4)
    # CheNgu12 docstring form 0.18728 b log2 b - 1.019 b + 16.10
    assert M.log2_enum_nodes("CheNgu12", b) == pytest.approx(
        0.18728 * b * math.log2(b) - 1.019 * b + 16.10, abs=0.2)
    n = M.log2_enum_nodes("ABLR21", 406)
    assert M.log2_grover_iterations(n) == pytest.approx(n / 2 + math.log2(math.pi / 4))
    assert M.log2_grover_iterations(4.0) == math.log2(math.ceil(math.pi / 4 * 4))


def test_row_count_and_labels():
    betas = M.read_betas()
    assert len(betas) == 12
    assert {b["param_set"]: b["beta"] for b in betas}["ML-KEM-512"] == 406
    ts = M.tasks(betas)
    assert len(ts) == 12 * 6
    # cheap stand-in counts (d = 60) keyed like the real run; build_rows takes beta from betas
    cache = {}
    counts = {}
    for t in ts:
        k = (t[1], t[2])
        if k not in cache:
            cache[k] = M.instance_counts(60, *k)
        counts[t] = cache[k]
    rows = M.build_rows(betas, counts, with_anb=False)
    head = [r for r in rows if r["headline"] == "yes"]
    assert len(head) == 12 * 3
    assert len(rows) == 12 * 3 * 6
    assert {(r["param_set"], r["enumeration_fit"]) for r in head} == {
        (b["param_set"], f) for b in betas for f in M.FITS}
    for r in rows:
        assert r["qram_mode"] == "none"
        assert r["basis_label"] == ("assumed (GSA profile at BKZ-beta, the lattice-estimator's "
                                    "model; random size-reduced mu)")
        assert r["iteration_mapping_label"].startswith("assumed")
        assert r["enumeration_fit_label"].startswith(
            f"estimated (published fit, {r['enumeration_fit']}; beta > 97 / > 92 branch")
        assert "extrapolated beyond the fits' data range" in r["enumeration_fit_label"]
        assert r["precision_label"].startswith("assumed")
        assert "not validated at d = beta" in r["precision_label"]
        assert r["coin_design_label"] == ("assumed (design_coins defaults, set on d <= 56; "
                                          "range tried: none)")
        assert "scale=0.85" in r["coin_design"] and "m_max=8" in r["coin_design"]
        assert "not a bound" in r["physical_scaled_label"] or r["physical_scaled_label"].startswith(
            "unknown")
        assert "lower bound" in r["grover_iterations_label"]
        assert "lower bound" in r["logical_per_search_label"]
        assert "2311.05801" not in json.dumps(r)
        assert set(r) - {"_it"} <= set(M.COLUMNS)
    for r in head:
        assert r["seed"] == 0 and r["precision"] == "base"
        assert r["seed_spread_label"] and r["precision_x2_label"]
        for v in ("x2_wx", "x2_F", "x2_G"):
            for q in ("iteration_toffoli", "iteration_cx"):
                assert float(r[f"precision_{v}_ratio_{q}"]) > 0
    assert not any("lower_bound" in c for c in M.COLUMNS)


def test_run_command_is_clean_clone():
    assert "scratchpad" not in M.RUN_COMMAND and "/tmp" not in M.RUN_COMMAND
    for part in ("git submodule update --init", "uv venv --python 3.11 .venv-anb",
                 "requirements-anb.txt", "scripts/provenance.sh", "quantum.m13_enum_at_scale"):
        assert part in M.RUN_COMMAND


def test_refuses_dirty_provenance(tmp_path):
    p = tmp_path / "prov.json"
    p.write_text(json.dumps({"repo_dirty": True}))
    assert M.main(["--provenance", str(p), "--out-dir", str(tmp_path)]) == 2
    assert not (tmp_path / M.OUT_NAME).exists()


@needs_anb
def test_anb_one_iteration():
    c = M.instance_counts(120, 0)
    p = M.physical(c, with_anb=True)
    assert p["status"] == "ok"
    assert p["physical_qubits"] > c["qubits"]
    assert p["runtime_seconds"] > 0

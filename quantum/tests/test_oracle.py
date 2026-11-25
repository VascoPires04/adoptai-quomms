"""Tests for the toy Grover oracle (quantum/oracle.py). Need Qiskit: run in the container."""
import numpy as np
import pytest

pytest.importorskip("qiskit")

from quantum.lattice_toy import partners, quantise  # noqa: E402
from quantum.oracle import (  # noqa: E402
    counts, formula, oracle_circuit, pad_list, run_reversible,
)


def random_problem(rng, N, d, b):
    top = 2 ** (b - 1) - 1
    v = rng.integers(-top, top + 1, size=d)
    L = rng.integers(-top, top + 1, size=(N, d))
    return v, L


@pytest.mark.parametrize("N,d,b,seed", [(4, 2, 3, 0), (8, 4, 4, 1), (8, 6, 5, 2), (16, 4, 3, 3)])
def test_oracle_phase_and_clean_work_registers(N, d, b, seed):
    # every basis input |i>|0>: phase -1 exactly on partners, all work registers back to 0
    rng = np.random.default_rng(seed)
    v, L = random_problem(rng, N, d, b)
    qc, lay = oracle_circuit(v, L, b)
    truth = partners(v, pad_list(L, 2 ** lay.n))
    for i in range(2 ** lay.n):
        out, phase = run_reversible(qc, i)
        assert out == i
        assert (phase == -1) == truth[i]


def test_oracle_marks_both_signs():
    # one entry reduces v by subtraction, one by addition, one is not a partner
    v = np.array([3, 0])
    L = np.array([[2, 0], [-2, 0], [0, 3], [0, 0]])
    qc, lay = oracle_circuit(v, L, 4)
    phases = [run_reversible(qc, i)[1] for i in range(4)]
    assert phases == [-1, -1, 1, 1]


@pytest.mark.parametrize("N,d,b", [(4, 2, 4), (16, 4, 5), (32, 3, 8)])
def test_formula_matches_built_circuit(N, d, b):
    # formula() assumes no zero coordinates (zeros let the circuit skip gates)
    rng = np.random.default_rng(N + d + b)
    top = 2 ** (b - 1) - 1
    v = rng.integers(1, top + 1, size=d) * rng.choice([-1, 1], size=d)
    L = rng.integers(1, top + 1, size=(N, d)) * rng.choice([-1, 1], size=(N, d))
    qc, _ = oracle_circuit(v, L, b)
    c, f = counts(qc), formula(N, d, b)
    assert c["toffoli"] == f["oracle_toffoli"]
    assert c["qubits"] == f["qubits"]


def test_quantise_fits_b_bits():
    rng = np.random.default_rng(7)
    v = rng.integers(-500, 500, size=8)
    L = rng.integers(-500, 500, size=(16, 8))
    for b in (3, 4, 5, 6):
        vq, Lq, _ = quantise(v, L, b)
        top = 2 ** (b - 1) - 1
        assert np.abs(vq).max() <= top and np.abs(Lq).max() <= top

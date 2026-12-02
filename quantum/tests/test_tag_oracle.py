"""Tests for the QRAM-free enumeration oracle (quantum/tags.py, quantum/tag_oracle.py).
Need Qiskit: run in the container (qpython -m pytest quantum/tests/test_tag_oracle.py)."""
from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("qiskit")

from quantum.tag_oracle import formula, forward_circuit, oracle_circuit, simulate, unslice  # noqa: E402
from quantum.tags import (  # noqa: E402
    Instance, all_coins, design_coins, emulate, encode, gso, make_instance, tags_from_coins,
)


def skewed_instance(seed, d=6, spread=40, R2=1.2, m_max=3, guard=None):
    """A basis of Z^d with unit Gram-Schmidt norms and large mu (lower triangular, unit diagonal):
    the shortest vectors +-e_i have large coefficients, so decoding overflows easily."""
    rng = np.random.default_rng(seed)
    B = np.eye(d, dtype=np.int64)
    for j in range(1, d):
        B[j, :j] = rng.integers(-spread, spread + 1, size=j)
    r, _ = gso(B)
    inst = make_instance(B, R2, coins=design_coins(r, R2, scale=1.0, m_max=m_max))
    if guard is not None:
        inst = Instance(B=inst.B, r=inst.r, mu=inst.mu, R2=inst.R2, coins=inst.coins,
                        fx=replace(inst.fx, guard=guard))
    return inst


def run(inst, coins):
    qc, _ = oracle_circuit(inst)
    coin_q = [qc.find_bit(q).index for q in qc.qregs[0]]
    S, phase = simulate(qc, coin_q, coins)
    work = [q for q in range(qc.num_qubits) if q not in set(coin_q)]
    dirty = sum(int(unslice(S[q], len(coins)).sum()) for q in work)
    return qc, unslice(phase, len(coins)), dirty


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_circuit_matches_emulator_on_every_coin_value(seed):
    inst = skewed_instance(seed)
    coins = all_coins(inst)
    em = emulate(inst, tags_from_coins(inst, coins))
    assert (~em["in_range"]).any(), "the test instance must exercise the range test"
    qc, phase, dirty = run(inst, coins)
    assert dirty == 0
    assert np.array_equal(phase, em["marked"])
    assert int(qc.count_ops().get("ccx", 0)) == formula(inst)["oracle_toffoli"]
    # the forward pass leaves every x_i, all wi bits, in the top of C_i
    fq, _ = forward_circuit(inst)
    fcoin = [fq.find_bit(q).index for q in fq.qregs[0]]
    S, _ = simulate(fq, fcoin, coins)
    C = [fq.find_bit(q).index for q in fq.qregs[1]]
    fx = inst.fx
    for i in range(inst.d):
        val = np.zeros(len(coins), dtype=np.int64)
        for k in range(fx.wi):
            val |= unslice(S[C[i * fx.Wc + fx.F + k]], len(coins)).astype(np.int64) << k
        assert np.array_equal(np.where(val >= 2 ** (fx.wi - 1), val - 2 ** fx.wi, val), em["x"][:, i])


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_marked_coins_decode_to_short_vectors(seed):
    # with the range test, a marked coin is a vector the norm test actually scored
    inst = skewed_instance(seed)
    em = emulate(inst, tags_from_coins(inst, all_coins(inst)))
    v = em["x"][em["marked"]] @ inst.B
    assert (np.einsum("ij,ij->i", v, v) <= 1.02 * inst.R2).all()


def test_without_guard_bits_wrapped_coefficients_are_marked():
    # the first version (guard = 0) marked coins whose wrapped coefficients give long vectors
    bad = 0
    for seed in range(3):
        inst = skewed_instance(seed, guard=0)
        em = emulate(inst, tags_from_coins(inst, all_coins(inst)))
        v = em["x"][em["marked"]] @ inst.B
        bad += int((np.einsum("ij,ij->i", v, v) > 4 * inst.R2).sum())
    assert bad > 0


def test_encode_inverts_the_decode_in_range():
    inst = skewed_instance(1)
    em = emulate(inst, tags_from_coins(inst, all_coins(inst)))
    for x in em["x"][em["in_range"]][:200]:
        t, ok = encode(inst, x)
        assert ok
        assert np.array_equal(emulate(inst, t[None, :])["x"][0], x)

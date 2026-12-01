"""Tests for quantum/model/ql26_keys.py: the exact nd of the key's rank-one submodule, and the
measured key statistics quoted in results/quantum_ql26_limits.md."""
import math

import numpy as np
import pytest

from quantum.model import ql26_keys as KS


def negacyclic_matrix(v):
    """Columns x^i v in Z[x]/(x^n + 1)."""
    n = len(v)
    cols = []
    for i in range(n):
        c = np.zeros(n)
        for j, a in enumerate(v):
            t = i + j
            c[t % n] += a if t < n else -a
        cols.append(c)
    return np.array(cols).T


@pytest.fixture(scope="module")
def rows():
    return {r["param_set"]: r for r in KS.build_rows()}


def test_spectrum_parseval():
    rng = np.random.default_rng(1)
    v = rng.integers(-3, 4, size=(4, 64)).astype(float)
    assert KS.spectrum(v).sum(axis=-1) == pytest.approx(64 * (v ** 2).sum(axis=-1))


@pytest.mark.parametrize("w", [1.0, 3.5, 10.0])
def test_nd_rank_one_equals_gram_determinant(w):
    rng = np.random.default_rng(2)
    n, k = 8, 3
    v = rng.integers(-3, 4, size=(k, n)).astype(float)
    gram = sum(negacyclic_matrix(p).T @ negacyclic_matrix(p) for p in v) + w * w * np.eye(n)
    sign, logdet = np.linalg.slogdet(gram)
    assert sign > 0
    nd_ref = math.exp(logdet / (2 * n))
    nd = KS.nd_rank_one(KS.spectrum(v[None]).sum(axis=1), w)[0]
    assert nd == pytest.approx(nd_ref, rel=1e-10)
    assert nd <= math.sqrt((v ** 2).sum() + w * w) + 1e-12      # Lemma 11.5(c)


def test_nd_embedding():
    lam, k, w = 57.7, 4, 28.0
    assert KS.nd_embedding(lam, k, w) == pytest.approx((lam ** k * w) ** (1 / (k + 1)))


def test_deterministic():
    a = KS.build_rows(keys=20, seed=7)
    b = KS.build_rows(keys=20, seed=7)
    assert a == b


def test_unique_radius(rows):
    # ML-KEM and AFS: every key outside lambda_q/2 >= ndmin/2. Maul (sigma = 1 mapping, k + 1
    # samples): every key inside.
    for name, r in rows.items():
        assert r["frac_outside_unique"] == (0.0 if name.startswith("Maul") else 1.0), name


def test_quoted_density_figures(rows):
    # w = lambda_q / 2: all ML-KEM-512/768 and AFS keys denser; ML-KEM-1024 at the edge.
    for name in ("ML-KEM-512", "ML-KEM-768", "AFS-MLKEM-1", "AFS-MLKEM-3", "AFS-MLKEM-5"):
        assert rows[name]["frac_denser_w_half_nd"] == 1.0
    r = rows["ML-KEM-1024"]
    assert 0.80 < r["frac_denser_w_half_nd"] < 0.95
    assert 0.98 < r["density_mean_w_half_nd"] < 1.0
    for r in rows.values():
        assert r["frac_denser_w_decoder"] == 1.0
        assert r["label"] == "measured"


def test_J_counts_parse(rows):
    for r in rows.values():
        counts = dict(map(int, x.split(":")) for x in r["J_key_counts"].split())
        assert sum(counts.values()) == r["keys"]
        assert min(counts) >= 1

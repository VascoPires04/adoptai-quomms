"""Tests for quantum/model/ql26_family.py: the closed-form Core-SVP against security-estimates,
and the family scan."""
import math
import sys
import warnings

import pytest

from quantum.model import ql26_family as F

SE = F.REPO / "external" / "security-estimates"


@pytest.fixture(scope="module")
def model_bkz():
    sys.dont_write_bytecode = True   # never write __pycache__ into external/
    if str(SE) not in sys.path:
        sys.path.insert(0, str(SE))
    warnings.filterwarnings("ignore", category=SyntaxWarning)
    import model_BKZ
    return model_BKZ


@pytest.fixture(scope="module")
def rows():
    return F.build_rows()


GRID = [(q, nq, n1, b) for q in (3329, 7681)
        for (nq, n1) in ((512, 513), (768, 769), (1024, 1025), (300, 513), (1, 257))
        for b in (60, 120, 250, 400, 600, 800) if b < nq + n1]


@pytest.mark.parametrize("q,nq,n1,b", GRID)
def test_closed_form_shape_equals_security_estimates(model_bkz, q, nq, n1, b):
    ref = math.log(model_bkz.BKZ_last_block_length(q, nq, n1, b))
    assert F.bkz_shape_last_block_log(q, nq, n1, b) == pytest.approx(ref, abs=1e-9)


@pytest.mark.parametrize("q,nq,n1,b", GRID)
def test_delta_equals_security_estimates(model_bkz, q, nq, n1, b):
    assert F.delta_bkz(b) == model_bkz.delta_BKZ(b)


@pytest.mark.parametrize("k,eta,beta", [(2, 3, 406), (3, 2, 626), (4, 2, 878)])
def test_beta_at_256_equals_core_svp_mlkem_csv(k, eta, beta):
    # results/core_svp_mlkem.csv, primal block sizes (security-estimates 75c2694)
    assert F.core_svp_primal_beta(3329, 256 * k, 256 * (k + 1), math.sqrt(eta / 2)) == beta


@pytest.mark.parametrize("k,eta,beta", [(2, 5, 386), (3, 4, 614), (4, 3, 832)])
def test_beta_at_256_equals_afs_params(k, eta, beta):
    # estimator/afs_params.py CORE_SVP_BETA, primal (security-estimates, AFS-MLKEM, q = 7681)
    assert F.core_svp_primal_beta(7681, 256 * k, 256 * (k + 1), math.sqrt(eta / 2)) == beta


def test_acceptance_is_monotone_in_b():
    n_lwe, max_m, s = 512, 768, math.sqrt(1.5)
    beta = F.core_svp_primal_beta(3329, n_lwe, max_m, s)
    for b in range(50, n_lwe + max_m - 1):
        assert F.primal_feasible(3329, n_lwe, max_m, s, b) == (b >= beta), b


def test_family_q_at_256_is_the_ml_kem_modulus():
    assert F.family_q(256) == 3329


def test_rows_cover_the_scan(rows):
    assert len(rows) == 3 * len(F.LOG2_N)
    assert {r["n"] for r in rows} == {2 ** a for a in F.LOG2_N}
    for r in rows:
        assert r["label"] == "estimated" and "assumed" in r["inputs"]


def test_summary_regression(rows):
    s = {x["family"]: x for x in F.build_summary(rows)}
    assert {k: v["first_log2_n_lm_holds"] for k, v in s.items()} == {
        "ML-KEM-512": 28, "ML-KEM-768": 28, "ML-KEM-1024": 28}
    assert {k: v["first_log2_n_lb_printed_not_above_core_q"] for k, v in s.items()} == {
        "ML-KEM-512": 16, "ML-KEM-768": 16, "ML-KEM-1024": 17}
    assert {k: v["first_log2_n_lb_chain_not_above_core_q"] for k, v in s.items()} == {
        "ML-KEM-512": 18, "ML-KEM-768": 19, "ML-KEM-1024": 20}
    assert all(v["first_log2_n_lm_holds_t0_packing"] is None for v in s.values())


def test_lower_bound_above_core_svp_below_the_crossover(rows):
    for r in rows:
        cross = {"ML-KEM-512": 16, "ML-KEM-768": 16, "ML-KEM-1024": 17}[r["family"]]
        assert r["lb_printed_above_core_q"] == (r["log2_n"] < cross), (r["family"], r["log2_n"])

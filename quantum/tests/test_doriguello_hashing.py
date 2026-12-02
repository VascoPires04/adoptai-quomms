"""Tests for M11 hashing rows: quantum/model/doriguello_hashing.py.

Targets: 2024/1692 Table 3 (p.38, NVSieve, |S| = 2.15e29) and Table 4 (p.40,
GaussSieve loop 1, |L| = 8.70e23), hashing columns, D = 400, one Grover
search, M = 1, QRAM priced.

Tolerance. The printed values have 3 significant figures, so a value is
rounded by up to 0.5 units in the last digit, that is up to 0.5 % of the
printed value (e.g. 1.35e15 covers 1.345e15 to 1.355e15, 0.37 %). The list
size |C| enters the Toffoli count as |C|^{3/2}, so a 0.5 % rounding of |C|
moves the Toffoli count by up to 0.75 %. We use 1 % for every value (as
Part B, test_doriguello.py). Observed: at most 0.4 % from the printed |C|
and 0.2 % for k, t, |C| from the Sec 8.2 rules.
"""
import math

import pytest

from quantum.model import constants_doriguello as K
from quantum.model import doriguello as G
from quantum.model import doriguello_hashing as H

REL = 0.01
LSH = [(s, h) for s in (G.NV, G.GAUSS) for h in (H.ANGULAR, H.SPHERICAL)]
ALL = [(s, h) for s in (G.NV, G.GAUSS) for h in (H.ANGULAR, H.SPHERICAL, H.LSF)]


def close(x, target, rel=REL):
    return abs(x - target) <= rel * abs(target)


def base_N(sieve):
    """Table 3 uses |S| = 2.15e29 (sourced test input, p.38); Table 4 the
    Gauss |L| formula (8.70e23, p.40)."""
    return K.TABLE3_NV_S if sieve == G.NV else 2.0 ** G.gauss_log2_L(400)


# --------------------------------------------------------------------------
# Published numbers: logical qubits and Toffoli from the printed |C|
# --------------------------------------------------------------------------

@pytest.mark.parametrize("sieve,hashing", ALL)
def test_table34_logical_qubits_and_toffoli_from_printed_C(sieve, hashing):
    """2024/1692 Tables 3 (p.38) and 4 (p.40): logical qubits and Toffoli
    count of one Grover search over the printed |C|."""
    p = H.PRINTED_D400[(sieve, hashing)]
    it = H.per_iteration(sieve, 400, p["C"])
    assert close(it["logical_qubits"], p["logical_qubits"])
    assert close(it["toffoli_per_search"], p["toffoli"])


@pytest.mark.parametrize("sieve,hashing", LSH)
def test_table34_k_t_C_from_rules(sieve, hashing):
    """k, t, |C| from the Sec 8.2 rules (items 11, 12 p.42), Eq. (1)/(3)
    (p.11-12) with our stated p2* method, reproduce the printed values."""
    p = H.PRINTED_D400[(sieve, hashing)]
    c = H.candidate_list(sieve, hashing, 400, N=base_N(sieve))
    assert c["k_printed"] == p["k"]
    assert close(c["t"], p["t"])
    assert close(c["C"], p["C"])


@pytest.mark.parametrize("sieve,hashing", LSH)
def test_table34_qubits_toffoli_from_rules(sieve, hashing):
    p = H.PRINTED_D400[(sieve, hashing)]
    c = H.candidate_list(sieve, hashing, 400, N=base_N(sieve))
    it = H.per_iteration(sieve, 400, c["C"])
    assert close(it["logical_qubits"], p["logical_qubits"])
    assert close(it["toffoli_per_search"], p["toffoli"])


def test_printed_k_from_printed_t():
    """k rules (p.11, p.12) at the printed t give the printed k after
    ceil (doriguello-hashing.md Sec 2.3)."""
    for (s, h), p in H.PRINTED_D400.items():
        if h == H.ANGULAR:
            assert math.ceil(H.k_angular(p["t"])) == p["k"]
        elif h == H.SPHERICAL:
            assert math.ceil(H.k_spherical(400, p["t"])) == p["k"]


def test_ceil_k_inside_p2_does_not_reproduce():
    """Documents the method choice: with ceil(k) inside p2* the printed |C|
    is far off (spherical Gauss by a factor > 100)."""
    p = H.PRINTED_D400[(G.GAUSS, H.SPHERICAL)]
    k = math.ceil(H.k_spherical(400, p["t"]))
    p2 = H.p2_star(H.SPHERICAL, 400, k, p["t"])
    assert base_N(G.GAUSS) * p2 < p["C"] / 100


def test_nv_balance_printed_form_is_off_by_sqrt_D():
    """Deviation recorded: item 11 prints D^2 |L| sqrt(|S| p2*) = k t |L|
    for NV. With the printed |C| and t it is off by sqrt(D) = 20; with |L| =
    D|S| under the root it holds."""
    p = H.PRINTED_D400[(G.NV, H.ANGULAR)]
    k = H.k_angular(p["t"])
    printed = 400**2 * math.sqrt(p["C"]) / (k * p["t"])
    ours = 400**2 * math.sqrt(400 * p["C"]) / (k * p["t"])
    assert close(printed, 1 / 20, 0.01)
    assert close(ours, 1.0, 0.01)


# --------------------------------------------------------------------------
# LSF
# --------------------------------------------------------------------------

def test_lsf_alpha_backsolved():
    """alpha from the printed t = 2.84e38 (Tables 3, 4) with
    t = ln(1/eps)/W_D(alpha, alpha, pi/3) (p.29). Recorded value 0.5134."""
    assert abs(H.LSF_ALPHA - 0.5134) < 5e-4
    t = H.lsf_params(400, 1.0)["t"]
    assert close(t, H.LSF_PRINTED_T, 1e-9)


@pytest.mark.parametrize("sieve", (G.NV, G.GAUSS))
def test_lsf_C_inconsistency_recorded(sieve):
    """With alpha back-solved from t, |C| = N t C_D^2 is 0.316 x the
    printed |C| for both sieves (doriguello-hashing.md Ambiguity 1)."""
    p = H.PRINTED_D400[(sieve, H.LSF)]
    c = H.candidate_list(sieve, H.LSF, 400, N=base_N(sieve))
    assert 0.30 < c["C"] / p["C"] < 0.33


# --------------------------------------------------------------------------
# Numerics and structure
# --------------------------------------------------------------------------

def test_p2_integral_converged():
    p = H.PRINTED_D400[(G.NV, H.ANGULAR)]
    k = H.k_angular(p["t"])
    a = H.p2_star(H.ANGULAR, 400, k, p["t"], panels=H.P2_PANELS)
    b = H.p2_star(H.ANGULAR, 400, k, p["t"], panels=4 * H.P2_PANELS)
    assert abs(a / b - 1) < 1e-6


@pytest.mark.parametrize("D", (300, 600, 900))
@pytest.mark.parametrize("lm", H.LIST_MODELS)
def test_solver_finds_balance_at_other_D(D, lm):
    for s in (G.NV, G.GAUSS):
        for h in (H.ANGULAR, H.SPHERICAL):
            c = H.candidate_list(s, h, D, lm)
            assert 0 < c["p2"] < 1
            assert c["C"] < c["N"]
            assert c["t"] > math.log(1 / H.EPS)


def test_t_grows_with_D():
    ts = [H.candidate_list(G.GAUSS, H.SPHERICAL, D)["t"] for D in (350, 450, 550)]
    assert ts[0] < ts[1] < ts[2]


def test_heuristic_list_size():
    assert H.base_log2_list(G.NV, 400, H.LIST_HEUR) == pytest.approx(
        200 * math.log2(4 / 3))
    assert H.base_log2_list(G.GAUSS, 400, H.LIST_FIT) == pytest.approx(
        G.gauss_log2_L(400))
    assert H.list_extrapolated(400, H.LIST_FIT) == "yes"
    assert H.list_extrapolated(60, H.LIST_FIT) == "no"
    assert H.list_extrapolated(400, H.LIST_HEUR) == "not a fit"


def test_per_iteration_times_Q_is_part_b_per_search():
    """Consistency with Part B: Toffoli per iteration x Q equals
    doriguello.per_search (unchanged)."""
    for qm in (K.QRAM_PRICED, K.QRAM_UNIT):
        it = H.per_iteration(G.GAUSS, 400, 5.0e14, qm)
        ps = G.per_search(G.GAUSS, 400, N=5.0e14, qram_mode=qm)
        assert it["toffoli_per_iteration"] * it["iterations"] == pytest.approx(
            ps["toffoli"], rel=1e-12)
        assert it["logical_qubits"] == ps["logical_qubits"]


# --------------------------------------------------------------------------
# CX rules (João's decision 1)
# --------------------------------------------------------------------------

def test_cx_parts_gauss_d400():
    k, D, N = 32, 400, 1e12
    cx = H.cx_per_iteration(G.GAUSS, D, N)
    n = math.ceil(math.log2(N))
    assert cx["qram"] == (N - 2) + k * N + (N - n - 1)        # Lemma 9 p.22
    assert cx["adders"] == (4 * D - 2) * 2 * (5 * k - 3)      # Gidney Fig 4(b)
    assert cx["mult_copy"] == 2 * D * (2 * k * k - 2 * k)     # p.19
    assert cx["mult_adders"] == 2 * D * (k - 1) * (5 * k - 6)
    assert cx["extra"] == 2 * D * k + 4                       # Table 2 p.26
    assert cx["diffusion"] == 0
    assert cx["total"] == sum(v for p, v in cx.items() if p != "total")


def test_cx_parts_nv_and_unit_cost():
    cx = H.cx_per_iteration(G.NV, 400, 1e12, K.QRAM_UNIT)
    assert cx["qram"] == 0
    assert cx["extra"] == 0
    assert cx["adders"] == 2 * 400 * 2 * (5 * 32 - 3)
    assert cx["mult_copy"] == 400 * (2 * 32 * 32 - 64)


def test_multiplier_internal_adders_match_sum():
    k = 32
    assert sum(2 * (5 * i - 3) for i in range(1, k)) == (k - 1) * (5 * k - 6)

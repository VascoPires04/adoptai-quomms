"""Tests for Part A: CL 2021/570 quantum gain ceiling."""
from collections import defaultdict

import pytest

from quantum.model import constants as C
from quantum.model.ceiling_cl import (
    bits_gained, build_rows, load_betas, load_core_svp_bits,
)
from quantum.model.d4f import d4f_ducas18, sieve_dim


@pytest.fixture(scope="module")
def rows():
    return build_rows()


@pytest.fixture(scope="module")
def betas():
    return {(b["level"], b["attack"]): b["beta"] for b in load_betas()}


# Full-precision values printed by lattice-estimator 7d59f86 in Sage:
#   scripts/in-docker.sh sage -c "import sys; sys.path.insert(0,'external/lattice-estimator'); from estimator.reduction import RC; print([repr(RC.Kyber.d4f(b)) for b in (500,406,626,878,403,620,868)])"
SAGE_D4F = {
    500: 42.597717988852594,
    406: 36.862806592219755,
    626: 50.00425162675986,
    878: 64.1115826362878,
    403: 36.6762711558392,
    620: 49.657770157898526,
    868: 63.566201093215064,
}


def test_d4f_matches_lattice_estimator_doctest():
    # lattice-estimator 7d59f86 estimator/reduction.py RC.Kyber.d4f doctest:
    # RC.Kyber.d4f(500) -> 42.597...
    # The doctest uses ELLIPSIS, i.e. a prefix match (truncation), not
    # rounding: the true value 42.59771... rounds to 42.598.
    assert repr(d4f_ducas18(500)).startswith("42.597")


@pytest.mark.parametrize("beta", sorted(SAGE_D4F))
def test_d4f_matches_sage_full_precision(beta):
    assert d4f_ducas18(beta) == pytest.approx(SAGE_D4F[beta], abs=1e-9)


def test_betas_read_from_csv(betas):
    # Brief: primal 406/626/878, dual 403/620/868 (security-estimates 75c2694).
    assert {k: v for k, v in betas.items() if k[1] == "primal"} == {
        (1, "primal"): 406, (3, "primal"): 626, (5, "primal"): 878}
    assert {k: v for k, v in betas.items() if k[1] == "dual"} == {
        (1, "dual"): 403, (3, "dual"): 620, (5, "dual"): 868}


@pytest.mark.parametrize("level", [1, 3, 5])
def test_laa16_point_reproduces_core_svp_gap(level, betas):
    # tau = 0.2653 ([Laa16], CL Fig 5 p.25), d = beta (no d4f):
    # round(Delta) must equal security-estimates classical - quantum bits
    # (118-107, 183-166, 256-232 = 11, 17, 24).
    beta = betas[(level, "primal")]
    cls, qnt = load_core_svp_bits()[(level, "primal")]
    expected = {1: 11, 3: 17, 5: 24}[level]
    assert cls - qnt == expected
    assert round(bits_gained(0.2653, sieve_dim(beta, "none"))) == expected


def test_cl_sec8_claim_128_to_124():
    # CL Sec 8 p.26: a 128-bit claim under 2^{0.2653 d} becomes 124 bits
    # under 2^{0.2570 d}.
    assert round(C.CL_SEC8_CLAIM_BEFORE * 0.2570 / 0.2653) == C.CL_SEC8_CLAIM_AFTER


def test_cor1_exponent_consistent():
    # CL Cor 1 proof p.3: 0.2570 + 0.0767/3 = 0.2826 (to 4 decimals).
    assert round(0.2570 + C.CL_COR1["M_prime"] / 3, 4) == C.CL_COR1["tau"]


def test_fig5_classical_point_gives_zero(rows):
    for r in rows:
        if r["M_prime"] == 0.0:
            assert r["delta_ceiling_bits"] == pytest.approx(0.0, abs=1e-12)


def test_delta_monotone_in_tau(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[(r["level"], r["attack"], r["d4f_edge"])].append(r)
    assert len(groups) == 12
    for key, rs in groups.items():
        rs = sorted(rs, key=lambda r: -r["tau"])  # tau decreasing
        deltas = [r["delta_ceiling_bits"] for r in rs]
        assert all(b > a for a, b in zip(deltas, deltas[1:])), key


def test_ducas18_edge_smaller_than_none(rows):
    by = {(r["level"], r["attack"], r["d4f_edge"], r["tau"], r["qram_model"]): r
          for r in rows}
    for (lvl, atk, edge, tau, qm), r in by.items():
        if edge != "ducas18":
            continue
        n = by[(lvl, atk, "none", tau, qm)]
        assert r["d"] < n["d"]
        if tau < C.CLASSICAL_SIEVE_EXP:
            assert r["delta_ceiling_bits"] < n["delta_ceiling_bits"]


@pytest.mark.parametrize("level,none_exp,d4f_exp,ducas_exp", [
    # Brief sanity values, primal, tau = 0.2570 (CL Thm 1).
    (1, 14.4, 37, 13.1),
    (3, 22.2, 50, 20.4),
    (5, 31.2, 64, 28.9),
])
def test_sanity_values_tau_02570(rows, level, none_exp, d4f_exp, ducas_exp):
    sel = {r["d4f_edge"]: r for r in rows
           if r["level"] == level and r["attack"] == "primal"
           and r["tau"] == 0.2570 and r["qram_model"] == C.CL_QRAM_MODEL_UNIT}
    assert round(sel["none"]["delta_ceiling_bits"], 1) == none_exp
    assert round(sel["ducas18"]["d4f"]) == d4f_exp
    assert round(sel["ducas18"]["delta_ceiling_bits"], 1) == ducas_exp


def test_every_row_labelled(rows):
    for r in rows:
        assert r["label"] == "estimated"
        assert r["cost_kind"] == C.COST_KIND
        for phrase in ("ceiling", "not physical cost", "not the BKZ loop",
                       "poly(d)", "no error correction"):
            assert phrase in r["cost_kind"]
        assert "QRAM" in r["qram_model"]
        assert "free" not in r["qram_model"].lower()


def test_csv_column_name():
    from quantum.model.ceiling_cl import COLUMNS
    assert "delta_ceiling_bits" in COLUMNS
    assert "bits_gained" not in COLUMNS


def test_cor1_rows_marked_derived(rows):
    cor1 = [r for r in rows if r["qram_model"] == C.CL_QRAM_MODEL_COR1]
    assert len(cor1) == 12
    for r in cor1:
        assert C.CL_COR1_DERIVED_NOTE in r["inputs"]
        assert "tau sourced CL 2021/570 Cor 1 p.3" in r["inputs"]
    for r in rows:
        if r["qram_model"] != C.CL_QRAM_MODEL_COR1:
            assert "derived" not in r["inputs"]


def test_d4f_docstring_example():
    import doctest
    import quantum.model.d4f as m
    res = doctest.testmod(m)
    assert res.attempted >= 1 and res.failed == 0

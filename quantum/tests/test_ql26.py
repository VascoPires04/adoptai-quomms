"""Tests for quantum/model/ql26.py: paper 1 (QL26) per parameter set, and the Part 1 copy counts.

Printed values come from the paper; constants_ql26.py gives the pages."""
import csv
import math

import pytest

from quantum.model import constants_ql26 as K
from quantum.model import ql26 as Q

NAMES = ["ML-KEM-512", "ML-KEM-768", "ML-KEM-1024", "AFS-MLKEM-1", "AFS-MLKEM-3",
         "AFS-MLKEM-5", "Maul512", "Maul768", "Maul1024"]


@pytest.fixture(scope="module")
def rows():
    return {r["param_set"]: r for r in Q.build_rows()}


# --------------------------------------------------------------------------
# Part 1: Table 5.1 and Section 8

def test_table51_m1024_matches_section8():
    t = Q.decoder(1024)
    assert (t["r"], t["lambda"], t["d"], t["kappa"]) == (1025, 40, 25600, 43)  # p.40
    assert round(t["log2_N"]) == K.SEC8_M1024["log2_N"]          # N ~ 2^841
    assert round(t["log2_copies"]) == K.SEC8_M1024["log2_copies"]  # N/2 ~ 2^840 copies


def test_table51_m9000_matches_section8():
    t = Q.decoder(9000)
    assert round(t["log2_N"]) == K.SEC8_M9000["log2_N"]            # N ~ 2^1288
    assert round(K.ZLIP_CLASSICAL_EXP * 9000) == K.SEC8_M9000["zlip_classical_bits"]


@pytest.mark.parametrize("exp,key", [(K.ZLIP_CLASSICAL_EXP, "0.146"),
                                     (K.ZLIP_QUANTUM_EXP, "0.1235")])
def test_crossovers_are_about_the_printed_values(exp, key):
    # p.40: "below 2^(0.146 m) only if m exceeds about 8800, ... 2^(0.1235 m) ... about 10 900"
    assert abs(Q.first_crossover(exp) - K.SEC8_CROSSOVER_ABOUT[key]) <= 150


def test_crossover_values_regression():
    assert Q.first_crossover(K.ZLIP_CLASSICAL_EXP) == 8795
    assert Q.first_crossover(K.ZLIP_QUANTUM_EXP) == 10856


@pytest.mark.parametrize("m", [1, 2, 16, 1024, 9000])
def test_lemma_51_bounds(m):
    t = Q.decoder(m)
    assert t["d"] >= 9 + 4 * math.log(t["r"])          # Lemma 5.1(a)
    assert 2 ** (t["kappa"] - 2) > t["R"]               # Lemma 5.1(a)
    assert t["log2_N"] <= 7 * t["lambda"] ** 2          # Lemma 5.1(b)


def test_rank_two_already_needs_about_2_to_the_71():
    assert 70.5 < Q.decoder(2)["log2_copies"] < 71.0


# --------------------------------------------------------------------------
# Definitions and helpers

def test_v_J_definition_11_7():
    assert K.v_J(1) == pytest.approx(2.0)
    vs = [K.v_J(j) for j in range(1, 200)]
    assert all(b < a for a, b in zip(vs, vs[1:])) and vs[-1] > 1.0      # Lemma 11.12(b)
    for j in range(1, 30):   # proof of Cor 11.17: v_j^(2j) = (j+1)^(j+1) / j^j
        assert K.v_J(j) ** (2 * j) == pytest.approx((j + 1) ** (j + 1) / j ** j, rel=1e-9)


@pytest.mark.parametrize("gamma", [1.05, 1.27, 1.47, 1.9])
def test_least_J_respects_lemma_11_12d(gamma):
    J = Q.least_J(gamma)
    assert K.v_J(J) < gamma and (J == 1 or K.v_J(J - 1) >= gamma)
    assert J < 1 + 3 / (2 * (gamma - 1)) * math.log(math.e / (gamma - 1))   # Theorem B(a)


@pytest.mark.parametrize("q,n,theta,f", [(3329, 256, math.sqrt(2), 2), (7681, 256, 2.0, 1),
                                         (9473, 256, math.sqrt(2), 2)])
def test_theta_q(q, n, theta, f):
    assert Q.theta_q(q, n) == (pytest.approx(theta), f)


def test_is_prime():
    assert [x for x in range(2, 40) if Q.is_prime(x)] == [2, 3, 5, 7, 11, 13, 17, 19, 23, 29,
                                                         31, 37]
    assert Q.is_prime(3329) and Q.is_prime(13958643737) and not Q.is_prime(3328)


def test_t0_paper_at_256():
    assert K.t0_paper(256) == pytest.approx(10 * (math.log(256) + 2))
    assert K.t0_paper(256) == pytest.approx(75.4518, abs=1e-4)


def test_t0_floor_R_is_the_threshold_for_Z_n():
    t = Q.t0_floor_R(256)
    assert t == pytest.approx(1.5076, abs=1e-3)

    def theta3n(x):
        return (1 + 2 * sum(math.exp(-math.pi * x * x * j * j) for j in range(1, 12))) ** 256
    assert theta3n(t) <= 1.5 < theta3n(t - 1e-6)


def test_t0_packing_is_the_threshold_of_the_integral_bound():
    t = Q.t0_packing(256)
    assert t == pytest.approx(9.479, abs=2e-3)
    assert Q._packing_integral_log(t, 256) <= math.log(0.5)
    assert Q._packing_integral_log(0.99 * t, 256) > math.log(0.5)


# --------------------------------------------------------------------------
# The nine parameter sets

def test_nine_rows(rows):
    assert list(rows) == NAMES


def test_large_modulus_fails_for_all_nine_with_printed_t0(rows):
    for name, r in rows.items():
        assert not r["lm_holds"], name
        assert -28.0 < r["lm_margin_bits"] < -13.0, name


@pytest.mark.parametrize("name,margin", [("ML-KEM-512", -13.75), ("ML-KEM-768", -20.37),
                                         ("ML-KEM-1024", -27.00), ("AFS-MLKEM-1", -13.04),
                                         ("Maul1024", -27.28)])
def test_large_modulus_margins(rows, name, margin):
    assert round(rows[name]["lm_margin_bits"], 2) == margin


def test_t0_window_straddles_every_threshold(rows):
    # Large modulus would hold with any valid t0 <= t0_max_for_lm. The best valid t0 lies in
    # [t0_floor_R, t0_packing], and every threshold lies inside: undecided, not "fails".
    for name, r in rows.items():
        assert r["t0_floor_R"] < r["t0_max_for_lm"] < r["t0_packing"], name
        assert -3.1 < r["lm_margin_bits_t0_packing"] < 0, name


def test_table_121_holds_for_ml_kem(rows):
    # p.77: "The conditions of Table 12.1 hold in all parameter sets and in the families"
    for name in NAMES[:3]:
        r = rows[name]
        assert r["table121_sigma_holds"]
        assert r["q"] >= K.TABLE121_Q_FACTOR * r["n"]


def test_theorem_91_applies_to_none(rows):
    assert not any(r["theorem91_holds"] for r in rows.values())


def test_unique_decoding_only_for_maul(rows):
    for name, r in rows.items():
        assert r["unique_decoding_possible"] == name.startswith("Maul"), name


@pytest.mark.parametrize("name,J", [("ML-KEM-512", 3), ("ML-KEM-768", 3), ("ML-KEM-1024", 6),
                                    ("AFS-MLKEM-1", 2), ("AFS-MLKEM-3", 3), ("AFS-MLKEM-5", 3),
                                    ("Maul512", 1), ("Maul768", 1), ("Maul1024", 1)])
def test_J_min(rows, name, J):
    r = rows[name]
    assert r["J_min"] == J
    assert r["kstar_min"] == max(r["k"] + 1, 2 * J - 1)


def test_nonvacuous_J_is_the_least_with_bound_below_one(rows):
    for name, r in rows.items():
        ps = next(p for p in Q.param_sets() if p.name == name)
        B0, p0 = Q.b0_p0(ps)
        J = r["J_nonvacuous"]
        assert r["failure_bound_nonvacuous"] < 1.0
        for j in range(r["J_min"], J):
            assert Q.failure_bound(j, r["small_ratio_max"], r["k"], r["n"], r["q"], B0, p0)[1] >= 1.0


def test_remark_239_printed_value_for_ml_kem_512(rows):
    # Sec 9.6 p.49: rank d + m + 1 = 5, n^(52 * 5^2) = 2^10400
    r = rows["ML-KEM-512"]
    assert r["query_rank"] == 5
    assert r["log2_rank_lb_printed"] == K.SEC96_MLKEM512_LOG2_RANK
    # p.10: ideals (k = 1) use rank-two lattices, n^(52 * 2^2) = n^208
    assert Q.log2_rank_lb_printed(2, 256) == 208 * 8


def test_chain_bound_is_stronger(rows):
    for r in rows.values():
        assert r["log2_rank_lb_chain"] > r["log2_rank_lb_printed"]


def test_lower_bound_far_above_core_svp(rows):
    for name, r in rows.items():
        assert r["gap_bits_printed"] > 10000, name


def test_core_svp_read_from_repository(rows):
    with open(Q.CORE_SVP_CSV, newline="") as f:
        q_rows = [x for x in csv.DictReader(f) if x["cost_model"].startswith("Core-SVP 0.265")]
    for name, level in (("ML-KEM-512", "1"), ("ML-KEM-768", "3"), ("ML-KEM-1024", "5")):
        assert rows[name]["core_svp_q_bits"] == min(int(x["bits"]) for x in q_rows
                                                    if x["level"] == level)
    assert (rows["ML-KEM-512"]["core_svp_q_bits"], rows["ML-KEM-512"]["core_svp_q_attack"]) == (106, "dual")


def test_meta_changed_paths_keeps_the_first_entry_intact():
    # Regression: stripping the output ate the leading space of " M ..." on the first line.
    from quantum.model.ql26_meta import changed_paths
    z = " M results/a.csv\0?? quantum/new.py\0R  results/b.csv\0quantum/old.py\0 M dash board.html\0"
    assert changed_paths(z) == ["results/a.csv", "quantum/new.py", "results/b.csv", "dash board.html"]
    assert changed_paths("") == []


def test_every_row_labelled(rows):
    for r in rows.values():
        assert r["label"] == "estimated"
        assert "lower bound" in r["cost_kind"] and "no cost estimate" in r["cost_kind"]
        assert "assumed" in r["inputs"] and "sourced" in r["inputs"]

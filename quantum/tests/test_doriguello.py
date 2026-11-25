"""Tests for Part B: Doriguello et al. 2024/1692 plain-sieve cost model.

Targets at D = 400 are Table 3 (p.38, NVSieve) and Table 4 (p.40,
GaussSieve loop 1), one Grover search with M = 1, QRAM priced, plus the
Sec 8.1 prose (p.36-39) and Sec 8.3 (p.45, D = 1000 depth terms).
Tolerance 1% unless stated. AV circuit times are not tested: the printed AV
times (p.37, p.39) are 1/4 of the printed formula, unexplained.
"""
import inspect
import math

import pytest

from quantum.model import constants_doriguello as K
from quantum.model import doriguello as G

REL = 0.01
HOUR = K.SECONDS_PER_HOUR
YEAR = K.SECONDS_PER_YEAR


def close(x, target, rel=REL):
    return abs(x - target) <= rel * abs(target)


# --------------------------------------------------------------------------
# NVSieve, D = 400, Table 3 input |S| = 2.15e29 (sourced test input, p.38)
# --------------------------------------------------------------------------

@pytest.fixture(scope="module")
def nv():
    ps = G.per_search(G.NV, 400, N=K.TABLE3_NV_S, M=1)
    return ps, G.physical(ps, G.BASELINE), G.physical(ps, G.AV)


@pytest.mark.parametrize("key", ["toffoli", "logical_qubits",
                                 "reaction_depth", "active_volume"])
def test_nv_logical_table3(nv, key):
    ps, _, _ = nv
    assert close(ps[key], K.TABLE3_NV[key])


def test_nv_baseline_table3(nv):
    _, b, _ = nv
    t = K.TABLE3_NV
    assert b["distance"] == t["baseline_distance"] == 34
    assert close(b["data_phys_qubits"], t["baseline_data_phys_qubits"])
    assert close(b["factory_phys_qubits"], t["baseline_factory_phys_qubits"])
    assert close(b["phys_qubits"], t["baseline_phys_qubits"])
    assert b["phys_qubits_complete"]
    assert close(b["final_time_s"] / HOUR, t["baseline_final_time_h"])
    # Factory count 8.54e28 with period 4d = 136, p.37 (the page prints
    # "4d = 132" at d = 34; only 136 reproduces 8.54e28).
    assert close(b["factory_count"], 8.54e28)


def test_nv_reaction_limit_and_av_final(nv):
    _, b, a = nv
    t = K.TABLE3_NV
    assert close(a["reaction_limit_s"] / HOUR, t["reaction_limit_h"])
    assert close(a["reaction_limit_s"] / YEAR, 52_000)        # p.37
    assert b["reaction_limit_s"] == a["reaction_limit_s"]
    assert close(a["final_time_s"] / HOUR, t["av_final_time_h"])
    assert close(a["final_time_quarter_s"] / HOUR, t["av_final_time_h"])


def test_nv_av_distance_expected_deviation(nv):
    """Expected deviation, sourced value kept in the table-as-printed CSV
    rows. The rule 2 AV d p_L(d) <= 1e-3 (Sec 8.1.1 p.37) gives d = 33;
    Table 3 p.38 reports 34. Our AV qubits are about 6% below 9.95e32."""
    _, _, a = nv
    assert a["distance"] == 33
    gap = 1 - a["phys_qubits"] / K.TABLE3_NV_AV_PHYS_QUBITS
    assert 0.05 < gap < 0.07
    assert K.TABLE3_NV_AV_DISTANCE == 34
    assert K.TABLE3_NV_AV_PHYS_QUBITS == 9.95e32


def test_nv_formula_list_size_gap():
    """Formula |S| = 2.108e29 (Sec 8.2 item 4 p.41) gives a Toffoli count
    about 2.9% below the Table 3 value, which uses |S| = 2.15e29 (p.38);
    2% list-size gap, so 2.15e29 is used only as a test input."""
    S = G.search_list_size(G.NV, 400)
    assert close(S, 2.108e29, rel=0.001)
    ps = G.per_search(G.NV, 400)
    gap = 1 - ps["toffoli"] / K.TABLE3_NV["toffoli"]
    assert abs(gap - 0.029) < 0.002


# --------------------------------------------------------------------------
# GaussSieve, D = 400, formula |L| = 8.70e23
# --------------------------------------------------------------------------

@pytest.fixture(scope="module")
def gauss():
    out = {}
    for loop in (1, 2):
        ps = G.per_search(G.GAUSS, 400, M=1, loop=loop)
        out[loop] = (ps, G.physical(ps, G.BASELINE), G.physical(ps, G.AV))
    return out


def test_gauss_list_size():
    assert close(G.search_list_size(G.GAUSS, 400), 8.70e23, rel=0.001)


@pytest.mark.parametrize("key", ["toffoli", "logical_qubits",
                                 "reaction_depth", "active_volume"])
def test_gauss_loop1_logical_table4(gauss, key):
    ps, _, _ = gauss[1]
    assert close(ps[key], K.TABLE4_GAUSS[key])


def test_gauss_loop1_physical_table4(gauss):
    _, b, a = gauss[1]
    t = K.TABLE4_GAUSS
    assert b["distance"] == t["baseline_distance"] == 29
    assert a["distance"] == t["av_distance"] == 28
    assert close(b["phys_qubits"], t["baseline_phys_qubits"])
    assert b["phys_qubits_complete"]
    assert close(b["data_phys_qubits"], 5.85e27)              # p.39
    assert close(b["factory_phys_qubits"], 3.03e28)           # p.39
    assert close(a["phys_qubits"], t["av_phys_qubits"])
    assert close(b["final_time_s"] / HOUR, t["baseline_final_time_h"])
    assert close(a["reaction_limit_s"] / HOUR, t["reaction_limit_h"])
    assert close(a["reaction_limit_s"] / YEAR, 96)            # p.39
    assert close(a["final_time_s"] / HOUR, t["av_final_time_h"])
    assert close(a["final_time_quarter_s"] / HOUR, t["av_final_time_h"])


def test_gauss_loop2_toffoli_and_av(gauss):
    ps, _, _ = gauss[2]
    assert close(ps["toffoli"], 2.51e36)                      # p.38
    assert close(ps["active_volume"], 3.47e38)                # p.39


def test_gauss_loop1_uses_most_qubits(gauss):
    # p.38: loop 1 uses the most qubits. The QRAM terms are equal, so
    # compare the rest (floats cannot resolve them next to 4|L|).
    rest = {loop: sum(v for k, v in gauss[loop][0]["terms"]["qubits"].items()
                      if k != "qram") for loop in (1, 2)}
    assert rest[1] > rest[2]


def test_sec83_depth_terms_D1000():
    ps = G.per_search(G.GAUSS, 1000, loop=1)
    dep = ps["terms"]["depth"]
    assert dep["qram"] == K.SEC83_D1000_QRAM_DEPTH_TERM == 390
    arith = dep["adders"] + dep["mult"]
    assert arith == pytest.approx(K.SEC83_D1000_ARITH_DEPTH_TERM)


# --------------------------------------------------------------------------
# QRAM access at unit cost
# --------------------------------------------------------------------------

@pytest.mark.parametrize("sieve,loop", [(G.NV, 1), (G.GAUSS, 1),
                                        (G.GAUSS, 2)])
def test_unit_cost_lower_than_priced(sieve, loop):
    pr = G.per_search(sieve, 400, loop=loop, qram_mode=K.QRAM_PRICED)
    un = G.per_search(sieve, 400, loop=loop, qram_mode=K.QRAM_UNIT)
    for key in ("toffoli", "logical_qubits", "active_volume",
                "reaction_depth"):
        assert un[key] < pr[key]
    assert un["Q"] == pr["Q"]
    assert un["terms"]["toffoli"]["diffusion"] > 0
    assert un["toffoli"] > 0
    assert un["toffoli_width"] is None
    # Model output: estimated; the unit-cost QRAM is an assumed input named
    # in the source string.
    assert un["label"] == "estimated"
    assert G.UNIT_QRAM_ASSUMED in un["source"]
    assert pr["label"] == "estimated"
    assert G.UNIT_QRAM_ASSUMED not in pr["source"]
    for arch in (G.BASELINE, G.AV):
        ph = G.physical(un, arch)
        assert ph["label"] == "estimated"
        assert G.UNIT_QRAM_ASSUMED in ph["source"]


def test_unit_cost_baseline_factories_unknown():
    un = G.per_search(G.GAUSS, 400, qram_mode=K.QRAM_UNIT)
    b = G.physical(un, G.BASELINE)
    assert b["factory_phys_qubits"] is None
    assert not b["phys_qubits_complete"]
    assert "lower bound" in b["phys_qubits_note"]
    assert b["phys_qubits"] == b["data_phys_qubits"]


def test_factory_unknown_at_other_distance():
    # NV at D = 300 needs a distance other than 34 or 29.
    ps = G.per_search(G.NV, 300)
    b = G.physical(ps, G.BASELINE)
    assert b["distance"] not in K.BASELINE_FACTORIES
    assert b["factory_phys_qubits"] is None
    assert "factory footprint unknown at this d" in b["phys_qubits_note"]


# --------------------------------------------------------------------------
# Grover query counts (Fact 7 p.21)
# --------------------------------------------------------------------------

def test_grover_queries():
    N = 1e20
    assert G.grover_queries(N, 1) == math.ceil(3.1 * 1e10)
    q0 = G.grover_queries(N, 0)
    assert q0 == math.ceil(9.2 * 1e10 * math.log(1e3, 3))
    assert q0 / G.grover_queries(N, 1) == pytest.approx(9.2 * 6.2877 / 3.1,
                                                        rel=1e-4)


# --------------------------------------------------------------------------
# Whole run and classical sanity
# --------------------------------------------------------------------------

@pytest.mark.parametrize("mode", [K.QRAM_PRICED, K.QRAM_UNIT])
def test_whole_run_nv(mode):
    D = 400
    w = G.whole_run(G.NV, D, qram_mode=mode)
    S = G.search_list_size(G.NV, D)
    assert 2 ** w["log2_searches"] == pytest.approx(S * D * (D + 1) / 2,
                                                    rel=1e-9)
    s = w["searches"]["search_M1"]
    for arch in (G.BASELINE, G.AV):
        t = s[arch]["final_time_s"]
        assert w[f"{arch}_log2_final_time_s"] == pytest.approx(
            math.log2(S * D * (D + 1) / 2 * t), abs=1e-9)
    assert w["label"] == "estimated"
    assert w["source"].startswith("whole run assumed")
    assert (G.UNIT_QRAM_ASSUMED in w["source"]) == (mode == K.QRAM_UNIT)


@pytest.mark.parametrize("mode", [K.QRAM_PRICED, K.QRAM_UNIT])
def test_whole_run_gauss(mode):
    D = 400
    w = G.whole_run(G.GAUSS, D, qram_mode=mode)
    I = 2 ** G.gauss_log2_I(D)
    s = w["searches"]
    for arch in (G.BASELINE, G.AV):
        t = (9 * s["loop1_M1"][arch]["final_time_s"]
             + s["loop1_M0"][arch]["final_time_s"]
             + s["loop2_M0"][arch]["final_time_s"])
        assert w[f"{arch}_log2_final_time_s"] == pytest.approx(
            math.log2(I * t), abs=1e-9)
        assert w[f"{arch}_phys_qubits"] == max(
            x[arch]["phys_qubits"] for x in s.values())
    assert s["loop1_M0"]["ps"]["M"] == 0 and s["loop2_M0"]["ps"]["M"] == 0
    assert s["loop2_M0"]["ps"]["loop"] == 2
    assert w["label"] == "estimated"
    assert w["source"].startswith("whole run assumed")


def test_gauss_fit_0491_ratio():
    a = G.whole_run(G.GAUSS, 400, gauss_fit="0.335")
    b = G.whole_run(G.GAUSS, 400, gauss_fit="0.491")
    for key in ("baseline_log2_final_time_s", "av_log2_final_time_s"):
        assert b[key] - a[key] == pytest.approx(0.156, abs=1e-9)
    ca = G.classical_time(G.GAUSS, 400, gauss_fit="0.335")
    cb = G.classical_time(G.GAUSS, 400, gauss_fit="0.491")
    assert cb["log2_time_s"] - ca["log2_time_s"] == pytest.approx(0.156)


def test_classical_nv_mult_ratio():
    for D in (100, 400):
        ours = G.classical_time(G.NV, D, nv_mult="ours")
        pr = G.classical_time(G.NV, D, nv_mult="printed")
        assert 2 ** (pr["log2_mults"] - ours["log2_mults"]) == pytest.approx(D)
        assert ours["label"] == "estimated" and pr["label"] == "estimated"
        assert "our count" in ours["source"]
        assert "Table 5 p.42 as printed" in pr["source"]
        assert "used as a sensitivity" in pr["source"]
        assert "our count assumed" not in ours["source"]


def test_classical_label_and_fit_range():
    """classical_time always returns "estimated" (no fit range is stated
    in 2024/1692); D > 71 is flagged as an extrapolated fit."""
    for sieve in (G.NV, G.GAUSS):
        for D in (60, 71, 72, 400):
            c = G.classical_time(sieve, D)
            assert c["label"] == "estimated"
            assert "Table 5 p.42 as printed" in c["source"]
            assert c["extrapolated"] == (D > 71)
            assert ("extrapolated fit" in c["source"]) == (D > 71)
            assert c["source"].count(K.FIT_RANGE_TEXT) == 1
    assert K.FIT_D_MAX == 71
    assert K.FIT_RANGE_TEXT == (
        "fit range taken as D <= 71 (assumed; Appendix A simulation range "
        "40 <= D <= 71, 2024/1692 App A p.61; the paper states no fit "
        "range); D > 71 extrapolated")


def test_classical_gauss_formula():
    D = 400
    c = G.classical_time(G.GAUSS, D)
    IL = 2 ** (G.gauss_log2_I(D) + G.gauss_log2_L(D))
    cycles = (41 * D - 19) * IL * 1 + 21 * D * IL * 4
    assert c["log2_time_s"] == pytest.approx(math.log2(cycles / 6e9))


# --------------------------------------------------------------------------
# Labels and wording
# --------------------------------------------------------------------------

def _all_results():
    D = 400
    out = []
    for mode in (K.QRAM_PRICED, K.QRAM_UNIT):
        for sieve, loops in ((G.NV, (1,)), (G.GAUSS, (1, 2))):
            for loop in loops:
                for M in (0, 1):
                    ps = G.per_search(sieve, D, M=M, loop=loop,
                                      qram_mode=mode)
                    out += [ps, G.physical(ps, G.BASELINE),
                            G.physical(ps, G.AV)]
        out += [G.whole_run(G.NV, D, mode), G.whole_run(G.GAUSS, D, mode)]
    out += [G.classical_time(G.NV, D, "ours"),
            G.classical_time(G.NV, D, "printed"),
            G.classical_time(G.GAUSS, D)]
    return out


def test_every_result_labelled():
    for r in _all_results():
        assert r["label"] in {"sourced", "estimated", "assumed"}
        assert "2024/1692" in r["source"] and "p." in r["source"]
        for key in ("cost_kind", "qram_model", "ec_model"):
            assert isinstance(r[key], str) and r[key]


def test_no_forbidden_wording():
    texts = [str(r) for r in _all_results()]
    texts += [inspect.getsource(G), inspect.getsource(K)]
    for t in texts:
        assert "qram free" not in t.lower()

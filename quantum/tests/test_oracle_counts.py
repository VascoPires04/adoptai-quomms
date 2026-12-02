"""Closed-form counts of the sieve search oracle against the measured M3 circuits.

No Qiskit needed: the checks read the committed ``results/quantum/m3_resources.csv``.
(``test_oracle.py`` checks ``formula`` against freshly built circuits, with Qiskit.)
"""
import csv
import os

from quantum import oracle_counts as OC

M3 = os.path.join(os.path.dirname(__file__), "..", "..", "results", "quantum",
                  "m3_resources.csv")


def _m3_rows():
    with open(M3, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_toffoli_and_qubits_match_every_m3_circuit():
    rows = _m3_rows()
    assert len(rows) == 135
    for r in rows:
        N, d, b = int(r["N"]), int(r["d"]), int(r["b"])
        f = OC.formula(N, d, b)
        assert f["oracle_toffoli"] == int(r["oracle_toffoli"]), r
        assert f["qubits"] == int(r["qubits"]), r
        assert f["W"] == int(r["W"])


def test_cx_estimate_within_band_of_m3_circuits():
    # measured / estimated oracle CX: 0.815 to 1.053 (median 0.959) on the 135 circuits
    ratios = []
    for r in _m3_rows():
        c = OC.cx_formula(int(r["N"]), int(r["d"]), int(r["b"]))
        ratios.append(int(r["oracle_cx"]) / c["oracle_cx_naive_qrom"])
    assert 0.80 <= min(ratios) and max(ratios) <= 1.10
    ratios.sort()
    assert 0.93 <= ratios[len(ratios) // 2] <= 0.99


def test_select_swap_is_m4s():
    # Berry et al. 2019 clean QROAM, as m4_compare used it before the move
    ss = OC.select_swap(2 ** 20, 64 * 8 + 23)
    assert ss["k"] == 32 and ss["k_uncompute"] == 1024
    assert ss["compute"] == 2 ** 20 // 32 + 535 * 31
    assert ss["uncompute"] == 2 ** 20 // 1024 + 1024
    assert ss["extra_qubits"] == 31 * 535

"""Closed-form gate counts of the part 1 oracle (oracle.py), without Qiskit.

``acc_width``, ``mcx_toffoli`` and ``formula`` moved here unchanged from ``oracle.py``, and
``select_swap`` unchanged from ``m4_compare.py``; both modules import them from here. They
live in a module of their own so that M12 can use them from the anb-estimator environment
(``.venv-anb``, Python 3.11), which has no Qiskit.

``formula`` reproduces the Toffoli counts of the built circuits exactly (checked in M3).
``cx_formula`` is new: it estimates the CX counts, which depend on the data.

* Arithmetic: each controlled constant addition is one Cuccaro adder (4W CX: W MAJ and W UMA
  blocks of 2 CX each, exact) plus the load and unload of the constant into the scratch
  register (2 CX per set bit; estimated as W in all, half of the 2W bits set).
* Lookup data: every entry XORs its d*b + W data bits into the target registers with one CX
  per set bit, estimated as m/2 per entry (half the bits set).

On the 135 circuits of M3 (random data with no zero coordinate, as in M3) the measured
oracle CX count is 0.82 to 1.05 times this estimate (median 0.96);
``quantum/tests/test_oracle_counts.py`` checks that band against ``m3_resources.csv``.
"""
import math


def acc_width(d, b):
    # |T| <= ‖w‖² + 2 |<v,w>| <= 3 d 4^(b-1) when |v_j|, |w_j| <= 2^(b-1); one more bit for the sign
    bound = 3 * d * 4 ** (b - 1)
    return math.ceil(math.log2(bound + 1)) + 1


# These reproduce the Toffoli counts of the circuits of oracle.py (checked exactly in M3), so
# the cost can be extended to sizes too large to build. They assume every entry is non-zero and
# every coordinate of v is non-zero (otherwise some gates are skipped and counts are lower).

def mcx_toffoli(k):
    return 0 if k <= 1 else (1 if k == 2 else 2 * k - 3)


def formula(N, d, b, both_signs=True):
    n = max(1, math.ceil(math.log2(N)))
    N = 2 ** n
    W = acc_width(d, b)
    passes = 3 if both_signs else 2
    qrom_load = N * 2 * mcx_toffoli(n)            # per load (naive QROM)
    arith_pass = d * b * 2 * W                    # one inner-product pass
    diff = mcx_toffoli(n - 1)
    oracle_t = 2 * qrom_load + passes * arith_pass
    return {"n": n, "N": N, "W": W,
            "qubits": n + d * b + 2 * W + 2 + max(n - 2, 0),
            "qrom_load_toffoli": qrom_load,
            "arith_pass_toffoli": arith_pass,
            "arith_toffoli": passes * arith_pass,
            "diffusion_toffoli": diff,
            "oracle_toffoli": oracle_t,
            "iteration_toffoli": oracle_t + diff}


def cx_formula(N, d, b, both_signs=True):
    """Estimated CX counts (see the module docstring); estimated, not measured."""
    f = formula(N, d, b, both_signs)
    W, N = f["W"], f["N"]
    passes = 3 if both_signs else 2
    m = d * b + W                                  # data bits per entry: w and ‖w‖²
    arith_pass = d * b * (4 * W + W)               # Cuccaro 4W + constant load/unload ~W
    data_per_lookup = N * m // 2                   # one CX per set data bit, half set
    return {"m": m,
            "arith_pass_cx": arith_pass,
            "arith_cx": passes * arith_pass,
            "data_cx_per_lookup": data_per_lookup,
            "oracle_cx_naive_qrom": 2 * data_per_lookup + passes * arith_pass}


def select_swap(N, m):
    # Berry et al. 2019 Sec 3.1 p.9: clean-ancilla QROAM, Toffoli counts minimised over k, k'
    ks = [2 ** j for j in range(int(math.log2(N)) + 1)]
    k = min(ks, key=lambda k: math.ceil(N / k) + m * (k - 1))
    ku = min(ks, key=lambda k: math.ceil(N / k) + k)
    return {"compute": math.ceil(N / k) + m * (k - 1), "uncompute": math.ceil(N / ku) + ku,
            "k": k, "k_uncompute": ku, "extra_qubits": (k - 1) * m}

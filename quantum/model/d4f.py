"""Dimensions for free (d4f): how much smaller the sieve is than the block.

Two band edges (see constants.D4F_EDGES):

  none    : d4f = 0, so the sieve dimension d = beta. assumed.
            security-estimates Core-SVP convention (model_BKZ.py sieves the
            full block, no d4f).
  ducas18 : d4f(beta) = max( beta ln(4/3) / ln(beta / (2 pi e)), 0 ).
            estimated. Same formula as lattice-estimator RC.Kyber.d4f
            (estimator/reduction.py lines 753-768, cites [EC:Ducas18]),
            commit constants.LATTICE_ESTIMATOR_COMMIT. Kept as an unfloored
            float, as the estimator does at line 800 (beta_ = beta - d4f).

Ducas18 (EC 2018) is not in docs/papers/. The formula here is taken from
the pinned lattice-estimator code, not checked against the paper.
"""
import math

from . import constants as C


def d4f_ducas18(beta: float) -> float:
    """lattice-estimator RC.Kyber.d4f, reimplemented in stdlib math.

    The estimator doctest prints "42.597..." (ELLIPSIS, a prefix match).
    The full value is 42.5977..., which rounds to 42.598, so compare a prefix:

    >>> repr(d4f_ducas18(500))[:6]
    '42.597'
    """
    return max(beta * math.log(4 / 3.0) / math.log(beta / (2 * math.pi * math.e)), 0.0)


def d4f(beta: float, edge: str) -> float:
    """d4f for one band edge."""
    if edge == "none":
        return 0.0
    if edge == "ducas18":
        return d4f_ducas18(beta)
    raise ValueError(f"unknown d4f edge {edge!r}, expected one of {C.D4F_EDGES}")


def sieve_dim(beta: float, edge: str) -> float:
    """Sieving dimension d = beta - d4f(beta). Float, not floored."""
    return beta - d4f(beta, edge)

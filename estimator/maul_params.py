"""Maul (DAKE, eprint 2025/1755) parameters and the Hint-MLWE to MLWE mapping.

Stdlib only. Imported by maul_lattice.sage and by the tests.

Source: Beguinet et al., "Bandwidth-Efficient (U)AKE from Double-KEM"
(eprint 2025/1755, docs/papers/2025-1755_DAKE.pdf).
  Table 5, paper page 20 (PDF page 20): n, k, q, B, D, (du, dv), bikz, failure, sizes.
  Section 5.3 (p. 19-20): parameter selection.
  Section 5.4 (p. 20), Heuristics 1 to 3: Hint-MLWE with (sigma_1, sigma_2 = sqrt(n) sigma_1^2)
      is treated as MLWE with sigma = sigma_1 / sqrt(2), because
      1/sigma^2 = 1/sigma_1^2 + s_1(H)^2 / sigma_2^2 and s_1(H)^2 ~ n sigma_1^2
      give 1/sigma^2 = 2 / sigma_1^2.
  Theorem 5 (p. 19): the Hint-MLWE instance has parameters R, k, k+1 (m = k+1 ring samples).
  B4 = centered binomial with eta = 4: variance eta/2 = 2, so sigma_1 = sqrt(2).
Label for the bikz and failure values below: sourced (Table 5).
"""
from math import sqrt

N = 256  # ring dimension, Table 5

# level -> parameters. bikz, failure_log2, pk, ct are the sourced Table 5 values.
MAUL = {
    "Maul512":  dict(level="1", k=2, q=7681, eta=4, du=10, dv=4,
                     bikz=337, failure_log2=-150, pk=826,  ct=896),
    "Maul768":  dict(level="3", k=3, q=7681, eta=4, du=11, dv=6,
                     bikz=557, failure_log2=-196, pk=1240, ct=1440),
    "Maul1024": dict(level="5", k=4, q=9473, eta=4, du=12, dv=5,
                     bikz=766, failure_log2=-257, pk=1691, ct=1856),
}

TABLE5_SOURCE = "eprint 2025/1755 Table 5, p. 20"
MAPPING_SOURCE = "eprint 2025/1755 Sec. 5.4 Heuristics 1-3, p. 20"


def sigma1(eta):
    """Std deviation of the centered binomial B_eta: sqrt(eta/2)."""
    return sqrt(eta / 2.0)


def sigma_mlwe(eta):
    """sigma = sigma_1 / sqrt(2) (Sec. 5.4, Heuristics 2-3). For eta = 4 this is 1."""
    return sigma1(eta) / sqrt(2.0)


def mlwe_shape(name):
    """(n, q, m_max) of the mapped MLWE instance.

    Secret dimension n*k. Up to n*(k+1) samples (Theorem 5: k+1 ring samples).
    """
    p = MAUL[name]
    return N * p["k"], p["q"], N * (p["k"] + 1)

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
from math import sqrt, log2, floor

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


# ---- Core-SVP block (tool: dake_estimator Maul.py), separate from lattice-estimator rows ----
# Block sizes from running Maul.py (dake_estimator 883bf0f, Table_5/Maul.py) in phase 1:
#   primal 339 / 561 / 773, dual 337 / 557 / 766. The dual values equal DAKE Table 5 bikz
#   (sourced, p. 20); tests/test_maul.py re-runs Maul.py for Maul512 (dual) and, with
#   MAUL_SLOW=1, for the other levels. We keep constants (not a live run) because Maul.py takes
#   minutes at levels 3 and 5 and phase 2 only needs to assemble the CSV. The primal values
#   are our own run of Maul.py: label estimated, not sourced.
# Bits per Core-SVP model: floor(c * beta) with c = log2 sqrt(3/2), log2 sqrt(13/9), log2 sqrt(4/3).
DAKE_ESTIMATOR_COMMIT = "883bf0f"
CORE_SVP_BETA = {  # scheme -> (primal beta, dual beta)
    "Maul512": (339, 337), "Maul768": (561, 557), "Maul1024": (773, 766),
}
CORE_SVP_MODELS = [  # (name, constant, mode text)
    ("Core-SVP classical", 0.2924812503605781, "classical 0.292*beta (log2 sqrt(3/2))"),
    ("Core-SVP quantum", log2(sqrt(13 / 9.0)), "quantum 0.265*beta, logical, QRAM free, no error correction"),
    ("Core-SVP paranoid", 0.2075187496394219, "paranoid 0.2075*beta, lower bound not an attack"),
]

CSV_COLUMNS = [
    "tool", "tool_commit", "scheme", "level", "attack", "attack_min", "cost_model",
    "cost_model_mode", "role", "noise", "noise_role", "noise_label", "sigma", "n", "k", "q",
    "m_max", "beta", "dim_d", "log2_rop", "usvp_bits", "label", "instance", "error", "notes",
]

# Written into the notes column of every lattice-estimator row (phase 2 output).
KYBER_COST_MODEL_NOTE = (
    "Kyber cost model excluded: in table_all.sage / results/estimates.csv it has no dual_hybrid "
    "(known issue 23), so the min over all attacks would not be comparable with other models.")


def core_svp_rows():
    """Rows (dicts with CSV_COLUMNS keys) for the Core-SVP block. attack = primal, dual,
    and min_of_two (min of the two bit values; attack_min says which)."""
    rows = []
    for name, (bp, bd) in CORE_SVP_BETA.items():
        p = MAUL[name]
        n, q, m = mlwe_shape(name)
        for cname, c, mode in CORE_SVP_MODELS:
            bits = {"primal": floor(c * bp), "dual": floor(c * bd)}
            best = min(bits, key=lambda a: bits[a])
            for attack in ("primal", "dual", "min_of_two"):
                src = best if attack == "min_of_two" else attack
                beta = bp if src == "primal" else bd
                rows.append(dict(
                    tool="dake_estimator Maul.py", tool_commit=DAKE_ESTIMATOR_COMMIT,
                    scheme=name, level=p["level"], attack=attack,
                    attack_min=(best if attack == "min_of_two" else ""),
                    cost_model=cname, cost_model_mode=mode, role="core_svp",
                    noise="gaussian sigma=1 (Maul.py)", noise_role="", noise_label="sourced",
                    sigma=round(float(sigma_mlwe(p["eta"])), 4), n=n, k=p["k"], q=q, m_max=m,
                    beta=beta, dim_d="", log2_rop=bits[src], usvp_bits="",
                    label="estimated", instance="Maul.py Maul_to_MLWE, eta=4 only (known issue 24)",
                    error="", notes=""))
    return rows

"""FrodoKEM parameters and sourced Table 6 for the lattice-estimator and Core-SVP rows.

Stdlib only. Imported by frodo_lattice.sage, frodo_merge.py, frodo_meta.py and the tests.
Source: "FrodoKEM (Glabush et al., 2025-10-07)", docs/papers/FrodoKEM-2025_Glabush-et-al.pdf
(no eprint id printed). Every value below is also in docs/context/frodo-sourced.md.
  Table 1, p.19 (sourced): n = 640 / 976 / 1344, q = 2^15 / 2^16 / 2^16, nbar = mbar = 8.
      Levels 1 / 3 / 5 (text p.19).
  Table 3, p.20 (sourced): sigma = 2.8 / 2.3 / 1.4. S and E come from the same chi (Alg. 5, p.13).
  Table 4, p.20 (sourced): failure rate 2^-138.7 / 2^-199.6 / 2^-252.5 (NOT in Table 1).
  Table 6, p.25 (sourced): core-SVP attack costs, log2, 3 SVP models x 4 attacks x 3 sets.
  Sec 7.2, p.23: only the ciphertext instance is estimated, m = n + nbar samples
      (words only; the number is in the authors' estimates.py, m = n + bar_n).
Noise: chi is approximated by DiscreteGaussian(sigma), as the authors' estimates.py does.
      So noise_label is "assumed" (the real chi is the Table 3 table, not a Gaussian).
Table 6 cost models contain d4f and a log2(beta dff_beta) term (p.24), not plain 0.292 beta.
Core-SVP block. Decision (João, 2026-11-30): security-estimates 75c2694, plain constant x beta,
bits floored, the same tool and formula as ML-KEM and AFS, even if it misses Table 6 (primal C-LSF
138.5 / 199.8 / 261.8, Q-Grover 126.5 / 182.2 / 238.5). The gap per level is reported, not tested.
CORE_SVP_BETA comes from the slow test; core_svp_rows() raises while it is unset.
Q-RW-Sieve values are sourced context only. They never go in the quantum column.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maul_params as MP  # same CSV columns, mode texts, argmin rule (Maul and AFS pipeline)

NBAR = 8  # nbar = mbar = 8 (Table 1, p.19)
PAPER = "FrodoKEM (Glabush et al., 2025-10-07)"

FRODO = {
    "FrodoKEM-640":  dict(level="1", n=640,  q=2 ** 15, sigma=2.8, nbar=NBAR,
                          failure_log2=-138.7, authors_name="\\FrodoLOne"),
    "FrodoKEM-976":  dict(level="3", n=976,  q=2 ** 16, sigma=2.3, nbar=NBAR,
                          failure_log2=-199.6, authors_name="\\FrodoLThree"),
    "FrodoKEM-1344": dict(level="5", n=1344, q=2 ** 16, sigma=1.4, nbar=NBAR,
                          failure_log2=-252.5, authors_name="\\FrodoLFive"),
}

TABLE1_SOURCE = "FrodoKEM (Glabush et al., 2025-10-07) Table 1, p.19; Table 3, p.20"
TABLE6_SOURCE = "FrodoKEM (Glabush et al., 2025-10-07) Table 6, p.25"
FAILURE_SOURCE = ("FrodoKEM (Glabush et al., 2025-10-07) Table 4, p.20: failure rate of (e)FrodoKEM, "
                  "equal to that of FrodoPKE (p.15) (sourced)")
FAILURE_LABEL = "sourced"
NOISE_TEXT = "DiscreteGaussian(sigma), Table 3 chi approximated by its sigma (sigma=%g)"
NOISE_LABEL = "assumed"
INSTANCE_BASE = ("FrodoKEM ciphertext LWE instance, n secret dim, m = n + nbar = n + 8 samples "
                 "(FrodoKEM p.19, p.23; authors' estimates.py)")
INSTANCE_CAVEAT = ("chi approximated by DiscreteGaussian(sigma); IND-CPA loss of 4 bits "
                   "(Thm 3, p.20) not subtracted")
INSTANCE_TEXT = INSTANCE_BASE + "; " + INSTANCE_CAVEAT

# Table 6, p.25 (sourced), log2 cost. (scheme, svp_model, attack) -> value.
# Attacks: usvp (primal uSVP), bdd (primal BDD), dual, dual_fft (Dual-sieve-FFT).
# No block sizes are printed. svp_model: q_rw (Q-RW-Sieve), q_grover (Q-Grover-Sieve),
# c_lsf (C-LSF-Sieve).
TABLE6_ATTACKS = ("usvp", "bdd", "dual", "dual_fft")
TABLE6_MODELS = ("q_rw", "q_grover", "c_lsf")
_T6 = {
    "FrodoKEM-640": {"q_rw": (123.0, 124.0, 129.3, 128.3),
                     "q_grover": (126.5, 127.5, 133.1, 132.1),
                     "c_lsf": (138.5, 139.5, 145.7, 144.4)},
    "FrodoKEM-976": {"q_rw": (177.0, 178.0, 184.1, 183.3),
                     "q_grover": (182.2, 183.2, 189.5, 187.8),
                     "c_lsf": (199.8, 200.8, 207.9, 205.4)},
    "FrodoKEM-1344": {"q_rw": (231.6, 232.6, 239.6, 227.6),
                      "q_grover": (238.5, 239.5, 246.8, 233.3),
                      "c_lsf": (261.8, 262.8, 270.9, 254.8)},
}
TABLE6 = {(s, m, a): v for s, d in _T6.items() for m, vals in d.items()
          for a, v in zip(TABLE6_ATTACKS, vals)}
# Model names as printed by the authors' cost_models.py (svp_models keys), for the wrapper.
AUTHORS_SVP_MODELS = {"q_rw": "\\qrandwalksieve", "q_grover": "\\qgroversieve",
                      "c_lsf": "\\clsfsieve"}
# Sourced constants used in the cost model text (p.24).
TABLE6_EXPONENTS = {"c_lsf": 0.292, "q_grover": 0.265, "q_rw": 0.257}

# Same cost model texts, columns, tie rule as the Maul and AFS pipelines.
LE_MODE_CLASSICAL = MP.LE_MODE_CLASSICAL
LE_MODE_QUANTUM = MP.LE_MODE_QUANTUM
LE_MODE_PARANOID = MP.LE_MODE_PARANOID
CORE_MODE_CLASSICAL = MP.CORE_MODE_CLASSICAL
CORE_MODE_QUANTUM = MP.CORE_MODE_QUANTUM
CORE_MODE_PARANOID = MP.CORE_MODE_PARANOID
ATTACK_ORDER = MP.ATTACK_ORDER
CORE_ATTACK_ORDER = MP.CORE_ATTACK_ORDER
CSV_COLUMNS = MP.CSV_COLUMNS
MERGED_COLUMNS = MP.MERGED_COLUMNS
KYBER_COST_MODEL_NOTE = MP.KYBER_COST_MODEL_NOTE
argmin_attack = MP.argmin_attack
core_bits = MP.core_bits
CORE_SVP_MODELS = MP.CORE_SVP_MODELS
SLOW_ENV = "FRODO_SLOW"

PAPER_LE_COMMIT = "5ba00f56dd1086c3a42b98fc596c64907adb96ff"  # FrodoKEM fn.10, p.23
OUR_LE_COMMIT = "7d59f86"
PQCRYPTO_LWEKE_COMMIT = "e1edeb3af1fae0d5727683bd2f5465280ec2437a"
SECURITY_ESTIMATES_COMMIT = "75c26949a902ca297b181375bfb7cfaf22cce784"

# ---- Core-SVP block: filled in phase 2 from the slow test output ----
# scheme -> (primal beta, dual beta); tool name string. None = not yet decided.
# Filled 2026-12-01 from the slow test test_security_estimates_core_svp_block_sizes on code 47b9ec0
# (container frodo_slow, 1175 s). security-estimates MLWE_optimize_attack, n, up to n + 8 samples,
# Gaussian sigma. beta is the same under the classical, quantum and plausible SVP models.
# Chosen m: primal 646 / 972 / 1214, dual 645 / 969 / 1224. Label estimated (our run).
CORE_SVP_BETA = {  # scheme -> (primal beta, dual beta)
    "FrodoKEM-640": (486, 483), "FrodoKEM-976": (707, 703), "FrodoKEM-1344": (931, 925),
}
CORE_TOOL = "security-estimates MLWE_security.py"
CORE_TOOL_COMMIT = SECURITY_ESTIMATES_COMMIT


def lwe_shape(name):
    """(n, q, m) of the ciphertext instance: secret dim n, m = n + nbar (p.19, p.23)."""
    p = FRODO[name]
    return p["n"], p["q"], p["n"] + p["nbar"]


def core_svp_rows():
    """Rows (dicts with CSV_COLUMNS keys) for the Core-SVP block: primal, dual, min_of_two,
    for classical, quantum, paranoid. Same shape as afs_params.core_svp_rows()."""
    if CORE_SVP_BETA is None or CORE_TOOL is None or CORE_TOOL_COMMIT is None:
        raise RuntimeError(
            "frodo_params.CORE_SVP_BETA / CORE_TOOL / CORE_TOOL_COMMIT are unset: phase 2 fills them "
            "from the slow security-estimates test (FRODO_SLOW=1). "
            "Evidence insufficient until then.")
    rows = []
    for name, (bp, bd) in CORE_SVP_BETA.items():
        p = FRODO[name]
        n, q, m = lwe_shape(name)
        for cname, ratio, mode in CORE_SVP_MODELS:
            bits = {"primal": core_bits(ratio, bp), "dual": core_bits(ratio, bd)}
            best = argmin_attack({"primal": (bits["primal"], bp), "dual": (bits["dual"], bd)},
                                 CORE_ATTACK_ORDER)
            for attack in ("primal", "dual", "min_of_two"):
                src = best if attack == "min_of_two" else attack
                beta = bp if src == "primal" else bd
                rows.append(dict(
                    tool=CORE_TOOL, tool_commit=CORE_TOOL_COMMIT,
                    scheme=name, level=p["level"], attack=attack,
                    attack_min=(best if attack == "min_of_two" else ""),
                    cost_model=cname, cost_model_mode=mode, role="core_svp",
                    noise=NOISE_TEXT % p["sigma"], noise_role="", noise_label=NOISE_LABEL,
                    sigma=p["sigma"], n=n, k="", q=q, m_max=m,
                    beta=beta, dim_d="", log2_rop=bits[src], usvp_bits="",
                    label="estimated", instance=INSTANCE_TEXT,
                    failure_log2=p["failure_log2"], failure_source=FAILURE_SOURCE,
                    error="", notes="Plain constant x beta; the paper's Table 6 cost models add d4f and "
                    "log2(beta dff_beta) (p.24), so these bits differ from Table 6. No module "
                    "structure (k empty)."))
    return rows

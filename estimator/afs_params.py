"""AFS-MLKEM parameters (AFS-KEM, eprint 2026/1581) for the lattice-estimator and Core-SVP rows.

Stdlib only. Imported by afs_lattice.sage, afs_merge.py and the tests.
Source: AFS-KEM, eprint 2026/1581.
  Table 2, p. 25 (sourced): n = 256, k, q = 7681, (eta1, eta2), (du, dv), printed Core-SVP
      (classical C, quantum Q) and failure rate delta.
  Fig. 9, p. 24: s and e are drawn from B_eta1.
  Thm 7.1 (failure, composite key), Thm 7.2 and 7.3 (pp. 24-25): IND-CPA reduces to
      MLWE_{B_eta1,k,k,q} (key) and MLWE_{B_eta1,k+1,k,q} (ciphertext).
  Sec 7.2, p. 24: composite key csk = sk_s + sk_e. Sum of two B_eta1 is B_{2 eta1}, variance eta1
      (inferred, not stated in the paper).
  p. 25: "Security is evaluated against primal attacks". No tool and no constants are named.
Label of the printed C, Q and delta values: sourced (Table 2, p. 25).
Open (stop and report, do not guess): which distribution and which tool made the printed
Core-SVP numbers. See the variant table in the phase 1 report.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maul_params as MP  # same CSV columns, mode texts, argmin rule (Maul pipeline)

N = 256
Q = 7681

AFS = {
    "AFS-MLKEM-1": dict(level="1", k=2, q=Q, eta1=5, eta2=3, du=11, dv=4,
                        printed_c=112, printed_q=102, failure_log2=-140),
    "AFS-MLKEM-3": dict(level="3", k=3, q=Q, eta1=4, eta2=2, du=11, dv=5,
                        printed_c=179, printed_q=162, failure_log2=-167),
    "AFS-MLKEM-5": dict(level="5", k=4, q=Q, eta1=3, eta2=2, du=11, dv=5,
                        printed_c=243, printed_q=220, failure_log2=-191),
}
# ML-KEM rows printed in the same Table 2 (sourced). Our security-estimates gives 118/107 at level 1.
AFS_TABLE2_MLKEM = {"1": (117, 108), "3": (183, 166), "5": (256, 232)}

TABLE2_SOURCE = "eprint 2026/1581 Table 2, p. 25"
FAILURE_SOURCE = "AFS-KEM 2026/1581, Table 2, p.25: failure rate delta (composite key, Thm 7.1) (sourced)"
FAILURE_LABEL = "sourced"
INSTANCE_BASE = "AFS-MLKEM key recovery as MLWE_{B_eta1,k,k,q} (2026/1581 Fig. 9 p.24, Thm 7.2 p.24-25)"
INSTANCE_CAVEAT = "compression (du,dv) and eta2 not modelled; composite key B_{2 eta1} only as alt"
INSTANCE_TEXT = INSTANCE_BASE + "; " + INSTANCE_CAVEAT

# Same cost model texts, columns, tie rule as the Maul pipeline (maul_params.py).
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
SLOW_ENV = "AFS_SLOW"


def sigma_cb(eta):
    """Std deviation of the centered binomial B_eta: sqrt(eta/2)."""
    return (eta / 2.0) ** 0.5


def lwe_shape(name):
    """(n, q, m) of the key-recovery instance: secret dimension 256 k, m = 256 k samples
    (Thm 7.2: k ring samples; same m as schemes.Kyber512 in lattice-estimator)."""
    p = AFS[name]
    return N * p["k"], p["q"], N * p["k"]


# ---- Core-SVP block (tool: security-estimates 75c2694, MLWE_security.py), phase 1 run ----
# Setup: s = sqrt(eta1/2) (B_eta1 for s and e), n = 256 k, up to 256 (k+1) samples (Kyber_to_MLWE
# uses m + 1 ring samples, the shape of Thm 7.3). The script applies NO compression noise and
# does not read eta2 in the security part (Kyber.py Kyber_to_MLWE; MLWE_security.py). (du, dv) and
# eta2 enter only the failure probability. Block sizes below are the quantum-model block sizes the
# script prints (all three models agree; the script checks it). They are our own runs, label estimated.
SECURITY_ESTIMATES_COMMIT = "75c26949a902ca297b181375bfb7cfaf22cce784"
CORE_SVP_BETA = {  # scheme -> (primal beta, dual beta)
    "AFS-MLKEM-1": (386, 384), "AFS-MLKEM-3": (614, 610), "AFS-MLKEM-5": (832, 825),
}
CORE_TOOL = "security-estimates MLWE_security.py"


def core_svp_rows():
    """Rows (dicts with CSV_COLUMNS keys) for the Core-SVP block: primal, dual, min_of_two,
    for classical, quantum, paranoid. Same layout as maul_params.core_svp_rows()."""
    rows = []
    for name, (bp, bd) in CORE_SVP_BETA.items():
        p = AFS[name]
        n, q, m = lwe_shape(name)
        m_max = N * (p["k"] + 1)
        for cname, ratio, mode in CORE_SVP_MODELS:
            bits = {"primal": core_bits(ratio, bp), "dual": core_bits(ratio, bd)}
            best = argmin_attack({"primal": (bits["primal"], bp), "dual": (bits["dual"], bd)},
                                 CORE_ATTACK_ORDER)
            for attack in ("primal", "dual", "min_of_two"):
                src = best if attack == "min_of_two" else attack
                beta = bp if src == "primal" else bd
                rows.append(dict(
                    tool=CORE_TOOL, tool_commit=SECURITY_ESTIMATES_COMMIT,
                    scheme=name, level=p["level"], attack=attack,
                    attack_min=(best if attack == "min_of_two" else ""),
                    cost_model=cname, cost_model_mode=mode, role="core_svp",
                    noise="centered binomial B_eta1 (MLWE_security.py, sigma=sqrt(eta1/2))",
                    noise_role="", noise_label="assumed",
                    sigma=round(sigma_cb(p["eta1"]), 4), n=n, k=p["k"], q=q, m_max=m_max,
                    beta=beta, dim_d="", log2_rop=bits[src], usvp_bits="",
                    label="estimated", instance=INSTANCE_TEXT,
                    failure_log2=p["failure_log2"], failure_source=FAILURE_SOURCE,
                    error="", notes="Core-SVP primal reproduces printed C, Q of Table 2 (floor of "
                    "bits); noise model not stated in AFS, B_eta1 inferred because it reproduces Table 2. "
                    "No compression noise, eta2 unused in the security part."))
    return rows

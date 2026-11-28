"""AFS-MLKEM key-recovery MLWE instance in lattice-estimator, several cost models, full attack set.

What it does
  Builds the MLWE instance behind AFS-MLKEM key recovery (AFS-KEM, eprint 2026/1581):
  dimension n*k, modulus q = 7681, secret and error both centered binomial B_eta1,
  samples m = n*k. Parameters: Table 2, p. 25. Same instance shape as the ML-KEM rows of
  results/estimates.csv (schemes.Kyber512 has m = n), so the rows are comparable.

  Where the distribution comes from (noise_label "assumed" for every row, as in the Maul CSV:
  AFS does not state its noise model for Table 2; B_eta1 is inferred because the Core-SVP rows
  reproduce Table 2, p. 25). Fig. 9 (p. 24): s and e are drawn from B_eta1. Theorems 7.2 and 7.3 (pp. 24-25)
  reduce IND-CPA to MLWE_{B_eta1,k,k,q} and MLWE_{B_eta1,k+1,k,q}. We use B_eta1 for s and e.
  The composite key csk = sk_s + sk_e (Sec. 7.2, p. 24) would be B_{2 eta1}, variance eta1. That
  is inferred, not stated. It is run as a second noise shape, noise_role "assumed_alt", and is
  NOT the default. Both shapes are in the CSV.
  eta2 and compression (du, dv) do not enter a key-recovery instance. They are not modelled.

  ATTACK SET, DEFAULT RULE, COST MODELS: identical to estimator/maul_lattice.sage (same 8
  attacks, min over all attacks as default_min, ADPS16 default, MATZOV, BDGL16 and GJ21 band,
  ADPS16 quantum and paranoid for comparison). The Kyber cost model is left out (known issue 23).

Label: estimated. Tool: lattice-estimator 7d59f86 (checked at run time).
Limit: AFS p. 25 says "Security is evaluated against primal attacks". Not an assessment.

Run (repo root, phase 2 only; slow):
  scripts/in-docker.sh -d afs_sage env AFS_SLOW=1 sage estimator/afs_lattice.sage
Without AFS_SLOW=1 the script stops before any estimate and prints the parameter objects only.
Output: CSV on stdout, header afs_params.CSV_COLUMNS. Stdout is kept raw (see afs_merge.py).
"""
import os, sys, csv, subprocess
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "external/lattice-estimator")
sys.path.insert(0, "estimator")
from estimator import *
from estimator.reduction import ADPS16
import afs_params as AP

EXPECTED_COMMIT = "7d59f86"

def est_commit():
    out = subprocess.run(["git", "-c", "safe.directory=*", "-C", "external/lattice-estimator",
                          "rev-parse", "HEAD"], capture_output=True, text=True)
    c = out.stdout.strip()
    if not c.startswith(EXPECTED_COMMIT):
        raise SystemExit("lattice-estimator commit is %r, expected %s" % (c, EXPECTED_COMMIT))
    return c

MODELS = [
    ("ADPS16", RC.ADPS16, AP.LE_MODE_CLASSICAL, "default"),
    ("MATZOV", RC.MATZOV, "classical, MATZOV 2022", "band"),
    ("BDGL16", RC.BDGL16, "classical, BDGL16 sieve", "band"),
    ("GJ21", RC.GJ21, "classical, Guo-Johansson 2021", "band"),
    ("ADPS16-quantum", ADPS16(mode="quantum"), AP.LE_MODE_QUANTUM, "compare"),
    ("ADPS16-paranoid", ADPS16(mode="paranoid"), AP.LE_MODE_PARANOID, "compare"),
]
ATTACKS = list(AP.ATTACK_ORDER)

def noise_objects(eta1):
    """(noise text, noise_role, distribution) for the two shapes. Variance eta1/2 and eta1."""
    return [("CenteredBinomial(eta1=%d), variance %g" % (eta1, float(eta1) / 2), "assumed_default",
             ND.CenteredBinomial(eta1)),
            ("CenteredBinomial(2*eta1=%d), variance %d (composite key, inferred)" % (2 * eta1, eta1),
             "assumed_alt", ND.CenteredBinomial(2 * eta1))]

def make_params(name):
    """List of (noise text, noise_role, LWE.Parameters) for one scheme. No estimate is run."""
    p = AP.AFS[name]
    n, q, m = AP.lwe_shape(name)
    return [(t, r, LWE.Parameters(n=n, q=q, Xs=d, Xe=d, m=m, tag=name))
            for t, r, d in noise_objects(p["eta1"])]

def fmt(res, name):
    r = res.get(name)
    if r is None:
        return ("", "", "", "missing from LWE.estimate output (failed or skipped)")
    bits = float(log(r["rop"], 2)) if r["rop"] != oo else float("inf")
    beta = int(r["beta"]) if "beta" in r else ""
    d = int(r["d"]) if "d" in r else ""
    return (beta, d, bits, "")

def run(commit):
    rows = []
    for name, p in AP.AFS.items():
        n, q, m = AP.lwe_shape(name)
        for noise, nrole, params in make_params(name):
            sig = float(params.Xs.stddev)
            for mname, model, mode, role in MODELS:
                try:
                    est = LWE.estimate(params, red_cost_model=model, quiet=True)
                    msg = ""
                except Exception as ex:
                    est, msg = {}, "LWE.estimate failed: " + str(ex)[:80]
                res = {a: fmt(est, a) for a in ATTACKS}
                if msg:
                    res = {a: ("", "", "", msg) for a in ATTACKS}
                ok = {a: v for a, v in res.items() if v[2] != "" and v[2] != float("inf")}
                best = AP.argmin_attack({a: (v[2], v[0]) for a, v in ok.items()}, ATTACKS)
                usvp_bits = res["usvp"][2]
                for attack in ATTACKS + ["default_min"]:
                    src = best if attack == "default_min" else attack
                    if src == "":
                        beta = d = bits = ""; err = "no attack succeeded"
                    else:
                        beta, d, bits, err = res[src]
                    rows.append(dict(
                        tool="lattice-estimator", tool_commit=commit,
                        scheme=name, level=p["level"], attack=attack,
                        attack_min=(best if attack == "default_min" else ""),
                        cost_model=mname, cost_model_mode=mode, role=role,
                        noise=noise, noise_role=nrole,
                        noise_label="assumed",  # AFS does not state its noise model; B_eta1 inferred (reproduces Table 2)
                        sigma=round(sig, 4), n=n, k=p["k"], q=q, m_max=m, beta=beta, dim_d=d,
                        log2_rop=("inf" if bits == float("inf") else round(bits, 1) if bits != "" else ""),
                        usvp_bits=(round(usvp_bits, 1) if usvp_bits not in ("", float("inf")) else ""),
                        label="estimated", instance=AP.INSTANCE_TEXT,
                        failure_log2=p["failure_log2"], failure_source=AP.FAILURE_SOURCE,
                        error=err, notes=AP.KYBER_COST_MODEL_NOTE))
    return rows

# sage runs scripts with __name__ != "__main__", so no guard. Importing this file is not supported.
if os.environ.get("AFS_SLOW") != "1":
    for name in AP.AFS:
        for t, r, P in make_params(name):
            print("# %s %s | %s" % (name, r, P), file=sys.stderr)
    print("AFS_SLOW is not 1: parameter objects printed to stderr, no estimate run.", file=sys.stderr)
else:
    rows = run(est_commit())
    w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)

"""FrodoKEM ciphertext LWE instance in lattice-estimator, several cost models, full attack set.

What it does
  Builds the LWE instance behind FrodoKEM (FrodoKEM, Glabush et al., 2025-10-07): secret dimension
  n = 640 / 976 / 1344, q = 2^15 / 2^16 / 2^16, m = n + 8 samples (ciphertext instance, pp.19, 23;
  the authors' estimates.py uses m = n + bar_n). Xs and Xe are both DiscreteGaussian(sigma) with
  sigma = 2.8 / 2.3 / 1.4 (Table 3, p.20). The real chi is the Table 3 table; the authors' script
  also approximates it by its sigma. So noise_label is "assumed" and noise_role "assumed_default".
  One noise shape only (S and E use the same chi, Alg. 5 p.13).

  ATTACK SET, DEFAULT RULE, COST MODELS: identical to estimator/afs_lattice.sage (same 8 attacks,
  min over all attacks as default_min, ADPS16 default, MATZOV, BDGL16 and GJ21 band, ADPS16
  quantum and paranoid for comparison). The Kyber cost model is left out (known issue 23).
  Row count: 3 schemes x 1 noise shape x 6 cost models x (8 attacks + default_min) = 162.

  The paper used lattice-estimator 5ba00f5 with its own cost models (C-LSF, Q-Grover, d4f and a
  log2(beta dff) term). We use 7d59f86 with the standard models, so numbers are not Table 6.
  Table 6 is reproduced separately by estimator/frodo_authors.sage.

Label: estimated. Tool: lattice-estimator 7d59f86 (checked at run time).

Run (repo root, phase 2 only; slow). Stdout is the raw CSV, so capture it with docker logs, as for
the AFS run (stderr goes to a file outside results/):
  scripts/in-docker.sh -d frodo_sage env FRODO_SLOW=1 sage estimator/frodo_lattice.sage
  docker wait frodo_sage
  docker logs frodo_sage > results/frodo_security.sage_stdout.csv 2> frodo_sage.err
  docker rm frodo_sage
Without FRODO_SLOW=1 the script stops before any estimate and prints the parameter objects to stderr.
Output: CSV on stdout, header frodo_params.CSV_COLUMNS.
"""
import os, sys, csv, subprocess
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "external/lattice-estimator")
sys.path.insert(0, "estimator")
from estimator import *
from estimator.reduction import ADPS16
import frodo_params as FP

EXPECTED_COMMIT = "7d59f86"

def est_commit():
    out = subprocess.run(["git", "-c", "safe.directory=*", "-C", "external/lattice-estimator",
                          "rev-parse", "HEAD"], capture_output=True, text=True)
    c = out.stdout.strip()
    if not c.startswith(EXPECTED_COMMIT):
        raise SystemExit("lattice-estimator commit is %r, expected %s" % (c, EXPECTED_COMMIT))
    return c

MODELS = [
    ("ADPS16", RC.ADPS16, FP.LE_MODE_CLASSICAL, "default"),
    ("MATZOV", RC.MATZOV, "classical, MATZOV 2022", "band"),
    ("BDGL16", RC.BDGL16, "classical, BDGL16 sieve", "band"),
    ("GJ21", RC.GJ21, "classical, Guo-Johansson 2021", "band"),
    ("ADPS16-quantum", ADPS16(mode="quantum"), FP.LE_MODE_QUANTUM, "compare"),
    ("ADPS16-paranoid", ADPS16(mode="paranoid"), FP.LE_MODE_PARANOID, "compare"),
]
ATTACKS = list(FP.ATTACK_ORDER)

def make_params(name):
    """(noise text, noise_role, LWE.Parameters) for one scheme. No estimate is run."""
    p = FP.FRODO[name]
    n, q, m = FP.lwe_shape(name)
    d = ND.DiscreteGaussian(float(p["sigma"]))
    return (FP.NOISE_TEXT % p["sigma"], "assumed_default",
            LWE.Parameters(n=n, q=q, Xs=d, Xe=d, m=m, tag=name))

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
    for name, p in FP.FRODO.items():
        n, q, m = FP.lwe_shape(name)
        noise, nrole, params = make_params(name)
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
            best = FP.argmin_attack({a: (v[2], v[0]) for a, v in ok.items()}, ATTACKS)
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
                    noise=noise, noise_role=nrole, noise_label=FP.NOISE_LABEL,
                    sigma=round(sig, 4), n=n, k="", q=q, m_max=m, beta=beta, dim_d=d,
                    log2_rop=("inf" if bits == float("inf") else round(bits, 1) if bits != "" else ""),
                    usvp_bits=(round(usvp_bits, 1) if usvp_bits not in ("", float("inf")) else ""),
                    label="estimated", instance=FP.INSTANCE_TEXT,
                    failure_log2=p["failure_log2"], failure_source=FP.FAILURE_SOURCE,
                    error=err, notes=FP.KYBER_COST_MODEL_NOTE))
    return rows

# sage runs scripts with __name__ != "__main__", so no guard. Importing this file is not supported.
if os.environ.get("FRODO_SLOW") != "1":
    for name in FP.FRODO:
        t, r, P = make_params(name)
        print("# %s %s | %s" % (name, r, P), file=sys.stderr)
    print("FRODO_SLOW is not 1: parameter objects printed to stderr, no estimate run.", file=sys.stderr)
else:
    rows = run(est_commit())
    w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)

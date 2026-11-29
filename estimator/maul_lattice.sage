"""Mapped Maul MLWE instance in lattice-estimator, several cost models, full attack set.

What it does
  Builds the MLWE instance that DAKE (eprint 2025/1755, Sec. 5.4, Heuristics 1-3, p. 20)
  uses as the security baseline for Maul: dimension n*k, modulus q, secret and error with
  standard deviation sigma = sigma_1 / sqrt(2) (= 1 for B4). Parameters: Table 5, p. 20.

  ATTACK SET. Same as the ML-KEM rows of results/estimates.csv, which estimator/table_all.sage
  makes with LWE.estimate(params, red_cost_model=model) (lattice-estimator 7d59f86):
    arora-gb, bkw, usvp, bdd, bdd_hybrid, bdd_mitm_hybrid, dual, dual_hybrid.
  We call the same function, so the set is the same. If an attack is missing from the result
  (failed or skipped by the estimator) the row has an error text. Nothing is dropped silently.
  arora-gb returns infinity (no finite cost) on this instance; it stays in the CSV as "inf".
  Note: table_all.sage also runs the "Kyber" cost model; there dual_hybrid is absent (known
  issue 23). Here we run the cost models in MODELS below.

  DEFAULT RULE (same for every scheme in this repo): for each cost model the default row is
  the minimum log2 rop over ALL attacks of the set, attack = "default_min", and column
  attack_min says which attack gave it. Ties: smaller beta wins, then the order of
  maul_params.ATTACK_ORDER (never dict order). Column usvp_bits repeats the uSVP (primal) cost
  on the default row, because G6K experiments validate the primal. Never report only the
  primal; never hide the dual.

  Cost models: ADPS16 classical (Core-SVP, 0.292 beta) is the default; MATZOV, BDGL16, GJ21
  are a sensitivity band. ADPS16 quantum (0.265) and paranoid (0.2075) compare with
  security-estimates.

  NOISE SHAPE (label: assumed). DAKE gives only the variance for the reduced MLWE instance.
  Heuristic 1 (Sec. 5.4, p. 20): "we assume similar hardness for non-Gaussian distributions of
  equal variance"; Heuristics 2-3 give sigma = sigma_1 / sqrt(2). No shape is given for the
  reduced instance (Appendix H.3, p. 67, uses discrete Gaussians of variance eta/2 for Maul-C,
  a different parameter set). We take DiscreteGaussian(sigma = 1) as the default (the object
  that Hint-MLWE and Heuristic 1 speak about) and also run CenteredBinomial(2) (variance 1,
  the shape Maul uses before the mapping, scaled). Column noise_role: "assumed_default" or
  "assumed_alt". Primal and plain dual read only stddev, so only the hybrids, bkw and the
  MITM variants can differ (lwe_guess.py:178 reads the distribution range). The measured
  difference is reported in the phase report, not hidden: both rows are in the CSV.

  Compression noise is not modelled (Hint-MLWE baseline).

Label: estimated. Tool: lattice-estimator, commit 7d59f86 (read at run time, checked).
Core-SVP block: see maul_params.core_svp_rows(); it is a separate tool and never shares a
column value with these rows (columns tool, tool_commit, cost_model differ).
Limit: this is the Heuristic 2-3 lower bound on Hint-MLWE security. The reduction is not
tight below the smoothing parameter (Sec. 5.5, p. 20). Not an assessment of Maul.

Run (repo root; phase 2). The raw stdout is kept as a result file, unchanged:
  (a) scripts/in-docker.sh -d maul_sage sage estimator/maul_lattice.sage
  (b) docker logs maul_sage > results/maul_security.sage_stdout.csv 2> maul_sage.err
      (stdout only goes to the CSV; stderr goes to the .err file, outside results/)
  (c) python3 estimator/maul_merge.py results/maul_security.sage_stdout.csv results/maul_security.csv
  (d) scripts/provenance.sh estimated x > prov.json
      python3 estimator/maul_meta.py prov.json <sage_run_commit> results/maul_security.meta.json
Both (c) and (d) refuse to overwrite. See estimator/maul_meta.py for the meta description.
"""
import os, sys, csv, subprocess
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")  # mode texts contain the middle dot and beta
sys.path.insert(0, "external/lattice-estimator")
sys.path.insert(0, "estimator")
from estimator import *
from estimator.reduction import ADPS16
import maul_params as MP

EXPECTED_COMMIT = "7d59f86"

def est_commit():
    out = subprocess.run(["git", "-c", "safe.directory=*", "-C", "external/lattice-estimator",
                          "rev-parse", "HEAD"], capture_output=True, text=True)
    c = out.stdout.strip()
    if not c.startswith(EXPECTED_COMMIT):
        raise SystemExit("lattice-estimator commit is %r, expected %s" % (c, EXPECTED_COMMIT))
    return c

# (label, cost model object, mode text, role)
# The Kyber cost model (RC.Kyber) is deliberately NOT in this list. Known issue 23: in
# table_all.sage / results/estimates.csv it has no dual_hybrid, so the min over all attacks
# would not be comparable across models. The same text goes into the CSV column "notes"
# (MP.KYBER_COST_MODEL_NOTE) on every row.
MODELS = [
    ("ADPS16", RC.ADPS16, MP.MODE_CLASSICAL, "default"),
    ("MATZOV", RC.MATZOV, "classical, MATZOV 2022", "band"),
    ("BDGL16", RC.BDGL16, "classical, BDGL16 sieve", "band"),
    ("GJ21", RC.GJ21, "classical, Guo-Johansson 2021", "band"),
    ("ADPS16-quantum", ADPS16(mode="quantum"), MP.MODE_QUANTUM, "compare"),
    ("ADPS16-paranoid", ADPS16(mode="paranoid"), MP.MODE_PARANOID, "compare"),
]

ATTACKS = list(MP.ATTACK_ORDER)
NOISES = [("DiscreteGaussian", "assumed_default", lambda sig: ND.DiscreteGaussian(sig)),
          ("CenteredBinomial(2)", "assumed_alt", lambda sig: ND.CenteredBinomial(2))]

def fmt(res, name):
    """(beta, d, bits, error) for one attack from LWE.estimate output."""
    r = res.get(name)
    if r is None:
        return ("", "", "", "missing from LWE.estimate output (failed or skipped)")
    bits = float(log(r["rop"], 2)) if r["rop"] != oo else float("inf")
    beta = int(r["beta"]) if "beta" in r else ""
    d = int(r["d"]) if "d" in r else ""
    return (beta, d, bits, "")

def run(commit):
    rows = []
    for name, p in MP.MAUL.items():
        n, q, m = MP.mlwe_shape(name)
        sig = float(MP.sigma_mlwe(p["eta"]))
        for nshape, nrole, mk in NOISES:
            nd = mk(sig)
            noise = "DiscreteGaussian(sigma=%.4f)" % sig if nshape == "DiscreteGaussian" else "CenteredBinomial(eta=2), variance 1"
            params = LWE.Parameters(n=n, q=q, Xs=nd, Xe=nd, m=m, tag=name)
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
                # Ties: smaller bits, then smaller beta, then MP.ATTACK_ORDER (not dict order).
                best = MP.argmin_attack({a: (v[2], v[0]) for a, v in ok.items()}, ATTACKS)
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
                        noise=noise, noise_role=nrole, noise_label="assumed",
                        sigma=round(sig, 4), n=n, k=p["k"], q=q, m_max=m, beta=beta, dim_d=d,
                        log2_rop=("inf" if bits == float("inf") else round(bits, 1) if bits != "" else ""),
                        usvp_bits=(round(usvp_bits, 1) if usvp_bits not in ("", float("inf")) else ""),
                        label="estimated",
                        instance=MP.INSTANCE_TEXT,
                        failure_log2=p["failure_log2"], failure_source=MP.FAILURE_SOURCE,
                        error=err, notes=MP.KYBER_COST_MODEL_NOTE))
    return rows

# sage runs scripts with __name__ != "__main__", so no guard here.
rows = run(est_commit())
w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
w.writeheader(); w.writerows(rows)

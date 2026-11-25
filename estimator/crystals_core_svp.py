"""Core-SVP baseline for ML-KEM via the CRYSTALS security-estimates scripts.

Model: Kyber round-3 specification Core-SVP, as implemented in
external/security-estimates (pq-crystals, plain clone, imported here, never copied):
  Kyber.py         KyberParameterSet, Kyber_to_MLWE (parameter sets of its __main__,
                   Kyber512/768/1024 = ML-KEM-512/768/1024)
  MLWE_security.py MLWE_optimize_attack; LWE_primal_cost (uSVP), LWE_dual_cost
  Kyber_failure.py p2_cyclotomic_error_probability (decryption failure)
  model_BKZ.py     cost of one SVP call in dimension beta (lines 12-27):
    classical  svp_classical  log2 sqrt(3/2)  * beta ~ 0.292 beta
    quantum    svp_quantum    log2 sqrt(13/9) * beta ~ 0.265 beta
               (logical cost, QRAM free, no error correction, not physical cost)
    paranoid   svp_plausible  log2 sqrt(4/3)  * beta ~ 0.2075 beta
               (lower bound, no known attack)
Output: results/core_svp_mlkem.csv, one row per number (level x attack x cost model).
Label: estimated.

Run from the repo root; scripts/in-docker.sh sets SECURITY_ESTIMATES_COMMIT
from `git -C external/security-estimates rev-parse HEAD` on the host:
  scripts/in-docker.sh python -u estimator/crystals_core_svp.py
"""
import csv, os, re, sys, warnings

sys.dont_write_bytecode = True  # never write __pycache__ into external/

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SE = os.path.join(ROOT, "external", "security-estimates")
OUT = os.path.join(ROOT, "results", "core_svp_mlkem.csv")

# Checks before any compute: commit must be given, output must not exist.
COMMIT = os.environ.get("SECURITY_ESTIMATES_COMMIT", "")
if not re.fullmatch(r"[0-9a-f]{40}", COMMIT):
    sys.exit("error: SECURITY_ESTIMATES_COMMIT is missing or not a 40-hex commit (got %r). "
             "Run via scripts/in-docker.sh, which reads it on the host with "
             "git -C external/security-estimates rev-parse HEAD." % COMMIT)
if os.path.exists(OUT):
    sys.exit("error: refusing to overwrite " + OUT)

from math import log, sqrt  # noqa: E402

# proba_util.py (Python 2 era) raises SyntaxWarnings at import; silence only those.
warnings.filterwarnings("ignore", category=SyntaxWarning)
sys.path.insert(0, SE)

from Kyber import KyberParameterSet, Kyber_to_MLWE  # noqa: E402
from Kyber_failure import p2_cyclotomic_error_probability  # noqa: E402
from MLWE_security import (MLWE_optimize_attack, LWE_primal_cost,  # noqa: E402
                           LWE_dual_cost)
from model_BKZ import svp_classical, svp_quantum, svp_plausible  # noqa: E402

ATTACKS = [("primal", "MLWE_security.LWE_primal_cost", LWE_primal_cost),
           ("dual", "MLWE_security.LWE_dual_cost", LWE_dual_cost)]
COST_MODELS = [
    ("classical", svp_classical,
     "Core-SVP 0.292*beta (log2 sqrt(3/2)*beta, model_BKZ.svp_classical), classical"),
    ("quantum", svp_quantum,
     "Core-SVP 0.265*beta (log2 sqrt(13/9)*beta), logical cost, QRAM free, "
     "no error correction, not physical cost"),
    ("paranoid", svp_plausible,
     "Core-SVP 0.2075*beta (log2 sqrt(4/3)*beta, model_BKZ.svp_plausible), "
     "lower bound, no known attack"),
]
FAILURE_SOURCE = "Kyber_failure.p2_cyclotomic_error_probability"

PARAMS = [  # Kyber.py __main__ parameter sets
    ("1", "ML-KEM-512 (Kyber512)", KyberParameterSet(256, 2, 3, 3, 3329, 2**12, 2**10, 2**4, ke_ct=2)),
    ("3", "ML-KEM-768 (Kyber768)", KyberParameterSet(256, 3, 2, 2, 3329, 2**12, 2**10, 2**4)),
    ("5", "ML-KEM-1024 (Kyber1024)", KyberParameterSet(256, 4, 2, 2, 3329, 2**12, 2**11, 2**5)),
]

rows = []
for level, name, ps in PARAMS:
    print("level %s %s: start" % (level, name), flush=True)
    mlwe = Kyber_to_MLWE(ps)
    n, q = mlwe.n * mlwe.d, mlwe.q
    max_m = mlwe.n * mlwe.m
    s = sqrt(mlwe.k / 2.)  # binomial: same as MLWE_summarize_attacks
    _, f = p2_cyclotomic_error_probability(ps)
    flog2 = "%.1f" % (log(f + 2.**(-300)) / log(2))  # as in Kyber.py:49
    for attack, attack_fn_name, attack_fn in ATTACKS:
        res = {cm: MLWE_optimize_attack(q, n, max_m, s, cost_attack=attack_fn,
                                        cost_svp=svp, verbose=False)
               for cm, svp, _ in COST_MODELS}
        if len({(r[0], r[1]) for r in res.values()}) != 1:
            print("NOTE: (m,b) differ across cost models for", name, attack,
                  {k: (v[0], v[1]) for k, v in res.items()}, flush=True)
        m, b, _ = res["quantum"]  # same convention as MLWE_summarize_attacks
        for cm, _, text in COST_MODELS:
            rows.append(dict(level=level, param_set=name, attack=attack,
                             attack_function=attack_fn_name, cost_model=text,
                             bits=int(res[cm][2]), block_size=b, samples=m,
                             failure_log2=flog2, failure_source=FAILURE_SOURCE,
                             tool_commit=COMMIT,
                             label="estimated (security-estimates %s, Core-SVP %s)"
                                   % (COMMIT[:7], cm)))
        print("level %s %s b=%s m=%s C/Q/P = %s/%s/%s fail=2^%s"
              % (level, attack, b, m, int(res["classical"][2]), int(res["quantum"][2]),
                 int(res["paranoid"][2]), flog2), flush=True)
    print("level %s: done" % level, flush=True)

with open(OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("wrote %s (%d rows)" % (OUT, len(rows)), flush=True)

"""Mapped Maul MLWE instance in lattice-estimator, several cost models.

What it does
  Builds the MLWE instance that DAKE (eprint 2025/1755, Sec. 5.4, Heuristics 1-3, p. 20)
  uses as the security baseline for Maul: dimension n*k, modulus q, secret and error with
  standard deviation sigma = sigma_1 / sqrt(2) (= 1 for B4). Parameters: Table 5, p. 20.
  Runs two attacks per cost model:
    primal : LWE.primal_usvp (uSVP, what G6K experiments validate).
    dual   : LWE.dual, the plain dual (distinguishing, no guessing: zeta = 0, h1 = 0).
  Why plain dual and not dual_hybrid: the Core-SVP dual in security-estimates / Maul.py
  (MLWE_security.py LWE_dual_cost) is a plain dual: BKZ-beta short vector, sieve to get many
  vectors, no guessed coordinates, no FFT. LWE.dual is the same structure, so it is the
  comparable variant. dual_hybrid (Espitau-Joux-Kharchenko) adds guessing and is a different,
  usually cheaper attack; it is not run here (open question for the report).
  Cost models: ADPS16 classical (Core-SVP, 0.292 beta) is the default; MATZOV, BDGL16, GJ21
  are a sensitivity band. ADPS16 quantum (0.265) and paranoid (0.2075) compare with
  security-estimates.
  DEFAULT RULE (same for every scheme in this repo): for each cost model the default row is
  min(primal, dual) by log2 rop, attack = "default_min", and column attack_min says which
  attack gave it. Never report only the primal; never hide the dual.
  Noise: discrete Gaussian with sigma = 1 only. A centered binomial row (eta = 2, variance 1)
  was dropped on purpose: lattice-estimator reads only Xs.stddev / Xe.stddev on both the
  primal and the dual path, so the two rows are identical by construction (see the comments
  at NOISE below and tests/test_maul.py::test_noise_shape_irrelevant, which checks it).
  Compression noise is not modelled (Hint-MLWE baseline).

Label: estimated. Tool: lattice-estimator, commit 7d59f86 (read at run time, checked).
Limit: this is the Heuristic 2-3 lower bound on Hint-MLWE security. The reduction is not
tight below the smoothing parameter (Sec. 5.5, p. 20). Not an assessment of Maul.

Run (repo root). The CSV goes to stdout; the shell redirect below refuses to overwrite
(set -C), which keeps the rule "never overwrite a committed result":
  ( set -C; scripts/in-docker.sh sage estimator/maul_lattice.sage > results/<new_name>.csv )
Write provenance separately:
  scripts/provenance.sh estimated "<desc>" > results/<name>.meta.json
"""
import os, sys, csv, subprocess
sys.dont_write_bytecode = True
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
MODELS = [
    ("ADPS16", RC.ADPS16, "classical Core-SVP 0.292*beta", "default"),
    ("MATZOV", RC.MATZOV, "classical, MATZOV 2022", "band"),
    ("BDGL16", RC.BDGL16, "classical, BDGL16 sieve", "band"),
    ("GJ21", RC.GJ21, "classical, Guo-Johansson 2021", "band"),
    ("ADPS16-quantum", ADPS16(mode="quantum"), "quantum Core-SVP 0.265*beta, logical, QRAM free", "compare"),
    ("ADPS16-paranoid", ADPS16(mode="paranoid"), "paranoid 0.2075*beta, lower bound not an attack", "compare"),
]

# NOISE: only the standard deviation reaches the algorithms (lattice-estimator 7d59f86).
#   primal_usvp: lwe_primal.py:37-40 (_xi_factor compares Xs < Xe; nd.py:113 compares stddev),
#     lwe_primal.py:98-99 (tau = Xe.stddev), :117-121 and :155-158 (Xe.stddev**2 in the uSVP
#     condition). No other attribute of Xs or Xe is read.
#   dual (zeta = 0): lwe_dual.py:70-71 (resize only copies the object and sets n),
#     :84 (c = Xs.stddev * q / Xe.stddev), :96-97 (new noise is a DiscreteGaussian built from
#     stddev). The distinguisher then sees that DiscreteGaussian, not the input shape.
#   So CenteredBinomial(2) and DiscreteGaussian(1) (both stddev 1) give the same numbers.
#   Shape would matter only for exhaustive/MITM guessing (lwe_guess.py:178, X_range), which
#   needs zeta > 0 (dual_hybrid, primal_hybrid). We use neither.

def solve(attack, params, model):
    r = LWE.primal_usvp(params, red_cost_model=model) if attack == "primal_usvp" \
        else LWE.dual(params, red_cost_model=model)
    return (int(r["beta"]), int(r["d"]), int(r["m"]) if "m" in r else int(r["d"]) - params.n - 1,
            float(log(r["rop"], 2)))

def run(commit):
    rows = []
    for name, p in MP.MAUL.items():
        n, q, m = MP.mlwe_shape(name)
        sig = float(MP.sigma_mlwe(p["eta"]))
        nd = ND.DiscreteGaussian(sig)
        noise = "DiscreteGaussian(sigma=%.4f)" % sig
        params = LWE.Parameters(n=n, q=q, Xs=nd, Xe=nd, m=m, tag=name)
        for mname, model, mode, role in MODELS:
            res = {}
            for attack in ("primal_usvp", "dual"):
                try:
                    res[attack] = solve(attack, params, model) + ("",)
                except Exception as ex:
                    res[attack] = ("", "", "", "", str(ex)[:80])
            ok = {a: v for a, v in res.items() if v[3] != ""}
            best = min(ok, key=lambda a: ok[a][3]) if ok else ""
            for attack in ("primal_usvp", "dual", "default_min"):
                src = best if attack == "default_min" else attack
                if src == "":
                    beta = d = mu = bits = ""; err = "no attack succeeded"
                else:
                    beta, d, mu, bits, err = res[src]
                rows.append(dict(
                    scheme=name, level=p["level"], attack=attack,
                    attack_min=(best if attack == "default_min" else ""),
                    cost_model=mname, cost_model_mode=mode, role=role, noise=noise,
                    sigma=round(sig, 4), n=n, k=p["k"], q=q, m_max=m, beta=beta,
                    dim_d=d, samples_used=mu,
                    log2_rop=(round(bits, 1) if bits != "" else ""),
                    label="estimated", tool="lattice-estimator", tool_commit=commit,
                    instance="Maul Hint-MLWE as MLWE, sigma=sigma_1/sqrt(2) (2025/1755 Sec 5.4)",
                    error=err))
    return rows

# sage runs scripts with __name__ != "__main__", so no guard here.
rows = run(est_commit())
w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
w.writeheader(); w.writerows(rows)

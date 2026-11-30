"""Lattice-estimator on any LWE / Module-LWE parameters, for the dashboard Lab.

    conda run -n sage python estimator/run_custom.py PARAMS.json OUT.json   (in the container)

PARAMS.json (written by api/tools.py after validation):
  {"n": 512, "q": 3329, "m": null,
   "secret": {"kind": "cbd", "eta": 3}, "error": {"kind": "cbd", "eta": 3},
   "models": ["MATZOV", "ADPS16"], "mode": "full", "include_slow": false}

  n        LWE dimension. Module-LWE of rank k over a degree-N ring: n = k * N
           (this is how the estimator models ML-KEM: Kyber512 is n = 512).
  m        number of samples; null = n (as in ML-KEM).
  secret / error kinds:
           cbd {eta}            centered binomial
           gaussian {sigma}     discrete Gaussian, standard deviation sigma
           uniform {a, b}       uniform on [a, b] (ternary = [-1, 1], binary = [0, 1])
  models   reduction cost models. Classical: MATZOV, ADPS16, BDGL16, Kyber, GJ21.
           Quantum (idealised, logical cost): ADPS16-quantum, LaaMosPol14, ChaLoy21.
  mode     "rough": Core-SVP quick check (ADPS16, GSA; usvp and dual_hybrid), seconds.
           "full": every attack under each chosen model, minutes.
  include_slow  also run arora-gb, bkw and bdd_mitm_hybrid (slow, rarely the cheapest).

Output: log2 of the estimated operations per model and attack, with beta and d, and the
cheapest attack per model. All outputs are estimated (asymptotic cost models, not a
physical attack). Progress lines go to stdout for the live log.
"""
import json
import math
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EST_PATH = os.environ.get("QUOMMS_ESTIMATOR_PATH", os.path.join(ROOT, "external", "lattice-estimator"))
sys.path.insert(0, EST_PATH)
PINNED = "7d59f866655362ea8eab803dbc833710c2bc362a"

CLASSICAL = ("MATZOV", "ADPS16", "BDGL16", "Kyber", "GJ21")
QUANTUM = ("ADPS16-quantum", "LaaMosPol14", "ChaLoy21")
SLOW = ("arora-gb", "bkw", "bdd_mitm_hybrid")


def say(*a):
    print(*a, flush=True)


def estimator_commit():
    try:
        out = subprocess.run(["git", "-C", EST_PATH, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5)
        return out.stdout.strip() or PINNED
    except Exception:
        return PINNED


def dist(ND, spec):
    k = spec["kind"]
    if k == "cbd":
        return ND.CenteredBinomial(int(spec["eta"]))
    if k == "gaussian":
        return ND.DiscreteGaussian(float(spec["sigma"]))
    if k == "uniform":
        return ND.Uniform(int(spec["a"]), int(spec["b"]))
    raise ValueError("unknown distribution kind %r" % k)


def model(RC, ADPS16, name):
    if name == "ADPS16-quantum":
        return ADPS16(mode="quantum")
    return getattr(RC, name)


def bits(x):
    """log2 of an estimator cost, or None for infinity / not defined."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v) or v <= 0:
        return None
    return round(math.log2(v), 2)


def plain(v):
    """Estimator values (Sage integers, reals, infinity) to JSON values."""
    try:
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v
        f = float(v)
        if not math.isfinite(f):
            return None
        return int(f) if f == int(f) and abs(f) < 2 ** 53 else f
    except (TypeError, ValueError, OverflowError):
        return str(v)


def row(model_name, kind, attack, cost):
    extra = {}
    for k, v in cost.items():
        if k in ("rop", "beta", "d", "tag"):
            continue
        if k in ("red", "guess", "mem", "m", "svp"):
            extra[str(k)] = bits(v) if k in ("red", "guess", "mem", "svp") else plain(v)
        else:
            extra[str(k)] = plain(v)
    return {"model": model_name, "model_kind": kind, "attack": attack,
            "log2_rop": bits(cost.get("rop")), "beta": plain(cost.get("beta")), "d": plain(cost.get("d")),
            "extra": extra}


def main(params_path, out_path):
    with open(params_path) as f:
        P = json.load(f)
    t_start = time.time()
    from estimator import LWE, ND, RC
    from estimator.reduction import ADPS16
    say("lattice-estimator loaded (%.1f s)" % (time.time() - t_start))

    m = P.get("m") or P["n"]
    params = LWE.Parameters(n=int(P["n"]), q=int(P["q"]), Xs=dist(ND, P["secret"]), Xe=dist(ND, P["error"]), m=int(m))
    say("parameters: %r" % (params,))
    rows = []
    if P["mode"] == "rough":
        t0 = time.time()
        res = LWE.estimate.rough(params, quiet=True)
        for attack, cost in res.items():
            r = row("Core-SVP (ADPS16, GSA)", "classical", attack, cost)
            rows.append(r)
            say("rough  %-16s log2 = %s  beta = %s" % (attack, r["log2_rop"], r["beta"]))
        say("rough estimate done (%.1f s)" % (time.time() - t0))
    else:
        deny = () if P.get("include_slow") else SLOW
        for name in P["models"]:
            kind = "quantum" if name in QUANTUM else "classical"
            t0 = time.time()
            say("model %s (%s): running ..." % (name, kind))
            res = LWE.estimate(params, red_cost_model=model(RC, ADPS16, name), deny_list=deny, quiet=True)
            for attack, cost in res.items():
                r = row(name, kind, attack, cost)
                rows.append(r)
                say("  %-16s log2 = %s  beta = %s" % (attack, r["log2_rop"], r["beta"]))
            say("model %s done (%.1f s)" % (name, time.time() - t0))

    cheapest = {}
    for r in rows:
        if r["log2_rop"] is None:
            continue
        c = cheapest.get(r["model"])
        if c is None or r["log2_rop"] < c["log2_rop"]:
            cheapest[r["model"]] = {"attack": r["attack"], "log2_rop": r["log2_rop"], "beta": r["beta"],
                                    "model_kind": r["model_kind"]}
    out = {
        "label": "estimated",
        "parameters": {"n": int(P["n"]), "q": int(P["q"]), "m": int(m), "secret": P["secret"], "error": P["error"],
                       "estimator_repr": repr(params)},
        "mode": P["mode"], "results": rows, "cheapest": cheapest,
        "estimator_commit": estimator_commit(), "seconds": round(time.time() - t_start, 1),
        "caveat": ("Estimated with asymptotic cost models (log2 of operations), not a physical attack. "
                   "Quantum models are idealised logical costs. Cost models disagree by tens of bits; "
                   "compare parameters under the same model."),
    }
    tmp = out_path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(out, f, indent=1)
    os.replace(tmp, out_path)
    say("done: %d rows, %.1f s" % (len(rows), out["seconds"]))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python estimator/run_custom.py PARAMS.json OUT.json  (a python that can import Sage)")
    main(sys.argv[1], sys.argv[2])

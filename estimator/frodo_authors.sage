"""Wrapper for the FrodoKEM authors' Core-SVP estimates (Table 6 only), serial.

What it does
  Calls estimate_attack((params, svp_model, "\\core", "core")) from
  external/PQCrypto-LWEKE/estimates/estimates.py (commit e1edeb3, MIT) for 3 parameter sets x
  3 SVP models (Q-RW, Q-Grover, C-LSF) = 9 calls, and prints one CSV row per (set, model, attack):
  scheme, svp_model, attack, log2_cost, beta_d_text, tool, tool_commit. Table 7 (beyond-core-SVP)
  and indcca are skipped. We call estimate_attack directly, not core_svp(), so tabulate is unused.
  The authors' C-LSF, Q-Grover and Q-RW are custom cost models (cost_models.py: d4f and a
  log2(beta) term, p.24), not plain 0.292 beta. Reproduces FrodoKEM Table 6, p.25 (sourced values in
  frodo_params.TABLE6). Label: estimated. The paper used lattice-estimator 5ba00f5; this wrapper
  refuses to run on any other commit of the authors' dependency.

Stubs (logged on stderr): the image has neither tqdm nor tabulate, and estimates.py and
  parallelism.py import them at module level. We insert minimal stub modules into sys.modules
  (tqdm = passthrough, tabulate unused). Nothing in external/ is edited, the Dockerfile is not
  touched.

Phase 2 commands, from the repo root, in this order:
  git clone https://github.com/malb/lattice-estimator ~/frodo-le-5ba00f5/lattice_estimator
  git -C ~/frodo-le-5ba00f5/lattice_estimator checkout 5ba00f56dd1086c3a42b98fc596c64907adb96ff
  touch ~/frodo-le-5ba00f5/lattice_estimator/__init__.py
  docker run -d --name frodo_authors -e PYTHONDONTWRITEBYTECODE=1 -e FRODO_SLOW=1 -e FRODO_LE_DIR=/le \\
      -v "$PWD":/work -v ~/frodo-le-5ba00f5:/le -w /work adoptai-quomms sage estimator/frodo_authors.sage
  docker wait frodo_authors
  docker logs frodo_authors > frodo_authors.stdout.csv 2> frodo_authors.err   # outside results/
  docker rm frodo_authors
(scripts/in-docker.sh cannot add a mount and is not edited, hence plain docker run.)
Without FRODO_SLOW=1 the script only prints the plan to stderr and exits.
Stdout is the raw CSV (header first).
"""
import os, sys, types, subprocess, re, csv
sys.dont_write_bytecode = True
HERE_REPO = os.getcwd()
sys.path.insert(0, os.path.join(HERE_REPO, "estimator"))
import frodo_params as FP

PAPER_COMMIT = "5ba00f5"
AUTHORS_DIR = os.path.join(HERE_REPO, "external", "PQCrypto-LWEKE", "estimates")

if os.environ.get("FRODO_SLOW") != "1":
    print("FRODO_SLOW is not 1: no estimate run. Plan: %d sets x %d SVP models, core analysis, serial; "
          "needs FRODO_LE_DIR (dir containing lattice_estimator/ at %s)."
          % (len(FP.FRODO), len(FP.AUTHORS_SVP_MODELS), PAPER_COMMIT), file=sys.stderr)
else:
    le_dir = os.environ.get("FRODO_LE_DIR", "")
    if not le_dir or not os.path.isdir(os.path.join(le_dir, "lattice_estimator")):
        raise SystemExit("FRODO_LE_DIR must contain lattice_estimator/ (see the docstring)")
    out = subprocess.run(["git", "-c", "safe.directory=*", "-C", os.path.join(le_dir, "lattice_estimator"),
                          "rev-parse", "HEAD"], capture_output=True, text=True)
    le_commit = out.stdout.strip()
    if not le_commit.startswith(PAPER_COMMIT):
        raise SystemExit("lattice_estimator commit is %r, expected %s" % (le_commit, PAPER_COMMIT))

    # Stubs: tqdm passthrough; tabulate placeholder (never called, we do not use core_svp()).
    if "tqdm" not in sys.modules:
        m = types.ModuleType("tqdm"); m.tqdm = lambda it, *a, **k: it; sys.modules["tqdm"] = m
        print("stub: tqdm (passthrough)", file=sys.stderr)
    if "tabulate" not in sys.modules:
        m = types.ModuleType("tabulate")
        def _unused(*a, **k):
            raise RuntimeError("tabulate stub: not available")
        m.tabulate = _unused; sys.modules["tabulate"] = m
        print("stub: tabulate (unused)", file=sys.stderr)

    sys.path.insert(0, AUTHORS_DIR)
    sys.path.insert(0, le_dir)  # first, so lattice_estimator.estimator resolves to the 5ba00f5 clone
    import estimates as AE
    from frodo import frodo_params as authors_params

    # Exact keys written by estimates.lattice_estimator (core analysis).
    ATT = [("usvp", r"uSVP $\log_2 \text{cost}$", r"uSVP $(\beta, d)$"),
           ("bdd", r"BDD $\log_2 \text{cost}$", r"BDD $(\beta_\text{red}, \beta_\text{svp}, d)$"),
           ("dual", r"Dual $\log_2 \text{cost}$", r"Dual $(\beta_\text{red}, d)$"),
           ("dual_fft", r"Dual hyb $\log_2 \text{red.\ cost}$",
            r"Dual hyb $(\beta_\text{red}, \beta_\text{sieve}, d)$")]
    def parse(cell):
        return str(cell).replace("$", "").strip()
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(["scheme", "svp_model", "attack", "log2_cost", "beta_d_text", "tool", "tool_commit"])
    by_n = {p["n"]: name for name, p in FP.FRODO.items()}
    for ap in authors_params:
        scheme = by_n[ap["n"]]
        for mkey, mname in FP.AUTHORS_SVP_MODELS.items():
            rv = AE.estimate_attack((ap, mname, "\\core", "core"))
            for attack, kc, kp in ATT:
                cost, pars = rv.get(kc, ""), rv.get(kp, "")
                w.writerow([scheme, mkey, attack, parse(cost),
                            parse(pars),
                            "PQCrypto-LWEKE estimates.py (authors, core-SVP, serial)",
                            "authors e1edeb3af1fae0d5727683bd2f5465280ec2437a; lattice-estimator " + le_commit])
            sys.stdout.flush()

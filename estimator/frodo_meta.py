"""Meta file for the FrodoKEM security CSV: provenance.sh JSON plus run fields and a description.

Same structure as estimator/afs_meta.py. scripts/provenance.sh cannot take extra fields, so this
helper reads its JSON, adds the fields below and sets "description". Stdlib only. Refuses to
overwrite. Refuses to write when:
  repo_dirty is not false in the provenance JSON,
  frodo_params.CORE_TOOL is unset (the Core-SVP column has no tool yet),
  a required run field is empty,
  security_estimates_commit or lattice_estimator_commit differs from frodo_params,
  the merged header is not FP.MERGED_COLUMNS.
If authors rows are present, the largest deviation from the sourced Table 6 is recorded. A
deviation above AUTHORS_TOL is written as "does not reproduce, evidence insufficient", not hidden.

Added fields: pqcrypto_lweke_commit, sage_run_commit, threads, run_start, run_end, run_seconds,
exit_code, core_svp_tool, core_svp_test_commit, core_svp_test_date, authors_run_date (optional).

  scripts/provenance.sh estimated "FrodoKEM security estimates, see description" > prov.json
  python3 estimator/frodo_meta.py prov.json results/frodo_security.csv results/frodo_security.meta.json \\
      --sage-run-commit <c> --run-start <t> --run-end <t> --exit-code 0 --threads 1 \\
      --core-svp-test-commit <c> --core-svp-test-date <d> [--authors-run-date <d>]
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frodo_params as FP  # noqa: E402
import frodo_merge as FM  # noqa: E402
import maul_meta as MMETA  # noqa: E402  (lattice-estimator constants citation)

PROV_DESC = "FrodoKEM security estimates, see description"
AUTHORS_TOL = 0.1  # Table 6 prints one decimal
SLOW_TEST_CMD = ("env FRODO_SLOW=1 python -m pytest -q estimator/tests/test_frodo.py -s "
                 "(inside the container, scripts/in-docker.sh -d frodo_slow ...)")

PAPER_TEXT = (
    f"Parameters: {FP.TABLE1_SOURCE} (sourced): n = 640 / 976 / 1344, q = 2^15 / 2^16 / 2^16, "
    f"nbar = mbar = 8, sigma = 2.8 / 2.3 / 1.4, levels 1 / 3 / 5. Failure rate "
    f"2^-138.7 / 2^-199.6 / 2^-252.5: {FP.FAILURE_SOURCE}, failure_label {FP.FAILURE_LABEL}. "
    f"Table 6 (sourced, {FP.TABLE6_SOURCE}) is stored as constants in frodo_params.TABLE6 (36 cells, "
    "Q-RW included as sourced context only; Q-RW is never in the quantum column).")
VERSION_TEXT = (
    f"Versions: the paper used lattice-estimator {FP.PAPER_LE_COMMIT[:7]} (p.23 fn.10) with custom "
    f"cost models (C-LSF, Q-Grover, Q-RW with d4f and a log2(beta dff) term, p.24). We use "
    f"{FP.OUR_LE_COMMIT} with the standard models, so our lattice-estimator rows are not Table 6. "
    f"Authors' scripts: PQCrypto-LWEKE {FP.PQCRYPTO_LWEKE_COMMIT} (estimates/).")
NOISE_TEXT = (
    "Noise: the real chi is the Table 3 table (p.20). Every row uses DiscreteGaussian(sigma) for S and E "
    "(same chi, Alg. 5 p.13). The authors' estimates.py approximates chi by its sigma too. noise_label "
    "assumed on every row.")
SAMPLES_TEXT = (
    "Samples: m = n + nbar = n + 8, the ciphertext instance (pp.19, 23; the authors' estimates.py has "
    "m = n + bar_n). The public key instance has fewer samples and is at least as hard (p.23). The "
    "4-bit IND-CPA loss (Thm 3, p.20) is not subtracted.")
SCOPE_TEXT = (
    "Scope: LWE key and ciphertext recovery only. Not covered: beyond-core-SVP (Table 7), IND-CCA "
    "analysis, decryption-failure attacks, side channels, multi-target attacks.")


def _parse_utc(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def authors_deviation(rows):
    """Largest |log2_rop - Table 6| over authors_reproduction rows, or None if there are none."""
    dev = []
    for r in rows:
        if r["role"] != FM.AUTHORS_ROLE:
            continue
        mkey = {v: k for k, v in FM.AUTHORS_COST_MODEL.items()}[r["cost_model"]]
        dev.append(abs(float(r["log2_rop"]) - FP.TABLE6[(r["scheme"], mkey, r["attack"])]))
    return max(dev) if dev else None


def build_description(le_commit, core_tool, core_test_commit, core_test_date, dev, commands):
    if dev is None:
        auth = "Authors' scripts: no reproduction rows in this file."
    elif dev <= AUTHORS_TOL:
        auth = (f"Authors' scripts (rows with role {FM.AUTHORS_ROLE}): reproduce Table 6, largest "
                f"deviation {dev:.2f} bits over 36 cells.")
    else:
        auth = (f"Authors' scripts (rows with role {FM.AUTHORS_ROLE}): do NOT reproduce Table 6, largest "
                f"deviation {dev:.2f} bits. Evidence insufficient for the paper's Table 6.")
    return (
        f"FrodoKEM security estimates. Instance: {FP.INSTANCE_TEXT}. {PAPER_TEXT} "
        f"Tools: lattice-estimator {le_commit} (same 8 attacks as Maul and AFS, min over attacks per "
        f"cost model, 6 cost models, m = n + 8) and the Core-SVP column from {core_tool}, confirmed "
        f"against Table 6 primal C-LSF and Q-Grover on code {core_test_commit} on {core_test_date} "
        f"by the slow test in estimator/tests/test_frodo.py. Plain constant x beta does not include "
        f"d4f or the log2(beta dff) term of the paper's cost models, so it may differ from Table 6. "
        f"Quantum mode (lattice-estimator block): {FP.LE_MODE_QUANTUM}. "
        f"Quantum mode (Core-SVP block): {FP.CORE_MODE_QUANTUM}. Paranoid is a lower bound, not an "
        f"attack. The two tools use different constants ({MMETA.LE_CONSTANTS_CITE}). "
        f"{VERSION_TEXT} {NOISE_TEXT} {SAMPLES_TEXT} {auth} {FP.KYBER_COST_MODEL_NOTE} {SCOPE_TEXT} "
        f"Run: {commands}")


def make_meta(prov_path, merged_path, out_path, *, sage_run_commit, run_start, run_end, exit_code,
              threads, core_svp_test_commit, core_svp_test_date, authors_run_date=""):
    if FP.CORE_TOOL is None:
        raise ValueError("frodo_params.CORE_TOOL is unset: the Core-SVP column has no tool yet")
    for name, v in (("sage_run_commit", sage_run_commit), ("core_svp_test_commit", core_svp_test_commit),
                    ("core_svp_test_date", core_svp_test_date), ("run_start", run_start),
                    ("run_end", run_end)):
        if not str(v or "").strip():
            raise ValueError(f"{name} is required and empty")
    seconds = int((_parse_utc(run_end) - _parse_utc(run_start)).total_seconds())
    if seconds < 0:
        raise ValueError("run_end is before run_start")
    with open(prov_path, encoding="utf-8") as f:
        meta = json.load(f)
    if meta.get("repo_dirty") is not False:
        raise ValueError("repo_dirty is not false in the provenance JSON: commit first, then run")
    le_commit = meta.get("lattice_estimator_commit", "")
    if not le_commit.startswith(FP.OUR_LE_COMMIT):
        raise ValueError(f"lattice_estimator_commit {le_commit!r} is not {FP.OUR_LE_COMMIT}")
    if meta.get("security_estimates_commit") != FP.SECURITY_ESTIMATES_COMMIT:
        raise ValueError("security_estimates_commit in provenance JSON differs from frodo_params")
    with open(merged_path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if r.fieldnames != FP.MERGED_COLUMNS:
            raise ValueError("merged CSV header differs from FP.MERGED_COLUMNS")
        rows = list(r)
    if authors_run_date and not any(x["role"] == FM.AUTHORS_ROLE for x in rows):
        raise ValueError("authors_run_date given but the merged CSV has no authors rows")
    dev = authors_deviation(rows)
    tc, td = core_svp_test_commit.strip(), core_svp_test_date.strip()
    meta.update(
        pqcrypto_lweke_commit=FP.PQCRYPTO_LWEKE_COMMIT, sage_run_commit=sage_run_commit.strip(),
        threads=int(threads), run_start=run_start, run_end=run_end, run_seconds=seconds,
        exit_code=int(exit_code), core_svp_tool=FP.CORE_TOOL, core_svp_test_commit=tc,
        core_svp_test_date=td, authors_run_date=authors_run_date,
        paper_lattice_estimator_commit=FP.PAPER_LE_COMMIT)
    cmds = (f"(a) at commit {sage_run_commit.strip()}: scripts/in-docker.sh -d frodo_sage env FRODO_SLOW=1 "
            f"sage estimator/frodo_lattice.sage, docker logs frodo_sage > "
            f"results/frodo_security.sage_stdout.csv 2> frodo_sage.err; "
            f"(b) on code {tc}: {SLOW_TEST_CMD}; (c) authors: see estimator/frodo_authors.sage docstring; "
            f"(d) python3 estimator/frodo_merge.py; (e) scripts/provenance.sh; (f) estimator/frodo_meta.py; "
            f"exit_code {int(exit_code)}, threads {int(threads)}, {seconds} s")
    meta["description"] = build_description(le_commit, FP.CORE_TOOL, tc, td, dev, cmds)
    with open(out_path, "x", encoding="utf-8") as f:  # 'x': refuse to overwrite
        json.dump(meta, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prov")
    ap.add_argument("merged_csv")
    ap.add_argument("out")
    ap.add_argument("--sage-run-commit", required=True)
    ap.add_argument("--run-start", required=True)
    ap.add_argument("--run-end", required=True)
    ap.add_argument("--exit-code", required=True, type=int)
    ap.add_argument("--threads", required=True, type=int)
    ap.add_argument("--core-svp-test-commit", required=True)
    ap.add_argument("--core-svp-test-date", required=True)
    ap.add_argument("--authors-run-date", default="")
    a = ap.parse_args(argv)
    make_meta(a.prov, a.merged_csv, a.out, sage_run_commit=a.sage_run_commit, run_start=a.run_start,
              run_end=a.run_end, exit_code=a.exit_code, threads=a.threads,
              core_svp_test_commit=a.core_svp_test_commit, core_svp_test_date=a.core_svp_test_date,
              authors_run_date=a.authors_run_date)


if __name__ == "__main__":
    main()

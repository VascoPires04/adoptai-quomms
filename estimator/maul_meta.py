"""Meta file for the Maul security CSV: provenance.sh JSON plus run fields and a description.

scripts/provenance.sh cannot take extra fields, so this helper reads its JSON, adds the fields
below and sets "description" from the constants in maul_params.py. Stdlib only. Refuses to
overwrite. Refuses to write without the Core-SVP test commit and date (the Core-SVP betas are
constants; the slow test test_maul_py_primal_and_dual_beta confirms them against Maul.py).

Added fields: sage_run_commit, threads, run_start, run_end, run_seconds, exit_code,
core_svp_test, core_svp_test_commit, core_svp_test_date.

  scripts/provenance.sh estimated x > prov.json
  python3 estimator/maul_meta.py prov.json results/maul_security.csv results/maul_security.meta.json \\
      --sage-run-commit e2f4b5e --run-start 2026-11-27T12:01:31Z --run-end 2026-11-27T12:19:18Z \\
      --exit-code 0 --threads 1 --core-svp-test-commit <commit> --core-svp-test-date <YYYY-MM-DD>
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maul_params as MP  # noqa: E402
import maul_merge as MM  # noqa: E402

CORE_SVP_TEST = "estimator/tests/test_maul.py::test_maul_py_primal_and_dual_beta"
LE_CONSTANTS_CITE = ("external/lattice-estimator/estimator/reduction.py lines 668-672 "
                     "(ADPS16.__call__, dict c: 0.2920, 0.2650, 0.2075)")
ISSUE_25 = (
    "Known issue 25 (docs/context/known-issues.md): the Core-SVP dual and the lattice-estimator dual "
    "differ by several bits (here, dual beta 354 / 580 / 796 against Core-SVP dual 337 / 557 / 766). "
    "Maul.py has no dual_hybrid attack. This explains why lattice-estimator ADPS16 default_min is "
    "214.1 bits at level 5 against Core-SVP 224.")
CONSTANTS_NOTE = (
    "The two tools use different constants: Core-SVP block (Maul.py) log2 sqrt(3/2) = 0.2925, "
    "log2 sqrt(13/9) = 0.2653, log2 sqrt(4/3) = 0.2075; lattice-estimator block 0.292, 0.265, 0.2075 "
    f"({LE_CONSTANTS_CITE}). This explains 1-bit differences between the blocks.")
RUN_COMMANDS = (
    "(a) scripts/in-docker.sh -d maul_sage sage estimator/maul_lattice.sage; "
    "(b) docker logs maul_sage > results/maul_security.sage_stdout.csv; "
    "(c) python3 estimator/maul_merge.py results/maul_security.sage_stdout.csv results/maul_security.csv; "
    "(d) scripts/provenance.sh estimated x > prov.json; "
    "(e) python3 estimator/maul_meta.py prov.json results/maul_security.csv results/maul_security.meta.json <args>")


def build_description(noise_text, le_commit, core_test_commit, core_test_date):
    return (
        f"Maul security estimates. Instance: {MP.INSTANCE_TEXT} (Sec 5.5, p.20). "
        f"Tools: lattice-estimator {le_commit} (all attacks, min over attacks per cost model) and "
        f"dake_estimator Maul.py {MP.DAKE_ESTIMATOR_COMMIT} (Core-SVP primal and dual). "
        f"Cost models: lattice-estimator ADPS16 (classical), MATZOV, BDGL16, GJ21, ADPS16 quantum, "
        f"ADPS16 paranoid; Core-SVP classical, quantum, paranoid. "
        f"Quantum mode (lattice-estimator block): {MP.LE_MODE_QUANTUM}. "
        f"Quantum mode (Core-SVP block): {MP.CORE_MODE_QUANTUM}. "
        f"Paranoid is a lower bound, not an attack. "
        f"{CONSTANTS_NOTE} "
        f"The Core-SVP betas (primal 339 / 561 / 773, dual 337 / 557 / 766) are constants in "
        f"maul_params.py, confirmed against Maul.py by the slow test {CORE_SVP_TEST} "
        f"at repo commit {core_test_commit} on {core_test_date}. "
        f"{ISSUE_25} "
        f"{MP.KYBER_COST_MODEL_NOTE} "
        f"{noise_text} "
        f"Failure rate (column failure_log2, failure_label {MP.FAILURE_LABEL}): {MP.FAILURE_SOURCE}. "
        f"Scope: {MP.SCOPE_TEXT} "
        f"Run: {RUN_COMMANDS}")


def _parse_utc(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def make_meta(prov_path, merged_path, out_path, *, sage_run_commit, run_start, run_end, exit_code,
              threads, core_svp_test_commit, core_svp_test_date):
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
    le_commit = meta.get("lattice_estimator_commit", "")
    if not le_commit or le_commit == "missing":
        raise ValueError("lattice_estimator_commit missing in provenance JSON")
    if meta.get("dake_estimator_commit") != MP.DAKE_ESTIMATOR_COMMIT:
        raise ValueError("dake_estimator_commit in provenance JSON differs from maul_params")
    with open(merged_path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if r.fieldnames != MP.MERGED_COLUMNS:
            raise ValueError("merged CSV header differs from MP.MERGED_COLUMNS")
        rows = list(r)
    meta.update(
        sage_run_commit=sage_run_commit.strip(), threads=int(threads), run_start=run_start,
        run_end=run_end, run_seconds=seconds, exit_code=int(exit_code),
        core_svp_test=CORE_SVP_TEST, core_svp_test_commit=core_svp_test_commit.strip(),
        core_svp_test_date=core_svp_test_date.strip())
    meta["description"] = build_description(MM.noise_shape_result(rows), le_commit,
                                            core_svp_test_commit.strip(), core_svp_test_date.strip())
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
    a = ap.parse_args(argv)
    make_meta(a.prov, a.merged_csv, a.out, sage_run_commit=a.sage_run_commit, run_start=a.run_start,
              run_end=a.run_end, exit_code=a.exit_code, threads=a.threads,
              core_svp_test_commit=a.core_svp_test_commit, core_svp_test_date=a.core_svp_test_date)


if __name__ == "__main__":
    main()

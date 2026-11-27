"""Meta file for the Maul security CSV: provenance.sh JSON plus run fields and a description.

scripts/provenance.sh cannot take extra fields, so this helper reads its JSON, adds the fields
below and sets "description" from the constants in maul_params.py. Stdlib only. Refuses to
overwrite. Refuses to write without the Core-SVP test commit and date (the Core-SVP betas are
constants; the two slow tests in CORE_SVP_TESTS confirm betas and bits against Maul.py).
Refuses to write if a number quoted in the description (QUOTED) differs from the merged rows.

Added fields: sage_run_commit, threads, run_start, run_end, run_seconds, exit_code,
core_svp_test (list of test ids), core_svp_test_commit, core_svp_test_date.

  scripts/provenance.sh estimated "Maul security estimates, see description" > prov.json
  python3 estimator/maul_meta.py prov.json results/maul_security.csv results/maul_security.meta.json \\
      --sage-run-commit e2f4b5e --run-start 2026-11-27T12:01:31Z --run-end 2026-11-27T12:19:18Z \\
      --exit-code 0 --threads 1 --core-svp-test-commit 99ca023 --core-svp-test-date 2026-11-27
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

CORE_SVP_TESTS = (
    "estimator/tests/test_maul.py::test_maul_py_primal_and_dual_beta",
    "estimator/tests/test_maul.py::test_maul_py_core_svp_bits_match_core_svp_rows",
)
SLOW_TEST_CMD = ('scripts/in-docker.sh -d maul_slow env MAUL_SLOW=1 python -m pytest -q '
                 'estimator/tests/test_maul.py -k "test_maul_py_primal_and_dual_beta or '
                 'test_maul_py_core_svp_bits" (inside the container; then docker wait maul_slow, '
                 'docker logs maul_slow, docker rm maul_slow)')
PROV_DESC = "Maul security estimates, see description"
LE_CONSTANTS_CITE = ("external/lattice-estimator/estimator/reduction.py lines 668-672 "
                     "(ADPS16.__call__, dict c: 0.2920, 0.2650, 0.2075)")

# Numbers quoted in the description. make_meta checks each one against the merged rows and
# refuses to write the meta if any differs. Key: (block, scheme, cost_model, attack, field).
# lattice-estimator rows: noise_role assumed_default. Core-SVP rows: tool dake_estimator.
QUOTED = {
    ("le", "Maul1024", "ADPS16", "default_min", "log2_rop"): "214.1",
    ("le", "Maul1024", "ADPS16", "default_min", "attack_min"): "dual_hybrid",
    ("le", "Maul1024", "ADPS16", "dual", "log2_rop"): "232.4",
    ("core", "Maul1024", "Core-SVP classical", "min_of_two", "log2_rop"): "224",
    ("le", "Maul512", "ADPS16", "dual", "beta"): "354",
    ("le", "Maul768", "ADPS16", "dual", "beta"): "580",
    ("le", "Maul1024", "ADPS16", "dual", "beta"): "796",
    ("core", "Maul512", "Core-SVP classical", "primal", "beta"): "339",
    ("core", "Maul768", "Core-SVP classical", "primal", "beta"): "561",
    ("core", "Maul1024", "Core-SVP classical", "primal", "beta"): "773",
    ("core", "Maul512", "Core-SVP classical", "dual", "beta"): "337",
    ("core", "Maul768", "Core-SVP classical", "dual", "beta"): "557",
    ("core", "Maul1024", "Core-SVP classical", "dual", "beta"): "766",
}

ISSUE_25 = (
    "Known issue 25 (docs/context/known-issues.md): the Core-SVP dual and the lattice-estimator dual "
    "differ (dual beta 354 / 580 / 796 in lattice-estimator against 337 / 557 / 766 in Maul.py). "
    "The lattice-estimator plain dual at level 5 is 232.4 bits, above Core-SVP 224. Maul.py has no "
    "dual_hybrid attack. So the whole drop at level 5, from Core-SVP 224 to lattice-estimator ADPS16 "
    "default_min 214.1 (about 10 bits), comes from dual_hybrid alone.")


def check_quoted(rows):
    """Raise ValueError if a number quoted in the description differs from the merged rows."""
    def pick(block, scheme, model, attack):
        hits = [r for r in rows if r["scheme"] == scheme and r["cost_model"] == model
                and r["attack"] == attack
                and (r["tool"] == "lattice-estimator") == (block == "le")
                and (block == "core" or r["noise_role"] == "assumed_default")]
        if len(hits) != 1:
            raise ValueError(f"quoted number: expected 1 row for {block}/{scheme}/{model}/{attack}, "
                             f"found {len(hits)}")
        return hits[0]
    for (block, scheme, model, attack, field), want in QUOTED.items():
        got = pick(block, scheme, model, attack)[field]
        if got != want:
            raise ValueError(f"quoted number differs: {block}/{scheme}/{model}/{attack}/{field} "
                             f"is {got!r} in the CSV, {want!r} in the description")
CONSTANTS_NOTE = (
    "The two tools use different constants: Core-SVP block (Maul.py) log2 sqrt(3/2) = 0.2925, "
    "log2 sqrt(13/9) = 0.2653, log2 sqrt(4/3) = 0.2075; lattice-estimator block 0.292, 0.265, 0.2075 "
    f"({LE_CONSTANTS_CITE}). This explains 1-bit differences between the blocks.")
def run_commands(*, sage_run_commit, run_start, run_end, exit_code, threads,
                 core_svp_test_commit, core_svp_test_date):
    """The exact command sequence, from the repo root, with every argument filled in."""
    return (
        f"(a) at commit {sage_run_commit}: scripts/in-docker.sh -d maul_sage sage "
        f"estimator/maul_lattice.sage; "
        f"(b) docker logs maul_sage > results/maul_security.sage_stdout.csv 2> maul_sage.err "
        f"(stdout only; stderr outside results/), then docker rm maul_sage; "
        f"(c) at commit {core_svp_test_commit}: {SLOW_TEST_CMD}; "
        f"(d) python3 estimator/maul_merge.py results/maul_security.sage_stdout.csv "
        f"results/maul_security.csv; "
        f"(e) scripts/provenance.sh estimated \"{PROV_DESC}\" > prov.json (outside results/, deleted "
        f"after); "
        f"(f) python3 estimator/maul_meta.py prov.json results/maul_security.csv "
        f"results/maul_security.meta.json --sage-run-commit {sage_run_commit} "
        f"--run-start {run_start} --run-end {run_end} --exit-code {exit_code} --threads {threads} "
        f"--core-svp-test-commit {core_svp_test_commit} --core-svp-test-date {core_svp_test_date}")


def build_description(noise_text, le_commit, core_test_commit, core_test_date, commands):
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
        f"The Core-SVP betas (primal 339 / 561 / 773, dual 337 / 557 / 766) and bits are constants "
        f"in maul_params.py. Betas and bits confirmed against Maul.py output at repo commit "
        f"{core_test_commit} on {core_test_date} by the slow tests {' and '.join(CORE_SVP_TESTS)}. "
        f"{ISSUE_25} "
        f"{MP.KYBER_COST_MODEL_NOTE} "
        f"{noise_text} "
        f"Failure rate (column failure_log2, failure_label {MP.FAILURE_LABEL}): {MP.FAILURE_SOURCE}. "
        f"Scope: {MP.SCOPE_TEXT} "
        f"Run: {commands}")


def _parse_utc(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def make_meta(prov_path, merged_path, out_path, *, sage_run_commit, run_start, run_end, exit_code,
              threads, core_svp_test_commit, core_svp_test_date, check_numbers=True):
    """check_numbers=False is for unit tests on synthetic rows only. The CLI always checks."""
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
    if check_numbers:
        check_quoted(rows)
    tc, td = core_svp_test_commit.strip(), core_svp_test_date.strip()
    meta.update(
        sage_run_commit=sage_run_commit.strip(), threads=int(threads), run_start=run_start,
        run_end=run_end, run_seconds=seconds, exit_code=int(exit_code),
        core_svp_test=list(CORE_SVP_TESTS), core_svp_test_commit=tc, core_svp_test_date=td)
    cmds = run_commands(sage_run_commit=sage_run_commit.strip(), run_start=run_start, run_end=run_end,
                        exit_code=int(exit_code), threads=int(threads),
                        core_svp_test_commit=tc, core_svp_test_date=td)
    meta["description"] = build_description(MM.noise_shape_result(rows), le_commit, tc, td, cmds)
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

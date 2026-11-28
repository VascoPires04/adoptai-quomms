"""Meta file for the AFS-MLKEM security CSV: provenance.sh JSON plus run fields and a description.

Same structure as estimator/maul_meta.py. scripts/provenance.sh cannot take extra fields, so this
helper reads its JSON, adds the fields below and sets "description" from the constants in
afs_params.py. Stdlib only. Refuses to overwrite. Refuses to write without the Core-SVP test commit
and date (the Core-SVP betas are constants in afs_params.CORE_SVP_BETA; the slow tests in
CORE_SVP_TESTS confirm them, and the printed Table 2 C and Q, against security-estimates output).
Refuses to write if a number quoted in the description (QUOTED) differs from the merged rows.

Added fields: sage_run_commit, threads, run_start, run_end, run_seconds, exit_code,
core_svp_test (list of test ids), core_svp_test_commit, core_svp_test_date.

  scripts/provenance.sh estimated "AFS-MLKEM security estimates, see description" > prov.json
  python3 estimator/afs_meta.py prov.json results/afs_security.csv results/afs_security.meta.json \\
      --sage-run-commit 26b0313 --run-start 2026-11-28T12:51:36Z --run-end 2026-11-28T13:03:54Z \\
      --exit-code 0 --threads 1 --core-svp-test-commit <commit> --core-svp-test-date <date>
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import afs_params as AP  # noqa: E402
import maul_meta as MMETA  # noqa: E402  (shared constants note, lattice-estimator citation)

CORE_SVP_TESTS = tuple(
    f"estimator/tests/test_afs.py::test_security_estimates_matches_stored_beta_and_bits[{name}]"
    for name in AP.AFS)
SLOW_TEST_CMD = ('scripts/in-docker.sh -d afs_slow env AFS_SLOW=1 python -m pytest -q '
                 'estimator/tests/test_afs.py -k test_security_estimates_matches_stored_beta_and_bits '
                 '(inside the container; then docker wait afs_slow, docker logs afs_slow, docker rm afs_slow)')
PROV_DESC = "AFS-MLKEM security estimates, see description"

# Numbers quoted in the description. make_meta checks each one against the merged rows and refuses
# to write the meta if any differs. Key: (block, scheme, cost_model, attack, field).
# lattice-estimator rows: noise_role assumed_default. Core-SVP rows: tool security-estimates.
QUOTED = {
    ("le", "AFS-MLKEM-1", "ADPS16", "default_min", "log2_rop"): "113.0",
    ("le", "AFS-MLKEM-1", "ADPS16", "default_min", "attack_min"): "usvp",
    ("le", "AFS-MLKEM-3", "ADPS16", "default_min", "log2_rop"): "173.2",
    ("le", "AFS-MLKEM-3", "ADPS16", "default_min", "attack_min"): "dual_hybrid",
    ("le", "AFS-MLKEM-5", "ADPS16", "default_min", "log2_rop"): "231.7",
    ("le", "AFS-MLKEM-5", "ADPS16", "default_min", "attack_min"): "dual_hybrid",
    ("le", "AFS-MLKEM-3", "ADPS16", "dual", "log2_rop"): "185.7",
    ("le", "AFS-MLKEM-5", "ADPS16", "dual", "log2_rop"): "250.5",
    ("le", "AFS-MLKEM-3", "ADPS16", "usvp", "log2_rop"): "179.3",
    ("le", "AFS-MLKEM-5", "ADPS16", "usvp", "log2_rop"): "242.7",
    ("core", "AFS-MLKEM-1", "Core-SVP classical", "primal", "beta"): "386",
    ("core", "AFS-MLKEM-3", "Core-SVP classical", "primal", "beta"): "614",
    ("core", "AFS-MLKEM-5", "Core-SVP classical", "primal", "beta"): "832",
    ("core", "AFS-MLKEM-1", "Core-SVP classical", "dual", "beta"): "384",
    ("core", "AFS-MLKEM-3", "Core-SVP classical", "dual", "beta"): "610",
    ("core", "AFS-MLKEM-5", "Core-SVP classical", "dual", "beta"): "825",
    ("core", "AFS-MLKEM-1", "Core-SVP classical", "primal", "log2_rop"): "112",
    ("core", "AFS-MLKEM-3", "Core-SVP classical", "primal", "log2_rop"): "179",
    ("core", "AFS-MLKEM-5", "Core-SVP classical", "primal", "log2_rop"): "243",
    ("core", "AFS-MLKEM-1", "Core-SVP quantum", "primal", "log2_rop"): "102",
    ("core", "AFS-MLKEM-3", "Core-SVP quantum", "primal", "log2_rop"): "162",
    ("core", "AFS-MLKEM-5", "Core-SVP quantum", "primal", "log2_rop"): "220",
}

TABLE2_TEXT = (
    "Core-SVP block reproduces AFS-KEM 2026/1581 Table 2, p.25 (sourced): primal classical / quantum "
    "112/102, 179/162, 243/220 (bits floored, as the script prints them). The setup is s and e from "
    "B_eta1 (Fig. 9 p.24, Thm 7.2 and 7.3 pp.24-25). The paper does not name its tool, constants or "
    "distribution for Table 2 (p.25: \"Security is evaluated against primal attacks\"); the match is "
    "evidence for this setup, not proof. Rounding the bits instead of flooring gives 113/102, 180/163, "
    "243/221 from the same betas, so it does not match. A composite-key variant (B_{2 eta1}) was tried "
    "in a phase 1 check and did not match; it has no stored row and no run record.")
SE_SETUP_TEXT = (
    "security-estimates setup: KyberParameterSet(n=256, k, ks=ke=eta1, q=7681, rqk=q, rqc=2^du, "
    "rq2=2^dv, ke_ct=eta2), then Kyber_to_MLWE, which gives MLWEParameterSet(256, k, k+1, eta1, q). "
    "The security part reads only n, k, eta1 and q: eta2 and (du, dv) do not change the bits. "
    "Kyber_to_MLWE (external/security-estimates/Kyber.py line 28) refuses a set whose ciphertext error "
    "variance eta2/2 + rounding variance is below the key error variance eta1/2; with the sourced eta2 "
    "every level passes.")
NOISE_TEXT = (
    "Noise (noise_label assumed on every row, as in results/maul_security.csv): AFS does not state its "
    "noise model for Table 2. B_eta1 for s and e is inferred because it reproduces Table 2 (p.25); it is "
    "also the key distribution of Fig. 9 (p.24). lattice-estimator block: noise_role assumed_default is "
    "CenteredBinomial(eta1); noise_role assumed_alt is CenteredBinomial(2 eta1), the composite key "
    "csk = sk_s + sk_e (Sec 7.2 p.24) as a sum of two B_eta1 (inferred, not stated). The two shapes are "
    "different instances, not a sensitivity check of one variance. Every comparison uses "
    "assumed_default.")
DUAL_HYBRID_TEXT = (
    "lattice-estimator ADPS16 default_min: level 1 is won by usvp (113.0; dual_hybrid 116.8 does not "
    "win), levels 3 and 5 by dual_hybrid (173.2 and 231.7, against usvp 179.3 and 242.7 and plain dual "
    "185.7 and 250.5). In MATZOV, BDGL16 and GJ21 at level 1, bdd wins. security-estimates has no "
    "dual_hybrid. So at levels 3 and 5 the lattice-estimator default_min sits below the Core-SVP "
    "classical primal (179 and 243, the column that matches Table 2) and below the Core-SVP classical "
    "min_of_two (178 and 241, the dual); against usvp the drop comes from dual_hybrid alone. At levels 3 "
    "and 5 this puts AFS-MLKEM below its own Table 2 under lattice-estimator. ML-KEM shows the same at all "
    "three levels (ADPS16 dual_hybrid 115.5 / 174.3 / 241.8 against Table 2 117 / 183 / 256, "
    "results/estimates.csv), so this is a property of the lattice-estimator dual_hybrid, not of AFS. "
    "The same pattern as Maul at "
    "level 5 (handoff step 6, open). Compare schemes only within one tool and one rule. Known issue 25 "
    "(Core-SVP dual against lattice-estimator dual) applies here too.")
CIPHERTEXT_TEXT = (
    "Sample count: the Core-SVP rows let the script choose up to 256 (k+1) samples (the shape of Thm 7.3, "
    "MLWE_{B_eta1,k+1,k,q}). At level 1 it chose m = 519 (primal) and 508 (dual); levels 3 and 5 not "
    "recorded. So at level 1 the primal row uses "
    "more than the 256 k samples of the key instance (Thm 7.2). The lattice-estimator rows use m = 256 k. "
    "The m chosen is printed by the script but not stored in the CSV. A quick lattice-estimator check of "
    "the ciphertext instance with an error of B_eta2 was a setup error and is not used.")
SCOPE_TEXT = (
    "Scope: key recovery only. Not covered: compression noise in the attack instance (not modelled), "
    "decryption-failure attacks, failure boosting on static or composite keys (evidence insufficient), "
    "side channels, the leakage scenario of Sec 7.3 (p.26).")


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
    "The two tools use different constants: Core-SVP block (security-estimates model_BKZ.py) "
    "log2 sqrt(3/2) = 0.2925, log2 sqrt(13/9) = 0.2653, log2 sqrt(4/3) = 0.2075; lattice-estimator "
    f"block 0.292, 0.265, 0.2075 ({MMETA.LE_CONSTANTS_CITE}). This explains 1-bit differences "
    "between the blocks.")


def run_commands(*, sage_run_commit, run_start, run_end, exit_code, threads,
                 core_svp_test_commit, core_svp_test_date):
    """The exact command sequence, from the repo root, with every argument filled in."""
    return (
        f"(a) at commit {sage_run_commit}: scripts/in-docker.sh -d afs_sage env AFS_SLOW=1 sage "
        f"estimator/afs_lattice.sage; "
        f"(b) docker logs afs_sage > results/afs_security.sage_stdout.csv 2> afs_sage.err "
        f"(stdout only; stderr outside results/), then docker rm afs_sage; "
        f"(c) on code {core_svp_test_commit}: {SLOW_TEST_CMD}; "
        f"(d) python3 estimator/afs_merge.py results/afs_security.sage_stdout.csv "
        f"results/afs_security.csv (to recheck from a clean clone: merge to a scratch path and diff "
        f"against results/afs_security.csv; the merge refuses to overwrite); "
        f"(e) scripts/provenance.sh estimated \"{PROV_DESC}\" > prov.json (outside results/, deleted "
        f"after); "
        f"(f) python3 estimator/afs_meta.py prov.json results/afs_security.csv "
        f"results/afs_security.meta.json --sage-run-commit {sage_run_commit} "
        f"--run-start {run_start} --run-end {run_end} --exit-code {exit_code} --threads {threads} "
        f"--core-svp-test-commit '{core_svp_test_commit}' --core-svp-test-date {core_svp_test_date}")


def build_description(le_commit, core_test_commit, core_test_date, commands):
    return (
        f"AFS-MLKEM security estimates. Instance: {AP.INSTANCE_TEXT}. "
        f"Parameters: {AP.TABLE2_SOURCE} (sourced): n = 256, q = 7681, k = 2 / 3 / 4, "
        f"(eta1, eta2) = (5,3) / (4,2) / (3,2), (du, dv) = (11,4) / (11,5) / (11,5). "
        f"Tools: lattice-estimator {le_commit} (same 8 attacks as Maul and the ML-KEM rows of "
        f"results/estimates.csv, min over attacks per cost model, m = 256 k) and security-estimates "
        f"{AP.SECURITY_ESTIMATES_COMMIT} MLWE_security.py (Core-SVP primal and dual, up to 256 (k+1) "
        f"samples). "
        f"Cost models: lattice-estimator ADPS16 (classical, default), MATZOV, BDGL16, GJ21 (band), "
        f"ADPS16 quantum, ADPS16 paranoid; Core-SVP classical, quantum, paranoid. "
        f"Quantum mode (lattice-estimator block): {AP.LE_MODE_QUANTUM}. "
        f"Quantum mode (Core-SVP block): {AP.CORE_MODE_QUANTUM}. "
        f"Paranoid is a lower bound, not an attack. "
        f"{CONSTANTS_NOTE} "
        f"{TABLE2_TEXT} "
        f"{SE_SETUP_TEXT} "
        f"The Core-SVP betas (primal 386 / 614 / 832, dual 384 / 610 / 825) are constants in "
        f"afs_params.py. Betas and the printed primal C and Q confirmed against security-estimates "
        f"output on code {core_test_commit} on {core_test_date} by the slow tests "
        f"{' and '.join(CORE_SVP_TESTS)}. "
        f"{DUAL_HYBRID_TEXT} "
        f"{AP.KYBER_COST_MODEL_NOTE} "
        f"{NOISE_TEXT} "
        f"{CIPHERTEXT_TEXT} "
        f"Failure rate (column failure_log2, failure_label {AP.FAILURE_LABEL}): {AP.FAILURE_SOURCE}. "
        f"Not reproduced: it needs the Thm 7.1 bound for the composite key, which is not implemented "
        f"(on standby). "
        f"{SCOPE_TEXT} "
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
    if meta.get("security_estimates_commit") != AP.SECURITY_ESTIMATES_COMMIT:
        raise ValueError("security_estimates_commit in provenance JSON differs from afs_params")
    with open(merged_path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if r.fieldnames != AP.MERGED_COLUMNS:
            raise ValueError("merged CSV header differs from AP.MERGED_COLUMNS")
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
    meta["description"] = build_description(le_commit, tc, td, cmds)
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

"""Meta file for the Maul security CSV: provenance.sh JSON plus sage_run_commit and a description.

scripts/provenance.sh cannot take extra fields, so this helper reads its JSON, adds
"sage_run_commit" (repo commit at which maul_lattice.sage ran; the merge may run later) and sets
"description" from the constants in maul_params.py. Stdlib only. Refuses to overwrite.

  scripts/provenance.sh estimated x > prov.json
  python3 estimator/maul_meta.py prov.json <sage_run_commit> results/maul_security.meta.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maul_params as MP  # noqa: E402

RUN_COMMANDS = (
    "(a) scripts/in-docker.sh -d maul_sage sage estimator/maul_lattice.sage; "
    "(b) docker logs maul_sage > results/maul_security.sage_stdout.csv; "
    "(c) python3 estimator/maul_merge.py results/maul_security.sage_stdout.csv results/maul_security.csv; "
    "(d) scripts/provenance.sh estimated x > prov.json; "
    "python3 estimator/maul_meta.py prov.json <sage_run_commit> results/maul_security.meta.json")


def build_description():
    return (
        f"Maul security estimates. Instance: {MP.INSTANCE_TEXT} (Sec 5.5, p.20). "
        f"Tools: lattice-estimator 7d59f86 (all attacks, min over attacks per cost model) and "
        f"dake_estimator Maul.py {MP.DAKE_ESTIMATOR_COMMIT} (Core-SVP primal and dual). "
        f"Cost models: lattice-estimator ADPS16 (classical), MATZOV, BDGL16, GJ21, ADPS16 quantum, "
        f"ADPS16 paranoid; Core-SVP classical, quantum, paranoid. "
        f"Quantum mode: {MP.MODE_QUANTUM}. Paranoid is a lower bound, not an attack. "
        f"Kyber cost model excluded: {MP.KYBER_COST_MODEL_NOTE} "
        f"{MP.NOISE_SHAPE_RESULT} "
        f"Failure rate: {MP.FAILURE_SOURCE}. "
        f"Run: {RUN_COMMANDS}")


def make_meta(prov_path, sage_run_commit, out_path):
    if not sage_run_commit.strip():
        raise ValueError("sage_run_commit is empty")
    with open(prov_path, encoding="utf-8") as f:
        meta = json.load(f)
    meta["sage_run_commit"] = sage_run_commit.strip()
    meta["description"] = build_description()
    with open(out_path, "x", encoding="utf-8") as f:  # 'x': refuse to overwrite
        json.dump(meta, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return meta


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    make_meta(*sys.argv[1:4])

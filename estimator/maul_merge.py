"""Join the two tool blocks of the Maul security CSV into one file.

  Core-SVP block:          maul_params.core_svp_rows() (dake_estimator 883bf0f, Maul.py;
                           dual beta = DAKE 2025/1755 Table 5, p. 20).
  lattice-estimator block: stdout of estimator/maul_lattice.sage (lattice-estimator 7d59f86).

The two blocks never share a cost_model value, so no column mixes tools. The output file
must not exist: the script refuses to overwrite it.

Run on the host or in the container, from the repo root (stdlib only):
  python3 estimator/maul_merge.py <sage_stdout.csv> results/<new_name>.csv
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maul_params as MP  # noqa: E402


def read_le_rows(path):
    """Read the lattice-estimator block. The header must equal MP.CSV_COLUMNS."""
    with open(path, newline="") as f:
        r = csv.DictReader(f)
        if r.fieldnames != MP.CSV_COLUMNS:
            raise ValueError(f"header mismatch: {r.fieldnames} != {MP.CSV_COLUMNS}")
        rows = list(r)
    if not rows:
        raise ValueError("no lattice-estimator rows")
    if any(x["tool"] != "lattice-estimator" for x in rows):
        raise ValueError("non lattice-estimator row in the sage output")
    return rows


def check_blocks(core, le):
    """Raise if the blocks share a cost model or a row lacks a column."""
    for x in core + le:
        if set(x) != set(MP.CSV_COLUMNS):
            raise ValueError(f"row columns differ from CSV_COLUMNS: {sorted(x)}")
    shared = {x["cost_model"] for x in core} & {x["cost_model"] for x in le}
    if shared:
        raise ValueError(f"tool blocks share cost models: {sorted(shared)}")
    if {x["tool"] for x in core} & {x["tool"] for x in le}:
        raise ValueError("tool blocks share a tool name")


def merge(le_path, out_path):
    """Write Core-SVP rows, then lattice-estimator rows. Mode 'x' refuses to overwrite."""
    core = MP.core_svp_rows()
    le = read_le_rows(le_path)
    check_blocks(core, le)
    with open(out_path, "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MP.CSV_COLUMNS)
        w.writeheader()
        w.writerows(core)
        w.writerows(le)
    return len(core), len(le)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    nc, nl = merge(sys.argv[1], sys.argv[2])
    print(f"core_svp={nc} lattice_estimator={nl} total={nc + nl}")

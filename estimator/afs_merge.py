"""Join the two tool blocks of the AFS-MLKEM security CSV into one file.

  Core-SVP block:          afs_params.core_svp_rows() (security-estimates 75c2694, MLWE_security.py;
                           printed C, Q = AFS Table 2, p. 25 are checked in the tests).
  lattice-estimator block: stdout of estimator/afs_lattice.sage (lattice-estimator 7d59f86).

The two blocks never share a cost_model value, so no column mixes tools. The output file
must not exist: the script refuses to overwrite it.

The raw sage stdout is kept next to the result (results/afs_security.sage_stdout.csv). This
script only reads it (never writes it) and checks it: header equals AP.CSV_COLUMNS (the 27 raw
columns), exactly EXPECTED_LE_ROWS rows, every row from lattice-estimator. The merged file has
AP.MERGED_COLUMNS: the raw columns plus failure_label ("sourced") right after failure_source,
added to both blocks here (the raw file has no such column).

Run on the host or in the container, from the repo root (stdlib only):
  python3 estimator/afs_merge.py results/afs_security.sage_stdout.csv results/afs_security.csv
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import afs_params as AP  # noqa: E402


# 3 schemes x 2 noise shapes x 6 cost models x (8 attacks + default_min)
EXPECTED_LE_ROWS = 324


def read_le_rows(path, expected_rows=EXPECTED_LE_ROWS):
    """Read the raw lattice-estimator block (read only). The header must equal AP.CSV_COLUMNS,
    the row count must equal expected_rows (None skips the count), all rows lattice-estimator."""
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if r.fieldnames != AP.CSV_COLUMNS:
            raise ValueError(f"header mismatch: {r.fieldnames} != {AP.CSV_COLUMNS}")
        rows = list(r)
    if not rows:
        raise ValueError("no lattice-estimator rows")
    if expected_rows is not None and len(rows) != expected_rows:
        raise ValueError(f"raw file has {len(rows)} rows, expected {expected_rows}")
    if any(x["tool"] != "lattice-estimator" for x in rows):
        raise ValueError("non lattice-estimator row in the sage output")
    return rows


def noise_shape_result(rows):
    """Text from the rows: which attacks change between the two noise shapes (noise_role
    assumed_default against assumed_alt) and whether any default_min changes. A change is any
    difference in log2_rop, beta or attack_min for the same scheme, cost model and attack."""
    by = {}
    for r in rows:
        if r["tool"] != "lattice-estimator":
            continue
        by.setdefault((r["scheme"], r["cost_model"], r["attack"]), {})[r["noise_role"]] = (
            r["log2_rop"], r["beta"], r["attack_min"])
    changed, pairs = {}, 0
    for (scheme, cm, attack), v in by.items():
        if "assumed_default" in v and "assumed_alt" in v:
            pairs += 1
            if v["assumed_default"] != v["assumed_alt"]:
                changed.setdefault(attack, []).append((scheme, cm))
    names = sorted(changed)
    dm = changed.get("default_min", [])
    head = (f"Noise shape check (DiscreteGaussian(sigma=1) against CenteredBinomial(eta=2), both variance 1; "
            f"{pairs} scheme, cost model, attack pairs compared on log2_rop, beta, attack_min): ")
    if dm:
        tail = f"default_min CHANGES for {len(dm)} of its pairs ({sorted(dm)})."
    else:
        tail = "default_min is unchanged under both shapes. "
    tail += ("Attacks that change: " + ", ".join(f"{a} ({len(changed[a])} pairs)" for a in names) + "."
             if names else "No attack changes.")
    return head + tail


def check_blocks(core, le):
    """Raise if the blocks share a cost model or a row lacks a column."""
    for x in core + le:
        if set(x) != set(AP.CSV_COLUMNS):
            raise ValueError(f"row columns differ from CSV_COLUMNS: {sorted(x)}")
    shared = {x["cost_model"] for x in core} & {x["cost_model"] for x in le}
    if shared:
        raise ValueError(f"tool blocks share cost models: {sorted(shared)}")
    if {x["tool"] for x in core} & {x["tool"] for x in le}:
        raise ValueError("tool blocks share a tool name")


def merge(le_path, out_path, expected_rows=EXPECTED_LE_ROWS):
    """Write Core-SVP rows, then lattice-estimator rows. Mode 'x' refuses to overwrite."""
    core = AP.core_svp_rows()
    le = read_le_rows(le_path, expected_rows)
    check_blocks(core, le)
    with open(out_path, "x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=AP.MERGED_COLUMNS)
        w.writeheader()
        for x in core + le:
            w.writerow(dict(x, failure_label=AP.FAILURE_LABEL))
    return len(core), len(le)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    nc, nl = merge(sys.argv[1], sys.argv[2])
    print(f"core_svp={nc} lattice_estimator={nl} total={nc + nl}")

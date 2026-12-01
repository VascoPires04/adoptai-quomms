"""Join the blocks of the FrodoKEM security CSV into one file.

  Core-SVP block:          frodo_params.core_svp_rows() (tool set in phase 2 by CORE_TOOL; raises
                           while CORE_SVP_BETA is unset).
  lattice-estimator block: stdout of estimator/frodo_lattice.sage (lattice-estimator 7d59f86).
  authors block (optional): stdout of estimator/frodo_authors.sage, turned into rows with role
                           "authors_reproduction" (never core_svp, default or band, so the join
                           ignores them). The sourced Table 6 value is put in the notes column.

No two blocks share a cost_model value. The output file must not exist: the script refuses to
overwrite. The raw sage stdout is only read. The merged file has FP.MERGED_COLUMNS (raw columns
plus failure_label "sourced" right after failure_source).

Run on the host or in the container, from the repo root (stdlib only):
  python3 estimator/frodo_merge.py results/frodo_security.sage_stdout.csv results/frodo_security.csv \\
      [--authors results/frodo_authors.stdout.csv]
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frodo_params as FP  # noqa: E402

# 3 schemes x 1 noise shape x 6 cost models x (8 attacks + default_min)
EXPECTED_LE_ROWS = 3 * 1 * 6 * 9  # 162
EXPECTED_AUTHORS_ROWS = 3 * 3 * 4  # 3 sets x 3 SVP models x 4 attacks = 36
AUTHORS_COLUMNS = ["scheme", "svp_model", "attack", "log2_cost", "beta_d_text", "tool", "tool_commit"]
AUTHORS_ROLE = "authors_reproduction"
AUTHORS_COST_MODEL = {"q_rw": "Q-RW-Sieve", "q_grover": "Q-Grover-Sieve", "c_lsf": "C-LSF-Sieve"}
AUTHORS_MODE = {
    "q_rw": "authors' custom cost model, 2^(0.257 b' ) b' with b' = beta - d4f(beta), p.24; logical cost, asymptotic, QRAM access at unit cost, no error correction, not physical cost; sourced context, not a quantum column",
    "q_grover": "authors' custom cost model, 2^(0.265 b') b' with b' = beta - d4f(beta), p.24; logical cost, asymptotic, QRAM access at unit cost, no error correction, not physical cost",
    "c_lsf": "authors' custom cost model, 2^(0.292 b') b' with b' = beta - d4f(beta), p.24",
}


def read_le_rows(path, expected_rows=EXPECTED_LE_ROWS):
    """Raw lattice-estimator block (read only): header equals FP.CSV_COLUMNS, row count equals
    expected_rows (None skips the count), all rows lattice-estimator."""
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if r.fieldnames != FP.CSV_COLUMNS:
            raise ValueError(f"header mismatch: {r.fieldnames} != {FP.CSV_COLUMNS}")
        rows = list(r)
    if not rows:
        raise ValueError("no lattice-estimator rows")
    if expected_rows is not None and len(rows) != expected_rows:
        raise ValueError(f"raw file has {len(rows)} rows, expected {expected_rows}")
    if any(x["tool"] != "lattice-estimator" for x in rows):
        raise ValueError("non lattice-estimator row in the sage output")
    return rows


def authors_rows(path, expected_rows=EXPECTED_AUTHORS_ROWS):
    """Read the raw authors CSV (read only) and return rows with FP.CSV_COLUMNS keys,
    role authors_reproduction."""
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if r.fieldnames != AUTHORS_COLUMNS:
            raise ValueError(f"authors header mismatch: {r.fieldnames} != {AUTHORS_COLUMNS}")
        raw = list(r)
    if expected_rows is not None and len(raw) != expected_rows:
        raise ValueError(f"authors file has {len(raw)} rows, expected {expected_rows}")
    out = []
    for x in raw:
        name, mkey, att = x["scheme"], x["svp_model"], x["attack"]
        if name not in FP.FRODO or mkey not in AUTHORS_COST_MODEL or att not in FP.TABLE6_ATTACKS:
            raise ValueError(f"unknown authors row: {name}, {mkey}, {att}")
        p = FP.FRODO[name]
        n, q, m = FP.lwe_shape(name)
        nums = [int(t) for t in re.findall(r"\d+", x["beta_d_text"])]
        beta = nums[0] if nums else ""
        dim_d = nums[-1] if nums else ""
        want = FP.TABLE6[(name, mkey, att)]
        out.append(dict(
            tool=x["tool"], tool_commit=x["tool_commit"], scheme=name, level=p["level"],
            attack=att, attack_min="", cost_model=AUTHORS_COST_MODEL[mkey],
            cost_model_mode=AUTHORS_MODE[mkey], role=AUTHORS_ROLE,
            noise=FP.NOISE_TEXT % p["sigma"], noise_role="", noise_label=FP.NOISE_LABEL,
            sigma=p["sigma"], n=n, k="", q=q, m_max=m, beta=beta, dim_d=dim_d,
            log2_rop=x["log2_cost"], usvp_bits="", label="estimated", instance=FP.INSTANCE_TEXT,
            failure_log2=p["failure_log2"], failure_source=FP.FAILURE_SOURCE, error="",
            notes=f"authors' Core-SVP script; {FP.TABLE6_SOURCE} prints {want} (sourced); "
                  f"reproduction only, not part of the security join"))
    return out


def check_blocks(*blocks):
    """Raise if a row lacks a column, or two blocks share a cost model or a tool name."""
    for blk in blocks:
        for x in blk:
            if set(x) != set(FP.CSV_COLUMNS):
                raise ValueError(f"row columns differ from CSV_COLUMNS: {sorted(x)}")
    for i in range(len(blocks)):
        for j in range(i + 1, len(blocks)):
            shared = {x["cost_model"] for x in blocks[i]} & {x["cost_model"] for x in blocks[j]}
            if shared:
                raise ValueError(f"tool blocks share cost models: {sorted(shared)}")
            if {x["tool"] for x in blocks[i]} & {x["tool"] for x in blocks[j]}:
                raise ValueError("tool blocks share a tool name")


def merge(le_path, out_path, expected_rows=EXPECTED_LE_ROWS, authors_path=None,
          authors_expected_rows=EXPECTED_AUTHORS_ROWS):
    """Write Core-SVP rows, lattice-estimator rows, optional authors rows. Mode 'x' refuses to
    overwrite. Returns (n_core, n_le, n_authors)."""
    core = FP.core_svp_rows()
    le = read_le_rows(le_path, expected_rows)
    au = authors_rows(authors_path, authors_expected_rows) if authors_path else []
    check_blocks(core, le, au) if au else check_blocks(core, le)
    with open(out_path, "x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FP.MERGED_COLUMNS)
        w.writeheader()
        for x in core + le + au:
            w.writerow(dict(x, failure_label=FP.FAILURE_LABEL))
    return len(core), len(le), len(au)


if __name__ == "__main__":
    args = sys.argv[1:]
    authors = None
    if "--authors" in args:
        i = args.index("--authors")
        authors = args[i + 1]
        del args[i:i + 2]
    if len(args) != 2:
        sys.exit(__doc__)
    nc, nl, na = merge(args[0], args[1], authors_path=authors)
    print(f"core_svp={nc} lattice_estimator={nl} authors={na} total={nc + nl + na}")

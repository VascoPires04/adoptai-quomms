"""Meta step for link/run.py output (phase 2). Stdlib only.

    python3 link/meta.py <provenance.json> <link_model.csv> <out.meta.json>

Reads the JSON that scripts/provenance.sh printed, then adds csv_file, csv_sha256,
row_count and columns. The description stays as given to provenance.sh.
Refuses to overwrite <out.meta.json>. Refuses unless the CSV is byte for byte what
link/run.py writes now (this covers header and row count, and every cell).
"""
import hashlib
import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from link import run  # noqa: E402


def build_meta(prov_path, csv_path, out_path):
    """Write the meta file. Returns the meta dict. Raises FileExistsError or ValueError."""
    if os.path.exists(out_path):
        raise FileExistsError(out_path)
    with open(prov_path) as f:
        meta = json.load(f)
    with open(csv_path, "rb") as f:
        data = f.read()
    expect, n = run.csv_text()
    exp_bytes = expect.encode("utf-8")
    exp_head = expect.split("\n", 1)[0]
    got_head = data.decode("utf-8", "replace").split("\n", 1)[0]
    got_rows = data.count(b"\n") - 1
    if got_head != exp_head:
        raise ValueError("CSV header differs from what link/run.py produces")
    if got_rows != n:
        raise ValueError(f"CSV has {got_rows} rows, link/run.py produces {n}")
    if data != exp_bytes:
        raise ValueError("CSV content differs from what link/run.py produces")
    meta["csv_file"] = os.path.basename(csv_path)
    meta["csv_sha256"] = hashlib.sha256(data).hexdigest()
    meta["row_count"] = n
    meta["columns"] = exp_head.split(",")
    with open(out_path, "x") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    return meta


def main(argv):
    if len(argv) != 4:
        print("usage: python3 link/meta.py <provenance.json> <csv> <out.meta.json>", file=sys.stderr)
        return 2
    try:
        meta = build_meta(argv[1], argv[2], argv[3])
    except FileExistsError:
        print(f"refusing to overwrite {argv[3]}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 1
    print(f"wrote {argv[3]} (sha256 {meta['csv_sha256']}, {meta['row_count']} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

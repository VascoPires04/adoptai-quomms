"""Meta step for link/run.py output (phase 2). Stdlib only.

    python3 link/meta.py <provenance.json> <link_model.csv> <out.meta.json> [--runner TEXT]

Reads the JSON that the provenance helper printed, then adds csv_file, csv_sha256,
row_count, columns, runner, threads and command.
  description  must equal run.DESCRIPTION (else refuse). It is not changed.
  runner       "host python3 3.12.3" on the host. Inside the container (/.dockerenv
               exists) "docker image <id>", with <id> = image_id from the provenance
               JSON. If that is missing or "missing", detection is unclear and the
               caller must give --runner TEXT. --runner always wins.
               On host runs the provenance image_id and nproc are recorded in the meta
               but not used (the runner text is the host python version, threads is 1).
  threads      1 (pure Python, one thread).
  command      list of the phase 2 commands, as run: the paths are the real arguments.
Refuses to overwrite <out.meta.json>. Refuses unless the CSV is byte for byte what
link/run.py writes now (this covers header and row count, and every cell).
"""
import hashlib
import json
import os
import platform
import shlex
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from link import run  # noqa: E402


def detect_runner(prov, override=None):
    """Runner text. override wins. On host runs image_id and nproc stay in the provenance
    JSON (recorded) but are not used here. /.dockerenv present: "docker image <id>" from the
    provenance image_id, ValueError if unknown. Else "host python3 <version>"."""
    if override:
        return override
    if os.path.exists("/.dockerenv"):
        img = str(prov.get("image_id", "")).strip()
        if not img or img == "missing":
            raise ValueError("inside a container and the image id is unknown: give --runner TEXT")
        return "docker image " + img
    return "host python3 " + platform.python_version()


def phase2_commands(csv_path, out_path):
    """The phase 2 command sequence (run.py docstring), with the real paths."""
    q = shlex.quote
    return [
        f"python3 link/run.py {q(csv_path)}",
        "PROV=$(mktemp)",
        f'scripts/provenance.sh estimated {q(run.DESCRIPTION)} > "$PROV"',
        f'python3 link/meta.py "$PROV" {q(csv_path)} {q(out_path)}',
        'rm "$PROV"',
    ]


def build_meta(prov_path, csv_path, out_path, runner=None):
    """Write the meta file. Returns the meta dict. Raises FileExistsError or ValueError."""
    if os.path.exists(out_path):
        raise FileExistsError(out_path)
    with open(prov_path) as f:
        meta = json.load(f)
    if meta.get("description") != run.DESCRIPTION:
        raise ValueError("provenance description differs from run.DESCRIPTION")
    runner_text = detect_runner(meta, runner)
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
    meta["runner"] = runner_text
    meta["threads"] = 1
    meta["command"] = phase2_commands(csv_path, out_path)
    with open(out_path, "x") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    return meta


def main(argv):
    runner = None
    if "--runner" in argv:
        k = argv.index("--runner")
        if k + 1 >= len(argv):
            print("--runner needs a value", file=sys.stderr)
            return 2
        runner = argv[k + 1]
        argv = argv[:k] + argv[k + 2:]
    if len(argv) != 4:
        print("usage: python3 link/meta.py <provenance.json> <csv> <out.meta.json> [--runner TEXT]",
              file=sys.stderr)
        return 2
    try:
        meta = build_meta(argv[1], argv[2], argv[3], runner)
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

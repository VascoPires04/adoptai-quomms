"""Provenance file (.meta.json) for the QL26 outputs. Stdlib only.

The repository's other meta files come from scripts/provenance.sh, which is not in the repository.
This helper records the same kind of fields itself: label, description, date, user, repo commit and
dirty flag, submodule commits, the paper file, runner, CPU, and the CSV hash, row count and columns.
"""
import hashlib
import json
import os
import platform
import subprocess
from datetime import datetime
from pathlib import Path

from . import constants_ql26 as K

REPO = Path(__file__).resolve().parents[2]
SUBMODULES = ("lattice-estimator", "g6k", "security-estimates", "dake_estimator",
              "leaky-LWE-Estimator")


def _git(*args, cwd=REPO):
    try:
        out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                             check=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _cpu():
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def changed_paths(porcelain_z):
    """Paths in `git status --porcelain -z` output: entries "XY path", NUL-separated; a rename
    or copy (X in "RC") is followed by its original path, which is skipped."""
    out, parts, i = [], porcelain_z.split("\0"), 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        out.append(entry[3:])
        if entry[0] in "RC":
            i += 1
    return out


def repo_dirty():
    """True if anything outside results/ differs from HEAD, untracked files included: outputs
    made from uncommitted code must not claim the HEAD commit."""
    try:
        res = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "-z",
                              "--untracked-files=all"], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return True   # cannot tell: do not claim a clean tree
    return any(not p.startswith("results/") for p in changed_paths(res.stdout))


def runner_text():
    """QL26_RUNNER wins (e.g. "docker image sha256:..."); else container or host python."""
    env = os.environ.get("QL26_RUNNER", "").strip()
    if env:
        return env
    if os.path.exists("/.dockerenv"):
        return f"docker container, python {platform.python_version()} (image id: set QL26_RUNNER)"
    return f"host python3 {platform.python_version()}"


def write_meta(csv_path, *, label, description, command, extra=None, force=False):
    """Write <csv>.meta.json next to csv_path (csv_path with .csv replaced). Returns the path."""
    csv_path = Path(csv_path)
    out = csv_path.with_suffix(".meta.json")
    if out.exists() and not force:
        raise FileExistsError(out)
    data = csv_path.read_bytes()
    text = data.decode("utf-8")
    header = text.split("\n", 1)[0].rstrip("\r")
    meta = {
        "label": label,
        "description": description,
        "date": datetime.now().astimezone().isoformat(timespec="seconds"),
        "user": _git("config", "user.name"),
        "repo_commit": _git("rev-parse", "HEAD"),
        "repo_dirty": repo_dirty(),
    }
    for sub in SUBMODULES:
        key = sub.replace("-", "_").lower() + "_commit"
        meta[key] = _git("rev-parse", "HEAD", cwd=REPO / "external" / sub)
    meta.update({
        "paper": K.PAPER,
        "paper_url": K.PAPER_URL,
        "paper_file_commit": K.PAPER_FILE_COMMIT,
        "paper_sha256": K.PAPER_SHA256,
        "runner": runner_text(),
        "cpu": _cpu(),
        "nproc": os.cpu_count(),
        "csv_file": csv_path.name,
        "csv_sha256": hashlib.sha256(data).hexdigest(),
        "row_count": max(text.count("\n") - 1, 0),
        "columns": header.split(","),
        "command": command,
    })
    if extra:
        meta.update(extra)
    with open(out, "w") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return out

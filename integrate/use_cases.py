"""Use-case scenarios: link model on the named use-case profiles, joined with security.

Profiles: every entry of link/profiles.json "profiles" whose name starts with "uc". Each carries
the extra fields orbit, use_case, key_mode, auth and source_rows (rows of the team's satellite
link parameter sheet). These fields are reading guides only. Every row of every protocol is
written; the reading guides say which setting and auth mode fit the case.

Link columns: link/model.py link_rows (link-model v1), rounded with link/run.py format_value,
column orbit after t_p_s, as in results/link_model.csv. Security columns: integrate/join_security
(same tables, same rules as results/headline.csv). Two columns are added at the end:
use_case and key_mode (copied from the profile).

Labels. Link inputs: assumed (values taken from the sheet rows, not source-checked by us).
Outputs: estimated. The use-case profiles never equal a sweep row of profiles.json, so
results/link_model.csv is unchanged (tested).

Usage: python3 -m integrate.use_cases [--out results/use_cases.csv]
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from integrate.join_security import (DEFAULTS, RES, build_tables, join, read_csv,  # noqa: E402
                                     write_csv)
from link.model import load_profiles, link_rows  # noqa: E402
from link.run import format_value  # noqa: E402

PREFIX = "uc"
PROFILES = os.path.join(ROOT, "link", "profiles.json")
EXTRA_COLS = ["use_case", "key_mode"]


def use_case_entries(path=PROFILES):
    """Raw profile entries (dicts) of the use cases, file order."""
    with open(path) as f:
        return [e for e in json.load(f)["profiles"] if e["name"].startswith(PREFIX)]


def use_case_link_rows(path=PROFILES):
    """Rounded link rows (str values) for every use-case profile, orbit after t_p_s."""
    profs = load_profiles(path)
    out = []
    for e in use_case_entries(path):
        for row in link_rows(profs[e["name"]]):
            r = {}
            for k, v in row.items():
                r[k] = format_value(k, v)
                if k == "t_p_s":
                    r["orbit"] = e["orbit"]
            out.append(r)
    return out


def build(paths=None, profiles_path=PROFILES):
    """(fields, rows): link rows joined with security, plus use_case and key_mode."""
    p = {**DEFAULTS, **{k: v for k, v in (paths or {}).items() if v}}
    tables = build_tables(read_csv(p["mlkem"]), read_csv(p["afs"]), read_csv(p["maul"]),
                          read_csv(p["estimates"]), read_csv(p["frodo"]))
    rows = use_case_link_rows(profiles_path)
    fields, joined = join(rows, tables)
    meta = {e["name"]: e for e in use_case_entries(profiles_path)}
    for r in joined:
        e = meta[r["profile"]]
        r["use_case"], r["key_mode"] = e["use_case"], e["key_mode"]
    return fields + EXTRA_COLS, joined


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k, v in DEFAULTS.items():
        if k != "link":
            ap.add_argument("--" + k, default=v)
    ap.add_argument("--out", default=os.path.join(RES, "use_cases.csv"))
    a = ap.parse_args(argv)
    fields, rows = build({k: v for k, v in vars(a).items() if k != "out"})
    write_csv(a.out, fields, rows)
    print("wrote %d rows to %s" % (len(rows), a.out))


if __name__ == "__main__":
    main()

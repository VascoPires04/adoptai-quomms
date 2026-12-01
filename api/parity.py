"""Golden cases for the Python/JS parity test of link model v1.

    python -m api.parity            # rewrite web/src/lib/link-parity.json

The browser keeps computing the link model itself (sliders must be instant), so the
TypeScript port in web/src/lib/linkModel.ts must give the same numbers as
link/model.py. This module runs the Python model on a fixed grid of profiles x the 30
protocol rows and writes inputs and outputs to a JSON file. web/src/lib/linkModel.test.ts
checks the port against it; api/tests/test_parity.py checks that the file is current,
so a change to link/model.py without regenerating the file fails the tests.

Link inputs are assumed, outputs estimated (link-model v1). Times are expected values
with no ARQ timeout (lower bounds if p > 0).
"""
import json
import os
import sys

from handshake.messages import all_protocols
from link.model import MODEL, Profile, forward, load_profiles, min_bitrate

from . import data

OUT = os.path.join(data.ROOT, "web", "src", "lib", "link-parity.json")
FIELDS = ("packets", "unpadded_bytes", "airtime_s", "t_key_s", "t_hs_s",
          "airtime_per_day_s", "duty_cycle", "bound")
T_MAX = (1.0, 20.0, 120.0)   # 1 s is below the GEO delay floor n t_p

BASE = dict(R=2400, t_p=0.27, P=1000, h=28, p=0.0, r=24, resend_unit="packet", framing="variable")
VARIANTS = [
    ("default", {}),
    ("LEO", {"t_p": 0.02}),
    ("9.6 kbps", {"R": 9600}),
    ("low rate 300 bps", {"R": 300}),
    ("no delay", {"t_p": 0.0}),
    ("loss 5 %, packet resend", {"p": 0.05}),
    ("loss 10 %, message resend", {"p": 0.10, "resend_unit": "message"}),
    ("loss 30 %, message resend, fixed", {"p": 0.30, "resend_unit": "message", "framing": "fixed"}),
    ("small frames 200 B, fixed", {"P": 200, "framing": "fixed"}),
    ("tiny frames 50 B, message resend, loss 1 %", {"P": 50, "p": 0.01, "resend_unit": "message"}),
    ("Ethernet payload 1472 B", {"P": 1472}),
    ("no header", {"h": 0}),
    ("1 rekey per day", {"r": 1}),
    ("96 rekeys per day, header 60 B", {"r": 96, "h": 60}),
]


def profiles():
    out = [(name, dict(BASE, **kw)) for name, kw in VARIANTS]
    for name, p in load_profiles().items():   # the named profiles of link/profiles.json
        out.append((f"profiles.json {name}", dict(R=p.R, t_p=p.t_p, P=p.P, h=p.h, p=p.p, r=p.r,
                                                  resend_unit=p.resend_unit, framing=p.framing)))
    return out


def _reason_kind(reason: str) -> str:
    if not reason:
        return ""
    if reason.startswith("delay floor"):
        return "delay floor"
    return reason   # "no key confirmation" or "key confirmation index unknown"


def build() -> dict:
    rows = [{k: r[k] for k in ("id", "protocol", "setting", "auth", "level", "params",
                               "split", "n", "total", "msgs")} for r in data.protocols()["rows"]
            if not r.get("split_assumed")]   # parity is with link/model.py, which keeps the papers' totals
    for r in rows:
        r["msgs"] = [{k: m[k] for k in ("b", "opt", "conf")} for m in r["msgs"]]
    by_id = {f"{p.name}|{p.setting}|{p.auth}|{p.level}|{p.params}": p for p in all_protocols()}
    profs = profiles()
    cases = []
    for pi, (name, kw) in enumerate(profs):
        prof = Profile(name, **kw)
        for r in rows:
            proto = by_id[r["id"]]
            f = forward(proto, prof)
            out = {k: f[k] for k in FIELDS}
            out["min_bitrate"] = []
            for t in T_MAX:
                for target in ("key", "hs"):
                    m = min_bitrate(proto, prof, t, target=target)
                    out["min_bitrate"].append({"t_max": t, "target": target, "R_min_bps": m["R_min_bps"],
                                               "bound": m["bound"], "reason": _reason_kind(m["reason"])})
            cases.append({"profile": pi, "id": r["id"], "out": out})
    return {
        "model": MODEL,
        "generated_by": "python -m api.parity",
        "labels": {"inputs": "assumed", "outputs": "estimated"},
        "profiles": [{"name": n, **kw} for n, kw in profs],
        "protocols": rows,
        "cases": cases,
    }


def dumps(obj) -> str:
    """One profile, protocol or case per line: small file, readable diffs."""
    one = lambda x: json.dumps(x, separators=(",", ":"))
    lines = ["{"]
    keys = list(obj)
    for i, k in enumerate(keys):
        end = "," if i < len(keys) - 1 else ""
        v = obj[k]
        if isinstance(v, list):
            lines.append(f" {one(k)}:[")
            lines += [f"  {one(x)}" + ("," if j < len(v) - 1 else "") for j, x in enumerate(v)]
            lines.append(" ]" + end)
        else:
            lines.append(f" {one(k)}:{one(v)}{end}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    text = dumps(build())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"wrote {os.path.relpath(OUT, data.ROOT)}: {text.count(chr(10))} lines")


if __name__ == "__main__":
    main(sys.argv[1:])

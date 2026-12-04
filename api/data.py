"""Read-only data layer for the dashboard API. Stdlib only.

Nothing here computes a new number. It reads what the repository already produced
(results/*.csv, results/*.meta.json, link/profiles.json) and the byte accounting in
handshake/messages.py, and passes it on with its evidence label.

Evidence labels: measured, sourced, estimated, assumed. Every value the API serves
carries one, either per row (a `label`-like column in the CSV) or per file (the
`label` of its .meta.json, or the label fixed in RESULTS below when the file has no
meta). A file without any label is a bug and the tests fail on it.

Rules kept from the repo (results/headline.meta.json):
  * no "Core-SVP classical minus quantum" number is derived or served;
  * protocol groups (setting x auth) are not compared here, the rows are only listed.
"""
import csv
import hashlib
import json
import os
import re
from typing import Dict, List, Optional

from handshake.messages import all_protocols
from quantum.model import constants as QK
from integrate.join_security import FRODO_TABLE6_MIN_C

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LABELS = ("measured", "sourced", "estimated", "assumed")

HEADLINE = "results/headline.csv"

# Saved results per Lab module. Each entry: repo-relative path, kind, and the label
# for files that carry none themselves (no meta, no label column). Paths are fixed
# here: the API never opens a path taken from a request.
RESULTS: Dict[str, dict] = {
    "join": {
        "title": "Join: link times with security estimates (default profile)",
        "command": "python3 -m integrate.join_security",
        "files": [
            {"path": HEADLINE, "kind": "csv", "meta": "results/headline.meta.json"},
        ],
    },
    "link": {
        "title": "Link model v1: assumed link profiles",
        "command": "python3 link/run.py results/link_model.csv",
        "files": [
            {"path": "link/profiles.json", "kind": "json", "label": "assumed"},
            {"path": "results/link_model.meta.json", "kind": "json", "label": "estimated"},
        ],
    },
    "estimator": {
        "title": "Lattice-estimator and Core-SVP tables",
        "command": "sage estimator/table_all.sage",
        "files": [
            {"path": "results/estimates.csv", "kind": "csv"},
            {"path": "results/core_svp_mlkem.csv", "kind": "csv", "meta": "results/core_svp_mlkem.meta.json"},
            {"path": "results/maul_security.csv", "kind": "csv", "meta": "results/maul_security.meta.json"},
            {"path": "results/afs_security.csv", "kind": "csv", "meta": "results/afs_security.meta.json"},
        ],
    },
    "g6k": {
        "title": "G6K attack on Kyber-like toy instances",
        "command": "python kyberlike/g6k_kyberlike.py --n N --seed S --threads T",
        "files": [
            {"path": "results/g6k_kyberlike_summary.csv", "kind": "csv", "label": "measured"},
            {"path": "results/g6k_kyberlike_summary_d4f0.csv", "kind": "csv", "label": "measured"},
            {"glob": r"results/g6k_kyberlike_(d4f0_)?n\d+_s\d+\.log", "kind": "text", "label": "measured"},
        ],
    },
    "quantum": {
        "title": "Quantum ceilings and Grover toy circuits",
        "command": "qpython -m quantum.m4_compare",
        "files": [
            {"path": "results/quantum_ceiling_cl.csv", "kind": "csv", "meta": "results/quantum_ceiling_cl.meta.json"},
            {"path": "results/quantum/m1_oracle_check.csv", "kind": "csv"},
            {"path": "results/quantum/m1_quantisation.csv", "kind": "csv"},
            {"path": "results/quantum/m2_grover.csv", "kind": "csv"},
            {"path": "results/quantum/m3_resources.csv", "kind": "csv"},
            {"path": "results/quantum/m4_compare.csv", "kind": "csv"},
            {"path": "results/quantum/m4_crossovers.csv", "kind": "csv"},
        ],
    },
}

_INT = re.compile(r"^-?\d+$")
_FLOAT = re.compile(r"^-?(\d+\.\d*|\.\d+|\d+)([eE][-+]?\d+)?$")
_NONFINITE = {"inf", "-inf", "+inf", "nan", "infinity", "-infinity"}


def cell(s: str):
    """CSV text to a JSON value. Integers and decimals become numbers, True/False
    booleans, empty and non-finite (inf, nan) become null (JSON has no inf). Anything
    else (2^5, hashes, notes) stays text."""
    t = s.strip()
    if t == "" or t.lower() in _NONFINITE:
        return None
    if _INT.match(t):
        return int(t)
    if _FLOAT.match(t):
        return float(t)
    if t in ("True", "False"):
        return t == "True"
    return s


def _abs(rel: str) -> str:
    return os.path.join(ROOT, *rel.split("/"))


def sha256(rel: str) -> str:
    with open(_abs(rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_csv(rel: str) -> List[dict]:
    with open(_abs(rel), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_json(rel: str):
    with open(_abs(rel), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ /api/protocols
def _key(protocol, setting, auth, level, params) -> str:
    return f"{protocol}|{setting}|{auth}|{level}|{params}"


def _weakest(labels) -> str:
    """Label of a sum: sourced only if every term is sourced, else the weakest."""
    order = {"measured": 0, "sourced": 1, "estimated": 2, "assumed": 3}
    return max(labels, key=lambda l: order.get(l, 99))


# Quantum band: Chailloux-Loyer 2021/570 Part A ceiling (results/quantum_band_limits.md),
# Delta = (0.2925 - tau) d with d = beta (no d4f, the Core-SVP convention), and beta read
# back from the row's classical Core-SVP (0.29248 beta, security-estimates). For ML-KEM this
# reproduces results/quantum_ceiling_cl.csv (test_api checks it); for AFS-MLKEM and Maul it
# applies the same formula to their own block size.
_CORE_SVP_C = 0.29248  # log2 sqrt(3/2), security-estimates model_BKZ.py
_TAU_UNIT = next(t for m, t, _, c in QK.CL_FIG5 if c == "CL Thm 1")
_TAU_COR1 = QK.CL_COR1["tau"]
QBAND_SOURCE = ("Chailloux-Loyer, ePrint 2021/570: Thm 1 (QRAM access at unit cost) and Cor 1 "
                "(QRAM access priced); Delta = (0.2925 - tau) beta is our derivation, see "
                "results/quantum_band_limits.md")


def qband(svp: float) -> dict:
    beta = svp / _CORE_SVP_C
    return {"hi": round((QK.CLASSICAL_SIEVE_EXP - _TAU_UNIT) * beta, 1),
            "qram": round((QK.CLASSICAL_SIEVE_EXP - _TAU_COR1) * beta, 1),
            "label": "estimated", "source": QBAND_SOURCE}


# The papers give the ML-KEM AKE (AFS Table 1 fn.1) and hence the FrodoKEM AKE only as totals
# (3 pk, 3 ct, 2 tags, four rounds), so the link model can give them a lower bound only. For
# the decision tool we assume a message order: the same as pMAKE (AFS Fig. 2), with the
# ephemeral and the static key of each side. Label estimated; the total is unchanged.
#   m1 I->R pk_e, pkA | m2 R->I ct_e, ctA, pkB | m3 I->R ctB, tag (confirms to R) | m4 R->I tag
SPLIT_NOTE = ("message order assumed by us (same as pMAKE, AFS-KEM Fig. 2): the paper gives "
              "only the total")


def assumed_split(p):
    if p.name not in ("MLKEM-AKE", "FRODO-AKE", "FRODO-AKE-salted") or p.split_known:
        return None
    pk = next(f.nbytes for _, f in p.aggregate if "pk" in f.name)
    tag = next(f.nbytes for _, f in p.aggregate if "tag" in f.name.lower())
    cts = [f.nbytes for c, f in p.aggregate if "ct" in f.name for _ in range(c)]
    ct_static, ct_eph = max(cts), min(cts)          # Frodo: salted to static keys, eFrodo to the ephemeral
    m = [([("pk_e", pk), ("pkA", pk)], None), ([("ct_e", ct_eph), ("ctA", ct_static), ("pkB", pk)], None),
         ([("ctB", ct_static), ("tagMAC", tag)], "responder"), ([("tagMAC", tag)], "initiator")]
    assert sum(b for parts, _ in m for _, b in parts) == p.total, p.name
    return [{"b": sum(b for _, b in parts), "opt": False, "conf": c, "label": "estimated",
             "parts": [{"n": n, "b": b, "k": part_kind(n)} for n, b in parts]} for parts, c in m]


def part_kind(name: str) -> str:
    """What a field is, for the Lab's link animation: public key, ciphertext, tag (key
    confirmation, incl. AFS cseed, which acts like a MAC), identity, or unkeyed hash."""
    n = name.lower()
    if n.startswith("id_"):
        return "id"
    if n == "h":
        return "hash"
    if "pk" in n:
        return "pk"
    if "ct" in n:
        return "ct"
    if "tag" in n or "cseed" in n:
        return "tag"
    return "other"


def protocols() -> dict:
    """The 42 protocol rows (30 from the three papers, 12 FrodoKEM) the Calculator and the Lab use, in headline.csv order.

    Shape per row (same keys as the static prototype, plus `labels` and the
    per-message `label`):
      id, protocol, setting, auth, level, params, split, n, total,
      msgs [{b, opt, conf, label}], svp, svp_p, svp_d, svp_q, adps, lo, hi,
      fail, fail_label, comp, qband {hi, qram, label, source}, labels {field: evidence label}
    Bytes come from handshake/messages.py, security and failure from headline.csv.
    """
    by_key = {_key(p.name, p.setting, p.auth, p.level, p.params): p for p in all_protocols()}
    rows = []
    for h in read_csv(HEADLINE):
        if h["variant"] != "base":
            continue
        k = _key(h["protocol"], h["setting"], h["auth"], h["level"], h["params"])
        p = by_key.get(k)
        if p is None:
            raise LookupError(f"headline row {k} has no protocol in handshake/messages.py")
        if int(h["payload_bytes"]) != p.total:
            raise ValueError(f"{k}: headline payload {h['payload_bytes']} != messages.py total {p.total}")
        if p.split_known:
            counted = [f.label for m in p.messages if not m.optional for f in m.fields]
        else:
            counted = [f.label for _, f in p.aggregate]
        sec = h["sec_label"]
        split = assumed_split(p)
        rows.append({
            "id": k, "protocol": p.name, "setting": p.setting, "auth": p.auth,
            "level": p.level, "params": p.params, "split": p.split_known or split is not None,
            "split_assumed": split is not None,
            "n": p.n_messages, "total": p.total,
            "msgs": split or [{"b": m.nbytes, "opt": m.optional, "conf": m.confirms_key_to, "label": m.label,
                               "parts": [{"n": f.name, "b": f.nbytes, "k": part_kind(f.name)} for f in m.fields]}
                              for m in p.messages],
            "svp": float(h["core_svp_c"]), "svp_p": float(h["core_svp_c_primal"]),
            "svp_d": float(h["core_svp_c_dual"]), "svp_q": float(h["core_svp_q"]),
            "adps": float(h["le_adps16_min"]), "lo": float(h["le_band_lo"]), "hi": float(h["le_band_hi"]),
            # failure rate as handshake/messages.py states it (FIPS 203 Table 1 for ML-KEM,
            # the papers for AFS and Maul), so the Calculator and the Lab show one value
            "fail": float(p.failure.log2), "fail_label": p.failure.label,
            "fail_caveat": p.failure.caveat,
            "comp": h["sec_components"],
            # "module" (ML-KEM, AFS-MLKEM, Maul) or "unstructured" (FrodoKEM); text, no number
            "structure": h.get("lattice_structure", ""),
            # FrodoKEM's own minimum (Table 6, C-LSF-Sieve, p.25, sourced), a different formula
            # from our plain Core-SVP; shown next to it, never instead of it
            "svp_paper": float(FRODO_TABLE6_MIN_C[h["level"]]) if p.params == "FrodoKEM" else None,
            "qband": qband(float(h["core_svp_c"])),
            "labels": {
                # a total we compose ourselves (FrodoKEM AKE: no paper prints one) is estimated
                "total": "estimated" if p.total_label == "estimated" else _weakest(counted), "n": "sourced",
                "svp": sec, "svp_p": sec, "svp_d": sec, "svp_q": sec,
                "adps": sec, "lo": sec, "hi": sec, "fail": p.failure.label,
            },
        })
    meta = read_json("results/headline.meta.json")
    return {
        "source": {
            "file": HEADLINE, "sha256": sha256(HEADLINE),
            "repo_commit": meta.get("repo_commit"), "date": meta.get("date"),
            "bytes": "handshake/messages.py",
            "profile": "default: 2.4 kbps, GEO 0.27 s, p = 0, P = 1000, h = 28, 24 rekeys/day, "
                       "packet resend, variable framing (link inputs assumed)",
        },
        "notes": [
            "Core-SVP and the estimator columns are estimated (asymptotic, logical cost, not physical).",
            "Do not compare rows across settings (post-id, predistributed) or authentication (mutual, unilateral).",
            "Rows with split false give only a lower bound on handshake time; their key point is unknown.",
            "Rows with split_assumed true (ML-KEM AKE, FrodoKEM AKE): " + SPLIT_NOTE + ".",
        ],
        "rows": rows,
    }


# ------------------------------------------------------------------ /api/results
def _expand(spec: dict) -> List[str]:
    if "path" in spec:
        return [spec["path"]]
    rx = re.compile(spec["glob"])
    folder = spec["glob"].rsplit("/", 1)[0]
    names = sorted(os.listdir(_abs(folder)))
    return [f"{folder}/{n}" for n in names if rx.fullmatch(f"{folder}/{n}")]


def _label_column(header: List[str]) -> Optional[str]:
    return "label" if "label" in header else None


def _file_entry(rel: str, spec: dict) -> dict:
    out = {"path": rel, "kind": spec["kind"], "sha256": sha256(rel)}
    meta = None
    if spec.get("meta"):
        meta = read_json(spec["meta"])
        out["meta_path"] = spec["meta"]
        out["meta"] = meta
    if spec["kind"] == "csv":
        raw = read_csv(rel)
        header = list(raw[0].keys()) if raw else []
        out["columns"] = header
        out["rows"] = [{k: cell(v) for k, v in r.items()} for r in raw]
        out["label_column"] = _label_column(header)
    elif spec["kind"] == "json":
        out["data"] = read_json(rel)
    else:
        with open(_abs(rel), encoding="utf-8", errors="replace") as f:
            out["text"] = f.read()
    # File-level label: fixed in RESULTS, else the meta label, else None (rows carry it).
    out["label"] = spec.get("label") or (meta or {}).get("label")
    return out


def modules() -> List[dict]:
    return [{"module": k, "title": v["title"], "command": v["command"]} for k, v in RESULTS.items()]


def results(module: str) -> dict:
    spec = RESULTS[module]  # KeyError -> 404 in the route
    files = []
    for f in spec["files"]:
        for rel in _expand(f):
            files.append(_file_entry(rel, f))
    return {"module": module, "title": spec["title"], "command": spec["command"], "files": files}

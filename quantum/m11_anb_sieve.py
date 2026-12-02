"""M11: quantum sieving (Doriguello et al. 2024/1692) on cat qubits (anb-estimator).

Run (Python 3.11 venv with anb-estimator 0.4.0, see quantum/requirements-anb.txt):

    scripts/provenance.sh estimated "M11 ..." > <scratch>/prov.json
    .venv-anb/bin/python -m quantum.m11_anb_sieve --provenance <scratch>/prov.json --replace

The run checks that the anb-estimator wheel version equals the version of the
pinned submodule external/anb-estimator (Cargo.toml at the pinned commit) and
fails on a mismatch.

Outputs (results/quantum/):
    m11_beta_inputs.csv       beta per scheme and level, read from committed CSVs
    m11_d400_check.csv        Tables 3 and 4 hashing rows: printed vs model
    m11_sieve_rows.csv        logical counts per Grover iteration and per
                              search, anb physical estimate per iteration,
                              serial runtime (anb), scaled serial runtime
                              lower bound, CX band
and a .meta.json next to each.

Scope
-----
One Grover search (Tables 3, 4: maximum list, M = 1) and one Grover
iteration of ONE sieve call in dimension D. Not the whole sieve, not the BKZ
tour. GaussSieve rows are loop 1 only (the only hashed loop tabulated).
No net bits: M11 reports physical qubits and runtime per iteration only. Net
bits stay in Part B (quantum/model/doriguello_run.py). Decisions:
docs/anb/sieve-on-cat-qubits-plan.md, "Decisions (2026-12-02)".

Pipeline
--------
1. beta: primal Core-SVP beta from results/core_svp_mlkem.csv (ML-KEM,
   security-estimates), results/maul_security.csv (Maul, dake_estimator
   Maul.py), results/afs_security.csv (AFS-MLKEM, security-estimates),
   results/frodo_security.csv (FrodoKEM, security-estimates; covers
   eFrodoKEM, same lattice parameters). Never hardcoded. The dual Core-SVP
   beta from the same file and tool is carried as information only. D = round(beta - d4f_ducas18(beta)) (quantum/model/d4f.py, as
   Part B), and D = beta as a sensitivity.
2. Logical counts: quantum/model/doriguello_hashing.py (k, t, |C|; CX rules)
   on top of quantum/model/doriguello.py (Toffoli, logical qubits).
3. Physical: anb-estimator through quantum/anb_estimate.estimate (imported,
   not edited). Baseline counts, not active volume. anb gets PRE-LAYOUT
   logical qubits: the Tables 3, 4 count divided by the baseline layout
   factor 2 of the Sec 8.1 templates (2024/1692 p.36, p.38). anb adds its own
   layout. One Grover iteration per anb call (anb stores counts in u64).
   anb runs the gates one after another, so its runtime is a serial runtime;
   the paper assumes parallel reaction depth. Scaled serial runtime =
   serial runtime per iteration x iterations, a lower bound (code distance
   chosen for one iteration, error budget 1e-3 per iteration, assumed).

anb-estimator limits (probed 2026-12-02, anb-estimator 0.4.0)
-------------------------------------------------------------
- qubit, cx or ccx count >= 2^64: ValueError ("... is too large").
- large ccx: Rust panic "logical depth is too large"; large qubits and ccx
  together: panic "Requested error probability is too low".
- physical qubits are returned modulo 2^64 without warning: 1e18 logical
  qubits gave 1.5e19 physical, 1e15 gave 7.05e16. We therefore refuse
  logical qubits above SAFE_LOGICAL_QUBITS = floor(2^64 / 1000) and check
  physical/logical in [1, 1000) after each call. Such rows are "unknown".
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

from quantum import anb_estimate as A
from quantum.model import constants_doriguello as K
from quantum.model import d4f as F
from quantum.model import doriguello as G
from quantum.model import doriguello_hashing as H

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "results", "quantum")
PAPER = "2024/1692"

MLKEM_CSV = os.path.join("results", "core_svp_mlkem.csv")
MAUL_CSV = os.path.join("results", "maul_security.csv")
AFS_CSV = os.path.join("results", "afs_security.csv")
FRODO_CSV = os.path.join("results", "frodo_security.csv")
BETA_CSVS = (MLKEM_CSV, MAUL_CSV, AFS_CSV, FRODO_CSV)
EFRODO_NOTE = ("covers eFrodoKEM (same lattice parameters n, q, sigma; "
               "FrodoKEM spec 2025-10-07)")
DUAL_LABEL = ("estimated (information only: dual Core-SVP beta, same tool "
              "and file as the primal beta; no sieve rows use it)")

U64 = 2**64
SAFE_LOGICAL_QUBITS = (U64 - 1) // 1000
MAX_PHYS_PER_LOGICAL = 1000

# Error budget handed to anb for ONE Grover iteration. 1e-3 is the paper's
# per-search target (2024/1692 Sec 3.2 p.14, Sec 8.2 item 15 p.42) applied
# to one iteration: a lower bound on the whole search. label: assumed.
ERROR_PER_ITERATION = 1e-3
# Sensitivity: the same 1e-3 split over the Q iterations of the search
# (error_total = 1e-3 / Q per iteration). label: assumed.
ERROR_SEARCH = 1e-3
CX_BAND = (0.5, 2.0)

# Pinned reference copy of anb-estimator (plan, Decisions 2026-12-02). The
# code runs from the pip wheel; check_anb_pin() compares the two versions.
ANB_SUBMODULE = os.path.join("external", "anb-estimator")
ANB_TAG = "v0.4.0"
ANB_COMMIT = "6aa0608275b90a70ab197dc13526351d06d6521b"
DECISIONS = ("docs/anb/sieve-on-cat-qubits-plan.md, section 'Decisions "
             "(2026-12-02)'")

ANB_MODEL = ("anb-estimator 0.4.0 (Alice & Bob): cat qubits + repetition "
             "code, magic-state factories, arXiv:2302.06639 and "
             "arXiv:2311.05801; hardware parameters are anb defaults "
             "(assumed; anb exposes no hardware knobs, only the error budget "
             "and a qubit cap, so the tried range is the error budget)")
# Baseline layout factor of the Sec 8.1 templates (2024/1692 p.36, p.38):
# Tables 3, 4 print 2 x the register count. label: sourced.
LAYOUT_FACTOR = 2
LAYOUT_NOTE = ("anb input qubits = pre-layout logical qubits = 2024/1692 "
               "Tables 3, 4 logical qubits / 2 (the baseline layout factor 2 "
               "of the Sec 8.1 templates, p.36, p.38, removed); anb adds its "
               "own layout. Decided: " + DECISIONS)
SERIAL_NOTE = ("serial runtime (anb): anb-estimator runs the gates one after "
               "another; 2024/1692 assumes parallel reaction depth, so this "
               "runtime is not the paper's time model")
SCOPE = ("one Grover search (maximum list, M = 1, as 2024/1692 Tables 3, 4) "
         "and one Grover iteration of ONE sieve call in dimension D; not the "
         "whole sieve, not the BKZ tour; GaussSieve loop 1 only; classical "
         "hashing and candidate gathering not costed (as Tables 3, 4)")
QRAM_TEXT = {
    K.QRAM_PRICED: ("QRAM priced: bucket brigade, Lemma 9 (2024/1692 p.22), "
                    "Toffoli and qubits as in the Sec 8.1 templates, CX from "
                    "the Lemma 9 proof"),
    K.QRAM_UNIT: ("QRAM access at unit cost: the whole QRAM brace zeroed in "
                  "Toffoli, qubits and CX (2024/1692 Sec 8.3 p.43 'zeroing "
                  "out all contributions from QRAM'; brace scope our choice, "
                  "as Part B); qubits exclude QRAM memory"),
}



# ==========================================================================
# beta inputs
# ==========================================================================

def _sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _rows(rel: str) -> List[Dict[str, str]]:
    with open(os.path.join(REPO, rel), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _one(values: List[Tuple], what: str) -> Tuple:
    s = set(values)
    if len(s) != 1:
        raise ValueError(f"{what}: expected one value, found {sorted(s)}")
    return s.pop()


def read_betas(repo_rel=BETA_CSVS) -> List[Dict[str, Any]]:
    """Primal Core-SVP beta per scheme and level. Rule for all: attack =
    primal, classical Core-SVP cost-model row (the beta is the same in the
    quantum and paranoid rows). The dual beta comes from the same rule with
    attack = dual (information only). FrodoKEM is appended last, so the row
    ids of the other schemes do not move."""
    mlkem, maul, afs, frodo = repo_rel
    out: List[Dict[str, Any]] = []
    rule = "primal Core-SVP beta (classical Core-SVP row; same beta in all Core-SVP rows)"

    all_ml = _rows(mlkem)
    for attack in ("primal", "dual"):
        rows = [r for r in all_ml if r["attack"] == attack
                and r["cost_model"].startswith("Core-SVP 0.292*beta")]
        for level in sorted({r["level"] for r in rows}, key=int):
            rs = [r for r in rows if r["level"] == level]
            name, beta, commit = _one([(r["param_set"], r["block_size"],
                                        r["tool_commit"]) for r in rs],
                                      f"ML-KEM level {level} {attack}")
            if attack == "primal":
                out.append({"scheme": "ML-KEM",
                            "param_set": name.split(" ")[0],
                            "level": int(level), "beta": int(beta),
                            "tool": ("security-estimates "
                                     "MLWE_security.LWE_primal_cost"),
                            "tool_commit": commit, "file": mlkem})
            else:
                b = next(x for x in out if x["scheme"] == "ML-KEM"
                         and x["level"] == int(level))
                assert b["tool_commit"] == commit
                b["beta_dual"] = int(beta)

    def _size(s: str) -> int:
        return int(s.split("-")[-1]) if "-" in s else int(s[4:])

    for rel, family, tool_prefix, note in (
            (maul, "Maul", "dake_estimator Maul.py", ""),
            (afs, "AFS-MLKEM", "security-estimates", ""),
            (frodo, "FrodoKEM", "security-estimates", EFRODO_NOTE)):
        allr = [r for r in _rows(rel) if r["tool"].startswith(tool_prefix)
                and r["cost_model"] == "Core-SVP classical"]
        rows = [r for r in allr if r["attack"] == "primal"]
        for scheme in sorted({r["scheme"] for r in rows}, key=_size):
            rs = [r for r in rows if r["scheme"] == scheme]
            level, beta, commit, tool = _one(
                [(r["level"], r["beta"], r["tool_commit"], r["tool"])
                 for r in rs], scheme)
            dual = _one([(r["level"], r["beta"], r["tool_commit"], r["tool"])
                         for r in allr if r["scheme"] == scheme
                         and r["attack"] == "dual"], f"{scheme} dual")
            assert dual[0] == level and dual[2:] == (commit, tool)
            out.append({"scheme": family, "param_set": scheme,
                        "level": int(level), "beta": int(beta),
                        "beta_dual": int(dual[1]), "scheme_note": note,
                        "tool": tool, "tool_commit": commit, "file": rel})
    for r in out:
        r.setdefault("scheme_note", "")
        r["beta_dual_label"] = DUAL_LABEL
        r["attack"] = "primal"
        r["rule"] = rule
        r["beta_source"] = (f"{r['tool']} {r['tool_commit'][:7]}, {r['file']}, "
                            f"attack=primal, rule: {rule}; decided "
                            f"({DECISIONS})")
        r["beta_label"] = "estimated"
        r["d4f_ducas18"] = F.d4f_ducas18(r["beta"])
        r["D_d4f"] = int(round(F.sieve_dim(r["beta"], "ducas18")))
        r["D_beta"] = r["beta"]
    return out


BETA_COLUMNS = ["scheme", "param_set", "level", "beta", "beta_label",
                "beta_source", "tool", "tool_commit", "file", "attack", "rule",
                "d4f_ducas18", "D_d4f", "D_beta", "D_label",
                "beta_dual", "beta_dual_label", "scheme_note"]
D_LABEL = {"d4f": ("estimated (D = round(beta - d4f), d4f Ducas18 as "
                   "lattice-estimator RC.Kyber.d4f, quantum/model/d4f.py; "
                   "rounding assumed)"),
           "beta": "assumed (sensitivity: D = beta, no d4f)"}


# ==========================================================================
# anb
# ==========================================================================

def _cargo_version(path: str) -> str:
    """version = "..." of the [package] table of a Cargo.toml (stdlib only,
    no tomllib needed)."""
    section = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            t = line.strip()
            if t.startswith("["):
                section = t
            elif section == "[package]" and t.startswith("version"):
                return t.split("=", 1)[1].strip().strip('"')
    raise ValueError(f"no [package] version in {path}")


def anb_pin(repo: str = REPO) -> Dict[str, str]:
    """Submodule path, commit (git rev-parse HEAD) and Cargo.toml version of
    the pinned anb-estimator."""
    import subprocess
    sub = os.path.join(repo, ANB_SUBMODULE)
    commit = subprocess.run(["git", "-C", sub, "rev-parse", "HEAD"],
                            check=True, capture_output=True,
                            text=True).stdout.strip()
    return {"path": ANB_SUBMODULE, "tag": ANB_TAG, "commit": commit,
            "cargo_version": _cargo_version(os.path.join(sub, "Cargo.toml"))}


def check_anb_pin(wheel_version: str, pin: Dict[str, str]) -> None:
    """Fail loudly unless the submodule is at the pinned commit and the
    wheel version equals the submodule version (= tag without 'v')."""
    if pin["commit"] != ANB_COMMIT:
        raise RuntimeError(f"anb-estimator submodule at {pin['commit']}, "
                           f"expected {ANB_COMMIT} ({ANB_TAG})")
    if pin["cargo_version"] != ANB_TAG.lstrip("v"):
        raise RuntimeError(f"submodule Cargo.toml version "
                           f"{pin['cargo_version']} != tag {ANB_TAG}")
    if wheel_version != pin["cargo_version"]:
        raise RuntimeError(f"anb-estimator wheel {wheel_version} != pinned "
                           f"submodule {pin['cargo_version']} ({ANB_TAG}, "
                           f"{pin['commit'][:7]})")


def anb_run(q: float, cx: float, ccx: float, error_total: float
            ) -> Dict[str, Any]:
    """One anb call with guards. Returns the anb dict plus 'status'."""
    qi, cxi, ccxi = (int(round(x)) for x in (q, cx, ccx))
    for name, v in (("logical qubits", qi), ("CX", cxi), ("Toffoli", ccxi)):
        if v >= U64:
            return {"status": f"unknown: {name} per iteration >= 2^64 "
                              f"(anb stores u64)"}
    if qi > SAFE_LOGICAL_QUBITS:
        return {"status": "unknown: logical qubits above 2^64/1000 (anb "
                          "returns physical qubits modulo 2^64, guard)"}
    if error_total <= 0 or not math.isfinite(error_total):
        return {"status": "unknown: error budget not representable"}
    try:
        r = A.estimate((qi, cxi, ccxi), error_total=error_total)
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as exc:  # pyo3 PanicException is a BaseException
        msg = str(exc).strip().splitlines()[0] if str(exc).strip() else ""
        return {"status": f"unknown: anb error {type(exc).__name__}: {msg}"}
    ratio = r["physical_qubits"] / qi
    if not (1 <= ratio < MAX_PHYS_PER_LOGICAL):
        return {"status": f"unknown: physical/logical = {ratio:.3g} outside "
                          f"[1, {MAX_PHYS_PER_LOGICAL}), u64 wrap suspected"}
    r["status"] = "ok"
    return r


# ==========================================================================
# rows
# ==========================================================================

SIEVE_COLUMNS = [
    "row_id", "headline", "scheme", "param_set", "level", "beta",
    "beta_label", "beta_source", "d_rule", "D", "D_label",
    "sieve", "loop", "hashing", "qram_mode", "qram_model",
    "list_model", "list_source", "list_label", "extrapolated",
    "fit_range_text",
    # hashing parameters
    "base_list_size", "hash_k_printed", "hash_k_unrounded", "hash_t",
    "lsf_alpha", "p2_star", "candidate_list_size", "hash_label",
    "hash_method",
    # logical, per iteration
    "logical_qubits_prelayout", "logical_qubits_incl_layout_factor_2",
    "logical_qubits_label", "logical_toffoli_per_iteration",
    "logical_cx_per_iteration", "logical_cx_qram", "logical_cx_adders",
    "logical_cx_mult_copy", "logical_cx_mult_adders", "logical_cx_extra",
    "logical_cx_diffusion", "logical_label", "logical_cx_label",
    "logical_cx_parts_labels",
    # logical, per search
    "grover_iterations_per_search", "logical_toffoli_per_search",
    "logical_cx_per_search", "logical_per_search_label",
    # anb input
    "anb_input_logical_qubits_prelayout", "anb_input_cx_per_iteration",
    "anb_input_toffoli_per_iteration", "anb_error_total_per_iteration",
    "anb_input_label",
    # physical, per iteration
    "physical_status", "physical_qubits",
    "physical_serial_runtime_anb_s_per_iteration",
    "physical_code_distance", "physical_cat_alpha2", "physical_factories",
    "physical_factory_fraction", "physical_total_error", "physical_label",
    "physical_serial_runtime_note",
    # scaled
    "physical_serial_runtime_anb_s_per_search_scaled_lower_bound",
    "log2_physical_serial_runtime_anb_s_per_search_scaled_lower_bound",
    "physical_scaled_label",
    # CX band
    "physical_qubits_cx_x0.5",
    "physical_serial_runtime_anb_s_per_iteration_cx_x0.5",
    "physical_qubits_cx_x2",
    "physical_serial_runtime_anb_s_per_iteration_cx_x2",
    "physical_band_status", "physical_band_label",
    # finding-5 sensitivity: multiplier internal adder CX set to 0
    "logical_cx_per_iteration_no_mult_adders",
    "physical_qubits_no_mult_adders",
    "physical_serial_runtime_anb_s_per_iteration_no_mult_adders",
    "physical_no_mult_adders_status", "physical_no_mult_adders_label",
    # error split sensitivity
    "anb_error_total_per_iteration_err_split", "physical_qubits_err_split",
    "physical_serial_runtime_anb_s_per_iteration_err_split",
    "physical_serial_runtime_anb_s_per_search_err_split",
    "physical_code_distance_err_split", "physical_err_split_status",
    "physical_err_split_label",
    "cost_model", "inputs", "source", "scope",
    "scheme_note",
]

CX_PARTS_LABELS = ("qram=estimated (rule sourced, Lemma 9 proof p.22); "
                   "adders=assumed (Gidney Fig 4(b) count); "
                   "mult_copy=estimated (rule sourced p.19); "
                   "mult_adders=assumed (same adder rule); "
                   "extra=estimated (rule sourced Table 2 p.26); "
                   "diffusion=assumed (0, native Toffoli)")


def _sci(x: Optional[float]) -> str:
    return "" if x is None else f"{float(x):.6e}"


def _f(x: Optional[float], nd: int = 4) -> str:
    return "" if x is None else f"{x:.{nd}f}"


def _hash_label(hashing: str) -> str:
    if hashing == H.LSF:
        return H.LSF_ALPHA_LABEL
    if hashing == H.PLAIN:
        return "estimated (|C| = base list)"
    return "estimated (k, t, |C| from the Sec 8.2 rules, method in hash_method)"


def _list_label(list_model: str) -> str:
    if list_model == H.LIST_FIT:
        return "estimated (sourced formula, evaluated at D, extrapolated)"
    return ("estimated (sourced formula (4/3)^(D/2), evaluated at D, "
            "o(D) dropped)")


def logical_row(b: Dict[str, Any], d_rule: str, sieve: str, hashing: str,
                qram: str, list_model: str) -> Dict[str, Any]:
    """Pure-Python part of one row (no anb)."""
    D = b["D_d4f"] if d_rule == "d4f" else b["D_beta"]
    c = H.candidate_list(sieve, hashing, D, list_model)
    it = H.per_iteration(sieve, D, c["C"], qram)
    headline = (d_rule == "d4f" and list_model == H.LIST_FIT
                and hashing != H.LSF)
    cx = it["cx_parts"]
    inputs = [
        f"beta {b['beta']} estimated ({b['beta_source']})",
        f"D {D}: {D_LABEL[d_rule]}",
        f"list: {H.LIST_SOURCE[list_model][sieve]}",
        f"per-search templates sourced ({PAPER} Sec 8.1 p.36-39, Table 2 "
        f"p.26, Fact 7 p.21) with N -> |C| (p.41)",
        f"eps = 1e-3 sourced ({H.EPS_SOURCE})",
        f"CX rules: {H.CX_RULES}",
        (f"multiplier internal adder CX (kappa-1)(5 kappa-6) = "
         f"{(K.KAPPA - 1) * (5 * K.KAPPA - 6)} per multiplier at kappa = "
         f"{K.KAPPA}, assumed (same adder rule as Gidney Fig 4(b))"),
        f"QRAM: {QRAM_TEXT[qram]}",
        f"anb qubits: {LAYOUT_NOTE}",
        f"anb error budget {ERROR_PER_ITERATION} per iteration assumed "
        f"(scaled serial runtime is a lower bound)",
        "anb hardware parameters: anb defaults, assumed",
        f"CX band x{CX_BAND[0]} and x{CX_BAND[1]} assumed",
    ]
    if hashing == H.LSF:
        inputs.append(f"LSF alpha = {H.LSF_ALPHA:.4f} {H.LSF_ALPHA_LABEL}")
    if hashing in (H.ANGULAR, H.SPHERICAL):
        inputs.append(f"Gauss I fit c = {H.GAUSS_FIT} sourced "
                      f"({K.GAUSS_I_SOURCE[H.GAUSS_FIT]})" if sieve == G.GAUSS
                      else "NV |L| = D |S| sourced (Sec 8.2 items 1, 11 p.41-42)")
    if list_model == H.LIST_FIT and G.fit_extrapolated(D):
        inputs.append(f"extrapolated fit: {K.FIT_RANGE_TEXT}")
    return {
        "headline": "yes" if headline else "no",
        "scheme": b["scheme"], "param_set": b["param_set"],
        "scheme_note": b.get("scheme_note", ""),
        "level": b["level"], "beta": b["beta"],
        "beta_label": b["beta_label"], "beta_source": b["beta_source"],
        "d_rule": "D = round(beta - d4f)" if d_rule == "d4f" else "D = beta",
        "D": D, "D_label": D_LABEL[d_rule],
        "sieve": sieve, "loop": 1, "hashing": hashing, "qram_mode": qram,
        "qram_model": QRAM_TEXT[qram],
        "list_model": list_model,
        "list_source": H.LIST_SOURCE[list_model][sieve],
        "list_label": _list_label(list_model),
        "extrapolated": H.list_extrapolated(D, list_model),
        "fit_range_text": (G.fit_range_text(D) if list_model == H.LIST_FIT
                           else "heuristic, not a fit"),
        "base_list_size": _sci(c["N"]),
        "hash_k_printed": "" if c["k_printed"] is None else c["k_printed"],
        "hash_k_unrounded": "" if c["k"] is None else f"{c['k']:.4f}",
        "hash_t": _sci(c["t"]),
        "lsf_alpha": "" if c["alpha"] is None else f"{c['alpha']:.6f}",
        "p2_star": _sci(c["p2"]),
        "candidate_list_size": _sci(c["C"]),
        "hash_label": _hash_label(hashing),
        "hash_method": c["method"] + (
            "; heuristic edge: the NV balance keeps |L| = D|S| from Sec 8.2, "
            "the heuristic sets only |S| = (4/3)^(D/2)"
            if (sieve == G.NV and list_model == H.LIST_HEUR
                and hashing in (H.ANGULAR, H.SPHERICAL)) else ""),
        "logical_qubits_prelayout": _sci(it["logical_qubits"] / LAYOUT_FACTOR),
        "logical_qubits_incl_layout_factor_2": _sci(it["logical_qubits"]),
        "logical_qubits_label": (
            "estimated; prelayout = incl_layout_factor_2 / 2 (anb input); "
            "incl_layout_factor_2 = 2024/1692 Tables 3, 4 convention, "
            "reproduces the printed D = 400 values (m11_d400_check.csv, "
            "printed sourced)"),
        "logical_toffoli_per_iteration": _sci(it["toffoli_per_iteration"]),
        "logical_cx_per_iteration": _sci(cx["total"]),
        "logical_cx_qram": _sci(cx["qram"]),
        "logical_cx_adders": _sci(cx["adders"]),
        "logical_cx_mult_copy": _sci(cx["mult_copy"]),
        "logical_cx_mult_adders": _sci(cx["mult_adders"]),
        "logical_cx_extra": _sci(cx["extra"]),
        "logical_cx_diffusion": _sci(cx["diffusion"]),
        "logical_label": "estimated",
        "logical_cx_label": "estimated (parts and rules in logical_cx_parts_labels and inputs)",
        "logical_cx_parts_labels": CX_PARTS_LABELS,
        "grover_iterations_per_search": _sci(it["iterations"]),
        "logical_toffoli_per_search": _sci(it["toffoli_per_search"]),
        "logical_cx_per_search": _sci(it["cx_per_search"]),
        "logical_per_search_label": "estimated",
        "anb_input_logical_qubits_prelayout": _sci(it["logical_qubits"]
                                                   / LAYOUT_FACTOR),
        "anb_input_cx_per_iteration": _sci(cx["total"]),
        "anb_input_toffoli_per_iteration": _sci(it["toffoli_per_iteration"]),
        "anb_error_total_per_iteration": ERROR_PER_ITERATION,
        "anb_input_label": f"estimated (logical, per iteration); {LAYOUT_NOTE}",
        "cost_model": (f"logical: {PAPER} Sec 8.1 templates + CX rules; "
                       f"physical: {ANB_MODEL}"),
        "inputs": "; ".join(inputs),
        "source": f"{it['source']}; {c['method']}",
        "scope": SCOPE,
        "_it": it, "_c": c,
    }


def physical_fields(row: Dict[str, Any], with_anb: bool = True
                    ) -> Dict[str, Any]:
    """anb part of one row. anb gets pre-layout logical qubits (Tables 3, 4
    count / LAYOUT_FACTOR), CX and Toffoli of ONE Grover iteration."""
    it = row["_it"]
    q, cx, tof = (it["logical_qubits"] / LAYOUT_FACTOR, it["cx_per_iteration"],
                  it["toffoli_per_iteration"])
    Q = it["iterations"]
    out: Dict[str, Any] = {
        "physical_label": "estimated",
        "physical_serial_runtime_note": SERIAL_NOTE,
        "physical_scaled_label": ("estimated, lower bound (serial runtime "
                                  "per iteration x iterations; code distance "
                                  "chosen for one iteration; error budget "
                                  "1e-3 per iteration, assumed)"),
        "physical_band_label": "assumed",
        "physical_err_split_label": ("estimated (sensitivity: error budget "
                                     "1e-3/Q per iteration, assumed)"),
    }
    if not with_anb:
        out["physical_status"] = "not run (anb-estimator not installed)"
        return out
    base = anb_run(q, cx, tof, ERROR_PER_ITERATION)
    out["physical_status"] = base["status"]
    if base["status"] != "ok":
        out["physical_label"] = f"unknown ({base['status']})"
        out["physical_scaled_label"] = f"unknown ({base['status']})"
    elif row["qram_mode"] == K.QRAM_PRICED and row["hashing"] == H.LSF:
        # the 16 priced-QRAM rows anb can size are LSF sensitivity rows
        out["physical_label"] = ("estimated, sensitivity only (LSF alpha "
                                 "assumed; priced QRAM; not headline)")
    if base["status"] == "ok":
        rt = base["runtime_seconds"]
        out.update({
            "physical_qubits": base["physical_qubits"],
            "physical_serial_runtime_anb_s_per_iteration": _sci(rt),
            "physical_code_distance": base["code_distance"],
            "physical_cat_alpha2": base["code_alpha2"],
            "physical_factories": base["factories"],
            "physical_factory_fraction": _f(base["factory_fraction"]),
            "physical_total_error": _sci(base["total_error"]),
            "physical_serial_runtime_anb_s_per_search_scaled_lower_bound":
                _sci(rt * Q),
            "log2_physical_serial_runtime_anb_s_per_search_scaled_lower_bound":
                _f(math.log2(rt * Q)),
        })
    band = []
    for f in CX_BAND:
        r = anb_run(q, cx * f, tof, ERROR_PER_ITERATION)
        tag = "x0.5" if f == 0.5 else "x2"
        band.append(f"{tag}: {r['status']}")
        if r["status"] == "ok":
            out[f"physical_qubits_cx_{tag}"] = r["physical_qubits"]
            out[f"physical_serial_runtime_anb_s_per_iteration_cx_{tag}"] = _sci(
                r["runtime_seconds"])
    out["physical_band_status"] = "; ".join(band)
    if any(not b.endswith(": ok") for b in band):
        bad = [b for b in band if not b.endswith(": ok")]
        out["physical_band_label"] = (
            f"unknown ({'; '.join(bad)})" if len(bad) == len(band) else
            f"assumed where ok; unknown ({'; '.join(bad)})")
    cx0 = cx - float(it["cx_parts"]["mult_adders"])
    out["logical_cx_per_iteration_no_mult_adders"] = _sci(cx0)
    r0 = anb_run(q, cx0, tof, ERROR_PER_ITERATION)
    out["physical_no_mult_adders_status"] = r0["status"]
    if r0["status"] == "ok":
        out["physical_qubits_no_mult_adders"] = r0["physical_qubits"]
        out["physical_serial_runtime_anb_s_per_iteration_no_mult_adders"] = (
            _sci(r0["runtime_seconds"]))
        out["physical_no_mult_adders_label"] = (
            "assumed (sensitivity: multiplier internal adder CX set to 0)")
    else:
        out["physical_no_mult_adders_label"] = f"unknown ({r0['status']})"
    err = ERROR_SEARCH / Q
    out["anb_error_total_per_iteration_err_split"] = _sci(err)
    sp = anb_run(q, cx, tof, err)
    out["physical_err_split_status"] = sp["status"]
    if sp["status"] != "ok":
        out["physical_err_split_label"] = f"unknown ({sp['status']})"
    if sp["status"] == "ok":
        out.update({
            "physical_qubits_err_split": sp["physical_qubits"],
            "physical_serial_runtime_anb_s_per_iteration_err_split": _sci(
                sp["runtime_seconds"]),
            "physical_serial_runtime_anb_s_per_search_err_split": _sci(
                sp["runtime_seconds"] * Q),
            "physical_code_distance_err_split": sp["code_distance"],
        })
    return out


GRID_SIEVES = (G.NV, G.GAUSS)
GRID_QRAM = (K.QRAM_PRICED, K.QRAM_UNIT)
D_RULES = ("d4f", "beta")


def build_rows(betas: List[Dict[str, Any]], with_anb: bool = True
               ) -> List[Dict[str, Any]]:
    rows = []
    for b in betas:
        for d_rule in D_RULES:
            for sieve in GRID_SIEVES:
                for hashing in H.HASHINGS:
                    for qram in GRID_QRAM:
                        for lm in H.LIST_MODELS:
                            r = logical_row(b, d_rule, sieve, hashing, qram, lm)
                            r.update(physical_fields(r, with_anb))
                            rows.append(r)
    for i, r in enumerate(rows):
        r["row_id"] = i
    return rows


# ==========================================================================
# D = 400 check (Tables 3 and 4 hashing rows)
# ==========================================================================

D400_COLUMNS = ["sieve", "hashing", "quantity", "printed", "printed_label",
                "printed_source", "model_from_printed_C",
                "rel_err_from_printed_C", "model_from_rules",
                "rel_err_from_rules", "model_label", "note"]


def d400_rows() -> List[Dict[str, Any]]:
    out = []
    for (sieve, hashing), p in H.PRINTED_D400.items():
        N = K.TABLE3_NV_S if sieve == G.NV else None
        src = H.TABLE3_SOURCE if sieve == G.NV else H.TABLE4_SOURCE
        c = H.candidate_list(sieve, hashing, 400, N=N)
        a = H.per_iteration(sieve, 400, p["C"])
        r = H.per_iteration(sieve, 400, c["C"])
        note = (("NV base list |S| = 2.15e29 as used in Table 3 (sourced "
                 "test input)") if sieve == G.NV else
                ("Gauss base list |L| = 2^(0.193 D + 2.325) = 8.70e23 at "
                 "D = 400, as used in Table 4 (sourced)")) + f"; {c['method']}"
        if hashing == H.LSF:
            note += ("; LSF from rules: alpha back-solved from the printed t, "
                     "so t matches by construction; |C| = N t C_D^2 is then "
                     "0.316 x printed (inconsistency in the paper, recorded)")
        vals = {
            "k": (p["k"], None, c["k_printed"]),
            "t": (p["t"], None, c["t"]),
            "candidate_list_size": (p["C"], None, c["C"]),
            # paper convention, incl. the layout factor 2 (sourced printed
            # value); anb gets this / LAYOUT_FACTOR (pre-layout).
            "logical_qubits_incl_layout_factor_2": (
                p["logical_qubits"], a["logical_qubits"], r["logical_qubits"]),
            "toffoli_per_search": (p["toffoli"], a["toffoli_per_search"],
                                   r["toffoli_per_search"]),
        }
        for qty, (pv, av, rv) in vals.items():
            out.append({
                "sieve": sieve, "hashing": hashing, "quantity": qty,
                "printed": pv, "printed_label": "sourced",
                "printed_source": src,
                "model_from_printed_C": _sci(av),
                "rel_err_from_printed_C": "" if av is None else _f(av / pv - 1, 6),
                "model_from_rules": _sci(rv),
                "rel_err_from_rules": _f(rv / pv - 1, 6),
                "model_label": ("estimated" if hashing != H.LSF else
                                f"estimated; alpha {H.LSF_ALPHA_LABEL}"),
                "note": note,
            })
    return out


# ==========================================================================
# output
# ==========================================================================

def _write(path: str, columns: List[str], rows: List[Dict[str, Any]],
           replace: bool = False) -> None:
    if os.path.exists(path) and not replace:
        raise FileExistsError(f"{path} exists; refusing to overwrite")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})


def band_summary(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """How much physical qubits and runtime per iteration move under the
    CX band, over rows where all three anb runs are ok."""
    out: Dict[str, Any] = {}
    for scope, sel in (("headline", lambda r: r["headline"] == "yes"),
                       ("all", lambda r: True)):
        ratios = {"qubits_x0.5": [], "qubits_x2": [], "runtime_x0.5": [],
                  "runtime_x2": []}
        for r in rows:
            if not sel(r) or r["physical_status"] != "ok":
                continue
            if "physical_qubits_cx_x0.5" not in r or "physical_qubits_cx_x2" not in r:
                continue
            q0 = r["physical_qubits"]
            t0 = float(r["physical_serial_runtime_anb_s_per_iteration"])
            ratios["qubits_x0.5"].append(r["physical_qubits_cx_x0.5"] / q0)
            ratios["qubits_x2"].append(r["physical_qubits_cx_x2"] / q0)
            ratios["runtime_x0.5"].append(
                float(r["physical_serial_runtime_anb_s_per_iteration_cx_x0.5"])
                / t0)
            ratios["runtime_x2"].append(
                float(r["physical_serial_runtime_anb_s_per_iteration_cx_x2"])
                / t0)
        out[scope] = {k: ({"n": len(v), "min": min(v), "max": max(v)}
                          if v else {"n": 0}) for k, v in ratios.items()}
    return out


def priced_qram_summary(rows: List[Dict[str, Any]]) -> str:
    """Decision 2026-12-02: priced QRAM physical cost stays unknown. Check
    it for the headline rows and state the LSF sensitivity exception."""
    pr = [r for r in rows if r["qram_mode"] == K.QRAM_PRICED]
    head_ok = [r for r in pr if r["headline"] == "yes"
               and r["physical_status"] == "ok"]
    if head_ok:
        raise RuntimeError(f"{len(head_ok)} headline priced-QRAM rows got an "
                           f"anb estimate; decision says unknown: review")
    ok = [r for r in pr if r["physical_status"] == "ok"]
    hs = sorted({r["hashing"] for r in ok})
    return ("unknown for every headline row (plain, angular LSH, spherical "
            "LSH): counts exceed 2^64 or anb fails, reason in "
            "physical_status; logical counts reported. Exception: "
            f"{len(ok)} non-headline sensitivity rows ({', '.join(hs)}) fit "
            "in anb and carry a physical estimate (sensitivity only)")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--provenance", required=True,
                    help="JSON from scripts/provenance.sh, made just before")
    ap.add_argument("--out-dir", default=OUT)
    ap.add_argument("--replace", action="store_true",
                    help="overwrite existing M11 outputs in place")
    args = ap.parse_args(argv)
    with open(args.provenance, encoding="utf-8") as f:
        prov = json.load(f)
    if prov.get("repo_dirty"):
        print("refusing: provenance says repo_dirty = true", file=sys.stderr)
        return 2

    wheel = A.estimator_version()
    pin = anb_pin()
    check_anb_pin(wheel, pin)  # raises on mismatch

    t0 = time.time()
    start = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    betas = read_betas()
    rows = build_rows(betas, with_anb=True)
    check = d400_rows()
    end = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    seconds = round(time.time() - t0, 1)

    files = {
        "m11_beta_inputs.csv": (BETA_COLUMNS, [dict(b, D_label=f"D_d4f: {D_LABEL['d4f']} | D_beta: {D_LABEL['beta']}") for b in betas]),
        "m11_d400_check.csv": (D400_COLUMNS, check),
        "m11_sieve_rows.csv": (SIEVE_COLUMNS, rows),
    }
    for name, (cols, rs) in files.items():
        _write(os.path.join(args.out_dir, name), cols, rs, args.replace)

    inputs = {rel: _sha256(os.path.join(REPO, rel))
              for rel in BETA_CSVS}
    code = {rel: _sha256(os.path.join(REPO, rel)) for rel in (
        "quantum/m11_anb_sieve.py", "quantum/anb_estimate.py",
        "quantum/model/doriguello_hashing.py", "quantum/model/doriguello.py",
        "quantum/model/constants_doriguello.py", "quantum/model/d4f.py")}
    descriptions = {
        "m11_beta_inputs.csv": (
            "M11 inputs: primal Core-SVP beta per scheme and level, read from "
            "committed CSVs (ML-KEM, AFS-MLKEM and FrodoKEM: "
            "security-estimates; Maul: dake_estimator Maul.py), and the sieve "
            "dimension D = round(beta - d4f_ducas18(beta)) with D = beta as a "
            "sensitivity. FrodoKEM rows cover eFrodoKEM. beta_dual: dual "
            "Core-SVP beta, information only."),
        "m11_d400_check.csv": (
            "M11 check: 2024/1692 Tables 3 (p.38) and 4 (p.40) hashing rows "
            "at D = 400. printed columns sourced; model columns estimated "
            "from the printed |C| and from the Sec 8.2 rules."),
        "m11_sieve_rows.csv": (
            "M11: logical (pre-layout qubits, CX, Toffoli) per Grover "
            "iteration and per Grover search for the 2024/1692 sieves "
            "(NVSieve, GaussSieve loop 1; plain, angular LSH, spherical LSH; "
            "spherical LSF as a sensitivity), QRAM priced and at unit cost, "
            "list size paper fit and heuristic (4/3)^(D/2), at the sieve "
            "dimension of each scheme and level; physical cat-qubit qubits "
            "and serial runtime (anb) per iteration from anb-estimator; "
            "scaled serial runtime lower bound; CX band. No net bits (Part B "
            "only). Supersedes the files of commit 3e73852."),
    }
    extra = {
        "run_command": ("git submodule update --init external/anb-estimator; "
                        "python3.11 -m venv .venv-anb && .venv-anb/bin/pip "
                        "install -r quantum/requirements-anb.txt; "
                        "scripts/provenance.sh estimated '<desc>' > "
                        "<scratch>/prov.json; .venv-anb/bin/python -m "
                        "quantum.m11_anb_sieve --provenance <scratch>/prov.json "
                        "--replace"),
        "supersedes": ("results of commit 3e73852 (same file names, "
                       "overwritten in place)"),
        "decisions": DECISIONS,
        "beta_tool_commits": {
            "security-estimates": "75c26949a902ca297b181375bfb7cfaf22cce784",
            "dake_estimator": "883bf0f0ae7a227d9ed3cd7dd3574411077d1ce1",
            "note": ("read from the input CSVs (tool_commit column); "
                     "submodules not initialised in the run worktree, hence "
                     "'missing' in the provenance fields")},
        "runtime_env": (".venv-anb on host (Python 3.11, anb-estimator wheel "
                        "0.4.0); Docker image not used"),
        "threads": 1,
        "run_start": start, "run_end": end, "run_seconds": seconds,
        "python_version": platform.python_version(),
        "anb_estimator_version": wheel,
        "anb_estimator_submodule": {
            "path": pin["path"], "tag": pin["tag"], "commit": pin["commit"],
            "cargo_version": pin["cargo_version"],
            "role": ("reference copy; code runs from the pip wheel "
                     f"anb-estimator=={wheel} in .venv-anb; wheel version "
                     "checked equal to the submodule version at run time")},
        "input_sha256": inputs,
        "code_sha256": code,
        "cost_model": {
            "logical": (f"{PAPER} Sec 8.1 per-search templates (doriguello.py, "
                        f"Part B) with N -> |C|; k, t, |C| from the Sec 8.2 "
                        f"rules ({H.P2_METHOD_TEXT}; {BALANCE_TEXT_ALL}); CX: "
                        f"{H.CX_RULES}"),
            "physical": ANB_MODEL,
            "anb_input": LAYOUT_NOTE,
            "runtime": SERIAL_NOTE,
            "qram": QRAM_TEXT,
            "net_bits": "not reported in M11 (Part B only); " + DECISIONS,
        },
        "beta_source": ("primal Core-SVP beta: security-estimates 75c2694 "
                        "(ML-KEM, AFS-MLKEM, FrodoKEM; FrodoKEM covers "
                        "eFrodoKEM), dake_estimator Maul.py 883bf0f (Maul); "
                        "decided, " + DECISIONS + ". Dual Core-SVP beta in "
                        "m11_beta_inputs.csv, information only: the dual "
                        "attack's extra steps are not costed."),
        "priced_qram_physical": priced_qram_summary(rows),
        "error_budget": {
            "primary": (f"anb error_total = {ERROR_PER_ITERATION} for ONE "
                        f"Grover iteration (the 2024/1692 per-search target "
                        f"applied to one iteration; assumed); scaled serial "
                        f"runtime is a lower bound"),
            "sensitivity": ("anb error_total = 1e-3 / Q per iteration "
                            "(whole-search budget split; assumed)"),
        },
        "scope": SCOPE,
        "lsf_alpha_backsolved": H.LSF_ALPHA,
        "lsf_alpha_label": H.LSF_ALPHA_LABEL,
        "anb_limits": ("counts >= 2^64 rejected; Rust panics on large depth "
                       "or tiny error; physical qubits wrap modulo 2^64 "
                       "silently (probed), guarded by logical qubits <= "
                       "2^64/1000 and physical/logical in [1, 1000)"),
        "list_size_band": ("paper fit (2024/1692 Sec 8.2) vs heuristic "
                           "(4/3)^(D/2) (p.28-30); fit range taken as D <= 71 "
                           "(assumed, doriguello.FIT_RANGE_TEXT)"),
        "cx_band": "all CX x0.5 and x2 (assumed)",
        "cx_band_effect": band_summary(rows),
        "not_dates": "No dates or 'secure for N years' statements; resource "
                     "comparison only.",
    }
    for name in files:
        meta = dict(prov)
        meta["description"] = descriptions[name]
        meta.update(extra)
        meta["output_sha256"] = _sha256(os.path.join(args.out_dir, name))
        mpath = os.path.join(args.out_dir, name.replace(".csv", ".meta.json"))
        if os.path.exists(mpath) and not args.replace:
            raise FileExistsError(f"{mpath} exists; refusing to overwrite")
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
            f.write("\n")
    print(f"wrote {len(rows)} sieve rows, {len(check)} check rows in "
          f"{seconds} s")
    return 0


BALANCE_TEXT_ALL = " | ".join(H.BALANCE_TEXT.values())

if __name__ == "__main__":
    sys.exit(main())

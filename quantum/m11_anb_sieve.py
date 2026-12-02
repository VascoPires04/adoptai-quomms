"""M11: quantum sieving (Doriguello et al. 2024/1692) on cat qubits (anb-estimator).

Run (Python 3.11 venv with anb-estimator 0.4.0, see quantum/requirements-anb.txt):

    scripts/provenance.sh estimated "M11 ..." > <scratch>/prov.json
    .venv-anb/bin/python -m quantum.m11_anb_sieve --provenance <scratch>/prov.json

Outputs (results/quantum/):
    m11_beta_inputs.csv       beta per scheme and level, read from committed CSVs
    m11_d400_check.csv        Tables 3 and 4 hashing rows: printed vs model
    m11_sieve_rows.csv        logical counts per Grover iteration and per
                              search, anb physical estimate per iteration,
                              scaled runtime lower bound, CX band, net bits
and a .meta.json next to each.

Scope
-----
One Grover search (Tables 3, 4: maximum list, M = 1) and one Grover
iteration of ONE sieve call in dimension D. Not the whole sieve, not the BKZ
tour. GaussSieve rows are loop 1 only (the only hashed loop tabulated).

Pipeline
--------
1. beta: primal Core-SVP beta from results/core_svp_mlkem.csv (ML-KEM,
   security-estimates), results/maul_security.csv (Maul, dake_estimator
   Maul.py), results/afs_security.csv (AFS-MLKEM, security-estimates). Never
   hardcoded. D = round(beta - d4f_ducas18(beta)) (quantum/model/d4f.py, as
   Part B), and D = beta as a sensitivity.
2. Logical counts: quantum/model/doriguello_hashing.py (k, t, |C|; CX rules)
   on top of quantum/model/doriguello.py (Toffoli, logical qubits).
3. Physical: anb-estimator through quantum/anb_estimate.estimate (imported,
   not edited). Baseline counts (logical qubits as in Tables 3, 4; Toffoli;
   CX), not active volume. One Grover iteration per anb call (anb stores
   counts in u64). Scaled runtime = runtime per iteration x iterations, a
   lower bound (code distance chosen for one iteration).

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

ANB_MODEL = ("anb-estimator 0.4.0 (Alice & Bob): cat qubits + repetition "
             "code, magic-state factories, arXiv:2302.06639 and "
             "arXiv:2311.05801; hardware parameters are anb defaults "
             "(assumed; anb exposes no hardware knobs, only the error budget "
             "and a qubit cap, so the tried range is the error budget)")
LAYOUT_NOTE = ("anb input qubits = logical qubits as in 2024/1692 Tables 3, 4 "
               "(baseline count incl. the outer factor 2 of the Sec 8.1 "
               "templates); anb expects pre-layout qubits and appears to add "
               "its own layout (about 41 physical per logical at d = 11, "
               "probed), so the factor 2 may be counted twice: sensitivity "
               "columns *_prelayout_input feed logical qubits / 2 (open "
               "question)")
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
NET_BITS_NOTE = ("net bits = log2(T_classical / T_quantum) for ONE search: "
                 "the same sieve scanning the same list |C| on one 6 GHz "
                 "core (2024/1692 p.28 and p.33 op counts, item 14 p.42, Sec "
                 "1.2 item 6 p.6), against the anb scaled runtime. The "
                 "quantum time is a lower bound, so this is an upper bound "
                 "on the quantum gain. Not Core-SVP bits, not the best "
                 "classical attack, not the whole sieve")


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


def read_betas(repo_rel=(MLKEM_CSV, MAUL_CSV, AFS_CSV)) -> List[Dict[str, Any]]:
    """Primal Core-SVP beta per scheme and level. Rule for all: attack =
    primal, classical Core-SVP cost-model row (the beta is the same in the
    quantum and paranoid rows)."""
    mlkem, maul, afs = repo_rel
    out: List[Dict[str, Any]] = []
    rule = "primal Core-SVP beta (classical Core-SVP row; same beta in all Core-SVP rows)"

    rows = [r for r in _rows(mlkem) if r["attack"] == "primal"
            and r["cost_model"].startswith("Core-SVP 0.292*beta")]
    for level in sorted({r["level"] for r in rows}, key=int):
        rs = [r for r in rows if r["level"] == level]
        name, beta, commit = _one([(r["param_set"], r["block_size"],
                                    r["tool_commit"]) for r in rs],
                                  f"ML-KEM level {level}")
        out.append({"scheme": "ML-KEM", "param_set": name.split(" ")[0],
                    "level": int(level), "beta": int(beta),
                    "tool": "security-estimates MLWE_security.LWE_primal_cost",
                    "tool_commit": commit, "file": mlkem})

    for rel, family, tool_prefix in ((maul, "Maul", "dake_estimator Maul.py"),
                                     (afs, "AFS-MLKEM",
                                      "security-estimates")):
        rows = [r for r in _rows(rel) if r["tool"].startswith(tool_prefix)
                and r["attack"] == "primal"
                and r["cost_model"] == "Core-SVP classical"]
        for scheme in sorted({r["scheme"] for r in rows},
                             key=lambda s: int(s.split("-")[-1])
                             if family == "AFS-MLKEM" else int(s[4:])):
            rs = [r for r in rows if r["scheme"] == scheme]
            level, beta, commit, tool = _one(
                [(r["level"], r["beta"], r["tool_commit"], r["tool"])
                 for r in rs], scheme)
            out.append({"scheme": family, "param_set": scheme,
                        "level": int(level), "beta": int(beta),
                        "tool": tool, "tool_commit": commit, "file": rel})
    for r in out:
        r["attack"] = "primal"
        r["rule"] = rule
        r["beta_source"] = (f"{r['tool']} {r['tool_commit'][:7]}, {r['file']}, "
                            f"attack=primal, rule: {rule}")
        r["beta_label"] = "estimated"
        r["d4f_ducas18"] = F.d4f_ducas18(r["beta"])
        r["D_d4f"] = int(round(F.sieve_dim(r["beta"], "ducas18")))
        r["D_beta"] = r["beta"]
    return out


BETA_COLUMNS = ["scheme", "param_set", "level", "beta", "beta_label",
                "beta_source", "tool", "tool_commit", "file", "attack", "rule",
                "d4f_ducas18", "D_d4f", "D_beta", "D_label"]
D_LABEL = {"d4f": ("estimated (D = round(beta - d4f), d4f Ducas18 as "
                   "lattice-estimator RC.Kyber.d4f, quantum/model/d4f.py; "
                   "rounding assumed)"),
           "beta": "assumed (sensitivity: D = beta, no d4f)"}


# ==========================================================================
# anb
# ==========================================================================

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
    "logical_qubits", "logical_toffoli_per_iteration",
    "logical_cx_per_iteration", "logical_cx_qram", "logical_cx_adders",
    "logical_cx_mult_copy", "logical_cx_mult_adders", "logical_cx_extra",
    "logical_cx_diffusion", "logical_label", "logical_cx_label",
    "logical_cx_parts_labels",
    # logical, per search
    "grover_iterations_per_search", "logical_toffoli_per_search",
    "logical_cx_per_search", "logical_per_search_label",
    # anb input
    "anb_input_logical_qubits", "anb_input_cx_per_iteration",
    "anb_input_toffoli_per_iteration", "anb_error_total_per_iteration",
    "anb_input_label",
    # physical, per iteration
    "physical_status", "physical_qubits", "physical_runtime_s_per_iteration",
    "physical_code_distance", "physical_cat_alpha2", "physical_factories",
    "physical_factory_fraction", "physical_total_error", "physical_label",
    # scaled
    "physical_runtime_s_per_search_scaled_lower_bound",
    "log2_physical_runtime_s_per_search_scaled_lower_bound",
    "physical_scaled_label",
    # CX band
    "physical_qubits_cx_x0.5", "physical_runtime_s_per_iteration_cx_x0.5",
    "physical_qubits_cx_x2", "physical_runtime_s_per_iteration_cx_x2",
    "physical_band_status", "physical_band_label",
    # pre-layout sensitivity
    "physical_qubits_prelayout_input",
    "physical_runtime_s_per_iteration_prelayout_input",
    "physical_prelayout_status", "physical_prelayout_label",
    # error split sensitivity
    "anb_error_total_per_iteration_err_split", "physical_qubits_err_split",
    "physical_runtime_s_per_iteration_err_split",
    "physical_runtime_s_per_search_err_split",
    "physical_code_distance_err_split", "physical_err_split_status",
    "physical_err_split_label",
    # classical and net bits
    "classical_time_s_per_search_one_core", "classical_label",
    "net_bits_per_search_vs_same_classical_search_one_core",
    "net_bits_label", "net_bits_note",
    "cost_model", "inputs", "source", "scope",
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


def classical_cycles_per_candidate(sieve: str, D: int) -> int:
    """Classical ops to test one candidate, add = 1 cycle, mult = 4 cycles.
    NV: 2D adds + D mults (p.28). Gauss loop 1: 4D-2 adds + 2D mults (p.33)."""
    if sieve == G.NV:
        return 2 * D * K.CLASSICAL_ADD_CYCLES + D * K.CLASSICAL_MULT_CYCLES
    return ((4 * D - 2) * K.CLASSICAL_ADD_CYCLES
            + 2 * D * K.CLASSICAL_MULT_CYCLES)


def _hash_label(hashing: str) -> str:
    if hashing == H.LSF:
        return H.LSF_ALPHA_LABEL
    if hashing == H.PLAIN:
        return "estimated (|C| = base list)"
    return "estimated (k, t, |C| from the Sec 8.2 rules, method in hash_method)"


def _list_label(list_model: str) -> str:
    if list_model == H.LIST_FIT:
        return "sourced (paper fit, evaluated at D)"
    return "sourced (heuristic (4/3)^(D/2), o(D) dropped assumed)"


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
        f"QRAM: {QRAM_TEXT[qram]}",
        f"anb error budget {ERROR_PER_ITERATION} per iteration assumed",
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
        "hash_method": c["method"],
        "logical_qubits": _sci(it["logical_qubits"]),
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
        "anb_input_logical_qubits": _sci(it["logical_qubits"]),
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
    """anb part of one row."""
    it = row["_it"]
    q, cx, tof = (it["logical_qubits"], it["cx_per_iteration"],
                  it["toffoli_per_iteration"])
    Q = it["iterations"]
    sieve, D, C = row["sieve"], row["D"], it["C"]
    out: Dict[str, Any] = {
        "physical_label": "estimated",
        "physical_scaled_label": ("estimated, lower bound (runtime per "
                                  "iteration x iterations; code distance "
                                  "chosen for one iteration)"),
        "physical_band_label": "assumed",
        "physical_prelayout_label": ("estimated (sensitivity: logical "
                                     "qubits / 2 fed to anb, assumed)"),
        "physical_err_split_label": ("estimated (sensitivity: error budget "
                                     "1e-3/Q per iteration, assumed)"),
        "classical_label": "estimated",
        "net_bits_label": ("estimated (upper bound on the quantum gain; "
                           "quantum time is a lower bound)"),
        "net_bits_note": NET_BITS_NOTE,
    }
    t_c = C * classical_cycles_per_candidate(sieve, D) / K.CLASSICAL_HZ
    out["classical_time_s_per_search_one_core"] = _sci(t_c)
    if not with_anb:
        out["physical_status"] = "not run (anb-estimator not installed)"
        return out
    base = anb_run(q, cx, tof, ERROR_PER_ITERATION)
    out["physical_status"] = base["status"]
    if base["status"] == "ok":
        rt = base["runtime_seconds"]
        out.update({
            "physical_qubits": base["physical_qubits"],
            "physical_runtime_s_per_iteration": _sci(rt),
            "physical_code_distance": base["code_distance"],
            "physical_cat_alpha2": base["code_alpha2"],
            "physical_factories": base["factories"],
            "physical_factory_fraction": _f(base["factory_fraction"]),
            "physical_total_error": _sci(base["total_error"]),
            "physical_runtime_s_per_search_scaled_lower_bound": _sci(rt * Q),
            "log2_physical_runtime_s_per_search_scaled_lower_bound":
                _f(math.log2(rt * Q)),
            "net_bits_per_search_vs_same_classical_search_one_core":
                _f(math.log2(t_c / (rt * Q))),
        })
    band = []
    for f in CX_BAND:
        r = anb_run(q, cx * f, tof, ERROR_PER_ITERATION)
        tag = "x0.5" if f == 0.5 else "x2"
        band.append(f"{tag}: {r['status']}")
        if r["status"] == "ok":
            out[f"physical_qubits_cx_{tag}"] = r["physical_qubits"]
            out[f"physical_runtime_s_per_iteration_cx_{tag}"] = _sci(
                r["runtime_seconds"])
    out["physical_band_status"] = "; ".join(band)
    pre = anb_run(q / 2.0, cx, tof, ERROR_PER_ITERATION)
    out["physical_prelayout_status"] = pre["status"]
    if pre["status"] == "ok":
        out["physical_qubits_prelayout_input"] = pre["physical_qubits"]
        out["physical_runtime_s_per_iteration_prelayout_input"] = _sci(
            pre["runtime_seconds"])
    err = ERROR_SEARCH / Q
    out["anb_error_total_per_iteration_err_split"] = _sci(err)
    sp = anb_run(q, cx, tof, err)
    out["physical_err_split_status"] = sp["status"]
    if sp["status"] == "ok":
        out.update({
            "physical_qubits_err_split": sp["physical_qubits"],
            "physical_runtime_s_per_iteration_err_split": _sci(
                sp["runtime_seconds"]),
            "physical_runtime_s_per_search_err_split": _sci(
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
        note = (f"NV base list |S| = 2.15e29 as used in Table 3 (sourced "
                f"test input); {c['method']}")
        if hashing == H.LSF:
            note += ("; LSF from rules: alpha back-solved from the printed t, "
                     "so t matches by construction; |C| = N t C_D^2 is then "
                     "0.316 x printed (inconsistency in the paper, recorded)")
        vals = {
            "k": (p["k"], None, c["k_printed"]),
            "t": (p["t"], None, c["t"]),
            "candidate_list_size": (p["C"], None, c["C"]),
            "logical_qubits": (p["logical_qubits"], a["logical_qubits"],
                               r["logical_qubits"]),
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

def _write(path: str, columns: List[str], rows: List[Dict[str, Any]]) -> None:
    if os.path.exists(path):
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
            t0 = float(r["physical_runtime_s_per_iteration"])
            ratios["qubits_x0.5"].append(r["physical_qubits_cx_x0.5"] / q0)
            ratios["qubits_x2"].append(r["physical_qubits_cx_x2"] / q0)
            ratios["runtime_x0.5"].append(
                float(r["physical_runtime_s_per_iteration_cx_x0.5"]) / t0)
            ratios["runtime_x2"].append(
                float(r["physical_runtime_s_per_iteration_cx_x2"]) / t0)
        out[scope] = {k: ({"n": len(v), "min": min(v), "max": max(v)}
                          if v else {"n": 0}) for k, v in ratios.items()}
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--provenance", required=True,
                    help="JSON from scripts/provenance.sh, made just before")
    ap.add_argument("--out-dir", default=OUT)
    args = ap.parse_args(argv)
    with open(args.provenance, encoding="utf-8") as f:
        prov = json.load(f)
    if prov.get("repo_dirty"):
        print("refusing: provenance says repo_dirty = true", file=sys.stderr)
        return 2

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
        _write(os.path.join(args.out_dir, name), cols, rs)

    inputs = {rel: _sha256(os.path.join(REPO, rel))
              for rel in (MLKEM_CSV, MAUL_CSV, AFS_CSV)}
    code = {rel: _sha256(os.path.join(REPO, rel)) for rel in (
        "quantum/m11_anb_sieve.py", "quantum/anb_estimate.py",
        "quantum/model/doriguello_hashing.py", "quantum/model/doriguello.py",
        "quantum/model/constants_doriguello.py", "quantum/model/d4f.py")}
    descriptions = {
        "m11_beta_inputs.csv": (
            "M11 inputs: primal Core-SVP beta per scheme and level, read from "
            "committed CSVs (ML-KEM and AFS-MLKEM: security-estimates; Maul: "
            "dake_estimator Maul.py), and the sieve dimension D = round(beta "
            "- d4f_ducas18(beta)) with D = beta as a sensitivity."),
        "m11_d400_check.csv": (
            "M11 check: 2024/1692 Tables 3 (p.38) and 4 (p.40) hashing rows "
            "at D = 400. printed columns sourced; model columns estimated "
            "from the printed |C| and from the Sec 8.2 rules."),
        "m11_sieve_rows.csv": (
            "M11: logical (qubits, CX, Toffoli) per Grover iteration and per "
            "Grover search for the 2024/1692 sieves (NVSieve, GaussSieve "
            "loop 1; plain, angular LSH, spherical LSH; spherical LSF as a "
            "sensitivity), QRAM priced and at unit cost, list size paper fit "
            "and heuristic (4/3)^(D/2), at the sieve dimension of each scheme "
            "and level; physical cat-qubit resources per iteration from "
            "anb-estimator; scaled runtime lower bound; CX band; net bits per "
            "search against the same classical search on one core."),
    }
    extra = {
        "run_command": ("scripts/provenance.sh estimated '<desc>' > "
                        "<scratch>/prov.json; .venv-anb/bin/python -m "
                        "quantum.m11_anb_sieve --provenance <scratch>/prov.json"),
        "run_start": start, "run_end": end, "run_seconds": seconds,
        "python_version": platform.python_version(),
        "anb_estimator_version": A.estimator_version(),
        "input_sha256": inputs,
        "code_sha256": code,
        "cost_model": {
            "logical": (f"{PAPER} Sec 8.1 per-search templates (doriguello.py, "
                        f"Part B) with N -> |C|; k, t, |C| from the Sec 8.2 "
                        f"rules ({H.P2_METHOD_TEXT}; {BALANCE_TEXT_ALL}); CX: "
                        f"{H.CX_RULES}"),
            "physical": ANB_MODEL,
            "anb_input": LAYOUT_NOTE,
            "qram": QRAM_TEXT,
            "classical": NET_BITS_NOTE,
        },
        "error_budget": {
            "primary": (f"anb error_total = {ERROR_PER_ITERATION} for ONE "
                        f"Grover iteration (the 2024/1692 per-search target "
                        f"applied to one iteration; assumed); scaled runtime "
                        f"is a lower bound"),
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
        if os.path.exists(mpath):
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

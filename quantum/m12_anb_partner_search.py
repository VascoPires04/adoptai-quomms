"""M12 - the part 1 partner search on the Alice & Bob roadmap (estimated).

M10 tests part 2 (the tag search) against Alice & Bob's 2026-2034 roadmap, and M11
prices Doriguello et al.'s Grover sieves at ML-KEM sizes on the same estimator. M12
does for part 1 what M10 does for part 2. It takes the partner search of M4 (one Grover
search for the single partner, M = 1, of a vector v among N list vectors, on M4's grid),
under each way of reading the list, and asks anb-estimator which roadmap machine can run
it. It then sets M11's rows (ML-KEM, AFS-MLKEM, Maul, FrodoKEM) against the same roadmap.

Run (Python 3.11 venv with anb-estimator 0.4.0, see quantum/requirements-anb.txt; the
submodule external/anb-estimator must be initialised, as for M11):

    .venv-anb/bin/python -m quantum.m12_anb_partner_search

Run it from a clean commit: it refuses a dirty tree unless --allow-dirty is given, and
records the commit and the dirty flag in every .meta.json.

Inputs
------
* Logical counts per Grover iteration of the part 1 circuit (oracle.py): closed forms of
  ``quantum/oracle_counts.py``. Toffolis and qubits match every built M3 circuit exactly
  (measured); the CX counts are estimated, within 0.82 to 1.05 of the M3 circuits.
* Grover iterations k = floor(pi / (4 theta)), sin(theta) = 1/sqrt(N), one run, as M4 and
  M10 (M4 also divides by the success probability; M12 reports it as a column).
* Memory models: how the oracle reads entry i of the list, twice per iteration (load and
  unload), as in M4:
    qrom_naive           measured circuits of M3 (2 n-controlled gates per entry)
    qrom_unary           N - 1 Toffolis per lookup (Babbush et al. 2018), as M4; one more
                         ancilla than the V-chain pool; N extra CX for the iteration
    qrom_select_swap     Berry et al. 2019 Sec 3.1 as M4: compute ceil(N/k) + m(k - 1),
                         measurement-based uncompute ceil(N/k') + k' Toffolis, with
                         (k - 1)m extra qubits; each controlled swap is 1 Toffoli + 2 CX
                         (as anb-estimator's Qualtran interface decomposes TwoBitCSwap);
                         the uncompute's phase fix-up is a 1-bit lookup (N/2 data CX)
    qram_bucket_brigade  QRAM priced as a circuit: Doriguello et al. 2024/1692 Lemma 9
                         p.22 (as Part B and M11): N - 2 Toffolis per access, 2N - 1
                         qubits beyond the output register, routing CX (N - 2) + (N - n - 1)
    qram_unit_cost       the lookup costs nothing: an assumption, not a circuit. The list
                         itself (N * m bits) must then sit in a QRAM outside the machine,
                         which no roadmap generation lists. Every fit in this row is
                         conditional on that memory (column fit_condition).
  All models write each entry's m = d b + W data bits with one CX per set bit (half set,
  estimated), except unit cost, which writes nothing.
* Physical: anb-estimator 0.4.0 through quantum/anb_estimate.estimate, with M11's guards
  (u64 limits, Rust panics, physical/logical sanity check). The whole search is one anb
  call at error budget 1/3, as M10; 1e-2 and 1e-3 as a sensitivity.
* Roadmap: quantum/anb_estimate.ROADMAP (sourced, alice-bob.com/roadmap, 2026-12-02). A
  search fits a generation when its logical qubits are at most the generation's logical
  qubits and anb finds an estimate within its physical qubits, as M10.

Scope: one partner search, that is one step of one sieve call at toy sizes (d = 8 and 64,
N = 2^3 to 2^40), not a sieve, not BKZ, not an attack. Part 2's M10 fits a whole toy
SVP solve; the two roadmap tables are not comparable row by row. The ML-KEM figures are
M11's, which M12 only sets against the roadmap (m12_anb_m11_roadmap.csv).

Outputs (results/quantum/), each with a .meta.json:
    m12_anb_searches.csv       one row per (d, b, memory model, N, error budget)
    m12_anb_roadmap.csv        per (d, b, memory model, generation): range of N that fits
    m12_anb_budget.csv         largest N that fits each generation, per error budget
    m12_anb_m11_roadmap.csv    M11's headline rows against the roadmap
    m12_anb_roadmap.png        physical and logical qubits against the roadmap
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

from quantum import anb_estimate as A
from quantum import m11_anb_sieve as M11
from quantum.oracle_counts import cx_formula, formula, select_swap

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "results", "quantum")
M11_ROWS = os.path.join("results", "quantum", "m11_sieve_rows.csv")

PANELS: Tuple[Tuple[int, int], ...] = ((8, 5), (64, 8))     # M4's two panels
LOG_NS = range(3, 41)                                        # M4's grid
BUDGETS = (1.0 / 3.0, 1e-2, 1e-3)
DEFAULT_BUDGET = BUDGETS[0]
MODELS = ("qrom_naive", "qrom_unary", "qrom_select_swap", "qram_bucket_brigade",
          "qram_unit_cost")
MODEL_TEXT = {
    "qrom_naive": "naive QROM, the measured circuits of M3 (oracle.formula)",
    "qrom_unary": "unary-iteration QROM, N - 1 Toffolis per lookup (Babbush et al. 2018)",
    "qrom_select_swap": "select-swap QROM, clean ancillas (Berry et al. 2019 Sec 3.1 p.9)",
    "qram_bucket_brigade": "bucket-brigade QRAM priced as a circuit (2024/1692 Lemma 9 p.22)",
    "qram_unit_cost": "QRAM at unit cost (assumption): lookup free, list held outside the machine",
}
MODEL_LABEL = {
    "qrom_naive": "measured Toffoli and qubits, estimated CX",
    "qrom_unary": "sourced cost",
    "qrom_select_swap": "sourced cost",
    "qram_bucket_brigade": "sourced cost",
    "qram_unit_cost": "assumed",
}
UNIT_CONDITION = ("fits only with an external QRAM of {bits:.3g} bits ({tb:.3g} TB) holding "
                  "the list; no roadmap generation lists a QRAM")


# --------------------------------------------------------------------------- counts
def grover(N: int) -> Tuple[int, float]:
    """Iterations and success probability for M = 1 known, as M4."""
    theta = math.asin(math.sqrt(1.0 / N))
    k = max(1, math.floor(math.pi / (4 * theta)))
    return k, math.sin((2 * k + 1) * theta) ** 2


def per_iteration(N: int, d: int, b: int, model: str) -> Dict[str, int]:
    """Logical (qubits, CX, Toffoli) of one Grover iteration, and the memory outside."""
    if model not in MODELS:
        raise ValueError(f"unknown memory model {model!r}")
    f = formula(N, d, b)
    c = cx_formula(N, d, b)
    N, n, m = f["N"], f["n"], c["m"]
    data = c["data_cx_per_lookup"]
    qubits = f["qubits"]
    toffoli = f["arith_toffoli"] + f["diffusion_toffoli"]
    cx = c["arith_cx"]
    external_bits = 0
    if model == "qrom_naive":
        toffoli += 2 * f["qrom_load_toffoli"]
        cx += 2 * data
    elif model == "qrom_unary":
        toffoli += 2 * (N - 1)
        cx += 2 * (data + N)
        qubits += 1
    elif model == "qrom_select_swap":
        ss = select_swap(N, m)
        toffoli += ss["compute"] + ss["uncompute"]
        cx += data + 2 * m * (ss["k"] - 1) + N // 2 + 2 * (ss["k_uncompute"] - 1)
        qubits += max(ss["extra_qubits"], ss["k_uncompute"] - 1)
    elif model == "qram_bucket_brigade":
        toffoli += 2 * (N - 2)
        cx += 2 * ((N - 2) + data + (N - n - 1))
        qubits += 2 * N - 1
    else:  # qram_unit_cost
        external_bits = N * m
    return {"N": N, "n": n, "m": m, "W": f["W"], "qubits": qubits, "cx": cx,
            "toffoli": toffoli, "external_qram_bits": external_bits}


def search_counts(N: int, d: int, b: int, model: str) -> Dict[str, Any]:
    it = per_iteration(N, d, b, model)
    k, p = grover(it["N"])
    return dict(it, grover_iterations=k, p_success=p,
                cx_total=k * it["cx"], toffoli_total=k * it["toffoli"])


# --------------------------------------------------------------------------- anb
def anb_guarded(counts: Tuple[int, int, int], error_total: float,
                cap: Optional[int] = None) -> Dict[str, Any]:
    """One anb call with M11's guards (u64 limits, panics, wrap check), optionally capped.

    status is "ok", "no fit within cap" (anb found no estimate within ``cap`` physical
    qubits) or "unknown: ..." (outside what anb can cost).
    """
    q, cx, ccx = (int(x) for x in counts)
    for name, v in (("logical qubits", q), ("CX", cx), ("Toffoli", ccx)):
        if v >= M11.U64:
            return {"status": f"unknown: {name} >= 2^64 (anb stores u64)"}
    if q > M11.SAFE_LOGICAL_QUBITS:
        return {"status": "unknown: logical qubits above 2^64/1000 (anb returns physical "
                          "qubits modulo 2^64, guard)"}
    try:
        r = A.estimate((q, cx, ccx), error_total, cap)
    except (KeyboardInterrupt, SystemExit):
        raise
    except ValueError as exc:
        # anb 0.4.0: "max physical qubits <cap> is too small: the smallest estimate
        # needs <n> physical qubits"
        if cap is not None and "too small" in str(exc).lower():
            return {"status": "no fit within cap"}
        return {"status": f"unknown: anb error ValueError: {str(exc).strip()[:80]}"}
    except BaseException as exc:  # pyo3 PanicException is a BaseException
        msg = str(exc).strip().splitlines()[0] if str(exc).strip() else ""
        return {"status": f"unknown: anb error {type(exc).__name__}: {msg}"}
    ratio = r["physical_qubits"] / q
    if not (1 <= ratio < M11.MAX_PHYS_PER_LOGICAL):
        return {"status": f"unknown: physical/logical = {ratio:.3g} outside "
                          f"[1, {M11.MAX_PHYS_PER_LOGICAL}), u64 wrap suspected"}
    r["status"] = "ok"
    return r


def fit(counts: Tuple[int, int, int], error_total: float, gen: A.Generation,
        base_status: str) -> Tuple[bool, str]:
    """Does the search fit ``gen``?  Returns (fits, reason if not)."""
    if gen.logical_qubits is None or counts[0] > gen.logical_qubits:
        return False, "logical"
    if base_status.startswith("unknown"):
        return False, "anb limit"
    r = anb_guarded(counts, error_total, gen.physical_qubits)
    if r["status"] == "ok":
        return True, ""
    return False, "physical" if r["status"] == "no fit within cap" else "anb limit"


def search_row(d: int, b: int, model: str, log_n: int, error_total: float
               ) -> Dict[str, Any]:
    s = search_counts(2 ** log_n, d, b, model)
    counts = (s["qubits"], s["cx_total"], s["toffoli_total"])
    base = anb_guarded(counts, error_total)
    row: Dict[str, Any] = {
        "d": d, "b": b, "memory_model": model, "memory_model_label": MODEL_LABEL[model],
        "log2_N": log_n, "N": s["N"], "data_bits_per_entry": s["m"],
        "error_total": error_total,
        "grover_iterations": s["grover_iterations"], "p_success": round(s["p_success"], 6),
        "logical_qubits_prelayout": s["qubits"],
        "cx_per_iteration": s["cx"], "toffoli_per_iteration": s["toffoli"],
        "cx_total": s["cx_total"], "toffoli_total": s["toffoli_total"],
        "log2_cx_total": round(math.log2(s["cx_total"]), 3),
        "log2_toffoli_total": round(math.log2(s["toffoli_total"]), 3),
        "external_qram_bits": s["external_qram_bits"],
        "anb_status": base["status"],
        "physical_qubits": base.get("physical_qubits", ""),
        "runtime_hours": round(base["runtime_hours"], 6) if "runtime_hours" in base else "",
        "code_distance": base.get("code_distance", ""),
        "factories": base.get("factories", ""),
    }
    first = ""
    for g in A.ROADMAP:
        ok, why = fit(counts, error_total, g, base["status"])
        row["fits_" + g.name.lower()] = ok
        row["miss_" + g.name.lower()] = why
        if ok and not first:
            first = g.name
    row["first_generation"] = first or "none"
    bits = s["external_qram_bits"]
    row["fit_condition"] = (UNIT_CONDITION.format(bits=bits, tb=bits / 8e12)
                            if model == "qram_unit_cost" and first else "")
    row["counts_label"] = ("estimated (oracle_counts closed forms: Toffoli and qubits "
                           "exact on M3 circuits, CX within 0.82-1.05 of M3)")
    row["physical_label"] = "estimated (anb-estimator 0.4.0)"
    row["roadmap_label"] = "sourced (alice-bob.com/roadmap, accessed %s)" % A.ROADMAP_ACCESSED
    return row


# --------------------------------------------------------------------------- summaries
def roadmap_summary(rows: Sequence[Dict[str, Any]], error_total: float = DEFAULT_BUDGET
                    ) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for d, b in PANELS:
        for model in MODELS:
            sub = [r for r in rows if r["d"] == d and r["memory_model"] == model
                   and r["error_total"] == error_total]
            sub.sort(key=lambda r: r["log2_N"])
            for g in A.ROADMAP:
                key = g.name.lower()
                fitting = [r for r in sub if r["fits_" + key]]
                entry: Dict[str, Any] = {
                    "d": d, "b": b, "memory_model": model, "error_total": error_total,
                    "generation": g.name, "year": g.year,
                    "generation_logical_qubits": g.logical_qubits,
                    "generation_physical_qubits": g.physical_qubits,
                    "n_fitting": len(fitting), "n_grid": len(sub),
                    "contiguous_from_smallest": bool(fitting) and [r["log2_N"] for r in fitting]
                    == [r["log2_N"] for r in sub[:len(fitting)]],
                }
                if fitting:
                    top = fitting[-1]
                    nxt = next((r for r in sub if r["log2_N"] == top["log2_N"] + 1), None)
                    entry.update({
                        "smallest_log2_N_fitting": fitting[0]["log2_N"],
                        "largest_log2_N_fitting": top["log2_N"],
                        "logical_qubits_at_largest": top["logical_qubits_prelayout"],
                        "physical_qubits_at_largest": top["physical_qubits"],
                        "runtime_hours_at_largest": top["runtime_hours"],
                        "stops_because": nxt["miss_" + key] if nxt else "end of grid (2^40)",
                        "fit_condition": top["fit_condition"],
                    })
                else:
                    entry.update({
                        "smallest_log2_N_fitting": "", "largest_log2_N_fitting": "",
                        "logical_qubits_at_largest": "", "physical_qubits_at_largest": "",
                        "runtime_hours_at_largest": "",
                        "stops_because": sub[0]["miss_" + key] if sub else "",
                        "fit_condition": "",
                    })
                entry["label"] = "estimated fit against a sourced roadmap"
                out.append(entry)
    return out


def budget_summary(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for error_total in BUDGETS:
        for r in roadmap_summary(rows, error_total):
            out.append({k: r[k] for k in (
                "d", "b", "memory_model", "error_total", "generation", "year",
                "n_fitting", "largest_log2_N_fitting", "stops_because", "label")})
    return out


def m11_roadmap(path: str = os.path.join(REPO, M11_ROWS), with_qrom: bool = True
                ) -> List[Dict[str, Any]]:
    """M11's headline rows (ML-KEM, AFS-MLKEM, Maul, FrodoKEM) against the roadmap.

    The logical count is M11's pre-layout count of one Grover iteration of one sieve call,
    which is also the search's width. M11's physical qubits are per iteration at an error
    budget of 1e-3 per iteration, a lower bound for the whole search (M11 README).

    ``with_qrom`` (needs anb-estimator): for each unit-cost row, replace the free QRAM by a
    unary-iteration QROM over the |C| candidates, one lookup per iteration as M11 counts
    its QRAM (|C| - 1 Toffolis, Babbush et al. 2018; n - 1 ancillas), and ask anb for one
    iteration at M11's budget. The lookup's data CNOTs are not added, which favours the
    quantum side: a row that anb cannot cost here cannot be costed with them either.
    """
    with open(path, newline="", encoding="utf-8") as f:
        src = [r for r in csv.DictReader(f) if r["headline"] == "yes"]
    out: List[Dict[str, Any]] = []
    neon = next(g for g in A.ROADMAP if g.name == "Neon")
    for r in src:
        logical = float(r["logical_qubits_prelayout"])
        phys_ok = r["physical_status"] == "ok"
        phys = float(r["physical_qubits"]) if phys_ok else None
        entry: Dict[str, Any] = {k: r[k] for k in (
            "row_id", "scheme", "param_set", "level", "D", "sieve", "hashing", "qram_mode",
            "list_model")}
        entry.update({
            "logical_qubits_prelayout": r["logical_qubits_prelayout"],
            "log2_logical_qubits": round(math.log2(logical), 2),
            "physical_status_m11": r["physical_status"],
            "physical_qubits_per_iteration_lower_bound": r["physical_qubits"] if phys_ok else "",
            "logical_over_neon": round(logical / neon.logical_qubits, 1),
            "physical_over_neon": round(phys / neon.physical_qubits, 1) if phys_ok else "",
        })
        first = ""
        for g in A.ROADMAP:
            ok = (g.logical_qubits is not None and logical <= g.logical_qubits
                  and phys_ok and phys <= g.physical_qubits)
            entry["fits_" + g.name.lower()] = ok
            if ok and not first:
                first = g.name
        entry["first_generation"] = first or "none"
        entry["unary_qrom_toffoli_per_iteration"] = ""
        entry["unary_qrom_anb_status"] = ""
        if with_qrom and r["qram_mode"] == "unit":
            C = float(r["candidate_list_size"])
            n = math.ceil(math.log2(C))
            # M11 writes counts in scientific notation (e.g. 7.911680e+05)
            counts = (int(float(r["anb_input_logical_qubits_prelayout"])) + n - 1,
                      int(float(r["anb_input_cx_per_iteration"])),
                      int(float(r["anb_input_toffoli_per_iteration"])) + math.ceil(C) - 1)
            entry["unary_qrom_toffoli_per_iteration"] = counts[2]
            entry["unary_qrom_anb_status"] = anb_guarded(
                counts, float(r["anb_error_total_per_iteration"]))["status"]
        entry["label"] = ("estimated (M11, read from m11_sieve_rows.csv) against a sourced "
                          "roadmap; unary QROM columns estimated (M12)")
        out.append(entry)
    return out


# --------------------------------------------------------------------------- output
def _sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", REPO, *args], check=True, capture_output=True,
                          text=True).stdout


def provenance(command: str) -> Dict[str, Any]:
    pin = M11.anb_pin(REPO)
    M11.check_anb_pin(A.estimator_version(), pin)
    dirty = bool(_git("status", "--porcelain", "--untracked-files=no").strip())
    return {
        "repo_commit": _git("rev-parse", "HEAD").strip(),
        "repo_dirty": dirty,
        "run_command": command,
        "run_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "anb_estimator_wheel": A.estimator_version(),
        "anb_estimator_submodule": pin,
        "anb_model": M11.ANB_MODEL,
        "roadmap": {"source": A.ROADMAP_URL, "accessed": A.ROADMAP_ACCESSED},
        "code_sha256": {rel: _sha256(os.path.join(REPO, rel)) for rel in (
            "quantum/m12_anb_partner_search.py", "quantum/oracle_counts.py",
            "quantum/anb_estimate.py", "quantum/m11_anb_sieve.py")},
        "input_sha256": {M11_ROWS: _sha256(os.path.join(REPO, M11_ROWS))},
        "check_sha256": {"results/quantum/m3_resources.csv": _sha256(
            os.path.join(REPO, "results", "quantum", "m3_resources.csv"))},
    }


def _write(path: str, rows: Sequence[Dict[str, Any]], description: str,
           prov: Dict[str, Any], label: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    meta = dict(prov, file=os.path.basename(path), description=description, label=label,
                scope=("one partner search (M = 1, one Grover run) of the part 1 circuit at "
                       "toy sizes; not a sieve, not BKZ, not an attack" if "m11" not in path
                       else "M11 headline rows (one Grover iteration of one sieve call) "
                            "against the roadmap; see M11's own scope"),
                output_sha256=_sha256(path))
    with open(path[:-4] + ".meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")


def plot(rows: Sequence[Dict[str, Any]], path: str) -> Optional[str]:
    try:
        from quantum.plotstyle import SERIES, note, plt
    except Exception:  # pragma: no cover - matplotlib optional
        return None
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.6), sharex=True)
    colours = dict(zip(MODELS, SERIES))
    names = {"qrom_naive": "naive QROM", "qrom_unary": "unary QROM",
             "qrom_select_swap": "select-swap QROM", "qram_bucket_brigade":
             "bucket-brigade QRAM (priced)", "qram_unit_cost": "QRAM at unit cost (list off-machine)"}
    for col, (d, b) in enumerate(PANELS):
        for model in MODELS:
            sub = sorted((r for r in rows if r["d"] == d and r["memory_model"] == model
                          and r["error_total"] == DEFAULT_BUDGET), key=lambda r: r["log2_N"])
            ok = [r for r in sub if r["anb_status"] == "ok"]
            style = ":" if model == "qram_unit_cost" else "-"
            axes[0, col].plot([r["log2_N"] for r in ok], [r["physical_qubits"] for r in ok],
                              style, color=colours[model], label=names[model])
            axes[1, col].plot([r["log2_N"] for r in sub],
                              [r["logical_qubits_prelayout"] for r in sub], style,
                              color=colours[model], label=names[model])
        for g in A.ROADMAP:
            if g.name not in ("Carbon", "Oxygen", "Neon"):
                continue
            for ax, val in ((axes[0, col], g.physical_qubits), (axes[1, col], g.logical_qubits)):
                ax.axhline(val, color="#888888", lw=0.8, ls="--")
                # the three lines are close on a log axis: Oxygen's label sits further left
                ax.text(33 if g.name == "Oxygen" else 40.5, val * 1.08, f"{g.name} {g.year}",
                        fontsize=7, color="#666666", ha="right", va="bottom")
        axes[0, col].set_title(f"d = {d}, b = {b}: physical qubits (anb; line ends where anb "
                               f"cannot cost the search)", fontsize=9)
        axes[1, col].set_title(f"d = {d}, b = {b}: logical qubits (pre-layout)", fontsize=9)
        axes[1, col].set_xlabel("log2 N (list vectors searched, one partner)")
        for ax in axes[:, col]:
            ax.set_yscale("log")
            ax.set_xlim(3, 41)
    axes[0, 0].set_ylabel("physical qubits")
    axes[1, 0].set_ylabel("logical qubits")
    axes[0, 0].legend(fontsize=7, loc="upper left")
    note(fig, "Estimated: closed-form counts of the part 1 circuit (M3/M4), anb-estimator 0.4.0, "
              "error total 1/3 for one Grover search. Roadmap sourced from alice-bob.com/roadmap "
              f"({A.ROADMAP_ACCESSED}).\nOne partner search at toy sizes, not a sieve. Unit-cost "
              "QRAM leaves the list (N x m bits) outside the machine.")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", default=OUT)
    ap.add_argument("--allow-dirty", action="store_true",
                    help="run from a dirty tree (the .meta.json records repo_dirty = true)")
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args(argv)
    command = "python -m quantum.m12_anb_partner_search " + " ".join(argv or sys.argv[1:])
    prov = provenance(command.strip())
    if prov["repo_dirty"] and not args.allow_dirty:
        print("refusing: the tree is dirty (commit first, or pass --allow-dirty)",
              file=sys.stderr)
        return 2
    os.makedirs(args.out_dir, exist_ok=True)

    rows = [search_row(d, b, model, log_n, budget)
            for budget in BUDGETS for d, b in PANELS for model in MODELS for log_n in LOG_NS]
    summary = roadmap_summary(rows)
    budget = budget_summary(rows)
    mlkem = m11_roadmap()

    out = args.out_dir
    _write(os.path.join(out, "m12_anb_searches.csv"), rows,
           "M12: one partner search of the part 1 circuit (M4's grid: d = 8, b = 5 and "
           "d = 64, b = 8, N = 2^3 to 2^40, M = 1) under five memory models, its logical "
           "counts, anb-estimator's physical estimate for the whole search, and the fit "
           "against each Alice & Bob roadmap generation; error budgets 1/3, 1e-2, 1e-3.",
           prov, "estimated (counts and physical), sourced (roadmap)")
    _write(os.path.join(out, "m12_anb_roadmap.csv"), summary,
           "M12 at error budget 1/3: for each panel, memory model and roadmap generation, "
           "the range of N whose partner search fits, the counts at the largest N, and why "
           "the next N does not fit (logical, physical, anb limit).",
           prov, "estimated fit against a sourced roadmap")
    _write(os.path.join(out, "m12_anb_budget.csv"), budget,
           "M12 sensitivity: largest N that fits each generation at error budgets 1/3, "
           "1e-2 and 1e-3.", prov, "estimated fit against a sourced roadmap")
    _write(os.path.join(out, "m12_anb_m11_roadmap.csv"), mlkem,
           "M11's headline rows (ML-KEM, AFS-MLKEM, Maul, FrodoKEM; NVSieve and GaussSieve; QRAM "
           "priced and unit cost) against the Alice & Bob roadmap: pre-layout logical "
           "qubits against each generation's logical count, and M11's per-iteration "
           "physical qubits (a lower bound) against its physical count. Unit-cost rows "
           "also get the anb status of one iteration with a unary QROM in place of the "
           "free QRAM (|C| - 1 more Toffolis, data CNOTs not added).",
           prov, "estimated (M11) against a sourced roadmap")
    if not args.no_plot:
        plot(rows, os.path.join(out, "m12_anb_roadmap.png"))

    print("M12, error budget 1/3: largest log2 N that fits (why the next N does not)")
    for d, b in PANELS:
        print(f"  d = {d}, b = {b}")
        for model in MODELS:
            cells = []
            for r in summary:
                if r["d"] == d and r["memory_model"] == model and r["generation"] in (
                        "Carbon", "Oxygen", "Neon"):
                    top = r["largest_log2_N_fitting"]
                    cells.append(f"{r['generation']} {('2^%s' % top) if top != '' else '-'}"
                                 f" ({r['stops_because']})")
            print(f"    {model:20s} " + "; ".join(cells))
    fits = sum(1 for r in mlkem if r["first_generation"] != "none")
    print(f"M11 headline rows fitting any generation: {fits} / {len(mlkem)}")
    unit = [r for r in mlkem if r["unary_qrom_anb_status"]]
    costed = sum(1 for r in unit if r["unary_qrom_anb_status"] == "ok")
    print(f"M11 unit-cost rows that anb can still cost with a unary QROM: {costed} / {len(unit)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

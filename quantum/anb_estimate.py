"""M10 - Alice & Bob cat-qubit resource estimate of the Grover tag search.

What is measured and what is estimated
--------------------------------------
* Measured inputs: ``m8_tag_resources.csv`` gives the logical width and the CX/Toffoli
  counts of one Grover iteration for every BKZ-20 tag-search circuit (d = 8 to 56);
  ``m9_tag_compare.csv`` gives the number of Grover iterations  k  for the non-trivial
  instances.  The logical counts handed to the estimator are
  ``(qubits, k * cx_per_iteration, k * iteration_toffoli)``.
* Estimated: the physical resources come from Alice & Bob's ``anb-estimator``
  (cat qubits + repetition code, arXiv:2302.06639 and arXiv:2311.05801).  The model
  expects pre-layout logical counts ``(qubits, cx, ccx)`` and ignores one-qubit gates.
* Sourced: the roadmap generations (year, logical/physical qubits, clock, LER, QEC code)
  are copied from https://alice-bob.com/roadmap/ (accessed 2026-12-02).

Clifford gates
--------------
The estimator's cost table supports ``x, y, z, h, s, sadj`` (free), ``cx/cy/cz`` (1 CX),
``swap`` (3 CX) and ``ccx`` (1 CCX); the tag circuit uses only ``{x, z, h, cx, ccx}``
(plus measurements, which the model counts as free).  So the circuit is *compatible*
with the estimator's gate set.  The model nevertheless prices every one-qubit gate at
zero.  We therefore also compute a conservative variant that prices each one-qubit gate
as one CX (``oneq_as_cx``); on the measured instances this changes the physical-qubit
count by under 0.2 % and the runtime by at most 22 % (usually a few percent), and on the
ML-KEM extrapolation by about 6 % of the runtime (physical qubits unchanged).
``gate_compatibility`` checks the gate set and the one-qubit count against a built
circuit.

The ML-KEM level is an extrapolation, not a measured circuit: the per-iteration counts
at beta = 406, 624 and 874 are polynomial fits through the measured d <= 56 circuits
(the same fits used by M9), and the number of iterations comes from
``m9_mlkem_extrapolation.csv``.  The full search needs more Toffoli gates than fit in a
64-bit integer, which is what the estimator stores, so the per-iteration estimate is a
lower bound on the width of any machine that could run it.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import math
import os
import statistics
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "results", "quantum")
M8 = os.path.join(OUT, "m8_tag_resources.csv")
M9 = os.path.join(OUT, "m9_tag_compare.csv")
M9_MLKEM = os.path.join(OUT, "m9_mlkem_extrapolation.csv")
ENUM_INSTANCES = os.path.join(OUT, "enum_instances.json")

ROADMAP_URL = "https://alice-bob.com/roadmap/"
ROADMAP_ACCESSED = "2026-12-02"

# The gate set the anb estimator knows about (README, "Supported gates and their costs");
# measurements are free.  The tag circuit uses a subset of this.
SUPPORTED_GATES = frozenset({
    "x", "y", "z", "h", "s", "sadj", "cx", "cy", "cz", "swap", "ccx",
    "m", "mresetz", "reset", "measure",
})


@dataclass(frozen=True)
class Generation:
    """One Alice & Bob roadmap generation (sourced)."""

    name: str
    year: int
    system: str
    physical_qubits: int
    logical_qubits: Optional[int]
    clock_us: Optional[float]
    ler: Optional[float]
    qec: str
    note: str = ""


# https://alice-bob.com/roadmap/ (accessed 2026-12-02).  Helium has no usable logical
# qubit count yet ("prototype"), so it can never host a tag-search circuit; Lithium is
# in the roadmap summary only, without clock/LER detail.
ROADMAP: Tuple[Generation, ...] = (
    Generation("Helium", 2026, "AB 12", 18, None, 1.3, None, "repetition",
               "error-correction prototype"),
    Generation("Lithium", 2027, "AB 48", 48, 4, None, None, "repetition"),
    Generation("Beryllium", 2028, "AB 400", 400, 6, 5.0, 1e-5, "repetition",
               "universal QC"),
    Generation("Carbon", 2030, "AB 400-X", 3600, 200, 10.0, 1e-7, "ldpc + repetition",
               "utility scale"),
    Generation("Oxygen", 2032, "AB 1600", 40000, 1024, 40.0, 1e-12, "ldpc + elevator",
               "crypto-relevant"),
    Generation("Neon", 2034, "AB 1600-X", 89600, 2048, 50.0, 1e-16, "ldpc + elevator",
               "science frontier"),
)
MAX_LOGICAL = max(g.logical_qubits for g in ROADMAP if g.logical_qubits is not None)
MAX_PHYSICAL = max(g.physical_qubits for g in ROADMAP)


@dataclass(frozen=True)
class Instance:
    """One non-trivial tag-search instance with its measured counts."""

    key: str
    d: int
    seed: int
    coins: int
    logical_qubits: int
    iterations: int
    cx_per_iteration: int
    ccx_per_iteration: int
    x_per_iteration: int

    @property
    def oneq_per_iteration(self) -> int:
        """One-qubit gates per Grover iteration after state preparation.

        Oracle X gates (measured) + diffusion X (2n) + diffusion H (2n + 2) + the
        oracle's Z on the flag (1).  The initial H layer (n) is added once by
        :meth:`oneq_total`, not once per iteration.
        """
        return self.x_per_iteration + 4 * self.coins + 3

    @property
    def oneq_total(self) -> int:
        return self.iterations * self.oneq_per_iteration + self.coins

    def counts(self, oneq_as_cx: bool = False) -> Tuple[int, int, int]:
        """Pre-layout (qubits, cx, ccx) for the whole Grover search.

        ``oneq_as_cx`` is the conservative Clifford sensitivity: every one-qubit gate
        is priced as one CX, which the estimator already knows how to cost.
        """
        cx = self.iterations * self.cx_per_iteration
        if oneq_as_cx:
            cx += self.oneq_total
        return self.logical_qubits, cx, self.iterations * self.ccx_per_iteration


# --------------------------------------------------------------------------- inputs
def _read_csv(path: str) -> List[Dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _int(row: Dict[str, str], key: str) -> int:
    value = row[key]
    return int(float(value)) if value not in ("", None) else 0


def load_instances() -> List[Instance]:
    """Join M8 (measured circuit counts) with M9 (Grover iterations).

    M9 uses the same BKZ-20 instances as M8, but only the non-trivial ones need a
    Grover search: on the other lattices a basis vector already meets the bound.
    """
    m8 = {r["key"]: r for r in _read_csv(M8)}
    out: List[Instance] = []
    for r in _read_csv(M9):
        if r["beta"] != "20" or r["nontrivial"] != "True":
            continue
        a = m8.get(r["key"])
        if a is None:
            continue
        iterations = _int(r, "grover_iterations_known_P")
        if iterations <= 0:
            continue
        out.append(Instance(
            key=r["key"], d=int(r["d"]), seed=int(r["seed"]),
            coins=_int(a, "coins"), logical_qubits=_int(a, "qubits"),
            iterations=iterations,
            cx_per_iteration=_int(a, "cx"),
            ccx_per_iteration=_int(a, "iteration_toffoli"),
            x_per_iteration=_int(a, "x"),
        ))
    out.sort(key=lambda x: (x.d, x.seed))
    return out


def instance_from_key(key: str, iterations: int = 1) -> Instance:
    m8 = {r["key"]: r for r in _read_csv(M8)}
    a = m8[key]
    return Instance(
        key=key, d=int(a["d"]), seed=int(a["seed"]),
        coins=_int(a, "coins"), logical_qubits=_int(a, "qubits"),
        iterations=iterations,
        cx_per_iteration=_int(a, "cx"),
        ccx_per_iteration=_int(a, "iteration_toffoli"),
        x_per_iteration=_int(a, "x"),
    )


# --------------------------------------------------------------------------- anb model
def _anb():
    try:
        from anb_estimator import LogicalCounts, estimate_logical_counts
    except ImportError as exc:  # pragma: no cover - the message is the useful part
        raise RuntimeError(
            "anb-estimator is not installed.  Use a Python 3.11 environment and\n"
            "    python -m pip install -r quantum/requirements-anb.txt\n"
            "or read the committed results in results/quantum/m10_anb_*.csv."
        ) from exc
    return LogicalCounts, estimate_logical_counts


def estimator_version() -> str:
    try:
        return importlib.metadata.version("anb-estimator")
    except importlib.metadata.PackageNotFoundError:  # pragma: no cover
        return "unknown"


def estimate(counts: Tuple[int, int, int], error_total: float = 1.0 / 3.0,
             max_physical_qubits: Optional[int] = None) -> Dict[str, Any]:
    """Run the anb estimator on pre-layout logical counts."""
    LogicalCounts, fn = _anb()
    result = fn(LogicalCounts(*counts), frontier=False, error_total=error_total,
                max_physical_qubits=max_physical_qubits)
    e = result.estimates
    return {
        "logical_qubits": int(counts[0]),
        "cx": int(counts[1]),
        "ccx": int(counts[2]),
        "physical_qubits": int(e.physical_qubits),
        "runtime_seconds": float(e.runtime_seconds),
        "runtime_hours": float(e.runtime_hours),
        "total_error": float(e.total_error),
        "code_distance": int(e.code_distance),
        "code_alpha2": float(e.code_alpha2),
        "factories": int(e.factories),
        "factories_distance": int(e.factories_distance),
        "factories_alpha2": float(e.factories_alpha2),
        "factory_fraction": float(e.factory_fraction),
    }


def fit_generations(instance: Instance, error_total: float = 1.0 / 3.0
                    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Estimate one instance and test it against every roadmap generation."""
    base = estimate(instance.counts(), error_total)
    fits: List[Dict[str, Any]] = []
    for g in ROADMAP:
        logical_ok = g.logical_qubits is not None and instance.logical_qubits <= g.logical_qubits
        entry: Dict[str, Any] = {
            "generation": g.name, "year": g.year, "system": g.system,
            "physical_qubits": g.physical_qubits, "logical_qubits": g.logical_qubits,
            "fits": False, "reason": "", "estimate": None,
            "logical_shortfall": max(0, instance.logical_qubits - (g.logical_qubits or 0)),
            "physical_shortfall": max(0, base["physical_qubits"] - g.physical_qubits),
        }
        if not logical_ok:
            entry["reason"] = "logical"
            fits.append(entry)
            continue
        try:
            entry["estimate"] = estimate(instance.counts(), error_total, g.physical_qubits)
            entry["fits"] = True
        except ValueError as exc:
            entry["reason"] = "physical"
            entry["detail"] = str(exc)
        fits.append(entry)
    first = next((f for f in fits if f["fits"]), None)
    return base, fits, first


def instance_row(instance: Instance, error_total: float = 1.0 / 3.0) -> Dict[str, Any]:
    base, fits, first = fit_generations(instance, error_total)
    conservative = estimate(instance.counts(oneq_as_cx=True), error_total)
    row: Dict[str, Any] = {
        "key": instance.key,
        "d": instance.d,
        "seed": instance.seed,
        "coins": instance.coins,
        "grover_iterations": instance.iterations,
        "logical_qubits": instance.logical_qubits,
        "cx_total": instance.counts()[1],
        "ccx_total": instance.counts()[2],
        "oneq_total": instance.oneq_total,
        "cx_total_oneq_as_cx": instance.counts(oneq_as_cx=True)[1],
        "physical_qubits": base["physical_qubits"],
        "runtime_hours": base["runtime_hours"],
        "code_distance": base["code_distance"],
        "code_alpha2": base["code_alpha2"],
        "factories": base["factories"],
        "total_error": base["total_error"],
        "physical_qubits_oneq_as_cx": conservative["physical_qubits"],
        "runtime_hours_oneq_as_cx": conservative["runtime_hours"],
        "first_generation": first["generation"] if first else "none",
        "first_year": first["year"] if first else "",
        "neon_logical_shortfall": max(0, instance.logical_qubits - MAX_LOGICAL),
        "neon_physical_shortfall": max(0, base["physical_qubits"] - MAX_PHYSICAL),
        "input_label": "measured",
        "estimate_label": "estimated",
        "roadmap_label": "sourced",
    }
    for f in fits:
        row["fits_" + f["generation"].lower()] = f["fits"]
    return row


# --------------------------------------------------------------------------- summaries
def roadmap_summary(instances: Sequence[Instance], rows: Sequence[Dict[str, Any]]
                    ) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for g in ROADMAP:
        key = "fits_" + g.name.lower()
        fitting = [r for r in rows if r[key]]
        ds = [r["d"] for r in fitting]
        out.append({
            "generation": g.name, "year": g.year, "system": g.system,
            "physical_qubits": g.physical_qubits, "logical_qubits": g.logical_qubits,
            "clock_us": g.clock_us, "ler": g.ler, "qec": g.qec,
            "instances_fitting": len(fitting), "instances_total": len(instances),
            "smallest_d_fitting": min(ds) if ds else "",
            "largest_d_fitting": max(ds) if ds else "",
            "instance_keys": " ".join(r["key"] for r in fitting),
            "label": "sourced roadmap + estimated fit",
            "source": ROADMAP_URL,
        })
    return out


def by_dimension(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    groups: Dict[int, List[Dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault(r["d"], []).append(r)
    out: List[Dict[str, Any]] = []
    for d in sorted(groups):
        rs = groups[d]
        firsts = {r["first_generation"] for r in rs}
        out.append({
            "d": d,
            "instances": len(rs),
            "median_logical_qubits": statistics.median(r["logical_qubits"] for r in rs),
            "median_physical_qubits": statistics.median(r["physical_qubits"] for r in rs),
            "median_runtime_hours": round(statistics.median(r["runtime_hours"] for r in rs), 4),
            "median_code_distance": statistics.median(r["code_distance"] for r in rs),
            "median_code_alpha2": statistics.median(r["code_alpha2"] for r in rs),
            "first_generation": firsts.pop() if len(firsts) == 1 else "mixed",
            "label": "estimated",
        })
    return out


def budget_sensitivity(instances: Sequence[Instance],
                       budgets: Sequence[float]) -> List[Dict[str, Any]]:
    """How the roadmap fit depends on the estimator's error budget."""
    out: List[Dict[str, Any]] = []
    for error_total in budgets:
        for g in ROADMAP:
            fitting: List[str] = []
            for inst in instances:
                if g.logical_qubits is None or inst.logical_qubits > g.logical_qubits:
                    continue
                try:
                    estimate(inst.counts(), error_total, g.physical_qubits)
                except ValueError:
                    continue
                fitting.append(inst.key)
            out.append({
                "error_total": error_total,
                "generation": g.name,
                "year": g.year,
                "instances_fitting": len(fitting),
                "instances_total": len(instances),
                "smallest_d_fitting": min((inst.d for inst in instances if inst.key in fitting),
                                          default=""),
                "largest_d_fitting": max((inst.d for inst in instances if inst.key in fitting),
                                         default=""),
                "instance_keys": " ".join(fitting),
                "label": "estimated",
            })
    return out


# --------------------------------------------------------------------------- ML-KEM
def _polyval(coeffs: Sequence[float], x: float) -> float:
    return sum(c * x ** (len(coeffs) - 1 - i) for i, c in enumerate(coeffs))


def _fit_medians() -> Dict[str, Any]:
    """Polynomial fits through the measured medians of the M8 circuits.

    ``qubits`` is linear in d; ``cx`` and Toffoli counts are quadratic (the O(d^2)
    centre additions dominate).  The same shape as M9's Level-3 extrapolation.
    """
    import numpy as np

    rows = _read_csv(M8)
    ds = sorted({int(r["d"]) for r in rows})
    med = {
        name: np.array([statistics.median(float(r[name]) for r in rows if int(r["d"]) == d)
                        for d in ds])
        for name in ("qubits", "cx", "iteration_toffoli")
    }
    specs = {"qubits": ("qubits", 1), "cx": ("cx", 2),
             "ccx": ("iteration_toffoli", 2)}
    fits: Dict[str, Any] = {}
    for name, (column, degree) in specs.items():
        coeffs = np.polyfit(ds, med[column], degree)
        predicted = np.polyval(coeffs, ds)
        relative = float(np.max(np.abs(predicted - med[column]) / med[column]))
        fits[name] = {"coefficients": [float(c) for c in coeffs], "degree": degree,
                      "max_relative_residual_on_measured_d": round(relative, 4)}
    return {"d": ds, "medians": {k: [float(x) for x in v] for k, v in med.items()},
            "fits": fits}


def mlkem_rows(error_total: float = 1.0 / 3.0
               ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Per-iteration anb estimate at ML-KEM block sizes, from M9's extrapolation.

    The one-qubit count at d = 406..874 is not extrapolated from a poor fit: we use the
    largest measured one-qubit / CX ratio (about 7 % at d = 28) as a conservative
    surcharge on CX.  The estimator prices one-qubit gates at zero, so this is the
    ``oneq_as_cx`` sensitivity.
    """
    fits = _fit_medians()
    f = fits["fits"]
    instances = load_instances()
    oneq_ratio = max(i.oneq_total / (i.iterations * i.cx_per_iteration)
                     for i in instances)
    fits["oneq_ratio_max_measured"] = round(oneq_ratio, 4)
    out: List[Dict[str, Any]] = []
    for r in _read_csv(M9_MLKEM):
        beta = int(r["beta"])
        q = int(round(_polyval(f["qubits"]["coefficients"], beta)))
        cx = int(round(_polyval(f["cx"]["coefficients"], beta)))
        ccx = int(round(_polyval(f["ccx"]["coefficients"], beta)))
        oneq = math.ceil(oneq_ratio * cx)
        per = estimate((q, cx, ccx), error_total)
        cons = estimate((q, cx + oneq, ccx), error_total)

        log2_it = (float(r["log2_quantum_tag_toffoli_no_depth_limit"])
                   - float(r["log2_iteration_toffoli"]))
        log2_it96 = (float(r["log2_quantum_tag_toffoli_maxdepth_2^96"])
                     - float(r["log2_iteration_toffoli"]))
        # years = per-iteration hours * 2^log2_iterations / 8760; do it in logs
        log10_years = (math.log10(per["runtime_hours"])
                       + log2_it * math.log10(2) - math.log10(8760))
        log10_years96 = (math.log10(per["runtime_hours"])
                         + log2_it96 * math.log10(2) - math.log10(8760))
        log2_total_ccx = math.log2(ccx) + log2_it
        log2_total_cx = math.log2(cx) + log2_it

        out.append({
            "variant": r["variant"],
            "beta": beta,
            "enumeration_fit": r["enumeration_fit"],
            "log2_iterations_no_depth": round(log2_it, 1),
            "log2_iterations_maxdepth_2^96": round(log2_it96, 1),
            "logical_qubits": q,
            "cx_per_iteration": cx,
            "ccx_per_iteration": ccx,
            "oneq_per_iteration": oneq,
            "physical_qubits": per["physical_qubits"],
            "runtime_hours_per_iteration": round(per["runtime_hours"], 4),
            "code_distance": per["code_distance"],
            "code_alpha2": per["code_alpha2"],
            "factories": per["factories"],
            "total_error": per["total_error"],
            "physical_qubits_oneq_as_cx": cons["physical_qubits"],
            "runtime_hours_oneq_as_cx": round(cons["runtime_hours"], 4),
            "log10_years_no_depth": round(log10_years, 1),
            "log10_years_maxdepth_2^96": round(log10_years96, 1),
            "log2_total_ccx": round(log2_total_ccx, 1),
            "log2_total_cx": round(log2_total_cx, 1),
            "full_counts_fit_u64": log2_total_ccx <= 64 and log2_total_cx <= 64,
            "fits_neon_logical": q <= MAX_LOGICAL,
            "fits_neon_physical": per["physical_qubits"] <= MAX_PHYSICAL,
            "neon_logical_ratio": round(q / MAX_LOGICAL, 1),
            "neon_physical_ratio": round(per["physical_qubits"] / MAX_PHYSICAL, 1),
            "earliest_generation": "none",
            "physical_qubits_is_lower_bound": True,
            "label": "estimated (extrapolation; anb model)",
        })
    return out, fits


# --------------------------------------------------------------------------- gate check
def gate_compatibility(key: str = "d8_s0_b20") -> Dict[str, Any]:
    """Build one tag circuit and check it against the estimator's gate set.

    Requires Qiskit (the repository's ``qpython`` environment).  The one-qubit count is
    compared with the closed form used in :class:`Instance`.
    """
    import numpy as np

    from .tag_oracle import grover_circuit
    from .tags import make_instance

    with open(ENUM_INSTANCES, encoding="utf-8") as f:
        db = json.load(f)
    e = next((row for row in db if row["key"] == key), None)
    if e is None:
        raise KeyError(f"no instance {key!r} in {ENUM_INSTANCES}")
    inst = make_instance(np.array(e["basis"]), e["R2"])
    qc, _ = grover_circuit(inst, 1)
    ops = {name: int(n) for name, n in qc.count_ops().items()}
    instance = instance_from_key(key, iterations=1)
    oneq_names = ("x", "y", "z", "h", "s", "sadj")
    oneq_actual = sum(ops.get(name, 0) for name in oneq_names)
    twoq = ops.get("cx", 0) + ops.get("ccx", 0)
    unsupported = sorted(set(ops) - SUPPORTED_GATES)
    return {
        "key": key,
        "qubits": qc.num_qubits,
        "ops": ops,
        "supported_gates": sorted(set(ops) & SUPPORTED_GATES),
        "unsupported_gates": unsupported,
        "compatible": not unsupported,
        "oneq_actual": oneq_actual,
        "oneq_formula": instance.oneq_total,
        "oneq_matches_formula": oneq_actual == instance.oneq_total,
        "twoq_actual": twoq,
        "oneq_over_twoq": round(oneq_actual / twoq, 4) if twoq else None,
        "label": "measured",
        "note": ("anb-estimator prices one-qubit gates at zero; this check shows that "
                 "the circuit uses only supported gates and how large the free part is"),
    }


# --------------------------------------------------------------------------- figure
def plot(dimension_rows: Sequence[Dict[str, Any]], mlkem: Sequence[Dict[str, Any]],
         path: str, error_total: float = 1.0 / 3.0) -> Optional[str]:
    try:
        from .plotstyle import SERIES, note, plt
    except Exception:  # pragma: no cover - matplotlib optional
        return None

    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11, 4.4))
    toy_d = [r["d"] for r in dimension_rows]
    ax.plot(toy_d, [r["median_physical_qubits"] for r in dimension_rows], "o-",
            color=SERIES[0], ms=5, label="tag search, measured circuits")
    bx.plot(toy_d, [r["median_logical_qubits"] for r in dimension_rows], "o-",
            color=SERIES[0], ms=5, label="tag search, measured circuits")
    ml = [r for r in mlkem if r["enumeration_fit"] == "ABLR21"]
    ax.plot([r["beta"] for r in ml], [r["physical_qubits"] for r in ml], "D",
            color=SERIES[1], ms=6, label="ML-KEM, one iteration (extrapolated)")
    bx.plot([r["beta"] for r in ml], [r["logical_qubits"] for r in ml], "D",
            color=SERIES[1], ms=6, label="ML-KEM, one iteration (extrapolated)")

    for g in ROADMAP:
        if g.physical_qubits:
            ax.axhline(g.physical_qubits, color=SERIES[3], lw=1, ls="--")
            ax.text(1050, g.physical_qubits * 1.06, f"{g.name} {g.year} · {g.physical_qubits:,}",
                    fontsize=7, color=SERIES[3], ha="right")
        if g.logical_qubits:
            bx.axhline(g.logical_qubits, color=SERIES[3], lw=1, ls="--")
            bx.text(1050, g.logical_qubits * 1.06, f"{g.name} {g.year} · {g.logical_qubits:,}",
                    fontsize=7, color=SERIES[3], ha="right")

    for a, title, ylabel in ((ax, "Physical qubits", "physical qubits"),
                             (bx, "Logical qubits", "logical qubits")):
        a.set_xscale("log")
        a.set_yscale("log")
        a.set_xlim(20, 1100)
        a.set_xlabel("lattice dimension d / ML-KEM block size beta")
        a.set_ylabel(ylabel)
        a.set_title(title)
        a.legend(fontsize=7, loc="upper left")
    note(fig, "Measured M8/M9 gate counts; anb-estimator 0.4.0 estimates (cat qubits + repetition code, "
              "error total %.2f); roadmap lines sourced from alice-bob.com/roadmap (2026-12-02).\n"
              "ML-KEM points are per-iteration lower bounds from M9's extrapolation, not built circuits."
              % error_total)
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path

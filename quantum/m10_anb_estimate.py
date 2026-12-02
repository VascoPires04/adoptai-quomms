"""M10 - Alice & Bob roadmap estimate of the Grover tag search.

Run from the repository root, in an environment with ``anb-estimator`` installed
(see ``quantum/requirements-anb.txt``)::

    python -m quantum.m10_anb_estimate

The script reads the measured M8/M9 counts, estimates the physical resources with the
Alice & Bob cat-qubit model, and writes:

  results/quantum/m10_anb_instances.csv   one row per non-trivial instance
  results/quantum/m10_anb_roadmap.csv     one row per roadmap generation
  results/quantum/m10_anb_by_dimension.csv
  results/quantum/m10_anb_budget.csv      fit vs the estimator's error budget
  results/quantum/m10_anb_mlkem.csv       per-iteration extrapolation to ML-KEM sizes
  results/quantum/m10_anb_summary.json    provenance, assumptions and the headline
  results/quantum/m10_anb_roadmap.png     physical/logical qubits against the roadmap

Add ``--check-gates`` in the repository's ``qpython`` environment to build a d = 8
circuit and check its gate set and one-qubit count against the estimator's assumptions.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import date
from typing import Any, Dict, List, Optional, Sequence

from .anb_estimate import (
    M8,
    M9,
    M9_MLKEM,
    MAX_LOGICAL,
    MAX_PHYSICAL,
    OUT,
    REPO,
    ROADMAP,
    ROADMAP_ACCESSED,
    ROADMAP_URL,
    by_dimension,
    budget_sensitivity,
    estimator_version,
    gate_compatibility,
    instance_row,
    load_instances,
    mlkem_rows,
    plot,
    roadmap_summary,
    sha256,
)


def _write_csv(path: str, rows: Sequence[Dict[str, Any]]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _headline(instances, summary, mlkem) -> Dict[str, Any]:
    any_fit = next((g for g in summary if g["instances_fitting"]), None)
    ablr = [r for r in mlkem if r["enumeration_fit"] == "ABLR21"]
    return {
        "measured_instances": len(instances),
        "measured_d_range": [min(i.d for i in instances), max(i.d for i in instances)],
        "generations_with_any_fit": {g["generation"]: g["instances_fitting"] for g in summary},
        "first_generation_with_any_fit": any_fit["generation"] if any_fit else None,
        "first_year_with_any_fit": any_fit["year"] if any_fit else None,
        "mlkem_ablr21_min_logical_ratio_vs_neon": min(r["neon_logical_ratio"] for r in ablr),
        "mlkem_ablr21_min_physical_ratio_vs_neon": min(r["neon_physical_ratio"] for r in ablr),
        "mlkem_ablr21_min_log10_years_no_depth": min(r["log10_years_no_depth"] for r in ablr),
        "tag_search_fits_roadmap": any_fit is not None,
        "mlkem_fits_roadmap": any(r["fits_neon_logical"] and r["fits_neon_physical"] for r in mlkem),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--error-total", type=float, default=1.0 / 3.0,
                        help="anb error budget (default: 1/3, the estimator default)")
    parser.add_argument("--out-dir", default=OUT, help="output directory")
    parser.add_argument("--check-gates", action="store_true",
                        help="build a d = 8 circuit and check its gate set (needs Qiskit)")
    parser.add_argument("--no-plot", action="store_true", help="do not write the PNG")
    args = parser.parse_args(argv)

    if not 0 < args.error_total <= 1:
        parser.error("--error-total must be in (0, 1]")

    os.makedirs(args.out_dir, exist_ok=True)
    try:
        instances = load_instances()
    except FileNotFoundError as exc:
        print(f"error: missing measured input: {exc}", file=sys.stderr)
        return 2
    if not instances:
        print("error: no non-trivial BKZ-20 instances in the measured inputs", file=sys.stderr)
        return 2

    try:
        rows = [instance_row(i, args.error_total) for i in instances]
        summary = roadmap_summary(instances, rows)
        by_dim = by_dimension(rows)
        budgets = budget_sensitivity(instances, [1.0 / 3.0, 0.1, 0.01, 0.001])
        mlkem, fits = mlkem_rows(args.error_total)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    gate = None
    if args.check_gates:
        try:
            gate = gate_compatibility()
        except ImportError as exc:
            print(f"warning: --check-gates needs Qiskit: {exc}", file=sys.stderr)

    paths = {
        "instances": os.path.join(args.out_dir, "m10_anb_instances.csv"),
        "roadmap": os.path.join(args.out_dir, "m10_anb_roadmap.csv"),
        "by_dimension": os.path.join(args.out_dir, "m10_anb_by_dimension.csv"),
        "budget": os.path.join(args.out_dir, "m10_anb_budget.csv"),
        "mlkem": os.path.join(args.out_dir, "m10_anb_mlkem.csv"),
        "summary": os.path.join(args.out_dir, "m10_anb_summary.json"),
        "figure": os.path.join(args.out_dir, "m10_anb_roadmap.png"),
    }
    _write_csv(paths["instances"], rows)
    _write_csv(paths["roadmap"], summary)
    _write_csv(paths["by_dimension"], by_dim)
    _write_csv(paths["budget"], budgets)
    _write_csv(paths["mlkem"], mlkem)

    headline = _headline(instances, summary, mlkem)
    document = {
        "experiment": "M10",
        "title": "Alice & Bob cat-qubit resource estimate of the Grover tag search",
        "generated": date.today().isoformat(),
        "estimator": {
            "package": "anb-estimator",
            "version": estimator_version(),
            "error_total": args.error_total,
            "model": "cat qubits + repetition code, magic-state factories",
            "papers": ["arXiv:2302.06639", "arXiv:2311.05801"],
            "assumption": ("pre-layout logical counts (qubits, cx, ccx); one-qubit gates "
                           "are free; the tag circuit uses only x, z, h, cx and ccx, all in "
                           "the estimator's supported set; the oneq_as_cx columns price "
                           "every one-qubit gate as a CX (largest measured ratio at ML-KEM)"),
            "logical_qubits_note": ("compared before the anb layout overhead; routing "
                                    "patches are included in the physical estimate"),
        },
        "roadmap": {
            "source": ROADMAP_URL, "accessed": ROADMAP_ACCESSED,
            "generations": [
                {"name": g.name, "year": g.year, "system": g.system,
                 "physical_qubits": g.physical_qubits, "logical_qubits": g.logical_qubits,
                 "clock_us": g.clock_us, "ler": g.ler, "qec": g.qec, "note": g.note}
                for g in ROADMAP
            ],
        },
        "inputs": {
            "m8": {"path": os.path.relpath(M8, REPO), "sha256": sha256(M8)},
            "m9": {"path": os.path.relpath(M9, REPO), "sha256": sha256(M9)},
            "m9_mlkem": {"path": os.path.relpath(M9_MLKEM, REPO),
                         "sha256": sha256(M9_MLKEM)},
        },
        "toy": {"instances": len(instances), "rows": rows, "roadmap": summary,
                "by_dimension": by_dim},
        "budget_sensitivity": budgets,
        "mlkem": {"extrapolation_fits": fits, "rows": mlkem},
        "gate_compatibility": gate,
        "headline": headline,
    }
    with open(paths["summary"], "w", encoding="utf-8") as f:
        json.dump(document, f, indent=1, sort_keys=False)
        f.write("\n")

    figure = None
    if not args.no_plot:
        figure = plot(by_dim, mlkem, paths["figure"], args.error_total)

    # ---------------------------------------------------------------- terminal summary
    print(f"M10: Alice & Bob roadmap estimate of the Grover tag search")
    print(f"  anb-estimator {estimator_version()} · error total {args.error_total:.3f} · "
          f"{len(instances)} measured non-trivial instances "
          f"(d = {min(i.d for i in instances)}..{max(i.d for i in instances)})")
    print()
    print("  roadmap generation      year   instances fitting")
    for g in summary:
        print(f"  {g['generation']:<22} {g['year']}   {g['instances_fitting']:>2} / "
              f"{g['instances_total']}")
    print()
    if headline["first_generation_with_any_fit"]:
        print(f"  first generation with any fit: {headline['first_generation_with_any_fit']} "
              f"({headline['first_year_with_any_fit']})")
    else:
        print("  no roadmap generation fits the measured tag search")
    ablr = [r for r in mlkem if r["enumeration_fit"] == "ABLR21"]
    print("  ML-KEM extrapolation (one iteration, most optimistic enumeration fit):")
    for r in ablr:
        print(f"    {r['variant']}: {r['logical_qubits']:,} logical, "
              f"{r['physical_qubits']:,} physical, "
              f"1e{r['log10_years_no_depth']} years for the full search")
    print()
    print(f"  wrote {os.path.relpath(paths['instances'])}")
    print(f"        {os.path.relpath(paths['roadmap'])}")
    print(f"        {os.path.relpath(paths['by_dimension'])}")
    print(f"        {os.path.relpath(paths['budget'])}")
    print(f"        {os.path.relpath(paths['mlkem'])}")
    print(f"        {os.path.relpath(paths['summary'])}")
    if figure:
        print(f"        {os.path.relpath(figure)}")
    if gate:
        print(f"  gate check: {gate['key']} uses {gate['supported_gates']}; "
              f"unsupported={gate['unsupported_gates']}; "
              f"one-qubit / two-qubit = {gate['oneq_over_twoq']:.2%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

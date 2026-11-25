"""Part A of module 3: Chailloux-Loyer quantum gain ceiling per ML-KEM level.

Ceiling under the CL model and the algorithms in CL, not a bound against
future algorithms (see results/quantum_band_limits.md).

Run from the repo root:
    python -m quantum.model.ceiling_cl
Writes results/quantum_ceiling_cl.csv. Pure stdlib (math, csv, pathlib).

Derivation (our derivation; CL give exponents only, no bits per level)
-------------------------------------------------------------------------
1. BKZ block size beta per level and attack: security-estimates @ 75c2694
   (results/core_svp_mlkem.csv, classical Core-SVP rows). estimated.
2. Sieving dimension d = beta - d4f(beta), with two band edges:
   d4f = 0 (assumed) and d4f = Ducas18 via lattice-estimator (estimated).
3. One SVP call in dimension d costs, up to 2^{o(d)}:
     classical sieve       T_c = 2^{0.2925 d}     (CL p.13, Fig 5 M'=0)
     quantum walk sieve    T_q = 2^{tau_{M'} d}   (CL Thm 6 / Fig 5 p.25)
4. Bits gained by the quantum attacker on that SVP call:
     Delta = log2 T_c - log2 T_q = (0.2925 - tau_{M'}) d.
   Logical cost, asymptotic, o(d) terms dropped, QRAM access at unit cost
   (CL Sec 2.2 p.5), no error correction. A ceiling under the CL model,
   not a cost. CSV column: delta_ceiling_bits.
5. Resources of the walk at that point (CL Thm 6):
     log2 QRAM size        = gamma_{M'} d = M' d
     log2 quantum memory   = mu_{M'} d
   (poly(d) factors dropped.)
6. Extra row, CL Cor 1 p.3: QRAM access to r registers costs r^{1/3}, so
     T_q = 2^{0.2570 d} (2^{0.0767 d})^{1/3} = 2^{0.2826 d},
     Delta = (0.2925 - 0.2826) d.
   M' and mu of this row are derived: taken from Thm 1, supported by the
   proof, not stated in the paper (constants.CL_COR1_DERIVED_NOTE).

Scope: one SVP call, not the whole BKZ loop (number of calls and
progressive overhead cancel in Delta only if they are the same in both
worlds; this is an assumption, not shown by CL).
"""
import csv
import sys
from pathlib import Path

from . import constants as C
from .d4f import d4f as d4f_of, sieve_dim

REPO = Path(__file__).resolve().parents[2]
CORE_SVP_CSV = REPO / "results" / "core_svp_mlkem.csv"
OUT_CSV = REPO / "results" / "quantum_ceiling_cl.csv"

COLUMNS = [
    "level", "param_set", "attack", "beta", "d4f_edge", "d4f", "d",
    "M_prime", "tau", "mu", "log2_qram", "log2_qmem", "delta_ceiling_bits",
    "cost_kind", "qram_model", "label", "inputs", "source",
]

# Classical Core-SVP rows in core_svp_mlkem.csv start with this string.
_CLASSICAL_PREFIX = "Core-SVP 0.292*beta"


def load_betas(path: Path = CORE_SVP_CSV):
    """Return [{level, param_set, attack, beta, tool_commit}] from the
    classical-cost-model rows, one per (level, attack).

    Raises if a (level, attack) has two different block sizes or if a
    classical row is missing.
    """
    seen = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if not r["cost_model"].startswith(_CLASSICAL_PREFIX):
                continue
            key = (int(r["level"]), r["attack"])
            rec = {
                "level": key[0],
                "param_set": r["param_set"],
                "attack": r["attack"],
                "beta": int(r["block_size"]),
                "tool_commit": r["tool_commit"],
            }
            if key in seen and seen[key]["beta"] != rec["beta"]:
                raise ValueError(f"conflicting beta for {key}: {seen[key]['beta']} vs {rec['beta']}")
            seen[key] = rec
    if not seen:
        raise ValueError(f"no classical Core-SVP rows in {path}")
    return [seen[k] for k in sorted(seen)]


def load_core_svp_bits(path: Path = CORE_SVP_CSV):
    """{(level, attack): (classical_bits, quantum_bits)} from the CSV.
    Used by the tests to compare Delta with the security-estimates gap."""
    out = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            key = (int(r["level"]), r["attack"])
            cm = r["cost_model"]
            if cm.startswith("Core-SVP 0.292*beta"):
                out.setdefault(key, {})["classical"] = int(r["bits"])
            elif cm.startswith("Core-SVP 0.265*beta"):
                out.setdefault(key, {})["quantum"] = int(r["bits"])
    return {k: (v["classical"], v["quantum"]) for k, v in out.items()}


def _points():
    """(M', tau, mu, qram_model, source) for every tau point in the sweep."""
    pts = [
        (m, tau, mu, C.CL_QRAM_MODEL_UNIT,
         f"{C.CL_FIG5_SOURCE}" + (f" ({cmt})" if cmt else ""))
        for (m, tau, mu, cmt) in C.CL_FIG5
    ]
    pts.append((C.CL_COR1["M_prime"], C.CL_COR1["tau"], C.CL_COR1["mu"],
                C.CL_QRAM_MODEL_COR1, C.CL_COR1_SOURCE))
    return pts


def bits_gained(tau: float, d: float, classical_exp: float = C.CLASSICAL_SIEVE_EXP) -> float:
    """Delta = (classical_exp - tau) * d. Logical, asymptotic, o(d) dropped."""
    return (classical_exp - tau) * d


def build_rows(betas=None):
    """All Part A rows as dicts (unrounded floats)."""
    if betas is None:
        betas = load_betas()
    le7 = C.LATTICE_ESTIMATOR_COMMIT[:7]
    rows = []
    for b in betas:
        se7 = b["tool_commit"][:7]
        for edge in C.D4F_EDGES:
            d4f = d4f_of(b["beta"], edge)
            d = sieve_dim(b["beta"], edge)
            if edge == "none":
                d4f_in = "d4f assumed 0 (security-estimates Core-SVP convention, no d4f)"
            else:
                d4f_in = f"d4f estimated Ducas18 via lattice-estimator {le7} RC.Kyber.d4f"
            for (m, tau, mu, qram_model, src) in _points():
                is_cor1 = qram_model == C.CL_QRAM_MODEL_COR1
                if is_cor1:
                    # tau sourced from Cor 1; M' and mu derived from Thm 1.
                    point_in = [
                        "tau sourced CL 2021/570 Cor 1 p.3",
                        f"M_prime and mu: {C.CL_COR1_DERIVED_NOTE} "
                        "(CL 2021/570 Thm 1 p.3, Cor 1 proof p.3)",
                    ]
                else:
                    point_in = [f"tau, M_prime, mu sourced CL 2021/570 Fig 5 p.25"]
                inputs = "; ".join(point_in + [
                    f"classical exponent {C.CLASSICAL_SIEVE_EXP} sourced CL 2021/570 p.13",
                    f"beta estimated security-estimates {se7} {b['attack']}",
                    d4f_in,
                ])
                rows.append({
                    "level": b["level"],
                    "param_set": b["param_set"],
                    "attack": b["attack"],
                    "beta": b["beta"],
                    "d4f_edge": edge,
                    "d4f": d4f,
                    "d": d,
                    "M_prime": m,
                    "tau": tau,
                    "mu": mu,
                    "log2_qram": m * d,       # gamma_{M'} = M'  (CL Thm 6)
                    "log2_qmem": mu * d,
                    "delta_ceiling_bits": bits_gained(tau, d),
                    "cost_kind": C.COST_KIND,
                    "qram_model": qram_model,
                    "label": C.ROW_LABEL,
                    "inputs": inputs,
                    "source": (f"{src}; classical 2^(0.2925 d) CL 2021/570 p.13; "
                               f"beta results/core_svp_mlkem.csv; "
                               f"Delta=(0.2925-tau)d is our derivation, a ceiling under the CL model"),
                })
    return rows


def _fmt(row):
    out = dict(row)
    for k in ("d4f", "d", "log2_qram", "log2_qmem", "delta_ceiling_bits"):
        out[k] = f"{row[k]:.4f}"
    return out


def write_csv(rows, path: Path = OUT_CSV):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow(_fmt(r))


def main(argv=None):
    rows = build_rows()
    write_csv(rows)
    print(f"wrote {len(rows)} rows to {OUT_CSV.relative_to(REPO)}")
    print("level attack edge     beta      d   tau     Delta  log2_qram log2_qmem  qram")
    for r in rows:
        if r["tau"] in (0.2653, 0.2570, 0.2826):
            q = "Cor1 r^1/3" if r["qram_model"] == C.CL_QRAM_MODEL_COR1 else "unit"
            print(f"{r['level']:>5} {r['attack']:<6} {r['d4f_edge']:<8} {r['beta']:>4} "
                  f"{r['d']:>7.2f} {r['tau']:.4f} {r['delta_ceiling_bits']:>6.2f} "
                  f"{r['log2_qram']:>9.2f} {r['log2_qmem']:>9.2f}  {q}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

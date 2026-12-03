"""M13: one enumeration-search Grover iteration at scheme block sizes (anb-estimator).

Run (Python 3.11 venv with anb-estimator 0.4.0, see quantum/requirements-anb.txt):

    scripts/provenance.sh estimated "M13 ..." > <scratch>/prov.json
    .venv-anb/bin/python -m quantum.m13_enum_at_scale --provenance <scratch>/prov.json

Writes results/quantum/m13_enum_rows.csv and m13_enum_rows.meta.json (or --out-dir).
Refuses a dirty tree (provenance repo_dirty, or any change or untracked file under
quantum/ or in the beta input) unless --allow-dirty.

What it costs
-------------
ONE Grover iteration of the QRAM-free enumeration search (tags.py, tag_oracle.py:
Ludwig's quantum search reduction over Aono-Nguyen discrete-pruning cells), on a
MODELLED instance in dimension d = beta, for the 12 parameter sets of
results/quantum/m11_beta_inputs.csv. No fit from the toy circuits (d <= 56) is
evaluated here (rule 1; the withdrawn rows of commit 1dde966 did that).

Logical counts per iteration
  Toffoli: tag_oracle.formula (Jules's closed form, exact for every built circuit;
           João, 2026-12-03). Not re-derived here.
  qubits:  the register sizes of tag_oracle.Layout.registers (tag_oracle.py l.268-288),
           summed without Qiskit (logical_qubits_prelayout below).
  CX:      formula gives Toffolis only, anb also needs CX. forward_cx below counts the
           CX of tag_oracle.forward / lookup / build_offset / cdkm_add / mcx / diffusion
           gate by gate. Both qubits and CX are checked against all 104 built M8
           circuits (results/quantum/m8_tag_resources.csv, measured) in the tests.
  One-qubit gates (X, H, Z) are not passed to anb (free in anb, as M10).

Modelled instance (decided by João, 2026-12-03)
  r_i  GSA profile of a beta-dimensional block with the BKZ-beta root Hermite factor
       delta(beta) of lattice-estimator (reduction.py ReductionCost._delta, l.17-79;
       simulator.py GSA, l.91-118), unit volume (the circuit depends on r_i / R^2 only).
  mu   lower triangular, unit diagonal, off-diagonal uniform in [-1/2, 1/2] (size
       reduced), numpy default_rng(seed).
  R^2  (1.05 GH)^2, the Darmstadt criterion of quantum/enum_instances.py (GH_FACTOR).
  coins  tags.design_coins defaults, as tags.make_instance.
  B    not needed by formula; Instance gets B = None (tags.py is not edited).
  precision  tags.FixedPoint defaults (F = 10, wx = 5, G = 12, eps_bits = 8,
       Fn_max = 8); guard from tags.guard_bits. Set on d <= 56 circuits, not validated
       at d = beta: assumed. Sensitivities at the headline seed: wx, F and G doubled,
       one at a time (guard recomputed).

Iterations per search
  log2 nodes n(beta) from the published fits as coded in lattice-estimator
  reduction.py (cycles-per-node term dropped): ABLR21 (beta > 97 branch, l.627-630),
  ABFKSW20 (beta > 92 branch, l.598-601), CheNgu12 (l.570-575). Mapping: one marked
  element per 2^n samples, 1/P = 2^n, no toy offset; k = ceil((pi/4) sqrt(2^n)).

Physical per iteration
  anb-estimator 0.4.0 through quantum.m11_anb_sieve.anb_run (M11's guards), error
  budget 1e-3 per iteration (M11). Serial runtime per search = runtime per iteration x
  k: NOT a bound. anb's serial schedule charges every fan-out CX (overstates); the code
  distance is set for 1e-3 per iteration, while a k-iteration search needs a far lower
  error per iteration (understates). Only k and the logical Toffoli per search are lower
  bounds (one machine, sequential Grover). QRAM: none (enumeration search reads only
  poly(d) constants).
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import hashlib
import importlib
import inspect
import json
import math
import os
import platform
import subprocess
import sys
import time
import types
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from quantum import anb_estimate as A
from quantum import m11_anb_sieve as M11
from quantum import tags

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "results", "quantum")
BETA_CSV = os.path.join("results", "quantum", "m11_beta_inputs.csv")
OUT_NAME = "m13_enum_rows.csv"
LATTICE_ESTIMATOR = os.path.join("external", "lattice-estimator")


# ==========================================================================
# Qiskit-free access to tag_oracle
# ==========================================================================

def _stub_class(name):
    def _init(self, *a, **k):
        raise RuntimeError(f"qiskit.{name}: Qiskit is not installed; m13 imported "
                           "tag_oracle through a stub, circuits cannot be built")
    return type(name, (), {"__init__": _init})


def load_tag_oracle():
    """quantum.tag_oracle, importable without Qiskit.

    tag_oracle.py imports Qiskit at module level, but formula and Layout do not use
    it. If Qiskit is missing, a stub 'qiskit' module is put in sys.modules for the
    import only, then removed together with quantum.oracle and quantum.tag_oracle,
    so no later import in the process sees the stub. tag_oracle.py is not edited."""
    try:
        import qiskit  # noqa: F401
        return importlib.import_module("quantum.tag_oracle")
    except ImportError:
        pass
    stub = types.ModuleType("qiskit")
    for n in ("ClassicalRegister", "QuantumCircuit", "QuantumRegister"):
        setattr(stub, n, _stub_class(n))
    sys.modules["qiskit"] = stub
    try:
        mod = importlib.import_module("quantum.tag_oracle")
    finally:
        sys.modules.pop("qiskit", None)
        pkg = sys.modules.get("quantum")
        for name in ("quantum.tag_oracle", "quantum.oracle"):
            sys.modules.pop(name, None)
            if pkg is not None and hasattr(pkg, name.split(".")[1]):
                delattr(pkg, name.split(".")[1])
    return mod


T = load_tag_oracle()


# ==========================================================================
# modelled instance at d = beta
# ==========================================================================

# lattice-estimator reduction.py ReductionCost._delta, l.59-79 (commit in the meta):
# table for beta <= 40, else (beta/(2 pi e) (pi beta)^(1/beta))^(1/(2(beta-1))).
_DELTA_SMALL = ((2, 1.02190), (5, 1.01862), (10, 1.01616), (15, 1.01485),
                (20, 1.01420), (25, 1.01342), (28, 1.01331), (40, 1.01295))


def delta_bkz(beta: float) -> float:
    """Root Hermite factor of BKZ-beta as lattice-estimator ReductionCost.delta
    (reduction.py l.82-89: beta rounded, then _delta l.17-79)."""
    beta = int(round(beta))
    if beta <= 2:
        return 1.0219
    if beta < 40:
        for i in range(1, len(_DELTA_SMALL)):
            if _DELTA_SMALL[i][0] > beta:
                return _DELTA_SMALL[i - 1][1]
    if beta == 40:
        return _DELTA_SMALL[-1][1]
    return (beta / (2 * math.pi * math.e) * (math.pi * beta) ** (1 / beta)) ** (1 / (2 * (beta - 1)))


def gsa_estimator(d: int, n: int, q: float, beta: int, xi: float = 1, tau: float = 1
                  ) -> List[float]:
    """lattice-estimator simulator.py GSA (l.91-118): squared GS norms."""
    if not tau:
        log_vol = math.log2(q) * (d - n) + math.log2(xi) * n
    else:
        log_vol = math.log2(q) * (d - n - 1) + math.log2(xi) * n + math.log2(tau)
    ld = math.log2(delta_bkz(beta))
    return [2 ** (2 * ((d - 1 - 2 * i) * ld + log_vol / d)) for i in range(d)]


def gsa_block(beta: int) -> np.ndarray:
    """GSA profile of a beta-dimensional block reduced with BKZ-beta, unit volume:
    r_i = delta^(2 (beta - 1 - 2 i)) (simulator.py l.116-117 with log_vol = 0)."""
    ld = math.log2(delta_bkz(beta))
    return np.array([2.0 ** (2 * (beta - 1 - 2 * i) * ld) for i in range(beta)])


def random_mu(d: int, seed: int) -> np.ndarray:
    """Lower triangular, unit diagonal, off-diagonal uniform in [-1/2, 1/2].
    (tags.gso leaves the diagonal at 0; tags/tag_oracle read only j > i entries.)"""
    rng = np.random.default_rng(seed)
    return np.tril(rng.uniform(-0.5, 0.5, size=(d, d)), -1) + np.eye(d)


GH_FACTOR = 1.05   # quantum/enum_instances.py GH_FACTOR (Darmstadt SVP-challenge criterion)
_FX0 = tags.FixedPoint()
# precision variants: FixedPoint keyword overrides. "base" = defaults (headline).
VARIANTS = {"base": {}, "x2_wx": {"wx": 2 * _FX0.wx}, "x2_F": {"F": 2 * _FX0.F},
            "x2_G": {"G": 2 * _FX0.G}}
X2_VARIANTS = ("x2_wx", "x2_F", "x2_G")
_COIN_DEFAULTS = {k: v.default for k, v in inspect.signature(tags.design_coins).parameters.items()
                  if k in ("scale", "m_max", "loss_bits", "p_active")}
COIN_DESIGN = ", ".join(f"{k}={v}" for k, v in _COIN_DEFAULTS.items()) + \
    " (p_active None = 2^-m_max)"
COIN_DESIGN_LABEL = "assumed (design_coins defaults, set on d <= 56; range tried: none)"


def modelled_instance(beta: int, seed: int, variant: str = "base") -> "tags.Instance":
    r = gsa_block(beta)
    mu = random_mu(beta, seed)
    R2 = GH_FACTOR ** 2 * tags.gaussian_heuristic2(r)
    coins = tags.design_coins(r, R2)          # defaults, as tags.make_instance
    fx = tags.FixedPoint(**VARIANTS[variant])
    # B is not read by formula, Layout or __post_init__ (tags.py l.270-300)
    return tags.Instance(B=None, r=r, mu=mu, R2=float(R2), coins=coins, fx=fx)


# ==========================================================================
# logical counts: qubits and CX (Toffoli from tag_oracle.formula)
# ==========================================================================

def logical_qubits(inst, keep_norm: bool = True) -> int:
    """Sum of the register sizes of tag_oracle.Layout.registers (l.268-288)."""
    lay = T.Layout(inst, keep_norm)
    d, fx = inst.d, inst.fx
    sizes = [lay.n_coins, d * fx.Wc, max(3 * lay.A, 1), max((d - 1) * fx.Wc, 1), fx.wi,
             lay.n_nt * lay.nt_width + lay.nt_ext, inst.Wn, 3, 1, lay.chain, lay.ui, 1, 1]
    if lay.guard:
        sizes.append(d)
    if lay.anc:
        sizes.append(lay.anc)
    return int(sum(sizes))


def _popcount(a: np.ndarray, width: int) -> np.ndarray:
    a = np.asarray(a, dtype=np.int64)
    return sum(((a >> k) & 1) for k in range(width))


def lookup_cx(rows: np.ndarray, width: int) -> int:
    """CX of tag_oracle.lookup (l.59-117) for a table given as rows: entry v is the
    concatenation of the fields rows[v, :] (each < 2^width). Same recursion as _plan:
    a node is constant iff all its rows are equal; emit under a control costs
    popcount(entry) CX, at the root (no control) X gates only."""
    rows = np.asarray(rows, dtype=np.int64)
    if rows.ndim == 1:
        rows = rows[:, None]
    pop = _popcount(rows, width).sum(axis=1)

    def const(lo, hi):
        return bool((rows[lo:hi] == rows[lo]).all())

    def zero(lo, hi):
        return const(lo, hi) and not rows[lo].any()

    def rec(ctrl, lo, hi):
        if const(lo, hi):
            return int(pop[lo]) if (ctrl and rows[lo].any()) else 0
        mid = (lo + hi) // 2
        zl, zr = zero(lo, mid), zero(mid, hi)
        c = 0
        if not zl:
            c += 0 if ctrl else 1                   # a = ctrl AND NOT b
            c += rec(True, lo, mid)
            if zr:
                return c + (0 if ctrl else 1)       # uncompute
            c += 1 if ctrl else 0                   # switch: cx(ctrl, a) or x(a)
        else:
            c += 0 if ctrl else 1
        c += rec(True, mid, hi)
        return c + (0 if ctrl else 1)
    return rec(False, 0, len(rows))


def centre_rows(inst, i: int) -> np.ndarray:
    """tag_oracle.centre_table(inst, i) as fields: rows[v, j] = -signed(v) M[i, j] mod 2^Wc."""
    wx, Wc = inst.fx.wx, inst.fx.Wc
    v = np.arange(2 ** wx, dtype=np.int64)
    sv = np.where(v >= 2 ** (wx - 1), v - 2 ** wx, v)
    return np.mod(-sv[:, None] * inst.M[i, :i].astype(np.int64)[None, :], 2 ** Wc)


def geq_cx(m: int, n: int) -> int:
    """CX of tag_oracle.geq_const (l.136-177)."""
    if n <= 0 or n >= 2 ** m:
        return 0
    K = 2 ** m - n
    k0 = (K & -K).bit_length() - 1
    return 1 if k0 == m - 1 else 0


def mcx_cx(k: int) -> int:
    """CX of oracle.mcx (oracle.py l.76-94): one CX for a single control."""
    return 1 if k == 1 else 0


def forward_cx(inst, keep_norm: bool = True) -> Dict[str, int]:
    """CX of tag_oracle.forward (l.301-394), by component."""
    fx, cs, d = inst.fx, inst.coins, inst.d
    Wc, wi, Wn = fx.Wc, fx.wi, inst.Wn
    comp = {"tags": 0, "decode": 0, "norm_index": 0, "norm_lookup": 0, "norm_add": 0,
            "centre_lookup": 0, "centre_add": 0, "range": 0, "flag": 0}
    for i in range(d):
        active = cs.m[i] > 0
        if active:
            comp["tags"] += sum(geq_cx(cs.m[i], n) for n in cs.n[i])
            # build_offset + unbuild_offset: wi + 9 CX each (o has wi qubits);
            # cdkm_add on wi bits: 4 wi CX
            comp["decode"] += 2 * (wi + 9) + 4 * wi
        if len(inst.tables[i]) > 1:
            comp["norm_index"] += 2 * ((3 if active else 0) + 2 + (inst.Fn[i] - 1))
            comp["norm_lookup"] += (1 if keep_norm else 2) * lookup_cx(inst.tables[i], fx.G + 2)
            comp["norm_add"] += 4 * Wn
        if i > 0:
            comp["centre_lookup"] += 2 * lookup_cx(centre_rows(inst, i), Wc)
            comp["centre_add"] += 4 * Wc * int(np.count_nonzero(inst.M[i, :i]))
    comp["flag"] = mcx_cx(len(cs.active))
    if fx.guard:
        comp["range"] = d * (2 * fx.guard + mcx_cx(fx.guard))
        comp["flag"] += mcx_cx(d + 2)
    return comp


def iteration_cx(inst, keep_norm: bool = True) -> Dict[str, int]:
    comp = forward_cx(inst, keep_norm)
    fwd = sum(comp.values())
    n = inst.coins.n_coins
    diff = mcx_cx(n - 1) if n > 1 else 0           # tag_oracle.diffusion l.405-419
    return {"components_forward": comp, "forward_cx": fwd, "oracle_cx": 2 * fwd,
            "diffusion_cx": diff, "iteration_cx": 2 * fwd + diff}


def instance_counts(beta: int, seed: int, variant: str = "base") -> Dict[str, Any]:
    """Everything M13 needs from one modelled instance (pure Python, no anb)."""
    t0 = time.time()
    inst = modelled_instance(beta, seed, variant)
    f = T.formula(inst)
    c = iteration_cx(inst)
    return {"beta": beta, "seed": seed, "variant": variant, "wx": inst.fx.wx, "F": inst.fx.F, "G": inst.fx.G,
            "guard": inst.fx.guard, "Wc": inst.fx.Wc, "Wn": inst.Wn,
            "n_coins": inst.coins.n_coins, "active_levels": len(inst.coins.active),
            "qubits": logical_qubits(inst), "formula": f, "cx": c,
            "seconds": round(time.time() - t0, 2)}


# ==========================================================================
# enumeration node fits (published) and Grover iterations
# ==========================================================================

FITS = ("ABLR21", "ABFKSW20", "CheNgu12")
FIT_SOURCE = {
    "ABLR21": ("ABLR21 (Albrecht, Bai, Li, Rowell, CRYPTO 2021) as coded in lattice-estimator "
               "reduction.py l.627-630, beta > 97 branch: 0.1250 b log2 b - 0.654 b + 25.84 "
               "(+ log2 64 cycles per node dropped)"),
    "ABFKSW20": ("ABFKSW20 (Albrecht et al., CRYPTO 2020) as coded in lattice-estimator "
                 "reduction.py l.598-601, beta > 92 branch: 0.125 b log2 b - 0.547 b + 10.4 "
                 "(+ log2 64 dropped)"),
    "CheNgu12": ("CheNgu12 (Chen-Nguyen, Chen PhD 2013 Table 5.2) as coded in lattice-estimator "
                 "reduction.py l.570-575: 0.270188776350190 b ln b - 1.0192050451318417 b + "
                 "16.10253135200765 (= 0.18728 b log2 b ...; + log2 100 dropped)"),
}
FIT_BRANCH_NOTE = ("beta > 97 / > 92 branch: SVP calls inside BKZ on the scheme lattice "
                   "(d about 2n > 1.5 beta); extrapolated beyond the fits' data range")


def log2_enum_nodes(fit: str, beta: float) -> float:
    b = float(beta)
    if fit == "ABLR21":
        return 0.1250 * b * math.log2(b) - 0.654 * b + 25.84
    if fit == "ABFKSW20":
        return 0.125 * b * math.log2(b) - 0.547 * b + 10.4
    if fit == "CheNgu12":
        return 0.270188776350190 * b * math.log(b) - 1.0192050451318417 * b + 16.10253135200765
    raise ValueError(fit)


def log2_grover_iterations(n: float) -> float:
    """log2 k, k = ceil((pi/4) sqrt(2^n)); the ceil is invisible at these sizes."""
    if n < 60:
        return math.log2(math.ceil(math.pi / 4 * 2 ** (n / 2)))
    return math.log2(math.pi / 4) + n / 2


# ==========================================================================
# rows
# ==========================================================================

SEEDS = (0, 1, 2)
HEADLINE_SEED = 0
SECONDS_PER_YEAR = 365.25 * 86400

BASIS_LABEL = ("assumed (GSA profile at BKZ-beta, the lattice-estimator's model; "
               "random size-reduced mu)")
_FX_TEXT = (f"F={_FX0.F}, G={_FX0.G}, eps_bits={_FX0.eps_bits}, Fn_max={_FX0.Fn_max}, "
            f"wx={_FX0.wx}; guard from tags.guard_bits")
PRECISION_LABEL = {
    "base": f"assumed (set on d <= 56 circuits, not validated at d = beta; {_FX_TEXT})",
    "x2_wx": (f"assumed (set on d <= 56 circuits, not validated at d = beta; sensitivity: wx doubled {_FX0.wx} -> {2 * _FX0.wx}, other values as "
              f"base: {_FX_TEXT}; guard recomputed)"),
    "x2_F": (f"assumed (set on d <= 56 circuits, not validated at d = beta; sensitivity: F doubled {_FX0.F} -> {2 * _FX0.F}, other values as "
             f"base: {_FX_TEXT}; guard recomputed)"),
    "x2_G": (f"assumed (set on d <= 56 circuits, not validated at d = beta; sensitivity: G doubled {_FX0.G} -> {2 * _FX0.G}, other values as "
             f"base: {_FX_TEXT}; guard recomputed)"),
}
ITERATION_MAPPING_LABEL = ("assumed (one marked element per 2^n(beta) samples; no toy offset)")
ITERATIONS_LABEL = ("estimated, lower bound (one machine, sequential Grover; k = ceil((pi/4) "
                    "sqrt(2^n)), n from the published fit, mapping assumed)")
QRAM_MODE = "none"
QRAM_MODEL = ("no QRAM, no QROM over data: the oracle reads only poly(d) constants of the "
              "reduced basis (tag_oracle.py docstring)")
ANB_MODEL = ("anb-estimator 0.4.0 (Alice & Bob): cat qubits + repetition code, magic-state "
             "factories, arXiv:2302.06639; hardware parameters are anb defaults (assumed)")
LOGICAL_LABEL = ("estimated (Toffoli: tag_oracle.formula, exact closed form of the built circuit; "
                 "on the modelled instance)")
QUBITS_LABEL = ("estimated (sum of tag_oracle.Layout register sizes; equals the 104 built M8 "
                "oracle circuits at wx = 5 and built Grover iterations under qpython (meta "
                "qpython_check); pre-layout, anb input)")
CX_LABEL = ("estimated (m13 forward_cx, mirrors tag_oracle.forward gate by gate; oracle CX "
            "equals the 104 built M8 circuits at wx = 5; iteration CX equals built Grover "
            "iterations under qpython, meta qpython_check)")
SEARCH_LABEL = ("estimated, lower bound (one machine, sequential Grover: Toffoli per iteration "
                "x k; k from the published fit and the assumed mapping)")
PHYSICAL_LABEL = ("estimated (anb-estimator 0.4.0, arXiv:2302.06639; pre-layout logical counts "
                  "of ONE iteration; error budget 1e-3 per iteration, assumed; anb defaults)")
SCALED_LABEL = ("estimated (anb serial schedule per iteration x k; not a bound: serial schedule "
                "overstates, per-iteration code distance understates)")
SCOPE = ("one Grover iteration of the enumeration search (tag oracle + diffusion) in dimension "
         "d = beta on a modelled instance; one search = k iterations, one SVP call; not the BKZ "
         "tour, not the classical part; no fit from the toy circuits (d <= 56) is used")
COST_MODEL = ("logical: tag_oracle.formula (Toffoli), Layout registers (qubits), m13 forward_cx "
              "(CX); iterations: published node fit, lattice-estimator reduction.py; physical: "
              + ANB_MODEL)

RATIO_QTYS = ("iteration_toffoli", "iteration_cx", "physical_qubits", "runtime_per_iteration")
RATIO_COLUMNS = [f"precision_{v}_ratio_{q}" for v in X2_VARIANTS for q in RATIO_QTYS] + \
    ["precision_x2_label"]

COLUMNS = [
    "row_id", "headline", "scheme", "param_set", "level", "beta", "beta_label", "beta_source",
    "d", "seed", "precision", "wx", "F", "G", "guard_bits", "Wc", "Wn", "n_coins",
    "active_levels", "basis_label", "precision_label", "coin_design", "coin_design_label",
    "qram_mode", "qram_model",
    "enumeration_fit", "log2_enum_nodes", "enumeration_fit_label", "enumeration_fit_source",
    "grover_iterations_per_search", "log2_grover_iterations_per_search",
    "grover_iterations_label", "iteration_mapping_label",
    "logical_qubits_prelayout", "logical_qubits_label",
    "logical_toffoli_per_iteration", "logical_toffoli_oracle", "logical_toffoli_diffusion",
    "logical_toffoli_forward_centre_add", "logical_label",
    "logical_cx_per_iteration", "logical_cx_label",
    "log2_logical_toffoli_per_search", "logical_per_search_label",
    "anb_input_logical_qubits_prelayout", "anb_input_cx_per_iteration",
    "anb_input_toffoli_per_iteration", "anb_error_total_per_iteration",
    "physical_status", "physical_qubits", "physical_serial_runtime_anb_s_per_iteration",
    "physical_code_distance", "physical_cat_alpha2", "physical_factories",
    "physical_factory_fraction", "physical_total_error", "physical_label",
    "physical_serial_runtime_anb_s_per_search_scaled",
    "log2_physical_serial_runtime_anb_s_per_search_scaled",
    "log2_physical_serial_runtime_anb_years_per_search_scaled",
    "physical_scaled_label",
    "seed_spread_rel_iteration_toffoli", "seed_spread_rel_physical_qubits",
    "seed_spread_rel_runtime_per_iteration", "seed_spread_label",
] + RATIO_COLUMNS + ["cost_model", "inputs", "source", "scope"]


def read_betas(path: str = BETA_CSV) -> List[Dict[str, Any]]:
    with open(os.path.join(REPO, path), newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [{"scheme": r["scheme"], "param_set": r["param_set"], "level": int(r["level"]),
             "beta": int(r["beta"]), "beta_label": r["beta_label"],
             "beta_source": r["beta_source"]} for r in rows]


def _sci(x) -> str:
    return "" if x is None else f"{float(x):.6e}"


def _f(x, nd: int = 4) -> str:
    return "" if x is None else f"{x:.{nd}f}"


def tasks(betas: Sequence[Dict[str, Any]]) -> List[tuple]:
    """(beta, seed, variant) per instance: 3 seeds at base precision; wx, F, G x2 at the
    headline seed. Ordered slowest first (x2_wx, large beta) for the process pool."""
    out = []
    for b in betas:
        for s in SEEDS:
            out.append((b["beta"], s, "base"))
        for v in X2_VARIANTS:
            out.append((b["beta"], HEADLINE_SEED, v))
    return sorted(out, key=lambda t: (t[2] != "x2_wx", -t[0]))


def _run_task(t):
    return instance_counts(*t)


def compute_counts(betas, workers: int = 1) -> Dict[tuple, Dict[str, Any]]:
    ts = tasks(betas)
    if workers <= 1:
        res = [_run_task(t) for t in ts]
    else:
        with cf.ProcessPoolExecutor(max_workers=workers) as ex:
            res = list(ex.map(_run_task, ts))
    return {t: r for t, r in zip(ts, res)}


def physical(c: Dict[str, Any], with_anb: bool) -> Dict[str, Any]:
    q, cx, tof = c["qubits"], c["cx"]["iteration_cx"], c["formula"]["iteration_toffoli"]
    if not with_anb:
        return {"status": "not run (anb-estimator not installed)"}
    return M11.anb_run(q, cx, tof, M11.ERROR_PER_ITERATION)


def _rel_spread(vals: List[float]) -> Optional[float]:
    vals = [v for v in vals if v is not None]
    if len(vals) < 2:
        return None
    return (max(vals) - min(vals)) / min(vals)


def build_rows(betas, counts, with_anb: bool = True) -> List[Dict[str, Any]]:
    phys = {k: physical(c, with_anb) for k, c in counts.items()}

    def qty(k, name):
        c, p = counts[k], phys[k]
        if name == "iteration_toffoli":
            return c["formula"]["iteration_toffoli"]
        if name == "iteration_cx":
            return c["cx"]["iteration_cx"]
        if p.get("status") != "ok":
            return None
        return p["physical_qubits"] if name == "physical_qubits" else p["runtime_seconds"]

    rows = []
    for b in betas:
        beta = b["beta"]
        h = (beta, HEADLINE_SEED, "base")
        base_keys = [(beta, s, "base") for s in SEEDS]
        keys = base_keys + [(beta, HEADLINE_SEED, v) for v in X2_VARIANTS]
        spread = {q: _rel_spread([qty(k, q) for k in base_keys])
                  for q in ("iteration_toffoli", "physical_qubits", "runtime_per_iteration")}
        ratios = {}
        for v in X2_VARIANTS:
            for q in RATIO_QTYS:
                a, z = qty((beta, HEADLINE_SEED, v), q), qty(h, q)
                ratios[f"precision_{v}_ratio_{q}"] = _f(a / z) if a and z else ""
        for fit in FITS:
            n = log2_enum_nodes(fit, beta)
            lk = log2_grover_iterations(n)
            for key in keys:
                c, p = counts[key], phys[key]
                prec = key[2]
                headline = key == h
                f = c["formula"]
                row = {
                    "headline": "yes" if headline else "no",
                    "scheme": b["scheme"], "param_set": b["param_set"], "level": b["level"],
                    "beta": beta, "beta_label": b["beta_label"], "beta_source": b["beta_source"],
                    "d": beta, "seed": key[1], "precision": prec, "wx": c["wx"], "F": c["F"],
                    "G": c["G"], "guard_bits": c["guard"], "Wc": c["Wc"], "Wn": c["Wn"],
                    "n_coins": c["n_coins"], "active_levels": c["active_levels"],
                    "basis_label": BASIS_LABEL, "precision_label": PRECISION_LABEL[prec],
                    "coin_design": COIN_DESIGN, "coin_design_label": COIN_DESIGN_LABEL,
                    "qram_mode": QRAM_MODE, "qram_model": QRAM_MODEL,
                    "enumeration_fit": fit, "log2_enum_nodes": _f(n),
                    "enumeration_fit_label": f"estimated (published fit, {fit}; {FIT_BRANCH_NOTE})",
                    "enumeration_fit_source": FIT_SOURCE[fit] + "; " + FIT_BRANCH_NOTE,
                    "grover_iterations_per_search": _sci(2.0 ** lk),
                    "log2_grover_iterations_per_search": _f(lk),
                    "grover_iterations_label": ITERATIONS_LABEL,
                    "iteration_mapping_label": ITERATION_MAPPING_LABEL,
                    "logical_qubits_prelayout": c["qubits"], "logical_qubits_label": QUBITS_LABEL,
                    "logical_toffoli_per_iteration": f["iteration_toffoli"],
                    "logical_toffoli_oracle": f["oracle_toffoli"],
                    "logical_toffoli_diffusion": f["diffusion_toffoli"],
                    "logical_toffoli_forward_centre_add": f["components_forward"]["centre_add"],
                    "logical_label": LOGICAL_LABEL,
                    "logical_cx_per_iteration": c["cx"]["iteration_cx"],
                    "logical_cx_label": CX_LABEL,
                    "log2_logical_toffoli_per_search": _f(math.log2(f["iteration_toffoli"]) + lk),
                    "logical_per_search_label": SEARCH_LABEL,
                    "anb_input_logical_qubits_prelayout": c["qubits"],
                    "anb_input_cx_per_iteration": c["cx"]["iteration_cx"],
                    "anb_input_toffoli_per_iteration": f["iteration_toffoli"],
                    "anb_error_total_per_iteration": M11.ERROR_PER_ITERATION,
                    "physical_status": p["status"],
                    "physical_label": PHYSICAL_LABEL if p["status"] == "ok"
                    else f"unknown ({p['status']})",
                    "physical_scaled_label": SCALED_LABEL if p["status"] == "ok"
                    else f"unknown ({p['status']})",
                    "cost_model": COST_MODEL,
                    "inputs": "; ".join([
                        f"beta {beta} {b['beta_label']} (results/quantum/m11_beta_inputs.csv)",
                        f"instance: {BASIS_LABEL}; d = beta; R^2 = (1.05 GH)^2; mu seed {key[1]}",
                        f"coins: {COIN_DESIGN} {COIN_DESIGN_LABEL}",
                        f"precision: {PRECISION_LABEL[prec]}",
                        f"nodes: {FIT_SOURCE[fit]}; {FIT_BRANCH_NOTE}",
                        f"mapping: {ITERATION_MAPPING_LABEL}",
                        f"anb error budget {M11.ERROR_PER_ITERATION} per iteration, assumed (M11)",
                        "one-qubit gates not passed to anb (free in anb, as M10)",
                    ]),
                    "source": ("quantum/tag_oracle.py formula; quantum/tags.py; lattice-estimator "
                               "reduction.py, simulator.py; anb-estimator 0.4.0"),
                    "scope": SCOPE,
                }
                if p["status"] == "ok":
                    r = p["runtime_seconds"]
                    lr = math.log2(r) + lk
                    row.update({
                        "physical_qubits": p["physical_qubits"],
                        "physical_serial_runtime_anb_s_per_iteration": _sci(r),
                        "physical_code_distance": p["code_distance"],
                        "physical_cat_alpha2": p["code_alpha2"],
                        "physical_factories": p["factories"],
                        "physical_factory_fraction": _f(p["factory_fraction"]),
                        "physical_total_error": _sci(p["total_error"]),
                        "physical_serial_runtime_anb_s_per_search_scaled":
                            _sci(2.0 ** lr) if lr < 1000 else "",
                        "log2_physical_serial_runtime_anb_s_per_search_scaled": _f(lr),
                        "log2_physical_serial_runtime_anb_years_per_search_scaled":
                            _f(lr - math.log2(SECONDS_PER_YEAR)),
                    })
                if headline:
                    row.update({
                        "seed_spread_rel_iteration_toffoli": _sci(spread["iteration_toffoli"]),
                        "seed_spread_rel_physical_qubits": _sci(spread["physical_qubits"]),
                        "seed_spread_rel_runtime_per_iteration":
                            _sci(spread["runtime_per_iteration"]),
                        "seed_spread_label": (f"estimated ((max - min) / min over mu seeds "
                                              f"{list(SEEDS)}, base precision)"),
                        "precision_x2_label": ("estimated (x2 row / headline row, same seed; "
                                               "x2_wx, x2_F, x2_G as in precision_label of "
                                               "those rows; " + PRECISION_LABEL["base"] + ")"),
                    })
                    row.update(ratios)
                rows.append(row)
    for i, r in enumerate(rows):
        r["row_id"] = i
    return rows


def summary(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    head = [r for r in rows if r["headline"] == "yes"]

    def vals(key):
        return [float(r[key]) for r in head if r.get(key) not in ("", None)]

    def mx(key):
        v = vals(key)
        return max(v) if v else None

    def rng(key):
        v = vals(key)
        return [min(v), max(v)] if v else None
    return {"headline_rows": len(head),
            "seed_spread_max_rel": {"iteration_toffoli": mx("seed_spread_rel_iteration_toffoli"),
                                    "physical_qubits": mx("seed_spread_rel_physical_qubits"),
                                    "runtime_per_iteration":
                                        mx("seed_spread_rel_runtime_per_iteration")},
            "precision_x2_ratio_range": {
                v: {q: rng(f"precision_{v}_ratio_{q}") for q in RATIO_QTYS}
                for v in X2_VARIANTS},
            "physical_status": sorted({r["physical_status"] for r in rows})}


# ==========================================================================
# output
# ==========================================================================

def _sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _git(*args) -> str:
    return subprocess.run(["git", "-C", REPO, *args], check=True, capture_output=True,
                          text=True).stdout.strip()


CODE_FILES = ("quantum/m13_enum_at_scale.py", "quantum/tags.py", "quantum/tag_oracle.py",
              "quantum/oracle.py", "quantum/oracle_counts.py", "quantum/m11_anb_sieve.py",
              "quantum/anb_estimate.py")


def tree_dirty(prov: Dict[str, Any]) -> List[str]:
    """Reasons the tree is dirty: provenance flag, or any change or untracked file under
    quantum/ or in the beta input (the M13 code itself must be committed)."""
    out = []
    if prov.get("repo_dirty"):
        out.append("provenance repo_dirty = true")
    try:
        st = _git("status", "--porcelain", "--untracked-files=all", "--", "quantum", BETA_CSV)
    except (OSError, subprocess.CalledProcessError) as exc:
        return out + [f"git status unavailable ({type(exc).__name__})"]
    st = "\n".join(l for l in st.splitlines() if "__pycache__" not in l)
    if st:
        out.append("git status under quantum/ or the beta input: " + st.replace("\n", "; "))
    return out


RUN_COMMAND = (
    "git submodule update --init external/anb-estimator external/lattice-estimator && "
    "uv venv --python 3.11 .venv-anb && "
    "uv pip install --python .venv-anb/bin/python -r quantum/requirements-anb.txt && "
    "scripts/in-docker.sh qpython -m quantum.m13_enum_at_scale --qpython-check "
    "> results/quantum/m13_qpython_check.json && "
    "prov=$(mktemp) && scripts/provenance.sh estimated 'M13 enumeration search at scheme "
    "block sizes' > \"$prov\" && "
    ".venv-anb/bin/python -m quantum.m13_enum_at_scale --provenance \"$prov\" "
    "--qpython-check-log results/quantum/m13_qpython_check.json  "
    "# writes results/quantum/m13_enum_rows.csv and .meta.json")

# built-circuit check under qpython: M8 instances up to these d, per wx
QPY_MAX_D = {5: 28, 10: 12}


def qpython_check() -> Dict[str, Any]:
    """Build one Grover iteration (tag_oracle.grover_circuit, Qiskit) for the M8 instances
    with d <= QPY_MAX_D[wx], at wx = 5 and wx = 10, and compare CX, Toffoli and qubits with
    iteration_cx, formula and logical_qubits. Needs Qiskit (container qpython)."""
    import qiskit  # noqa: F401  (fail loudly without Qiskit)
    with open(os.path.join(OUT, "enum_instances.json")) as f:
        db = {e["key"]: e for e in json.load(f)}
    with open(os.path.join(OUT, "m8_tag_resources.csv"), newline="") as f:
        keys = [(r["key"], int(r["d"])) for r in csv.DictReader(f)]
    res = []
    for wx, dmax in QPY_MAX_D.items():
        for key, d in keys:
            if d > dmax:
                continue
            e = db[key]
            inst = tags.make_instance(np.array(e["basis"]), e["R2"], wx=wx)
            qc, _ = T.grover_circuit(inst, 1, measure=False)
            ops = qc.count_ops()
            got = (int(ops.get("cx", 0)), int(ops.get("ccx", 0)), qc.num_qubits)
            want = (iteration_cx(inst)["iteration_cx"], T.formula(inst)["iteration_toffoli"],
                    logical_qubits(inst))
            res.append({"key": key, "d": d, "wx": wx, "built_cx_ccx_qubits": got,
                        "model_cx_ccx_qubits": want, "ok": got == want})
    return {"check": "one built Grover iteration vs iteration_cx, formula, logical_qubits",
            "max_d_per_wx": QPY_MAX_D, "n": len(res), "n_ok": sum(r["ok"] for r in res),
            "all_ok": all(r["ok"] for r in res),
            "command": "scripts/in-docker.sh qpython -m quantum.m13_enum_at_scale --qpython-check",
            "qiskit_version": __import__("qiskit").__version__, "rows": res}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--qpython-check", action="store_true",
                    help="print the built-circuit check as JSON (needs Qiskit) and exit")
    ap.add_argument("--qpython-check-log", default=None,
                    help="JSON written by --qpython-check, copied into the meta")
    ap.add_argument("--provenance", default=None,
                    help="JSON from scripts/provenance.sh, made just before (required for a run)")
    ap.add_argument("--out-dir", default=OUT)
    ap.add_argument("--replace", action="store_true", help="overwrite existing M13 outputs")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="run on a dirty tree (dry runs only; recorded in the meta)")
    ap.add_argument("--workers", type=int, default=min(20, os.cpu_count() or 1))
    args = ap.parse_args(argv)
    if args.qpython_check:
        out = qpython_check()
        print(json.dumps(out, indent=1))
        return 0 if out["all_ok"] else 1
    if not args.provenance:
        ap.error("--provenance is required for a run")
    qcheck = None
    if args.qpython_check_log:
        with open(args.qpython_check_log, encoding="utf-8") as f:
            qcheck = json.load(f)
    with open(args.provenance, encoding="utf-8") as f:
        prov = json.load(f)
    dirty = tree_dirty(prov)
    if dirty and not args.allow_dirty:
        print("refusing: dirty tree (" + " | ".join(dirty) + "); commit first or "
              "pass --allow-dirty for a dry run", file=sys.stderr)
        return 2

    wheel = A.estimator_version()
    pin = M11.anb_pin()
    M11.check_anb_pin(wheel, pin)  # raises on mismatch

    os.makedirs(args.out_dir, exist_ok=True)
    out = os.path.join(args.out_dir, OUT_NAME)
    mpath = out.replace(".csv", ".meta.json")
    for p in (out, mpath):
        if os.path.exists(p) and not args.replace:
            raise FileExistsError(f"{p} exists; refusing to overwrite (use --replace)")

    t0 = time.time()
    start = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    betas = read_betas()
    counts = compute_counts(betas, args.workers)
    rows = build_rows(betas, counts, with_anb=True)
    end = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    seconds = round(time.time() - t0, 1)

    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLUMNS})

    meta = dict(prov)
    meta.update({
        "description": ("M13: one Grover iteration of the QRAM-free enumeration search "
                        "(tag oracle) at d = beta for the 12 parameter sets of "
                        "m11_beta_inputs.csv, on a modelled instance (GSA at BKZ-beta, random "
                        "size-reduced mu); logical qubits, Toffoli (tag_oracle.formula) and CX "
                        "per iteration; anb-estimator physical qubits and serial runtime per "
                        "iteration; Grover iterations per search from three published "
                        "enumeration node fits; serial runtime per search (anb serial "
                        "schedule x k, not a bound). Seeds 1, 2 and wx, F, G x2 as "
                        "sensitivities. No fit from d <= 56."),
        "repo_dirty_effective": bool(dirty),
        "dirty_reasons": dirty,
        "allow_dirty": args.allow_dirty,
        "run_command": RUN_COMMAND,
        "invoked_command": " ".join([".venv-anb/bin/python -m quantum.m13_enum_at_scale"]
                                    + (argv if argv is not None else sys.argv[1:])),
        "qpython_check": qcheck if qcheck is not None else "not supplied (--qpython-check-log)",
        "runtime_env": ".venv-anb on host (Python 3.11, anb-estimator wheel); Docker not used",
        "workers": args.workers,
        "run_start": start, "run_end": end, "run_seconds": seconds,
        "instance_seconds": {f"beta{k[0]}_s{k[1]}_{k[2]}": counts[k]["seconds"]
                             for k in counts},
        "python_version": platform.python_version(),
        "numpy_version": np.__version__,
        "anb_estimator_version": wheel,
        "anb_estimator_submodule": pin,
        "lattice_estimator_submodule": {
            "path": LATTICE_ESTIMATOR,
            "commit": _git("-C", LATTICE_ESTIMATOR, "rev-parse", "HEAD")
            if os.path.isdir(os.path.join(REPO, LATTICE_ESTIMATOR, ".git"))
            or os.path.isfile(os.path.join(REPO, LATTICE_ESTIMATOR, ".git")) else "missing",
            "role": ("source of delta(beta), GSA and the node fits (re-implemented in "
                     "m13, checked in tests against values from the container's Sage)")},
        "input_sha256": {BETA_CSV: _sha256(os.path.join(REPO, BETA_CSV))},
        "code_sha256": {p: _sha256(os.path.join(REPO, p)) for p in CODE_FILES},
        "cost_model": {
            "logical": COST_MODEL, "physical": ANB_MODEL, "qram": QRAM_MODEL,
            "instance": BASIS_LABEL, "precision": PRECISION_LABEL,
            "coins": f"{COIN_DESIGN}: {COIN_DESIGN_LABEL}",
            "iteration_mapping": ITERATION_MAPPING_LABEL, "fits": FIT_SOURCE,
            "fit_branch": FIT_BRANCH_NOTE,
            "runtime": SCALED_LABEL,
            "lower_bounds": f"k: {ITERATIONS_LABEL}; log2 logical Toffoli per search: "
                            f"{SEARCH_LABEL}",
        },
        "error_budget": f"anb error_total = {M11.ERROR_PER_ITERATION} per iteration (assumed, M11)",
        "sensitivity_summary": summary(rows),
        "scope": SCOPE,
        "rule_1": "no fit from d <= 56 is evaluated at beta >= 300 (no toy offset, no toy fit)",
        "not_dates": "No dates or 'secure for N years' statements; resource comparison only.",
        "output_sha256": _sha256(out),
    })
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    print(f"wrote {len(rows)} rows ({sum(r['headline'] == 'yes' for r in rows)} headline) "
          f"to {out} in {seconds} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

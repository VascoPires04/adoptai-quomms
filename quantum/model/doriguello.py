"""Part B of module 3: Doriguello et al. (2024/1692) plain-sieve cost model.

Scope
-----
Plain NVSieve and plain GaussSieve, no hashing. Doriguello's best quantum
case (GaussSieve with spherical LSF, the 1e13 qubits and 1e31 years
headline) is NOT modelled. So this module is not the paper's best case for
the quantum side. Never feed the Chailloux-Loyer exponent into these
circuits: CL walk, Doriguello sieves and the G6K sieve are different
algorithms.

Pure stdlib (math). Runs on the host and in the container.

What the functions return
-------------------------
Every function returns a dict with values plus the strings
  label      : sourced / estimated / assumed
  source     : paper, section, page, equation
  cost_kind  : "logical" or "physical"
  qram_model : constants_doriguello.QRAM_MODEL_TEXT[...]
  ec_model   : constants_doriguello.EC_*

  per_search(sieve, D, N, M, loop, qram_mode)  logical cost of ONE Grover
      search (Sec 8.1 p.36-39): Toffoli, logical qubits, active volume,
      reaction depth.
  physical(ps, arch)  physical cost of that search, arch in
      {"baseline", "av"} (Sec 3, Sec 8.1).
  whole_run(sieve, D, qram_mode, gauss_fit)  sum of sequential searches,
      max of physical qubits (Sec 1.2 p.6-7, Sec 8.4 p.46). estimated; the
      summation itself is an assumed input, stated in the source string.
  Labels of model outputs are always "estimated"; assumed inputs (QRAM
  access at unit cost, whole-run summation) are named in the source
  strings, never as the label of an output.
  classical_time(sieve, D, ...)  Table 5 p.42 on a 6 GHz core. estimated.

Floats and log2
---------------
List sizes reach 2^196 (Gauss |L| at D = 1000) and 2^248 (NV |L| at
D = 1000). Per-search quantities reach about 2^380 and whole-run classical
operation counts about 2^510. IEEE doubles hold up to 2^1023, so per-search
values are plain floats (relative error 1e-16, far below the 1% test
tolerance). Whole-run and classical totals are returned in log2 (seconds or
operations) as well, and are computed in log2 so that larger D or other
fits cannot overflow. The code-distance rule is evaluated in log10, because
p_L(d) underflows for large d.

Ambiguous points in 2024/1692 (our choice in brackets)
------------------------------------------------------
We use each printed formula as printed, and comment the choice where it is
used:
  - Sec 8.1.2 p.37 loop-2 Toffoli: brace label "5D-1 adders" vs printed
    term (D+1)(k-1) [printed term].
  - Sec 8.1.2 p.39 Gauss depth: one formula "in each search loop" with the
    non-hybrid "+4" [used for both loops]; NV depth (p.36) has one adder
    more than Gauss [each as printed].
  - Sec 3.3 p.15 baseline qubits 2 n_Q + sqrt(8 n_Q) + 1 vs Sec 8.1 p.36,
    p.38 templates with factor 2 only [factor 2 only].
  - Sec 8.3 p.43 "zeroing out all contributions from QRAM": zeroed terms
    not listed [whole QRAM brace, diffusion kept].
  - Lemma 9 p.22 and Sec 8.1 templates: QRAM size N directly, but
    ceil(log2 N) in depth [as printed].
  - Sec 8.1.2 p.37 M = 1 "for simplicity" while Sec 7.2.1 item 3 p.32 says
    M varies [M = 1].
  - Sec 8.1.1 p.37, Sec 8.1.2 p.39 printed AV circuit times are 1/4 of the
    printed formula, unexplained [formula; x1/4 as sensitivity only].
  - Sec 8.1.1 p.37 "4d = 132" at d = 34, but 4*34 = 136 [4d].
"""
import math

from . import constants_doriguello as K

NV = "NV"
GAUSS = "Gauss"
BASELINE = "baseline"
AV = "av"
PAPER = "2024/1692"

# Assumed input named in the source strings of unit-cost outputs.
UNIT_QRAM_ASSUMED = (f"QRAM access at unit cost assumed ({PAPER} Sec 8.3 "
                     f"p.43, whole brace zeroed)")


def _unit_suffix(ps):
    """'; <unit-cost assumption>' for a unit-cost search, else ''."""
    return f"; {UNIT_QRAM_ASSUMED}" if ps["qram_mode"] == K.QRAM_UNIT else ""


# ==========================================================================
# List sizes and iteration counts (Sec 8.2 p.41-42)
# ==========================================================================

def nv_log2_S(D):
    """log2 |S| for NVSieve, Sec 8.2 item 4 p.41:
    |S| = 2^{0.2352 D + 0.102 log2 D + 2.45}."""
    return K.NV_S_A * D + K.NV_S_B * math.log2(D) + K.NV_S_C


def nv_log2_L(D):
    """log2 of the NVSieve initial list |L| = D |S|, Sec 8.2 item 1 p.41."""
    return math.log2(D) + nv_log2_S(D)


def gauss_log2_L(D):
    """log2 of the GaussSieve max list |L| = 2^{0.193 D + 2.325},
    Sec 8.2 items 6, 7 p.41 (constant over the run)."""
    return K.GAUSS_L_A * D + K.GAUSS_L_C


def gauss_log2_I(D, fit="0.335"):
    """log2 of the GaussSieve iteration count I = 2^{0.283 D + c}.
    fit "0.335": Sec 8.2 item 6 p.41 (primary).
    fit "0.491": Sec 7.2.1 item 4 p.32 (authors' own fit, second row)."""
    if fit not in K.GAUSS_I_C:
        raise ValueError(f"fit must be one of {sorted(K.GAUSS_I_C)}")
    return K.GAUSS_I_A * D + K.GAUSS_I_C[fit]


def search_list_size(sieve, D):
    """List size N that one Grover search scans, from the formulas.
    NV searches over |S| (Sec 7.1.2 p.26); Gauss over |L| (Sec 8.1.2)."""
    if sieve == NV:
        return 2.0 ** nv_log2_S(D)
    if sieve == GAUSS:
        return 2.0 ** gauss_log2_L(D)
    raise ValueError(f"sieve must be {NV!r} or {GAUSS!r}")


# ==========================================================================
# One Grover search, logical cost (Sec 8.1 p.36-39)
# ==========================================================================

def grover_queries(N, M, delta=K.DELTA):
    """Expected oracle queries, Fact 7 p.21.
    M >= 1: ceil(3.1 sqrt(N/M)).  M = 0: ceil(9.2 sqrt(N) log_3(1/delta))."""
    if M >= 1:
        return math.ceil(K.GROVER_C_FOUND * math.sqrt(N / M))
    if M == 0:
        return math.ceil(K.GROVER_C_NONE * math.sqrt(N)
                         * math.log(1.0 / delta, 3))
    raise ValueError("M must be >= 0")


def _ceil_log2(x):
    return math.ceil(math.log2(x))


def _mult_depth(kappa, hybrid=False):
    """Multiplier reaction depth, Table 1 p.19:
    2 k log2 k - 2k - 2 log2 k + 4 (hybrid: + 2)."""
    lk = math.log2(kappa)
    return 2 * kappa * lk - 2 * kappa - 2 * lk + (2 if hybrid else 4)


def _brackets(sieve, loop, D, N, kappa, C):
    """Per-query bracket terms of the four templates, split into the QRAM
    brace and the rest. Returns {quantity: {term_name: value}}.
    Qubits are not per query; they are the full width (no Q factor)."""
    k = kappa
    # Lemma 9 p.22 and the Sec 8.1 templates use N itself for the QRAM size
    # (Toffoli, qubits, AV) but ceil(log2 N) in depth and diffusion, not a
    # power of two; we use both as printed.
    n = _ceil_log2(N)
    add_av = (k - 1) * (39 + C) + 7                       # Table 1 p.19
    mult_av = 28 * k**2 - 42 * k + 28 + (k**2 - k + 1) * C
    hmult_av = (20.25 * k**2 - 48.75 * k + 32
                + (0.5 * k**2 - 1.5 * k + 1) * C)
    qram_tof = N - 2                                      # Lemma 9 p.22
    qram_qub = 2 * N + D * k - 1
    qram_av = (25 + 1.5 * k + C) * N
    qram_dep = 2 * n - 2
    diff_tof = n - 1                                      # Fact 7 p.21
    diff_av = (n - 1) * (18 + C)
    diff_dep = 2 * _ceil_log2(n)

    if sieve == NV:
        if loop != 1:
            raise ValueError("NVSieve has one search loop (loop=1)")
        # Sec 8.1.1 p.36. Oracle: 1 QRAM, 2D adders, D multipliers (Table 2).
        return {
            "toffoli": {"qram": qram_tof,
                        "adders": 2 * D * (k - 1),
                        "mult": D * (k**2 - k + 1),
                        "diffusion": diff_tof},
            # p.36, grouping read from the page image. Outer factor 2 applies
            # to everything (fast data blocks / AV workspace). Ambiguous: Sec
            # 3.3 p.15 gives baseline qubits 2 n_Q + sqrt(8 n_Q) + 1, the p.36
            # template prints only the factor 2. We use the factor 2 only.
            "qubits": {"qram": qram_qub,
                       "adders_1": 2 * D * k,
                       "mult": 2 * D * k**2,
                       "adders_2": D * k + k},
            "av": {"qram": qram_av,
                   "adders": 2 * D * add_av,
                   "mult": D * mult_av,
                   "diffusion": diff_av},
            # p.36. NV adder depth 2(ceil(log2 D)+2)(k-1), as printed. It
            # has one adder more than the Gauss term 2(1+ceil(log2 D))(k-1)
            # of p.39; the paper does not explain this. Each used as printed.
            "depth": {"qram": qram_dep,
                      "mult": _mult_depth(k),
                      "adders": 2 * (_ceil_log2(D) + 2) * (k - 1),
                      "diffusion": diff_dep},
        }

    if sieve != GAUSS:
        raise ValueError(f"sieve must be {NV!r} or {GAUSS!r}")

    # Sec 8.1.2 p.37-39. Ambiguous: p.39 prints one reaction-depth formula
    # "in each search loop", with the non-hybrid "+4" multiplier term,
    # although loop 2 uses hybrid multipliers ("+2", Table 1 p.19). Our
    # choice: the printed "+4" formula for both loops. Gauss adder depth
    # 2(1+ceil(log2 D))(k-1) as printed.
    depth = {"qram": qram_dep,
             "adders": 2 * (1 + _ceil_log2(D)) * (k - 1),
             "mult": _mult_depth(k),
             "diffusion": diff_dep}
    if loop == 1:
        # Oracle: 1 QRAM, 4D-2 adders, 2D multipliers, 2Dk+4 extra CNOTs.
        return {
            "toffoli": {"qram": qram_tof,                         # p.37
                        "adders": (4 * D - 2) * (k - 1),
                        "mult": 2 * D * (k**2 - k + 1),
                        "diffusion": diff_tof},
            "qubits": {"qram": qram_qub,                          # p.38
                       "copying": D * k,
                       "adders_2D": 4 * D * k,
                       "mult": 2 * D * (2 * k**2 - k),
                       "adders_2D-2": 2 * (D - 1) * k},
            "av": {"qram": qram_av,                               # p.38-39
                   "diffusion": diff_av,
                   "adders": (4 * D - 2) * add_av,
                   "cnot": 4 * (2 * D * k + 4),
                   "mult": 2 * D * mult_av},
            "depth": depth,
        }
    if loop == 2:
        # Oracle: 1 QRAM, D+1 adders, D hybrid multipliers, 4 extra CNOTs.
        return {
            # p.37. Ambiguous: the under-brace label reads "5D-1 adders" but
            # the printed term is (D+1)(k-1), as in Table 2 p.26 (D+1
            # adders). We use the printed term.
            "toffoli": {"qram": qram_tof,
                        "adders": (D + 1) * (k - 1),
                        "mult": D * (0.5 * k**2 - 1.5 * k + 1),
                        "diffusion": diff_tof},
            # p.38 gives only the components; no loop-2 total is printed.
            # Our build: 2 (2|L| + kD - 1 + D(1.5k^2 - 0.5k) + (D-1)k + 3k),
            # with the same factor 2 as loop 1 (our derivation).
            "qubits": {"qram": qram_qub,
                       "hmult": D * (1.5 * k**2 - 0.5 * k),
                       "adders": (D - 1) * k,
                       "final": 3 * k},
            # p.39 as printed: no extra-CNOT term, although Table 2 lists
            # 4 extra CNOTs for loop 2.
            "av": {"qram": qram_av,
                   "diffusion": diff_av,
                   "adders": (D + 1) * add_av,
                   "hmult": D * hmult_av},
            "depth": depth,
        }
    raise ValueError("GaussSieve loop must be 1 or 2")


def per_search(sieve, D, N=None, M=1, loop=1, qram_mode=K.QRAM_PRICED,
               kappa=K.KAPPA, C=K.C_CCZ, delta=K.DELTA):
    """Logical cost of one Grover search, Sec 8.1 p.36-39.

    sieve     : "NV" or "Gauss"
    D         : lattice dimension
    N         : list size searched; default from the Sec 8.2 fits
                (NV: |S|, Gauss: |L|)
    M         : number of solutions; 1 for "solution exists" searches
                (Sec 8.1.2 p.37 "for simplicity"; Sec 7.2.1 item 3 p.32
                says M varies; our choice M = 1), 0 for the no-solution
                searches (Fact 7 p.21)
    loop      : Gauss loop 1 or 2 (NV: 1)
    qram_mode : "priced" (bucket-brigade, Lemma 9, as printed) or "unit"
                (QRAM access at unit cost: the whole QRAM brace is zeroed
                in all four quantities, Sec 8.3 p.43 "zeroing out all
                contributions from QRAM"; the paper does not list the
                zeroed terms, so the brace scope is our choice). Diffusion
                terms and Q are kept. The qubit count then excludes QRAM
                memory qubits.

    Returns logical Toffoli count, logical qubits, active volume, reaction
    depth, Q, Toffoli width (QRAM, Lemma 9: N/2; None at unit cost) and the
    per-query term breakdown.
    """
    if qram_mode not in K.QRAM_MODEL_TEXT:
        raise ValueError(f"qram_mode must be one of {sorted(K.QRAM_MODEL_TEXT)}")
    N_given = N is not None
    if N is None:
        N = search_list_size(sieve, D)
    terms = _brackets(sieve, loop, D, N, kappa, C)
    if qram_mode == K.QRAM_UNIT:
        for q in terms.values():
            q["qram"] = 0
    Q = grover_queries(N, M, delta)
    sums = {q: sum(t.values()) for q, t in terms.items()}

    if sieve == NV:
        src = f"{PAPER} Sec 8.1.1 p.36; Table 2 p.26; Fact 7 p.21"
    else:
        src = (f"{PAPER} Sec 8.1.2 p.37-39 (loop {loop}); Table 2 p.26; "
               f"Fact 7 p.21")
    if sieve == GAUSS and loop == 2:
        src += "; loop-2 qubit total our derivation from p.38 components"
    n_src = ("N given by caller" if N_given else
             (K.NV_SIZE_SOURCE if sieve == NV else K.GAUSS_SIZE_SOURCE))

    return {
        "sieve": sieve, "loop": loop, "D": D, "N": N, "M": M,
        "qram_mode": qram_mode,
        "Q": Q,
        "toffoli": Q * sums["toffoli"],
        "logical_qubits": 2 * sums["qubits"],       # factor 2, p.36 / p.38
        "active_volume": Q * sums["av"],
        "reaction_depth": Q * sums["depth"],
        # Toffoli width of the search = QRAM width 2^{n-1} -> N/2 (Lemma 9
        # p.22, used for factories p.37, p.39). The paper defines no width
        # without QRAM, so None at unit cost.
        "toffoli_width": N / 2 if qram_mode == K.QRAM_PRICED else None,
        "terms": terms,
        # Model output: always estimated. At unit cost the QRAM model is an
        # assumed input, named in the source string.
        "label": "estimated",
        "source": (f"{src}; N: {n_src}" if qram_mode == K.QRAM_PRICED else
                   f"{src}; N: {n_src}; {UNIT_QRAM_ASSUMED}"),
        "cost_kind": "logical",
        "qram_model": K.QRAM_MODEL_TEXT[qram_mode],
        "ec_model": K.EC_NONE,
    }


# ==========================================================================
# Error correction and physical cost (Sec 3 p.13-17; Sec 8.1 p.36-39)
# ==========================================================================

def log10_p_L(d, p_phy=K.P_PHY):
    """log10 of p_L(p_phy, d) = 0.1 (100 p_phy)^((d+1)/2), Sec 3.2 p.14."""
    return (math.log10(K.P_L_PREFACTOR)
            + (d + 1) / 2 * math.log10(K.P_L_BASE_FACTOR * p_phy))


def code_distance(spacetime, p_phy=K.P_PHY, target=K.FAILURE_TARGET,
                  d_min=K.D_MIN, d_max=2001):
    """Smallest integer d >= d_min with spacetime * d * p_L(d) <= target.
    spacetime = n_Q * logical cycles (baseline, p.36, p.39) or 2 AV
    (active volume, p.37, p.39). Sec 3.2 p.14. Evaluated in log10."""
    ls = math.log10(spacetime)
    lt = math.log10(target)
    for d in range(d_min, d_max + 1):
        if ls + math.log10(d) + log10_p_L(d, p_phy) <= lt:
            return d
    raise ValueError("no code distance up to d_max meets the target")


def _baseline_factories(ps, d):
    """Baseline factory count and qubits, p.37 and p.39:
    count = (code cycles per CCZ)/(4 d) * Toffoli width.
    Returns (count, phys_qubits, note). phys_qubits is None when the paper
    gives no footprint: no Toffoli width (unit cost), or d not 34 / 29, or
    the sourced factory error is above the per-CCZ requirement
    0.001 / Toffoli count (p.37)."""
    if ps["toffoli_width"] is None:
        return None, None, ("data qubits only, lower bound; the paper "
                            "defines no Toffoli width without QRAM, so the "
                            "factory count is unknown")
    f = K.BASELINE_FACTORIES.get(d)
    if f is None:
        return None, None, ("data qubits only, lower bound; factory "
                            "footprint unknown at this d")
    if f["out_error"] > K.FAILURE_TARGET / ps["toffoli"]:
        return None, None, ("data qubits only, lower bound; the sourced "
                            "factory at this d does not meet the per-CCZ "
                            "error 0.001/Toffoli (p.37)")
    # Period 4d. Sec 8.1.1 p.37 prints "4d = 132" at d = 34; 4*34 = 136,
    # and only 136 reproduces the printed 8.54e28 factories. We use 4d.
    count = (f["cycles_per_ccz"] / (K.TOFFOLI_LAYER_CODE_CYCLES_PER_D * d)
             * ps["toffoli_width"])
    return count, count * f["phys_qubits"], f"factories: {f['source']}"


def physical(ps, arch=BASELINE, p_phy=K.P_PHY):
    """Physical cost of the Grover search ps (output of per_search).

    arch "baseline" (Sec 8.1.1 p.36-37, Sec 8.1.2 p.39):
        logical cycles = 2 x reaction depth
        d: smallest d >= 3 with n_Q * cycles * d * p_L(d) <= 1e-3
        data qubits = 2 d^2 n_Q; factories as in _baseline_factories
        circuit time = cycles * d * 100 ns
    arch "av" (p.37, p.39):
        d: smallest d >= 3 with 2 AV d p_L(d) <= 1e-3
        physical qubits = d^2 n_Q (factories inside C_CCZ)
        logical cycles = 2 AV / n_Q; circuit time = cycles * d * 100 ns
        (printed formula). Sensitivity: circuit time x 1/4, because the
        printed AV times (2,670 years Sec 8.1.1 p.37, 4.4 years Sec 8.1.2
        p.39) are exactly 1/4 of this formula; the paper does not explain
        the factor (open).
    Both: reaction limit = reaction depth * 1 us (p.37);
          final time = max(circuit time, reaction limit) (Tables 3, 4).
    The 1e-3 target is per search; a whole run is then not at 1e-3 overall
    (assumed, like the paper).
    label: "estimated" (model output). At unit cost the source string names
    the assumed QRAM model.
    """
    nQ = ps["logical_qubits"]
    reaction_s = ps["reaction_depth"] * K.REACTION_TIME_S
    common = {
        "sieve": ps["sieve"], "loop": ps["loop"], "D": ps["D"],
        "M": ps["M"], "qram_mode": ps["qram_mode"], "arch": arch,
        "logical_qubits": nQ,
        "reaction_limit_s": reaction_s,
        "label": "estimated",
        "cost_kind": "physical",
        "qram_model": ps["qram_model"],
    }
    if arch == BASELINE:
        cycles = K.BASELINE_CYCLES_PER_REACTION_DEPTH * ps["reaction_depth"]
        d = code_distance(nQ * cycles, p_phy)
        data = K.BASELINE_PHYS_PER_LOGICAL_D2 * d**2 * nQ
        count, fq, note = _baseline_factories(ps, d)
        circuit_s = cycles * d * K.CODE_CYCLE_S
        out = dict(common)
        out.update({
            "distance": d, "logical_cycles": cycles,
            "data_phys_qubits": data,
            "factory_count": count, "factory_phys_qubits": fq,
            "phys_qubits": data + fq if fq is not None else data,
            "phys_qubits_complete": fq is not None,
            "phys_qubits_note": note,
            "circuit_time_s": circuit_s,
            "final_time_s": max(circuit_s, reaction_s),
            "source": (f"{PAPER} Sec 3.2-3.4 p.14-17; Sec 8.1 p.36-37, "
                       f"p.39; factory period 4d (p.37 prints "
                       f"'4d = 132' at d = 34; 4*34 = 136 used)"
                       + _unit_suffix(ps)),
            "ec_model": K.EC_BASELINE,
        })
        return out
    if arch == AV:
        av2 = K.AV_SPACETIME_FACTOR * ps["active_volume"]
        d = code_distance(av2, p_phy)
        cycles = av2 / nQ
        circuit_s = cycles * d * K.CODE_CYCLE_S
        quarter_s = circuit_s / 4
        out = dict(common)
        out.update({
            "distance": d, "logical_cycles": cycles,
            "phys_qubits": K.AV_PHYS_PER_LOGICAL_D2 * d**2 * nQ,
            "phys_qubits_complete": True,
            "phys_qubits_note": "factories inside C_CCZ (p.37, p.39)",
            "circuit_time_s": circuit_s,
            "circuit_time_quarter_s": quarter_s,
            "final_time_s": max(circuit_s, reaction_s),
            "final_time_quarter_s": max(quarter_s, reaction_s),
            "source": (f"{PAPER} Sec 3.3-3.4 p.15-17; Sec 8.1 p.37, p.39; "
                       f"x1/4 sensitivity: printed AV times p.37, p.39 are "
                       f"1/4 of the printed formula, unexplained (open)"
                       + _unit_suffix(ps)),
            "ec_model": K.EC_AV,
        })
        return out
    raise ValueError(f"arch must be {BASELINE!r} or {AV!r}")


# ==========================================================================
# Whole run (estimated; summation assumed; Sec 8.2 items 4, 5, 9, 11;
# Fact 7; Sec 1.2, Sec 8.4)
# ==========================================================================

def _log2_sum(log2s):
    """log2(sum 2^x) for a list of log2 values, without forming 2^x."""
    m = max(log2s)
    return m + math.log2(sum(2.0 ** (x - m) for x in log2s))


def _time_keys(arch):
    return (["final_time_s"] if arch == BASELINE
            else ["final_time_s", "final_time_quarter_s"])


def whole_run(sieve, D, qram_mode=K.QRAM_PRICED, gauss_fit="0.335"):
    """Whole-sieve cost: time = sum of sequential Grover searches, physical
    qubits = max over searches (Sec 1.2 p.6-7; Sec 8.4 p.46). label
    estimated (model output). The summation is an assumed input, named in
    the source string: the paper states sum and max in words only, with no
    closed form and no NV search count; the closed forms below are ours.

    NV (our derivation from Sec 8.2 items 1, 4, 5, 11 and Sec 7.1.2 p.26):
      steps j = 0..D-1; step j has (D-j)|S| searches, each over |S| with
      M = 1. Total searches |S| D (D+1)/2.
    Gauss (Sec 8.2 items 6, 7, 9): I iterations; each runs loop 1 nine times
      with M = 1 and once with M = 0, and loop 2 once with M = 0, all over
      |L|. M = 0 query count from Fact 7 p.21; the paper does not say which
      M = 0 count its whole-run figures use (Sec 8.4 p.46 prints
      9.2 log_3(1/delta) sqrt(|L|/F) in its depth formula); our choice:
      Fact 7.
    Code distance is set per search (the paper's 1e-3 target is per
    search), so the whole-run failure probability is not 1e-3 (assumed,
    like the paper).

    Returns, per arch, log2 total seconds (final time; AV also with the x1/4
    circuit-time sensitivity), max physical qubits, and whether that
    maximum includes factories.
    """
    if sieve == NV:
        log2_S = nv_log2_S(D)
        log2_n = log2_S + math.log2(D * (D + 1) / 2)
        kinds = [("search_M1", 1, 1, log2_n)]
        src = (f"whole run assumed ({PAPER} Sec 8.2 items 1, 4, 5, 11 "
               f"p.41-42; Sec 7.1.2 p.26; Fact 7 p.21; Sec 1.2 p.6-7; "
               f"Sec 8.4 p.46; sum over searches, max of qubits; search count "
               f"|S| D(D+1)/2 our derivation)")
        extra = {"log2_searches": log2_n, "log2_S": log2_S}
    elif sieve == GAUSS:
        log2_I = gauss_log2_I(D, gauss_fit)
        kinds = [("loop1_M1", 1, 1, log2_I + math.log2(9)),
                 ("loop1_M0", 1, 0, log2_I),
                 ("loop2_M0", 2, 0, log2_I)]
        src = (f"whole run assumed ({PAPER} Sec 8.2 items 6, 7, 9 p.41; "
               f"{K.GAUSS_I_SOURCE[gauss_fit]}; Fact 7 p.21; "
               f"Sec 1.2 p.6-7; Sec 8.4 p.46; sum over searches, max of "
               f"qubits)")
        extra = {"log2_I": log2_I, "gauss_fit": gauss_fit,
                 "log2_searches": log2_I + math.log2(11)}
    else:
        raise ValueError(f"sieve must be {NV!r} or {GAUSS!r}")

    searches = {}
    for name, loop, M, log2_count in kinds:
        ps = per_search(sieve, D, M=M, loop=loop, qram_mode=qram_mode)
        searches[name] = {"ps": ps, "log2_count": log2_count,
                          BASELINE: physical(ps, BASELINE),
                          AV: physical(ps, AV)}

    out = {"sieve": sieve, "D": D, "qram_mode": qram_mode}
    out.update(extra)
    # Logical qubits: loop 1 uses the most (p.38); max over searches.
    out["logical_qubits"] = max(s["ps"]["logical_qubits"]
                                for s in searches.values())
    out["log2_toffoli"] = _log2_sum(
        [s["log2_count"] + math.log2(s["ps"]["toffoli"])
         for s in searches.values()])
    for arch in (BASELINE, AV):
        for key in _time_keys(arch):
            # Sum over search kinds of count * per-search time, in log2.
            terms = [s["log2_count"] + math.log2(s[arch][key])
                     for s in searches.values()]
            out[f"{arch}_log2_{key}"] = _log2_sum(terms)
        phys = [s[arch] for s in searches.values()]
        out[f"{arch}_phys_qubits"] = max(p["phys_qubits"] for p in phys)
        out[f"{arch}_phys_qubits_complete"] = all(
            p["phys_qubits_complete"] for p in phys)
        out[f"{arch}_distances"] = {n: s[arch]["distance"]
                                    for n, s in searches.items()}
    out["searches"] = searches
    if qram_mode == K.QRAM_UNIT:
        src += f"; {UNIT_QRAM_ASSUMED}"
    out.update({
        "label": "estimated",
        "source": src,
        "cost_kind": "physical",
        "qram_model": K.QRAM_MODEL_TEXT[qram_mode],
        "ec_model": f"baseline: {K.EC_BASELINE} | av: {K.EC_AV}",
    })
    return out


# ==========================================================================
# Classical reference (Table 5 p.42; Sec 1.2 item 6 p.6; Sec 8.2 item 14)
# ==========================================================================

def fit_extrapolated(D):
    """True if D > constants_doriguello.FIT_D_MAX = 71: beyond the range
    where we assume the Sec 8.2 size fits hold. K.FIT_RANGE_TEXT: fit range
    taken as D <= 71 (assumed; Appendix A simulation range 40 <= D <= 71,
    App A p.61; the paper states no fit range); D > 71 extrapolated."""
    return D > K.FIT_D_MAX


def fit_range_text(D):
    """Short reason string for the fit range at dimension D. The canonical
    fit-range text (K.FIT_RANGE_TEXT) appears once."""
    if fit_extrapolated(D):
        return f"extrapolated fit; {K.FIT_RANGE_TEXT}"
    return f"D inside the assumed fit range; {K.FIT_RANGE_TEXT}"


def classical_time(sieve, D, nv_mult="ours", gauss_fit="0.335"):
    """Classical search time on one 6 GHz core, add 1 cycle, mult 4 cycles,
    memory access ignored (p.6, p.7). Returned in log2 (ops, seconds).

    NV, |L| = D |S| (Sec 8.2 item 1):
      adds = D |L|^2 (Table 5 p.42)
      nv_mult "ours":    mults = (1/2) D |L|^2, estimated (our count:
                         |L|^2/2 pairs, D mults each; matches the LSH rows
                         of Table 5 p.42). Primary.
      nv_mult "printed": mults = (1/2) D^2 |L|^2, the Table 5 p.42 formula
                         as printed, used as a sensitivity. Ambiguous: the
                         printed entry has a factor D more than the adds
                         entry D |L|^2 and the LSH rows of Table 5 p.42.
    Gauss: adds = (41D - 19) I |L|, mults = 21 D I |L| (Table 5 p.42 as
      printed, I from the chosen fit).

    label: always "estimated" (model output). The source string says
    "Table 5 p.42 as printed" or "our count", plus "extrapolated fit" when
    D > 71, i.e. beyond the range where we assume the fits hold (fit range
    taken as D <= 71, assumed; the paper states no fit range;
    fit_extrapolated).
    """
    if sieve == NV:
        log2_L = nv_log2_L(D)
        log2_adds = math.log2(D) + 2 * log2_L
        if nv_mult == "ours":
            log2_mults = math.log2(0.5 * D) + 2 * log2_L
            src = (f"{PAPER} Table 5 p.42 as printed for adds; mults "
                   f"(1/2) D|L|^2 estimated (our count: |L|^2/2 pairs, D "
                   f"mults each; matches the LSH rows of Table 5 p.42); "
                   f"Table 5 prints (1/2) D^2|L|^2 (sensitivity "
                   f"nv_mult=printed)")
        elif nv_mult == "printed":
            log2_mults = math.log2(0.5 * D * D) + 2 * log2_L
            src = (f"{PAPER} Table 5 p.42 as printed, mults "
                   f"(1/2) D^2|L|^2 (Table 5 formula as printed, used as a "
                   f"sensitivity)")
        else:
            raise ValueError("nv_mult must be 'ours' or 'printed'")
        src += f"; |L| = D|S|, {K.NV_SIZE_SOURCE}"
        extra = {"log2_L": log2_L, "nv_mult": nv_mult}
    elif sieve == GAUSS:
        log2_L = gauss_log2_L(D)
        log2_I = gauss_log2_I(D, gauss_fit)
        log2_adds = math.log2(41 * D - 19) + log2_I + log2_L
        log2_mults = math.log2(21 * D) + log2_I + log2_L
        src = (f"{PAPER} Table 5 p.42 as printed; {K.GAUSS_SIZE_SOURCE}; "
               f"{K.GAUSS_I_SOURCE[gauss_fit]}")
        extra = {"log2_L": log2_L, "log2_I": log2_I, "gauss_fit": gauss_fit}
    else:
        raise ValueError(f"sieve must be {NV!r} or {GAUSS!r}")

    # cycles = adds * 1 + mults * 4, in log2.
    a, m = log2_adds, log2_mults + math.log2(K.CLASSICAL_MULT_CYCLES)
    hi = max(a, m)
    log2_cycles = hi + math.log2(2.0 ** (a - hi) + 2.0 ** (m - hi))
    log2_s = log2_cycles - math.log2(K.CLASSICAL_HZ)
    out = {"sieve": sieve, "D": D,
           "log2_adds": log2_adds, "log2_mults": log2_mults,
           "log2_cycles": log2_cycles, "log2_time_s": log2_s}
    out.update(extra)
    out.update({
        "extrapolated": fit_extrapolated(D),
        # estimated: model output.
        "label": "estimated",
        "source": f"{src}; {K.CLASSICAL_SOURCE}; {fit_range_text(D)}",
        "cost_kind": "classical",
        "qram_model": "not applicable (classical)",
        "ec_model": "not applicable (classical)",
    })
    return out

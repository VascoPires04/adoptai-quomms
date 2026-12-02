"""QAOA on the shortest vector problem: a toy demonstration (measured in exact simulation).

SVP as an optimisation problem: find integer x != 0 that minimises E(x) = ||x B||^2 = x G x^T,
G = B B^T (rows of B are the basis). This script writes that as a diagonal cost Hamiltonian on
qubits and runs QAOA (Farhi, Goldstone, Gutmann 2014) on small q-ary lattices.

Encoding (the "naive" 2-qubit mapping; cf. Albrecht, Prokop, Shen, Wallden, Quantum 7, 933 (2023)):
  x_i = z_{i,0} - z_{i,1} in {-1, 0, 1}, z the qubit values. Qubit 2i is z_{i,0}, qubit 2i+1 is z_{i,1}.
  So d coefficients use n = 2d qubits, and only lattice vectors with all |x_i| <= 1 (in the
  LLL-reduced basis) can be found. Instances are chosen so that the shortest vector is such a
  vector AND is not already a basis vector (non-trivial, as in M7).
Zero vector: x = 0 has energy 0 and would be the ground state. It gets the penalty
  P = ||b_1||^2 + 1, an upper bound on lambda_1^2 that needs no knowledge of the answer, so every
  shortest nonzero vector stays strictly below it.
QAOA: |+>^n, then p layers of exp(-i gamma_l H_C) and exp(-i beta_l sum X). H_C = E / P (scaled).
  Parameters by COBYLA from 8 random starts per (instance, p), plus a warm start from depth p - 1;
  two objectives:
    mean    the expectation <H_C> (standard QAOA)
    cvar    CVaR at alpha = 0.1, the mean of the best 10% of the distribution (Barkoutsos et al.,
            Quantum 4, 256 (2020))
  Reported: P(success) = probability that one measurement returns a shortest nonzero vector (+v or -v,
  every bit pattern that decodes to it), against the same probability for a uniformly random bit
  string, and the classical brute-force count 3^d - 1. Also the number of objective evaluations
  the optimiser used (each one is an expectation value; on hardware it would need many shots).
Grover on the same register, for comparison: mark every bit string with E = lambda_1^2 (M of the
  N = 2^n strings) and apply k Grover iterations; P(success) = sin^2((2k+1) theta), sin^2 theta = M/N
  (exact). One Grover iteration and one QAOA layer each apply the cost function once. Grover needs
  the threshold lambda_1^2 (in practice a bound such as 1.05 GH, as in M7); QAOA does not.
Simulation: exact statevector in numpy (diagonal phase + one 2x2 rotation per qubit); cross-checked
  against Qiskit's Statevector of the real circuit (H, PauliEvolutionGate, RX) at the optimum, which
  is also transpiled to {cx, rz, sx, x} for gate counts.

Labels: P(success), energies and gate counts are measured (exact simulation of these circuits).
This is not an attack and is not evidence of a speed-up: at d <= 6 classical brute force checks
at most 728 vectors. Run: qpython -m quantum.qaoa_svp (about 35 minutes)
Writes results/quantum/qaoa_svp.csv, qaoa_svp_summary.csv, qaoa_svp.png, qaoa_svp_landscape.png.
qpython -m quantum.qaoa_svp --figures redraws the figures from the two CSVs (the state in the right
panel is rebuilt from the stored angles and checked against the stored P(success)).
"""
import csv
import itertools
import math
import os
import time

import numpy as np
from scipy.optimize import minimize

from .lattice_toy import lll, qary_basis
from .plotstyle import SERIES, note, plt

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "quantum")
Q = 3329                    # ML-KEM modulus, as in the rest of quantum/
DIMS = (4, 5, 6)
# Seeds of the non-trivial instances (found by find_instances(d, 3, seed0=100 d); such instances are
# rare after LLL at these sizes: d = 4 has only two below seed 5400). Re-checked at run time.
SEEDS = {4: [3060, 3393], 5: [1444, 4005, 5374], 6: [1348, 1377, 1679]}
P_MAX = 6
STARTS = 8
ALPHA = 0.1


# ---------------------------------------------------------------- instances

def decode_table(d):
    """x for every basis state index k (qubit j = bit j of k): x_i = z_{2i} - z_{2i+1}."""
    n = 2 * d
    k = np.arange(2 ** n)
    bits = (k[:, None] >> np.arange(n)[None, :]) & 1
    return bits[:, 0::2] - bits[:, 1::2]


def find_instances(d, count, seed0=0):
    """Non-trivial LLL-reduced q-ary instances whose shortest vector has all |x_i| <= 1."""
    out, seed = [], seed0
    # exact shortest vector: all coefficients in [-3, 3]^d (enough after LLL at d <= 6), vectorised
    grid = np.array([x for x in itertools.product(range(-3, 4), repeat=d) if any(x)], dtype=np.int64)
    while len(out) < count and seed < seed0 + 5000:
        rng = np.random.default_rng(seed)
        B = lll(qary_basis(d, Q, rng))
        G = B @ B.T
        e = np.einsum("ki,ij,kj->k", grid, G, grid)
        best = int(e.min())
        arg = list(grid[e == best])
        nontrivial = all(int(np.count_nonzero(x)) > 1 for x in arg)
        small = all(np.abs(x).max() <= 1 for x in arg)
        if nontrivial and small:
            out.append({"key": "d%d_s%d" % (d, seed), "d": d, "seed": seed, "B": B, "G": G,
                        "lambda1_2": best, "b1_2": int(B[0] @ B[0]), "svs": arg})
        seed += 1
    return out


def energies(inst):
    X = decode_table(inst["d"])
    E = np.einsum("ki,ij,kj->k", X, inst["G"], X).astype(float)
    zero = ~X.any(axis=1)
    P = inst["b1_2"] + 1
    E[zero] = P
    success = E == inst["lambda1_2"]
    return E, P, success, X


# ---------------------------------------------------------------- exact QAOA simulation

def qaoa_state(h, gammas, betas, n):
    psi = np.full(2 ** n, 2 ** (-n / 2), dtype=complex)
    for g, b in zip(gammas, betas):
        psi = psi * np.exp(-1j * g * h)
        c, s = math.cos(b), -1j * math.sin(b)           # exp(-i b X) = RX(2b) = [[c, s], [s, c]]
        for q in range(n):
            t = psi.reshape(-1, 2, 2 ** q)              # middle axis = qubit q
            psi = (c * t + s * t[:, ::-1, :]).reshape(-1)
    return psi


def objective(h, probs, kind):
    if kind == "mean":
        return float(probs @ h)
    order = np.argsort(h, kind="stable")
    cum = np.cumsum(probs[order])
    k = int(np.searchsorted(cum, ALPHA))
    w = probs[order][: k + 1].copy()
    w[-1] -= cum[k] - ALPHA if k < len(cum) else 0.0
    return float(w @ h[order][: k + 1] / ALPHA)


def optimise(h, n, p, kind, rng, warm=None):
    """COBYLA from STARTS random points, plus (p > 1) the previous depth's optimum with one layer
    appended (warm start), so a deeper circuit never does worse than the shallower one it contains."""
    def f(th):
        psi = qaoa_state(h, th[:p], th[p:], n)
        return objective(h, np.abs(psi) ** 2, kind)
    starts = [np.concatenate([rng.uniform(0, math.pi, p), rng.uniform(0, math.pi / 2, p)]) for _ in range(STARTS)]
    if warm is not None:
        g, b = warm[:p - 1], warm[p - 1:]
        starts.insert(0, np.concatenate([g, [g[-1]], b, [0.0]]))
    best, nfev = None, 0
    for x0 in starts:
        r = minimize(f, x0, method="COBYLA", options={"maxiter": 200 * p, "rhobeg": 0.3})
        nfev += int(r.nfev)
        if best is None or r.fun < best.fun:
            best = r
    return best.x, nfev


def grover(p_marked, k):
    """Exact success probability of k Grover iterations when a fraction p_marked of the strings is
    marked, and the iteration count that maximises it."""
    theta = math.asin(math.sqrt(p_marked))
    return math.sin((2 * k + 1) * theta) ** 2, int(round(math.pi / (4 * theta) - 0.5))


# ---------------------------------------------------------------- Qiskit cross-check and gate counts

def qiskit_check(inst, h, gammas, betas, psi_np):
    from qiskit import QuantumCircuit, transpile
    from qiskit.circuit.library import PauliEvolutionGate
    from qiskit.quantum_info import SparsePauliOp, Statevector
    n = 2 * inst["d"]
    # Walsh-Hadamard transform of the diagonal: h = sum_S c_S Z_S (exact)
    c = h.astype(float).copy()
    step = 1
    while step < len(c):
        for i in range(0, len(c), 2 * step):
            a, b = c[i:i + step].copy(), c[i + step:i + 2 * step].copy()
            c[i:i + step], c[i + step:i + 2 * step] = a + b, a - b
        step *= 2
    c /= len(c)
    terms = []
    for S, coef in enumerate(c):
        if S == 0 or abs(coef) < 1e-12:
            continue
        label = "".join("Z" if (S >> (n - 1 - j)) & 1 else "I" for j in range(n))
        terms.append((label, coef))
    op = SparsePauliOp.from_list(terms)
    qc = QuantumCircuit(n)
    qc.h(range(n))
    for g, b in zip(gammas, betas):
        qc.append(PauliEvolutionGate(op, time=g), range(n))
        qc.rx(2 * b, range(n))
    sv = Statevector.from_instruction(qc).data
    # global phase from the dropped identity term c_0
    sv = sv * np.exp(-1j * c[0] * sum(gammas))
    err = float(np.max(np.abs(sv - psi_np)))
    tq = transpile(qc, basis_gates=["cx", "rz", "sx", "x"], optimization_level=1, seed_transpiler=1)
    ops = tq.count_ops()
    return err, len(terms), max(lbl.count("Z") for lbl, _ in terms), int(ops.get("cx", 0)), tq.depth()


# ---------------------------------------------------------------- figures

def landscape_figure(path):
    """2D picture for slides: E(x) = ||x B||^2 over integer x in a small window, one d=2 lattice."""
    rng = np.random.default_rng(7)
    B = lll(qary_basis(2, 97, rng))
    G = B @ B.T
    r = 4
    xs = np.arange(-r, r + 1)
    E = np.array([[np.array([a, b]) @ G @ np.array([a, b]) for a in xs] for b in xs], dtype=float)
    Ez = E.copy()
    Ez[r, r] = np.nan
    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    im = ax.imshow(np.sqrt(Ez), origin="lower", extent=(-r - .5, r + .5, -r - .5, r + .5), cmap="viridis_r")
    m = np.nanmin(Ez)
    for (i, j) in zip(*np.where(Ez == m)):
        ax.plot(xs[j], xs[i], marker="o", ms=14, mfc="none", mec=SERIES[1], mew=2)
    ax.plot(0, 0, marker="x", ms=10, color=SERIES[7], mew=2)
    ax.set_xlabel("coefficient x1")
    ax.set_ylabel("coefficient x2")
    ax.set_title("Length ||x1 b1 + x2 b2|| over integer coefficients\n(circles: shortest vector, x: zero vector, excluded)")
    fig.colorbar(im, ax=ax, label="vector length")
    note(fig, "illustration, d = 2, q = 97")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    t0 = time.time()
    for d in DIMS:
        insts = [i for s in SEEDS[d] for i in find_instances(d, 1, seed0=s)]
        assert [i["seed"] for i in insts] == SEEDS[d], "instance seeds changed"
        for inst in insts:
            n = 2 * d
            E, P, success, X = energies(inst)
            h = E / P
            p_uniform = float(success.mean())
            for kind in ("mean", "cvar"):
                rng = np.random.default_rng(inst["seed"] * 7 + (kind == "cvar"))
                th = None
                for p in range(1, P_MAX + 1):
                    th, nfev = optimise(h, n, p, kind, rng, warm=th)
                    g_p, g_kopt = grover(p_uniform, p)
                    psi = qaoa_state(h, th[:p], th[p:], n)
                    probs = np.abs(psi) ** 2
                    ps = float(probs[success].sum())
                    row = {"key": inst["key"], "d": d, "qubits": n, "objective": kind, "p": p,
                           "lambda1_2": inst["lambda1_2"], "b1_2": inst["b1_2"], "penalty": P,
                           "n_shortest": len(inst["svs"]), "p_success": ps, "p_uniform": p_uniform,
                           "gain_over_uniform": ps / p_uniform,
                           "shots_expected_qaoa": 1 / ps if ps > 0 else float("inf"),
                           "shots_expected_uniform": 1 / p_uniform,
                           "classical_bruteforce_vectors": 3 ** d - 1,
                           "p_zero_vector": float(probs[~X.any(axis=1)].sum()),
                           "optimiser_evaluations": nfev,
                           "grover_p_success_same_k": g_p, "grover_optimal_k": g_kopt,
                           "grover_p_success_optimal_k": grover(p_uniform, g_kopt)[0],
                           "mean_energy_over_lambda1_2": float(probs @ E / inst["lambda1_2"]),
                           "gammas": " ".join("%.6f" % g for g in th[:p]), "betas": " ".join("%.6f" % b for b in th[p:])}
                    if kind == "cvar" and p == P_MAX:
                        err, nterms, maxw, cx, depth = qiskit_check(inst, h, th[:p], th[p:], psi)
                        row.update({"qiskit_max_amp_error": err, "pauli_terms": nterms, "max_pauli_weight": maxw,
                                    "cx_count": cx, "depth": depth})
                    rows.append(row)
                    print("%-9s %-4s p=%d  P(success) %.4f  uniform %.4f  x%.1f" % (
                        inst["key"], kind, p, ps, p_uniform, ps / p_uniform), flush=True)
    keys = sorted({k for r in rows for k in r}, key=lambda k: list(rows[0]).index(k) if k in rows[0] else 99)
    with open(os.path.join(OUT, "qaoa_svp.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})

    # summary: medians per (d, objective, p)
    summ = []
    for d in DIMS:
        for kind in ("mean", "cvar"):
            for p in range(1, P_MAX + 1):
                rs = [r for r in rows if r["d"] == d and r["objective"] == kind and r["p"] == p]
                if rs:
                    summ.append({"d": d, "qubits": 2 * d, "objective": kind, "p": p, "instances": len(rs),
                                 "median_p_success": float(np.median([r["p_success"] for r in rs])),
                                 "median_p_uniform": float(np.median([r["p_uniform"] for r in rs])),
                                 "median_gain_over_uniform": float(np.median([r["gain_over_uniform"] for r in rs])),
                                 "median_grover_p_success_same_k": float(np.median([r["grover_p_success_same_k"] for r in rs])),
                                 "median_grover_optimal_k": float(np.median([r["grover_optimal_k"] for r in rs])),
                                 "median_optimiser_evaluations": float(np.median([r["optimiser_evaluations"] for r in rs])),
                                 "classical_bruteforce_vectors": 3 ** d - 1})
    with open(os.path.join(OUT, "qaoa_svp_summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0]))
        w.writeheader()
        for r in summ:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})

    make_figures(rows, summ)
    print("done in %.0f s" % (time.time() - t0))


def make_figures(rows, summ):
    """Left: median P(success) against depth, QAOA and Grover. Right: what one measurement returns on the
    largest instance (CVaR, p = P_MAX), rebuilt from the stored angles. Works on rows read back from CSV."""
    num = lambda r, k: float(r[k])
    fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.2))
    ax = axs[0]
    for i, d in enumerate(DIMS):
        for kind, ls, mk in (("mean", "--", "o"), ("cvar", "-", "o")):
            sr = [r for r in summ if int(r["d"]) == d and r["objective"] == kind]
            ax.plot([int(r["p"]) for r in sr], [num(r, "median_p_success") for r in sr], ls=ls, marker=mk, ms=5,
                    color=SERIES[i])
        u = [r for r in summ if int(r["d"]) == d and r["objective"] == "mean"]
        ax.axhline(num(u[0], "median_p_uniform"), color=SERIES[i], lw=1, ls=":")
        ax.plot([int(r["p"]) for r in u], [num(r, "median_grover_p_success_same_k") for r in u], ls=(0, (1, 1.5)),
                marker="s", ms=4, color=SERIES[i], alpha=.8)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=SERIES[i], lw=6, label="d = %d (%d qubits)" % (d, 2 * d)) for i, d in enumerate(DIMS)]
    handles += [Line2D([], [], color="0.35", ls=(0, (1, 1.5)), marker="s", ms=4, label="Grover, same register"),
                Line2D([], [], color="0.35", ls="-", marker="o", ms=5, label="QAOA, CVaR 10 %"),
                Line2D([], [], color="0.35", ls="--", marker="o", ms=5, label="QAOA, mean energy"),
                Line2D([], [], color="0.35", ls=":", lw=1, label="random bit string")]
    ax.legend(handles=handles, loc="upper left", fontsize=7, ncol=2)
    ax.set_ylim(0, 1.18)
    ax.set_xlabel("QAOA depth p  /  Grover iterations k  (each applies the cost function once)")
    ax.set_ylabel("P(one shot returns a shortest vector)")
    ax.set_title("Success per shot, median over instances")

    # right panel: rebuild the state of the largest instance from its stored angles
    big = [r for r in rows if int(r["d"]) == max(DIMS) and r["objective"] == "cvar" and int(r["p"]) == P_MAX]
    row = sorted(big, key=lambda r: r["key"])[-1]
    seed = int(row["key"].split("_s")[1])
    inst = find_instances(max(DIMS), 1, seed0=seed)[0]
    E, P, success, X = energies(inst)
    th = [float(x) for x in str(row["gammas"]).split()] + [float(x) for x in str(row["betas"]).split()]
    probs = np.abs(qaoa_state(E / P, th[:P_MAX], th[P_MAX:], 2 * max(DIMS))) ** 2
    ps = float(probs[success].sum())
    assert abs(ps - num(row, "p_success")) < 2e-3, (ps, row["p_success"])
    zero = ~X.any(axis=1)
    uni = np.full(len(probs), 1 / len(probs))
    L = np.sqrt(E[~zero] / inst["lambda1_2"])
    bins = np.concatenate([[0.97, 1.03], np.linspace(1.03, float(np.percentile(L, 99)), 25)[1:]])
    ax = axs[1]
    ax.hist(L, bins=bins, weights=probs[~zero], color=SERIES[1], alpha=.85, label="QAOA, CVaR, p = %d" % P_MAX)
    ax.hist(L, bins=bins, weights=uni[~zero], histtype="step", color=SERIES[0], lw=2, label="random bit string")
    ax.text(0.97, 0.97, "shortest vector: QAOA %.1f %%, random %.1f %%\nzero vector (left out): QAOA %.1f %%, random %.1f %%"
            % (100 * ps, 100 * float(uni[success].sum()), 100 * float(probs[zero].sum()), 100 * float(uni[zero].sum())),
            transform=ax.transAxes, ha="right", va="top", fontsize=7.5)
    ax.set_xlabel("measured length / shortest length (first bar: the shortest vector)")
    ax.set_ylabel("probability")
    ax.set_title("What one measurement returns, %s" % row["key"])
    ax.legend(loc="upper right", bbox_to_anchor=(1, 0.86), fontsize=7.5)
    note(fig, "measured: exact statevector simulation; q-ary lattices, q = 3329, LLL, d = 4-6; "
              "Grover: exact sin^2((2k+1)theta) on the same register; classical brute force: at most 3^d - 1 = 728 vectors")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(os.path.join(OUT, "qaoa_svp.png"), dpi=160)
    plt.close(fig)
    landscape_figure(os.path.join(OUT, "qaoa_svp_landscape.png"))


def figures_from_csv():
    with open(os.path.join(OUT, "qaoa_svp.csv")) as f:
        rows = list(csv.DictReader(f))
    with open(os.path.join(OUT, "qaoa_svp_summary.csv")) as f:
        summ = list(csv.DictReader(f))
    make_figures(rows, summ)
    print("figures redrawn")


if __name__ == "__main__":
    import sys
    figures_from_csv() if "--figures" in sys.argv[1:] else main()

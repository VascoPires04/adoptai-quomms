"""Toy (not evidence): at small ring degree, classical lattice reduction finds the rank-one
submodule that a Module-LWE key generates in the module embedding lattice. That submodule is the
object paper 1 (QL26) gets from its quantum canonical-filtration algorithm (Proposition 11.11,
Theorem 11.14); here BKZ stands in for the quantum step. This is the classical primal attack at
toy size: it illustrates the structure and says nothing about cost at n = 256.

Run from the repo root inside the container (needs fpylll and numpy):
    python toy/ql26_slopes.py [--n 8 16] [--seeds 10] [--beta-max 40] [--w 1 half]
Writes results/toy_ql26_slopes.csv (label: measured, toy). --w takes integers or "half"
(w = round(lambda_q / 2), the factor of Proposition 11.11 with ndmin replaced by nd).
At n = 32 (rank 160) the 2016 estimate asks for BKZ block size about 70, beyond this toy.

Instance (ML-KEM-512 shape): d = m = 2, s and e from CBD(3), q = the least prime >= 13 n,
A uniform. Embedding lattice X = (Lambda_A x 0) + R (t, 1) with integer factor w (Definition
11.9), as a Z-lattice of rank (d + m + 1) n. Its key vector is v = (-s, e, w), and the key's
submodule is L = R v. After LLL and after each BKZ tour with block sizes 10, 15, ... the first
basis vector b1 is tested for b1 in L: its last block must be w c for some c in R, and then
b1 = c v. If c = +-x^i the key is read off b1.
"""
import argparse
import csv
import math
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from quantum.model import ql26  # noqa: E402
from quantum.model.ql26_keys import nd_embedding, nd_rank_one, spectrum  # noqa: E402

OUT_CSV = REPO / "results" / "toy_ql26_slopes.csv"
D_RANK, M_SAMPLES, ETA = 2, 2, 3


def negacyclic(a, b):
    """a * b in Z[x]/(x^n + 1), integer coefficients."""
    n = len(a)
    c = np.convolve(a, b)
    out = c[:n].copy()
    out[: len(c) - n] -= c[n:]
    return out


def shift(a, i):
    """x^i * a in Z[x]/(x^n + 1)."""
    return negacyclic(np.eye(1, len(a), i, dtype=np.int64)[0], a)


def instance(n, seed):
    q = n * 13
    while not ql26.is_prime(q):
        q += 1
    rng = np.random.Generator(np.random.PCG64([seed, n]))
    A = rng.integers(0, q, size=(M_SAMPLES, D_RANK, n), dtype=np.int64)
    s = (rng.binomial(ETA, 0.5, (D_RANK, n)) - rng.binomial(ETA, 0.5, (D_RANK, n))).astype(np.int64)
    e = (rng.binomial(ETA, 0.5, (M_SAMPLES, n)) - rng.binomial(ETA, 0.5, (M_SAMPLES, n))).astype(np.int64)
    u = np.array([(sum(negacyclic(A[i, j], s[j]) for j in range(D_RANK)) + e[i]) % q
                  for i in range(M_SAMPLES)])
    return q, A, s, e, u


def embedding_basis(n, q, A, u, w):
    """Rows of a Z-basis of X: (x^i f_j, A x^i f_j), (0, q x^i f'_l), x^i (0, u, w)."""
    dim = (D_RANK + M_SAMPLES + 1) * n
    rows = []
    for j in range(D_RANK):
        for i in range(n):
            r = np.zeros(dim, dtype=np.int64)
            r[j * n + i] = 1
            for l in range(M_SAMPLES):
                r[(D_RANK + l) * n:(D_RANK + l + 1) * n] = shift(A[l, j], i) % q
            rows.append(r)
    for l in range(M_SAMPLES):
        for i in range(n):
            r = np.zeros(dim, dtype=np.int64)
            r[(D_RANK + l) * n + i] = q
            rows.append(r)
    for i in range(n):
        r = np.zeros(dim, dtype=np.int64)
        for l in range(M_SAMPLES):
            r[(D_RANK + l) * n:(D_RANK + l + 1) * n] = shift(u[l], i) % q
        r[(D_RANK + M_SAMPLES) * n + i] = w
        rows.append(r)
    return [list(map(int, r)) for r in rows]


def in_key_submodule(b1, n, s, e, w):
    """(member, c): b1 = c (-s, e, w) for some c in R? c from the last block."""
    b1 = np.array(b1, dtype=np.int64)
    last = b1[(D_RANK + M_SAMPLES) * n:]
    if np.any(last % w):
        return False, None
    c = last // w
    if not np.any(c):
        return False, None
    parts = [-s[j] for j in range(D_RANK)] + [e[l] for l in range(M_SAMPLES)]
    expect = np.concatenate([negacyclic(c, p) for p in parts] + [w * c])
    return bool(np.array_equal(expect, b1)), c


def run_one(n, seed, beta_max, w_spec):
    from fpylll import BKZ, LLL, IntegerMatrix

    q, A, s, e, u = instance(n, seed)
    lam = q ** (M_SAMPLES / (D_RANK + M_SAMPLES))
    w = max(1, round(lam / 2)) if w_spec == "half" else int(w_spec)
    v = np.concatenate([-s.ravel(), e.ravel()]).astype(float)
    norm_v = math.sqrt(float(v @ v) + w * w)
    spec = spectrum(np.concatenate([-s, e]).astype(float)[None]).sum(axis=1)
    density = float(nd_rank_one(spec, w)[0] / nd_embedding(lam, D_RANK + M_SAMPLES, w))
    M = IntegerMatrix.from_matrix(embedding_basis(n, q, A, u, w))
    t0 = time.time()
    LLL.reduction(M)
    found, c = in_key_submodule(list(M[0]), n, s, e, w)
    beta_found = "LLL" if found else ""
    beta = 10
    while not found and beta <= beta_max:
        BKZ.reduction(M, BKZ.Param(block_size=beta, max_loops=8,
                                   flags=BKZ.MAX_LOOPS | BKZ.AUTO_ABORT))
        found, c = in_key_submodule(list(M[0]), n, s, e, w)
        if found:
            beta_found = beta
        beta += 5
    secs = time.time() - t0
    b1 = np.array(list(M[0]), dtype=float)
    monomial = bool(found and np.count_nonzero(c) == 1 and abs(int(c[np.nonzero(c)][0])) == 1)
    return {
        "n": n, "q": q, "d": D_RANK, "m": M_SAMPLES, "eta": ETA, "w_rule": w_spec, "w": w,
        "seed": seed,
        "dim": (D_RANK + M_SAMPLES + 1) * n, "lambda_q": lam, "norm_key_vector": norm_v,
        "density_ratio": density, "b1_in_key_submodule": found, "found_at": beta_found,
        "key_read_off": monomial, "norm_b1": float(math.sqrt(b1 @ b1)), "seconds": secs,
        "label": "measured (toy, not evidence)",
    }


COLUMNS = ["n", "q", "d", "m", "eta", "w_rule", "w", "seed", "dim", "lambda_q", "norm_key_vector",
           "density_ratio", "b1_in_key_submodule", "found_at", "key_read_off", "norm_b1",
           "seconds", "label"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, nargs="+", default=[8, 16])
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--beta-max", type=int, default=40)
    ap.add_argument("--w", nargs="+", default=["1", "half"],
                    help='embedding factors: integers or "half" (round(lambda_q / 2))')
    ap.add_argument("--out", default=str(OUT_CSV))
    args = ap.parse_args(argv)
    for w in args.w:
        if w != "half" and not w.isdigit():
            raise SystemExit(f'--w {w}: give a positive integer or "half"')
    rows = []
    for n in args.n:
        if n & (n - 1):
            raise SystemExit(f"n = {n} is not a power of two")
        for w_spec in args.w:
            for seed in range(1, args.seeds + 1):
                r = run_one(n, seed, args.beta_max, w_spec)
                rows.append(r)
                print(f"n={n:<3} w={r['w']:<3} seed={seed:<2} dim={r['dim']:<4} q={r['q']:<5} "
                      f"nd(L)/nd(X)={r['density_ratio']:.3f} |v|={r['norm_key_vector']:.2f} "
                      f"|b1|={r['norm_b1']:.2f} in L: {r['b1_in_key_submodule']} at "
                      f"{r['found_at'] or '-'} key read off: {r['key_read_off']} "
                      f"({r['seconds']:.1f} s)", flush=True)
    with open(args.out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=COLUMNS)
        wr.writeheader()
        for r in rows:
            wr.writerow({c: (f"{r[c]:.4f}" if isinstance(r[c], float) else r[c]) for c in COLUMNS})
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

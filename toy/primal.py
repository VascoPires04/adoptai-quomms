import random
import numpy as np
import argparse
import time


def cbd(rng, eta):
    # centered binomial sample: sum of eta differences of two random bits
    return sum(rng.randint(0, 1) - rng.randint(0, 1) for _ in range(eta))


def gen_instance(n, m, q, eta, seed):
    # LWE instance: secret s, error e, public matrix A, and b = A.s + e (mod q)
    rng = random.Random(seed)
    s = [cbd(rng, eta) for _ in range(n)]
    e = [cbd(rng, eta) for _ in range(m)]
    A = [[rng.randrange(q) for _ in range(n)] for _ in range(m)]
    An = np.array(A, dtype=np.int64)
    b = (An @ np.array(s, dtype=np.int64) + np.array(e, dtype=np.int64)) % q
    return s, e, An, b


def build_basis(n, m, q, A, b):
    # embedding lattice of dimension m + n + 1; it contains the short vector (e | s | 1)
    d = m + n + 1
    rows = []
    for i in range(m):
        r = [0] * d
        r[i] = q
        rows.append(r)
    for j in range(n):
        r = [0] * d
        for i in range(m):
            r[i] = int((-A[i][j]) % q)
        r[m + j] = 1
        rows.append(r)
    r = [0] * d
    for i in range(m):
        r[i] = int(b[i])
    r[d - 1] = 1
    rows.append(r)
    return rows


def find_needle(rows, n, m, q, eta, A, b):
    # look for a row with last coordinate +-1 whose entries are small
    # and that satisfies A.s + e = b (mod q)
    for r in rows:
        t = r[-1]
        if abs(t) != 1:
            continue
        x = [t * v for v in r[:m]]
        y = [t * v for v in r[m:m + n]]
        if max(abs(v) for v in x) > eta or max(abs(v) for v in y) > eta:
            continue
        s = np.array(y, dtype=np.int64)
        e = np.array(x, dtype=np.int64)
        if np.all((A @ s + e - b) % q == 0):
            return [int(v) for v in s], [int(v) for v in e]
    return None


def to_rows(B):
    return [[B[i, j] for j in range(B.ncols)] for i in range(B.nrows)]


def run_attack(rows, A, b, a):
    # LLL first, then BKZ with increasing block size until the needle appears
    from fpylll import IntegerMatrix, LLL, BKZ

    t0 = time.time()
    B = IntegerMatrix.from_matrix(rows)
    LLL.reduction(B)
    found = find_needle(to_rows(B), a.n, a.m, a.q, a.eta, A, b)
    print(f"LLL: {'needle found' if found else 'nothing'} ({time.time() - t0:.1f}s)", flush=True)
    if found:
        return found, 2, time.time() - t0

    beta = a.bstart
    while beta <= a.bmax:
        tb = time.time()
        par = BKZ.Param(block_size=beta, strategies=BKZ.DEFAULT_STRATEGY,
                        max_loops=a.loops, flags=BKZ.MAX_LOOPS | BKZ.AUTO_ABORT)
        BKZ.reduction(B, par, float_type=a.ft, precision=a.prec)
        found = find_needle(to_rows(B), a.n, a.m, a.q, a.eta, A, b)
        print(f"BKZ-{beta}: {'NEEDLE FOUND' if found else 'nothing'}  "
              f"(+{time.time() - tb:.1f}s, total {time.time() - t0:.1f}s)", flush=True)
        if found:
            return found, beta, time.time() - t0
        beta += a.step
    return None, None, time.time() - t0


def main():
    ap = argparse.ArgumentParser(description="Primal (uSVP) attack on small LWE instances")
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--m", type=int, required=True)
    ap.add_argument("--q", type=int, default=3329)
    ap.add_argument("--eta", type=int, default=3)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--bstart", type=int, default=10)
    ap.add_argument("--bmax", type=int, default=80)
    ap.add_argument("--step", type=int, default=2)
    ap.add_argument("--loops", type=int, default=8)
    ap.add_argument("--ft", type=str, default="long double")
    ap.add_argument("--prec", type=int, default=0)
    a = ap.parse_args()

    s, e, A, b = gen_instance(a.n, a.m, a.q, a.eta, a.seed)
    rows = build_basis(a.n, a.m, a.q, A, b)
    print(f"instance: n={a.n} m={a.m} q={a.q} eta={a.eta} seed={a.seed} dim={len(rows)}", flush=True)

    found, beta_found, total = run_attack(rows, A, b, a)
    if found:
        print(f"recovered secret equals the true secret: {found[0] == s}")
    print(f"RESULT,n={a.n},m={a.m},q={a.q},eta={a.eta},seed={a.seed},beta={beta_found},time={total:.1f}")


if __name__ == "__main__":
    main()

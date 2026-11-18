import argparse
import math
import random
import time
import numpy as np
from primal import cbd, gen_instance


def build_dual_basis(n, m, q, A):
    d = m + n
    rows = []
    for i in range(m):
        r = [0] * d
        r[i] = 1
        for j in range(n):
            r[m + j] = int(A[i][j]) % q
        rows.append(r)
    for j in range(n):
        r = [0] * d
        r[m + j] = q
        rows.append(r)
    return rows


def reduce_basis(rows, beta, loops=8, ft="long double", prec=0):
    if beta <= 0:
        return [list(r) for r in rows]

    from fpylll import IntegerMatrix, LLL, BKZ
    B = IntegerMatrix.from_matrix(rows)
    LLL.reduction(B)
    if beta > 2:
        par = BKZ.Param(block_size=beta, strategies=BKZ.DEFAULT_STRATEGY,
                        max_loops=loops, flags=BKZ.MAX_LOOPS | BKZ.AUTO_ABORT)
        BKZ.reduction(B, par, float_type=ft, precision=prec)
    return [[B[i, j] for j in range(B.ncols)] for i in range(B.nrows)]


def shortest_rows(rows, k):
    rows = [r for r in rows if any(r)]
    rows.sort(key=lambda r: sum(x * x for x in r))
    return rows[:k]


def dual_score(rows, b, m, q):
    total = 0.0
    for r in rows:
        w = r[:m]
        v = sum(w[i] * int(b[i]) for i in range(m)) % q
        total += math.cos(2 * math.pi * v / q)
    return total / len(rows)


def predicted_bias(rows, q, eta):
    sigma2 = eta / 2
    vals = []
    for r in rows:
        L2 = sum(x * x for x in r)
        vals.append(math.exp(-2 * math.pi ** 2 * sigma2 * L2 / q ** 2))
    return sum(vals) / len(vals)


def main():
    p = argparse.ArgumentParser(description="Distinguidor dual em instâncias pequenas de LWE")
    p.add_argument("--n", type=int, required=True)
    p.add_argument("--m", type=int, required=True)
    p.add_argument("--q", type=int, default=3329)
    p.add_argument("--eta", type=int, default=3)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--betas", default="0,2,10,20,30",
                   help="lista de beta separada por vírgulas (0 = sem redução, 2 = LLL)")
    p.add_argument("--top", type=int, default=50, help="quantos vetores curtos usar no score")
    p.add_argument("--randoms", type=int, default=30, help="quantos b aleatórios para comparar")
    p.add_argument("--loops", type=int, default=8)
    p.add_argument("--ft", default="long double")
    p.add_argument("--prec", type=int, default=0)
    a = p.parse_args()

    s, e, A, b = gen_instance(a.n, a.m, a.q, a.eta, a.seed)
    rng = random.Random(a.seed + 1000)
    randoms = [[rng.randrange(a.q) for _ in range(a.m)] for _ in range(a.randoms)]
    base = build_dual_basis(a.n, a.m, a.q, A)
    print(f"instancia: n={a.n} m={a.m} q={a.q} eta={a.eta} seed={a.seed} top={a.top}")
    print(f"{'beta':>5} {'|v1|':>8} {'previsto':>9} {'verdadeiro':>11} {'aleat.max':>10} "
          f"{'ruido 1/sqrt(2K)':>17} {'z-score':>8} {'tempo(s)':>9}  separa?")

    for beta in [int(x) for x in a.betas.split(",")]:
        t0 = time.time()
        try:
            red = reduce_basis(base, beta, a.loops, a.ft, a.prec)
        except Exception as ex:
            print(f"{beta:>5}  falhou: {ex}")
            continue
        dt = time.time() - t0
        top = shortest_rows(red, a.top)
        K = len(top)
        v1 = math.sqrt(sum(x * x for x in top[0]))
        true = dual_score(top, b, a.m, a.q)
        rnd = [dual_score(top, rb, a.m, a.q) for rb in randoms]
        noise = 1 / math.sqrt(2 * K)
        z = true / noise
        sep = "SIM" if true > max(rnd) and z > 4 else "nao"
        print(f"{beta:>5} {v1:>8.1f} {predicted_bias(top, a.q, a.eta):>9.3f} {true:>11.3f} "
              f"{max(rnd):>10.3f} {noise:>17.3f} {z:>8.1f} {dt:>9.1f}  {sep}")


if __name__ == "__main__":
    main()
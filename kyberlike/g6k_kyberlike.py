#!/usr/bin/env python
"""Primal attack with G6K on Kyber-like LWE instances: measure the BKZ block size at success.

Instance: b = A s + e mod q, A uniform, s and e centered binomial (eta = 3 for ML-KEM-512),
q = 3329. The lattice has dimension m + n + 1 and contains the short vector (e, s, 1).

The reduction is progressive: BKZ tours with growing block size (fpylll below 51, G6K
pump-and-jump BKZ from 51). After each tour we check whether the first basis vector is
the planted vector (e, s, 1). The block size of that tour is the measured beta, the same
quantity as the beta the lattice-estimator predicts. No extra "large SVP" pump is used,
so that the attack is plain BKZ, as the estimator models it.

Usage (inside the container, from /work):
  python kyberlike/g6k_kyberlike.py --n 50 --m 50 --seed 1 --threads 4
"""
import argparse
import csv
import os
import sys
import time

from kyber_instance import make_instance, embedding_rows, planted_vector

# m = d - n - 1, where n, d come from estimator/predict_kyberlike.sage (results/predict_kyberlike.txt).
EST = {  # n: (m, predicted beta)
    120: (118, 42), 130: (128, 53), 140: (135, 63), 150: (145, 72),
    160: (154, 81), 170: (162, 90),
}


def schedule(beta_max, fpylll_max=50):
    """Block sizes of the progressive reduction: 10..40 in steps of 5, then every integer."""
    return [b for b in list(range(10, 40, 5)) + list(range(40, beta_max + 1)) if b <= beta_max]


def run(n, m, seed, threads, beta_max, max_hours, out_csv, verbose, extra_dim4free=12, q=3329, eta=3):
    # G6K and fpylll are imported here so that --dry-run works without them.
    from fpylll import IntegerMatrix, BKZ as fplll_bkz
    from fpylll.algorithms.bkz2 import BKZReduction
    from g6k.algorithms.bkz import pump_n_jump_bkz_tour
    from g6k.siever import Siever
    from g6k.siever_params import SieverParams
    from g6k.utils.stats import dummy_tracer

    A, b, s, e = make_instance(n, m, q, eta, seed)
    rows = embedding_rows(A, b, q)
    v = planted_vector(rows, A, s, e, q)
    target = sum(x * x for x in v) + 0.5          # squared norm of the planted vector
    d = m + n + 1
    print("Kyber-like instance: n=%d m=%d d=%d q=%d eta=%d seed=%d" % (n, m, d, q, eta, seed))
    print("planted vector squared norm = %.0f, threads = %d, extra_dim4free = %d" % (target - 0.5, threads, extra_dim4free))
    sys.stdout.flush()

    B = IntegerMatrix.from_matrix(rows)
    g6k = Siever(B, SieverParams(threads=threads))
    print("GSO precision:", g6k.M.float_type)
    g6k.lll(0, g6k.full_n)

    def check():
        r00 = g6k.M.get_r(0, 0)
        b0 = [int(x) for x in g6k.M.B[0]]
        ok = False
        if r00 <= target:
            for sign in (1, -1):
                if [sign * x for x in b0] == v:
                    ok = True
        return r00, ok

    T0 = time.time()
    found_beta, ok = None, False
    for beta in schedule(beta_max):
        if beta > d:
            break
        if beta < 51:
            bkz = BKZReduction(g6k.M)
            par = fplll_bkz.Param(beta, strategies=fplll_bkz.DEFAULT_STRATEGY, max_loops=1)
            bkz(par)
            kind = "fpylll BKZ"
        else:
            pump_n_jump_bkz_tour(g6k, dummy_tracer, beta, jump=1, verbose=False,
                                 extra_dim4free=extra_dim4free,
                                 dim4free_fun="default_dim4free_fun",
                                 goal_r0=target,
                                 pump_params={"down_sieve": True})
            kind = "pnjBKZ"
        g6k.lll(0, g6k.full_n)
        r00, ok = check()
        print("%s-%d done, r00 = %.1f (target %.1f), walltime %.1f s" % (kind, beta, r00, target - 0.5, time.time() - T0))
        sys.stdout.flush()
        if ok:
            found_beta = beta
            break
        if (time.time() - T0) > max_hours * 3600:
            print("Time limit reached, stopping.")
            break

    total = time.time() - T0
    if ok:
        b0 = [int(x) for x in g6k.M.B[0]]
        z = b0[-1]
        s_rec = [z * x for x in b0[m:m + n]]
        secret_ok = s_rec == [int(x) for x in s]
        print("Finished! measured beta = %d, TT = %.1f s, secret recovered = %s" % (found_beta, total, secret_ok))
    else:
        secret_ok = False
        print("FAILED: no solution up to beta = %d, TT = %.1f s" % (beta, total))

    new = not os.path.exists(out_csv)
    with open(out_csv, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["n", "m", "d", "seed", "threads", "measured_beta", "time_s", "secret_recovered"])
        w.writerow([n, m, d, seed, threads, found_beta if ok else "", "%.1f" % total, secret_ok])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--n", type=int, required=True)
    p.add_argument("--m", type=int, default=None, help="samples; default: the estimator's choice for this n, else n")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--beta-max", type=int, default=None, help="default: estimator beta + 25")
    p.add_argument("--max-hours", type=float, default=48.0)
    p.add_argument("--extra-dim4free", type=int, default=12, help="G6K default in lwe_challenge.py is 12; 0 = no extra lift")
    p.add_argument("--q", type=int, default=3329, help="modulus (ML-KEM: 3329)")
    p.add_argument("--eta", type=int, default=3, help="centered binomial parameter of secret and error (ML-KEM-512: 3)")
    p.add_argument("--csv", default="results/g6k_kyberlike_summary.csv")
    p.add_argument("--dry-run", action="store_true", help="build the instance and the schedule, no G6K")
    a = p.parse_args()
    m = a.m if a.m is not None else EST.get(a.n, (a.n, None))[0]
    bmax = a.beta_max if a.beta_max is not None else (EST[a.n][1] + 25 if a.n in EST else 60)
    if a.dry_run:
        A, b, s, e = make_instance(a.n, m, a.q, a.eta, a.seed)
        rows = embedding_rows(A, b, a.q)
        v = planted_vector(rows, A, s, e, a.q)
        print("dry run OK: n=%d m=%d d=%d, |v|^2=%d, schedule=%s" % (a.n, m, a.n + m + 1, sum(x * x for x in v), schedule(bmax)))
        return
    run(a.n, m, a.seed, a.threads, bmax, a.max_hours, a.csv, True, a.extra_dim4free, a.q, a.eta)


if __name__ == "__main__":
    main()

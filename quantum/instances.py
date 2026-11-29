"""Search problems taken from a real Gauss sieve run, used by M1 and M2.

A search problem is (v, bucket): the sieve is looking for a partner of v in its list, and
the bucket is N list vectors drawn at random from that list (the candidates an LSF-style
sieve would hand to the search). Coordinates are then rounded to b bits for the circuit.
"""
import os

import numpy as np

from .lattice_toy import qary_basis, lll, gauss_sieve, partners, quantise

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "results", "quantum")

# the two settings simulated in M2; M1 checks these and a grid of smaller ones
SETTINGS = {
    "A": {"d": 8, "q": 31, "b": 5, "N": 8},
    "B": {"d": 12, "q": 61, "b": 5, "N": 16},
}


def search_problems(d, q, N, seed):
    # run one sieve and collect every search problem whose list has at least N vectors
    rng = np.random.default_rng(seed)
    B = lll(qary_basis(d, q, rng))
    problems = []

    def hook(v, L):
        if len(L) >= N:
            pick = rng.choice(len(L), N, replace=False)
            problems.append((v.copy(), L[pick].copy()))

    gauss_sieve(B, rng, on_search=hook)
    return problems


def pick_by_M(d, q, N, b, targets, seed=0, max_seeds=20):
    # one problem per target number of partners M (counted on the rounded data, which is
    # what the circuit sees); returns dicts with the exact and rounded data
    found = {}
    for s in range(seed, seed + max_seeds):
        for v, Lb in search_problems(d, q, N, s):
            vq, Lq, scale = quantise(v, Lb, b)
            M = int(partners(vq, Lq).sum())
            if M in targets and M not in found:
                found[M] = {"seed": s, "v": v, "L": Lb, "vq": vq, "Lq": Lq, "scale": scale,
                            "M": M, "M_exact": int(partners(v, Lb).sum()),
                            "marked_q": partners(vq, Lq), "marked_exact": partners(v, Lb)}
        if len(found) == len(targets):
            break
    return [found[m] for m in sorted(found)]

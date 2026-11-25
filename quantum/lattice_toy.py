"""Classical side of the toy experiment: small lattices, a Gauss sieve, and the
partner test that the quantum oracle reproduces.

Pure numpy, so it runs in the quantum environment (`qpython`) without fpylll.
"""
import numpy as np


# ---------------------------------------------------------------- lattices

def qary_basis(d, q, rng):
    # q-ary lattice of dimension d: rows (q e_i | 0) for i < k and (a_j | e_j) for the rest,
    # with k = d // 2. Its determinant is q^k, so short vectors have coordinates of size ~ sqrt(q).
    k = d // 2
    B = np.zeros((d, d), dtype=np.int64)
    for i in range(k):
        B[i, i] = q
    for j in range(k, d):
        B[j, :k] = rng.integers(0, q, size=k)
        B[j, j] = 1
    return B


def lll(B, delta=0.99):
    # textbook LLL on the rows of an integer basis (floating-point Gram-Schmidt, small d only)
    B = np.array(B, dtype=np.int64)
    n = B.shape[0]

    def gso(B):
        Bs = np.zeros(B.shape, dtype=float)
        mu = np.zeros((n, n))
        for i in range(n):
            Bs[i] = B[i]
            for j in range(i):
                mu[i, j] = B[i] @ Bs[j] / (Bs[j] @ Bs[j])
                Bs[i] -= mu[i, j] * Bs[j]
        return Bs, mu

    Bs, mu = gso(B)
    k = 1
    while k < n:
        for j in range(k - 1, -1, -1):
            r = int(round(mu[k, j]))
            if r:
                B[k] -= r * B[j]
                Bs, mu = gso(B)
        if Bs[k] @ Bs[k] >= (delta - mu[k, k - 1] ** 2) * (Bs[k - 1] @ Bs[k - 1]):
            k += 1
        else:
            B[[k, k - 1]] = B[[k - 1, k]]
            Bs, mu = gso(B)
            k = max(k - 1, 1)
    return B


# ---------------------------------------------------------------- partner test

def partners(v, L):
    # boolean mask over the rows of L: w is a partner of v when ||v - w|| < ||v|| or ||v + w|| < ||v||,
    # i.e. 2 |<v, w>| > ||w||^2. This is the predicate the quantum oracle evaluates.
    L = np.asarray(L)
    if len(L) == 0:
        return np.zeros(0, dtype=bool)
    ip = L @ v
    return 2 * np.abs(ip) > np.einsum("ij,ij->i", L, L)


# ---------------------------------------------------------------- Gauss sieve

def gauss_sieve(B, rng, max_collisions=None, max_samples=200000, on_search=None):
    """Gauss sieve (Micciancio-Voulgaris) on the lattice spanned by the rows of B.

    New vectors are random {-1, 0, 1} combinations of the (LLL-reduced) basis rows.
    `on_search(v, L)` is called every time the sieve searches the current list L for a
    partner of v, including the last search that finds none. These search problems are the
    ones Grover would replace: this is how buckets are taken for the quantum toy and how
    partner statistics are collected.
    Returns the final list and a dict of statistics.
    """
    d = B.shape[1]
    L = np.zeros((0, d), dtype=np.int64)
    stack = []
    collisions = samples = 0
    if max_collisions is None:
        max_collisions = 50
    while collisions < max_collisions and samples < max_samples:
        if stack:
            v = stack.pop()
        else:
            v = rng.integers(-1, 2, size=B.shape[0]) @ B
            samples += 1
        # reduce v against the list until no partner is left
        while len(L):
            if on_search is not None:
                on_search(v, L)
            mask = partners(v, L)
            if not mask.any():
                break
            w = L[np.argmax(mask)]
            v = v - w if (v - w) @ (v - w) < v @ v else v + w
        if not v.any():
            collisions += 1
            continue
        # list vectors that v reduces go back on the stack
        if len(L):
            ip = L @ v
            red = 2 * np.abs(ip) > v @ v
            for w in L[red]:
                stack.append(w - np.sign(w @ v) * v)
            L = L[~red]
        L = np.vstack([L, v])
        # stop rule scales with the list: 0.1 |L| + 50 collisions (MV10 use a fixed count)
        max_collisions = max(max_collisions, int(0.1 * len(L)) + 50)
    norms = np.sqrt(np.einsum("ij,ij->i", L, L))
    return L, {"samples": samples, "collisions": collisions, "list_size": len(L),
               "shortest_norm": float(norms.min()) if len(L) else float("nan")}


# ---------------------------------------------------------------- quantisation

def quantise(v, L, b):
    # scale v and L by a common factor so every coordinate fits in a signed b-bit range
    # [-(2^(b-1) - 1), 2^(b-1) - 1], then round. Returns integer arrays and the scale used.
    top = 2 ** (b - 1) - 1
    m = max(int(np.abs(v).max()), int(np.abs(L).max()), 1)
    scale = max(1.0, m / top)
    vq = np.rint(np.asarray(v) / scale).astype(np.int64)
    Lq = np.rint(np.asarray(L) / scale).astype(np.int64)
    return vq, Lq, scale

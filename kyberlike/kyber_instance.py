"""Kyber-like LWE instances and the primal-attack lattice (no G6K needed).

An instance is b = A s + e mod q with A uniform, and secret s and error e drawn from the
centered binomial distribution of ML-KEM (q = 3329, eta = 3 for ML-KEM-512). Unlike the
Darmstadt challenges, the secret is small, so it is part of the short vector.
"""
import numpy as np


def cbd(rng, eta, size):
    a = rng.integers(0, 2, size=(size, eta)).sum(axis=1)
    b = rng.integers(0, 2, size=(size, eta)).sum(axis=1)
    return (a - b).astype(np.int64)


def make_instance(n, m, q, eta, seed):
    rng = np.random.default_rng(1000003 * seed + n)
    A = rng.integers(0, q, size=(m, n), dtype=np.int64)
    s = cbd(rng, eta, n)
    e = cbd(rng, eta, m)
    b = (A @ s + e) % q
    return A, b, s, e


def embedding_rows(A, b, q):
    """Basis rows of {(x, y, z) : x + A y - b z = 0 mod q}, of dimension m + n + 1.

    The lattice contains the short vector (e, s, 1): this is the primal (Kannan) embedding
    that keeps the secret in the short vector, which is what the lattice-estimator models
    for small secrets.
    """
    m, n = A.shape
    d = m + n + 1
    rows = []
    for i in range(m):                      # q * e_i
        r = [0] * d
        r[i] = q
        rows.append(r)
    for j in range(n):                      # (-A[:, j] | e_j | 0)
        r = [0] * d
        for i in range(m):
            r[i] = int((-A[i, j]) % q)
        r[m + j] = 1
        rows.append(r)
    r = [0] * d                             # (b | 0 | 1)
    for i in range(m):
        r[i] = int(b[i] % q)
    r[d - 1] = 1
    rows.append(r)
    return rows


def planted_vector(rows, A, s, e, q):
    """Write (e, s, 1) as an integer combination of the rows; fails if it is not in the lattice."""
    m, n = A.shape
    d = m + n + 1
    v = [0] * d
    for j in range(n):
        for k in range(d):
            v[k] += int(s[j]) * rows[m + j][k]
    for k in range(d):
        v[k] += rows[m + n][k]
    for i in range(m):                      # add multiples of q * e_i
        diff = int(e[i]) - v[i]
        assert diff % q == 0, "target is not in the lattice"
        v[i] += diff
    assert v[:m] == [int(x) for x in e]
    assert v[m:m + n] == [int(x) for x in s]
    assert v[d - 1] == 1
    return v


if __name__ == "__main__":
    # Self-test: the planted vector is in the lattice, and has the expected norm.
    for n, m, seed in [(6, 6, 1), (30, 30, 2), (60, 60, 3), (100, 100, 4), (40, 55, 5)]:
        A, b, s, e = make_instance(n, m, 3329, 3, seed)
        rows = embedding_rows(A, b, 3329)
        assert len(rows) == m + n + 1 and all(len(r) == m + n + 1 for r in rows)
        v = planted_vector(rows, A, s, e, 3329)
        norm2 = sum(x * x for x in v)
        print("n=%d m=%d seed=%d: planted vector in lattice, |v|^2=%d (expected about %.0f)"
              % (n, m, seed, norm2, 1.5 * (m + n) + 1))
    # Same instance for the same seed, different for another seed.
    a1 = make_instance(50, 50, 3329, 3, 1)[0]
    a2 = make_instance(50, 50, 3329, 3, 1)[0]
    a3 = make_instance(50, 50, 3329, 3, 2)[0]
    assert (a1 == a2).all() and not (a1 == a3).all()
    # The error and secret follow CBD(3): mean 0, variance eta/2 = 1.5.
    big = make_instance(20000, 20000, 3329, 3, 7)
    print("secret var %.3f, error var %.3f (expected 1.5)" % (big[2].var(), big[3].var()))
    print("all checks passed")

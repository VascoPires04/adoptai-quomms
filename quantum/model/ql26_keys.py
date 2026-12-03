"""Measured: where sampled keys sit relative to the decoding radii of paper 1 (QL26), n = 256.

Run from the repo root (needs numpy: the container's python or qpython):
    python -m quantum.model.ql26_keys [--force] [--keys 200] [--seed 20261201]
Writes results/quantum_ql26_keys.csv (one row per parameter set) and its .meta.json.

For each of the nine parameter sets of ql26.py, keys (s, e) are sampled from the set's
coefficient distribution with numpy's PCG64 generator (seed recorded). They are not produced by
an implementation's PRF, but they have the same distribution. For Maul the distribution is the
repository's heuristic MLWE mapping (discrete Gaussian, sigma = 1, k + 1 samples), not a Maul key.

Nothing below depends on the matrix A. For A uniform, nd(Lambda_A) = lambda_q = q^(m/k)
exactly (omega = 1 for all nine sets), and ndmin(Lambda_A) <= lambda_q, so the radii are upper
bounds and the J below are lower bounds. Per key, with r = |(s, e)| (coefficient norm):

  outside_unique  r >= lambda_q / 2 >= ndmin / 2: unique decoding (Corollary 11.15, J = 1)
                  cannot return this key. Certain, not heuristic.
  J_key           least J with v_J < lambda_q / r. Theorem 11.14 returns the key only if
                  v_J rho < ndmin with rho >= r, so it needs J >= J_key; k* >= max{k+1, 2J_key-1}.
  density ratio   nd(L) / nd(X). X = (Lambda_A x 0) + R (t, 1) is the embedding lattice of
                  Definition 11.9 with factor w, and L = R (-s, e, 1) the saturated rank-one
                  submodule of X that contains the key. nd(X) = (lambda_q^k w)^(1/(k+1)). nd(L) is
                  exact: the Gram matrix of L has the eigenvalues sum_l |v_l(zeta)|^2 + w^2 over
                  the primitive 2n-th roots of unity zeta (negacyclic convolution).
                  Two embedding factors: w = lambda_q / 2 (Proposition 11.11, ndmin replaced by
                  its upper bound nd) and w = r / sqrt(J_key) (Construction 11.13 with rho = r).
                  ratio < 1: the key's submodule is denser than X, so X is not semistable. This is
                  the module analogue of the gap that the classical primal attack uses; it holds
                  for any LWE instance with a unique short solution and says nothing about cost.
Label: measured (sampling), on a sourced model.
"""
import argparse
import csv
import math
import sys
from collections import Counter

import numpy as np

from . import constants_ql26 as K
from . import ql26
from . import ql26_meta

REPO = ql26.REPO
OUT_CSV = REPO / "results" / "quantum_ql26_keys.csv"
ROW_LABEL = "measured"
DEFAULT_KEYS = 200
DEFAULT_SEED = 20261201


def sample_coeffs(rng, ps, shape):
    """Coefficients of the set's distribution: CBD(eta), or a discrete Gaussian of parameter sigma
    (probabilities proportional to exp(-x^2 / (2 sigma^2)), support |x| <= 12 sigma + 1)."""
    if ps.coeff == "cbd":
        return rng.binomial(ps.eta, 0.5, shape) - rng.binomial(ps.eta, 0.5, shape)
    t = int(12 * ps.sigma_s) + 1
    zs = np.arange(-t, t + 1)
    p = np.exp(-zs.astype(float) ** 2 / (2.0 * ps.sigma_s ** 2))
    return rng.choice(zs, size=shape, p=p / p.sum())


def spectrum(v):
    """|v_l(zeta_j)|^2 for v of shape (..., n), zeta_j the primitive 2n-th roots of unity.

    v(zeta_j^-1) = sum_i v_i e^(-i pi i/n) e^(-2 pi i ij/n), the DFT of the twisted vector; for
    real v its modulus equals |v(zeta_j)|, and j runs over all n primitive roots."""
    n = v.shape[-1]
    twist = np.exp(-1j * np.pi * np.arange(n) / n)
    return np.abs(np.fft.fft(v * twist, axis=-1)) ** 2


def nd_rank_one(spec_sum, w):
    """nd(R (v, w)) from S_j = sum_l |v_l(zeta_j)|^2: det = prod_j (S_j + w^2) over the n roots,
    and nd = det^(1/(2n)). spec_sum has shape (keys, n); w a scalar or shape (keys,)."""
    w2 = np.asarray(w, dtype=float) ** 2
    if w2.ndim:
        w2 = w2[:, None]
    return np.exp(0.5 * np.mean(np.log(spec_sum + w2), axis=-1))


def nd_embedding(lam_q, k, w):
    """nd(X) = (lambda_q^(kn) w^n)^(1/((k+1) n))."""
    return np.exp((k * math.log(lam_q) + np.log(w)) / (k + 1))


def key_stats(ps, keys, rng):
    """Per-key arrays for one parameter set."""
    n, k = ps.n, ps.k
    v = sample_coeffs(rng, ps, (keys, k, n)).astype(float)   # rows: -s (d polys), e (m polys)
    r = np.sqrt((v ** 2).sum(axis=(1, 2)))
    lam = ps.q ** (ps.m / k)
    ratio = lam / r
    J = np.array([ql26.least_J(x) or 0 for x in ratio])
    spec_sum = spectrum(v).sum(axis=1)
    out = {"r": r, "ratio": ratio, "J": J, "outside_unique": r >= lam / 2.0}
    rules = {"w_half_nd": np.full(keys, lam / 2.0),
             "w_decoder": np.where(J > 0, r / np.sqrt(np.maximum(J, 1)), np.nan)}
    for name, w in rules.items():
        ndl = nd_rank_one(spec_sum, w)
        out[f"density_{name}"] = ndl / nd_embedding(lam, k, w)
    return out


COLUMNS = [
    "param_set", "scheme", "level", "n", "q", "d", "m", "k", "coeff_dist", "keys", "seed",
    "lambda_q", "r_mean", "r_min", "r_max", "ratio_min", "ratio_mean", "ratio_max",
    "frac_outside_unique", "J_key_counts", "kstar_key_counts",
    "frac_denser_w_half_nd", "density_mean_w_half_nd", "density_min_w_half_nd",
    "density_max_w_half_nd",
    "frac_denser_w_decoder", "density_mean_w_decoder", "density_min_w_decoder",
    "density_max_w_decoder",
    "label", "inputs", "source",
]


def _counts(values):
    c = Counter(int(x) for x in values)
    return " ".join(f"{key}:{c[key]}" for key in sorted(c))


def build_rows(keys=DEFAULT_KEYS, seed=DEFAULT_SEED):
    rows = []
    for i, ps in enumerate(ql26.param_sets()):
        rng = np.random.Generator(np.random.PCG64([seed, i]))
        st = key_stats(ps, keys, rng)
        J = st["J"]
        kstar = np.where(J > 0, np.maximum(ps.k + 1, 2 * J - 1), 0)
        row = {
            "param_set": ps.name, "scheme": ps.scheme, "level": ps.level, "n": ps.n, "q": ps.q,
            "d": ps.d, "m": ps.m, "k": ps.k,
            "coeff_dist": (f"CBD({ps.eta})" if ps.coeff == "cbd"
                           else f"discrete Gaussian sigma={ps.sigma_s:g} (Maul mapping)"),
            "keys": keys, "seed": f"PCG64([{seed}, {i}])",
            "lambda_q": ps.q ** (ps.m / ps.k),
            "r_mean": float(st["r"].mean()), "r_min": float(st["r"].min()),
            "r_max": float(st["r"].max()),
            "ratio_min": float(st["ratio"].min()), "ratio_mean": float(st["ratio"].mean()),
            "ratio_max": float(st["ratio"].max()),
            "frac_outside_unique": float(st["outside_unique"].mean()),
            "J_key_counts": _counts(J), "kstar_key_counts": _counts(kstar),
            "label": ROW_LABEL,
            "inputs": (f"{ps.instance}; parameters sourced ({ps.source}); keys sampled "
                       "(numpy PCG64), not from an implementation's PRF; A not needed"),
            "source": f"{K.SRC} Def 11.7 p.63, Def 11.9 p.65, Prop 11.11 p.66, Thm 11.14 p.67, "
                      "Cor 11.15 p.67, Sec 12.1 p.69-70",
        }
        for rule in ("w_half_nd", "w_decoder"):
            dens = st[f"density_{rule}"]
            ok = ~np.isnan(dens)
            row[f"frac_denser_{rule}"] = float((dens[ok] < 1.0).mean()) if ok.any() else float("nan")
            row[f"density_mean_{rule}"] = float(np.nanmean(dens))
            row[f"density_min_{rule}"] = float(np.nanmin(dens))
            row[f"density_max_{rule}"] = float(np.nanmax(dens))
        rows.append(row)
    return rows


DESCRIPTION = (
    "Measured: keys sampled from the coefficient distributions of the nine parameter sets "
    "(n = 256, numpy PCG64, seed in each row; Maul: the repository's sigma = 1 MLWE mapping). Per "
    "set: |(s,e)| against lambda_q = nd(Lambda_A) = q^(m/k) (an upper bound for ndmin), the share "
    "of keys outside the unique-decoding radius lambda_q/2, the least J of paper 1's list decoder "
    "that can return the key, and nd(L)/nd(X) for the key's rank-one submodule L of the embedding "
    "lattice X (w = lambda_q/2 and w = r/sqrt(J)). Independent of A. Limits: "
    "results/quantum_ql26_limits.md.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="overwrite existing outputs")
    ap.add_argument("--keys", type=int, default=DEFAULT_KEYS)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = ap.parse_args(argv)
    if OUT_CSV.exists() and not args.force:
        print(f"refusing to overwrite {OUT_CSV.relative_to(REPO)} (use --force)", file=sys.stderr)
        return 1
    rows = build_rows(args.keys, args.seed)
    ql26.write_csv(rows, COLUMNS, OUT_CSV)
    ql26_meta.write_meta(
        OUT_CSV, label=ROW_LABEL, description=DESCRIPTION, force=True,
        command=[f"python -m quantum.model.ql26_keys --force --keys {args.keys} --seed {args.seed}"],
        extra={"numpy": np.__version__})
    print(f"wrote {OUT_CSV.relative_to(REPO)} ({len(rows)} rows)")
    print(f"{'set':<13}{'r mean':>8}{'lam_q':>8}{'ratio':>14}{'outside':>8}  {'J counts':<14}"
          f"{'denser(w=nd/2)':>15}{'mean':>7}{'denser(dec)':>12}{'mean':>7}")
    for r in rows:
        print(f"{r['param_set']:<13}{r['r_mean']:>8.2f}{r['lambda_q']:>8.2f}"
              f"{r['ratio_min']:>7.3f}-{r['ratio_max']:<6.3f}{r['frac_outside_unique']:>8.2f}  "
              f"{r['J_key_counts']:<14}{r['frac_denser_w_half_nd']:>15.3f}"
              f"{r['density_mean_w_half_nd']:>7.3f}{r['frac_denser_w_decoder']:>12.3f}"
              f"{r['density_mean_w_decoder']:>7.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

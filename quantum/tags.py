"""QRAM-free quantum enumeration, classical side: tags, coin samplers and a bit-exact emulator.

The search is Ludwig's quantum search reduction (ISAAC 2003; PhD thesis, TU Darmstadt, 2005, Ch. 4)
over Aono-Nguyen discrete-pruning cells, with non-uniform (dyadic) weights on the tags; see
quantum/README.md, "Relation to the literature (enumeration search)".

The idea
--------
Grover inside a sieve searches a *stored* list, so every oracle call must read the list
(QRAM, or a QROM costing ~N Toffolis). Here the candidates are *computed*: a register of
random coins is decoded, inside the circuit, into a lattice vector. The only data the
circuit needs is the reduced basis (its Gram-Schmidt coefficients): poly(d) numbers
written into the circuit as constants. Nothing is stored that grows with the search space.

Tags (Schnorr-Euchner zig-zag ranks; the cells of Aono-Nguyen discrete pruning)
------------------------------------------------------------------------------
Rows b_0..b_{d-1} of B, Gram-Schmidt b_i*, r_i = ||b_i*||^2, mu[j, i] = <b_j, b_i*> / r_i.
For coefficients x (v = sum_i x_i b_i), the centre at level i is
    c_i = - sum_{j > i} mu[j, i] x_j .
Decoding a tag vector t goes from the top level d-1 down to 0:
    x_i = round(c_i) + s_i zeta(t_i),   s_i = +1 if c_i >= round(c_i) else -1,
    zeta(0, 1, 2, 3) = 0, +1, -1, +2,
so x_i is the (t_i + 1)-th integer closest to c_i. Decoding is a bijection between tag
vectors and coefficient vectors, and the all-zero tag is the zero vector. The GSO
coordinate y_i = x_i - c_i satisfies |y_i| = t_i / 2 + u_i with u_i in [0, 1/2], and
||v||^2 = sum_i y_i^2 r_i.

Coins
-----
Level i gets m_i coin bits and three thresholds n0 <= n1 <= n2 <= 2^m_i:
t_i = [coin >= n0] + [coin >= n1] + [coin >= n2]. A uniform coin register therefore samples
tags from a product distribution with dyadic probabilities. Levels with m_i = 0 always take
t_i = 0 (Babai rounding). The distribution comes from the GSO profile only, never from the
solution: y_i ~ N(0, scale^2 R^2 / (d r_i)), the spherical heuristic for a vector of norm R.
Amplitude amplification over the coins needs ~ 1 / sqrt(P) oracle calls, where P is the
probability that the sampler outputs a vector of norm <= R.

Fixed point (what the circuit computes, bit for bit)
-----------------------------------------------------
  Coefficients are wx-bit two's complement, x_i in [-2^(wx-1), 2^(wx-1) - 1]. Centres carry
  `guard` more integer bits, wi = wx + guard, so that a coefficient leaving that range is
  detected instead of wrapping (see `guard_bits`).
  C_i   centre register, Wc = wi + F bits, two's complement mod 2^Wc, holding 2^F (c_i + 1/2):
        C_i = 2^(F-1) - sum_{j>i} M[j, i] x_j  with M[j, i] = round(mu[j, i] 2^F).
  floor(c_i + 1/2) = C_i >> F (mod 2^wi);  S_i = bit F-1 of C_i (S_i = 1 iff s_i = +1).
  x_i = (C_i >> F) + s_i zeta(t_i) mod 2^wi: the circuit adds this offset to the top wi bits
        of C_i, which then hold x_i. The centre update reads only the low wx bits of x_i.
  range x_i is in range iff its top guard + 1 bits are equal. If every x_j above level i is in
        range, guard_bits makes |x_i| < 2^(wi-1), so the first coefficient out of range is
        always seen; after it the decode is meaningless, and the vector is not marked.
  norm  |y_i| = t_i / 2 + u_i. u_i's bin is read off bits F-2 .. F-Fn_i of C_i, bitwise
        complemented when (S_i = 0) xor (t_i odd) (CNOTs only). Table entry
        E_i[t, bin] = min(2^G + 1, round(2^G rho_i (t/2 + (bin + 1/2) 2^-Fn_i)^2)),
        rho_i = r_i / R^2, is added into an accumulator. Each tag t gets the coarsest bins
        (f bits) whose error rho_i (t/2 + 1/2) 2^-f is at most 2^-eps_bits; Fn_i is the largest
        f at that level, and coarser tags repeat entries (the lookup skips constant runs).
  Marked iff sum_i E_i <= 2^G (the circuit reads the sign of sum - 2^G - 1), some t_i >= 1
  (v != 0) and every x_i is in range. Without the range test (guard = 0, the first version of
  this circuit) a coefficient beyond 2^(wx-1) wrapped, and the norm test then scored a vector
  that the register did not hold: such coins were marked although they decode to vectors of
  tens of times R.
tag_oracle.py builds exactly this circuit; m6 checks it against `emulate` gate by gate.
"""
from dataclasses import dataclass, field, replace
import math

import numpy as np

ZETA = np.array([0, 1, -1, 2], dtype=np.int64)


# ---------------------------------------------------------------- GSO helpers

def gso(B):
    """Gram-Schmidt of the rows of an integer basis: (r, mu), r_i = ||b_i*||^2."""
    B = np.asarray(B, dtype=float)
    d = B.shape[0]
    Bs = np.zeros_like(B)
    mu = np.zeros((d, d))
    for i in range(d):
        Bs[i] = B[i]
        for j in range(i):
            mu[i, j] = B[i] @ Bs[j] / (Bs[j] @ Bs[j])
            Bs[i] -= mu[i, j] * Bs[j]
    return np.einsum("ij,ij->i", Bs, Bs), mu


def gaussian_heuristic2(r):
    """GH(L)^2 from the squared GSO norms: (vol / V_d(1))^(2/d)."""
    d = len(r)
    log_vol = 0.5 * float(np.sum(np.log(r)))
    log_ball = (d / 2) * math.log(math.pi) - math.lgamma(d / 2 + 1)
    return math.exp(2 * (log_vol - log_ball) / d)


def exact_tags(x, mu):
    """Tag vector of coefficient vector x with exact (float) centres."""
    d = len(x)
    t = np.zeros(d, dtype=np.int64)
    for i in range(d - 1, -1, -1):
        c = -float(np.dot(mu[i + 1:, i], x[i + 1:]))
        rc = math.floor(c + 0.5)
        s = 1 if c - rc >= 0 else -1
        k = (int(x[i]) - rc) * s
        t[i] = 2 * k - 1 if k > 0 else -2 * k
    return t


# ---------------------------------------------------------------- coin samplers

@dataclass
class CoinSpec:
    """Per-level coin bits m and thresholds (n0, n1, n2); t = #{thresholds <= coin}."""
    m: list
    n: list

    @property
    def d(self):
        return len(self.m)

    @property
    def n_coins(self):
        return int(sum(self.m))

    @property
    def active(self):
        return [i for i in range(self.d) if self.m[i] > 0]

    def probs(self, i):
        """Tag distribution of level i: p(t) for t = 0..3."""
        if self.m[i] == 0:
            return np.array([1.0, 0.0, 0.0, 0.0])
        n0, n1, n2 = self.n[i]
        tot = 2 ** self.m[i]
        return np.array([n0, n1 - n0, n2 - n1, tot - n2], dtype=float) / tot

    def log2_prob(self, t):
        """log2 of the probability that the sampler outputs tag vector t (-inf if impossible)."""
        lp = 0.0
        for i, ti in enumerate(t):
            if ti > 3:
                return -math.inf
            p = self.probs(i)[ti]
            if p <= 0:
                return -math.inf
            lp += math.log2(p)
        return lp

    def coin_offsets(self):
        """Bit offset of each level's coins inside the coin register (level d-1 first)."""
        off, pos = {}, 0
        for i in range(self.d - 1, -1, -1):
            off[i] = pos
            pos += self.m[i]
        return off


def matched_probs(sigma):
    """P(|y| in [t/2, (t+1)/2]) for y ~ N(0, sigma^2), t = 0, 1, 2; the tail goes to t = 3."""
    def Phi(z):
        return 0.5 * (1 + math.erf(z / math.sqrt(2)))
    p = [2 * (Phi((t + 1) / (2 * sigma)) - Phi(t / (2 * sigma))) for t in range(3)]
    p.append(max(0.0, 1.0 - sum(p)))
    return np.array(p)


def dyadic_counts(p, m, p_floor):
    """Integer counts summing to 2^m, close to 2^m p; every tag with p >= p_floor keeps >= 1."""
    tot = 2 ** m
    need = [t for t in range(4) if p[t] >= p_floor]
    if len(need) > tot:
        return None
    cnt = np.floor(p * tot).astype(int)
    for t in need:
        cnt[t] = max(cnt[t], 1)
    while cnt.sum() < tot:
        cnt[int(np.argmax(p * tot - cnt))] += 1
    while cnt.sum() > tot:
        room = [t for t in range(4) if cnt[t] > (1 if t in need else 0)]
        cnt[max(room, key=lambda t: cnt[t] - p[t] * tot)] -= 1
    return cnt


def design_coins(r, R2, scale=0.85, m_max=8, loss_bits=0.02, p_active=None):
    """Dyadic product sampler matched to the spherical heuristic, from the GSO profile only.

    sigma_i = scale R / sqrt(d r_i). Level i gets the smallest m <= m_max whose dyadic
    rounding is within `loss_bits` of the heuristic entropy (cross-entropy excess). Levels
    with P(t >= 1) < p_active (default 2^-m_max) get m = 0 (always Babai rounding, no coins).
    """
    d = len(r)
    p_floor = 2.0 ** -m_max
    if p_active is None:
        p_active = p_floor
    ms, ns = [], []
    for i in range(d):
        p = matched_probs(scale * math.sqrt(R2 / (d * r[i])))
        if 1 - p[0] < p_active:
            ms.append(0)
            ns.append((0, 0, 0))
            continue
        H = -sum(pt * math.log2(pt) for pt in p if pt > 0)
        best = None
        for m in range(1, m_max + 1):
            cnt = dyadic_counts(p, m, p_floor)
            if cnt is None:
                continue
            q = cnt / 2 ** m
            loss = -sum(p[t] * math.log2(q[t]) for t in range(4) if p[t] > 0 and q[t] > 0)
            best = (m, cnt)
            if loss - H < loss_bits:
                break
        m, cnt = best
        c = np.cumsum(cnt)
        ms.append(m)
        ns.append((int(c[0]), int(c[1]), int(c[2])))
    return CoinSpec(m=ms, n=ns)


# ---------------------------------------------------------------- fixed-point specification

@dataclass
class FixedPoint:
    F: int = 10          # fractional bits of the centres
    wx: int = 5          # coefficient bits (two's complement)
    G: int = 12          # norm unit: 2^-G R^2
    eps_bits: int = 8    # per-level norm-table error target 2^-eps_bits (units of R^2)
    Fn_max: int = 8      # cap on the fractional bits a norm table reads
    guard: int = None    # extra integer bits of the centres; None: the smallest safe value (guard_bits)

    @property
    def wi(self):
        return self.wx + self.guard

    @property
    def Wc(self):
        return self.wi + self.F


def guard_bits(M, F, wx):
    """Smallest number of extra integer bits that makes the range test exact.

    If x_j is in [-2^(wx-1), 2^(wx-1) - 1] for every j > i, then |2^F c_i| <= 2^(wx-1) sum_j |M[j, i]|
    and x_i = floor(c_i + 1/2) + offset with |offset| <= 2, so
        |x_i| <= B_i = (2^(wx-1) sum_{j>i} |M[j, i]| + 2^(F-1)) / 2^F + 3.
    With wi = wx + guard >= log2(B_i + 1) + 1 for every i, the first coefficient out of range
    still fits in wi bits (it cannot wrap back into range), and no centre register wraps."""
    M = np.abs(np.asarray(M, dtype=np.int64))
    d = M.shape[0]
    B = max([(2 ** (wx - 1) * int(M[i + 1:, i].sum()) + 2 ** (F - 1)) / 2 ** F + 3 for i in range(d)])
    return max(0, math.ceil(math.log2(B + 1)) + 1 - wx)


@dataclass
class Instance:
    """A reduced basis and every constant the circuit needs."""
    B: np.ndarray
    r: np.ndarray
    mu: np.ndarray
    R2: float
    coins: CoinSpec
    fx: FixedPoint
    M: np.ndarray = field(default=None)       # M[j, i] = round(mu[j, i] 2^F)
    Fn: list = field(default=None)            # fractional bits read at each level
    tables: list = field(default=None)        # norm table of each level (np.int64 array)
    T: int = 0                                # threshold 2^G
    Wn: int = 0                               # accumulator width
    const_norm: int = 0                       # sum of the one-entry tables (folded in the init)

    def __post_init__(self):
        d, fx = len(self.r), self.fx
        self.M = np.rint(self.mu * 2 ** fx.F).astype(np.int64)
        if fx.guard is None:
            self.fx = fx = replace(fx, guard=guard_bits(self.M, fx.F, fx.wx))
        self.T = 2 ** fx.G
        rho = np.asarray(self.r) / self.R2
        self.Fn, self.tables, self.const_norm = [], [], 0
        for i in range(d):
            ts = range(4) if self.coins.m[i] > 0 else range(1)
            # bins per tag: the coarsest whose error rho_i (t/2 + 1/2) 2^-f is <= 2^-eps_bits
            f_t = {}
            for t in ts:
                f = 1
                while f < fx.Fn_max and rho[i] * (t / 2 + 0.5) * 2.0 ** -f > 2.0 ** -fx.eps_bits:
                    f += 1
                f_t[t] = f
            Fn = max(f_t.values())
            nb = 2 ** (Fn - 1)
            tab = []
            for t in ts:
                group = 2 ** (Fn - f_t[t])          # fine bins per coarse bin of this tag
                for b in range(nb):
                    y = t / 2 + (b // group + 0.5) * 2.0 ** -f_t[t]
                    tab.append(min(self.T + 1, int(round(2 ** fx.G * rho[i] * y * y))))
            tab = np.array(tab, dtype=np.int64)
            self.Fn.append(Fn)
            self.tables.append(tab)
            if len(tab) == 1:
                self.const_norm += int(tab[0])
        self.Wn = (d * (self.T + 1)).bit_length() + 1

    @property
    def d(self):
        return len(self.r)

    def table_index(self, i, t, Ci):
        """Index into level i's norm table, from tags t and centre registers Ci (arrays)."""
        F, Fn = self.fx.F, self.Fn[i]
        S = (Ci >> (F - 1)) & 1
        lb = (Ci >> (F - Fn)) & ((1 << (Fn - 1)) - 1)
        mirror = (1 - S) ^ (t & 1)
        ub = lb ^ (mirror * ((1 << (Fn - 1)) - 1))
        if self.coins.m[i] > 0:
            return (t << (Fn - 1)) | ub
        return ub


def make_instance(B, R2, coins=None, fx=None, scale=0.85, m_max=8, p_active=None, **fxkw):
    B = np.asarray(B, dtype=np.int64)
    r, mu = gso(B)
    if coins is None:
        coins = design_coins(r, R2, scale=scale, m_max=m_max, p_active=p_active)
    if fx is None:
        fx = FixedPoint(**fxkw)
    return Instance(B=B, r=r, mu=mu, R2=float(R2), coins=coins, fx=fx)


# ---------------------------------------------------------------- bit-exact emulator

def _signed(v, bits):
    v = np.asarray(v, dtype=np.int64) & ((1 << bits) - 1)
    return np.where(v >= 1 << (bits - 1), v - (1 << bits), v)


def tags_from_coins(inst, coin_bits):
    """coin_bits: (N, n_coins) array of 0/1 (coin register, qubit k = column k) -> tags (N, d)."""
    cs = inst.coins
    off = cs.coin_offsets()
    coin_bits = np.asarray(coin_bits, dtype=np.int64)
    t = np.zeros((coin_bits.shape[0], inst.d), dtype=np.int64)
    for i in cs.active:
        c = np.zeros(coin_bits.shape[0], dtype=np.int64)
        for b in range(cs.m[i]):
            c |= coin_bits[:, off[i] + b] << b
        n0, n1, n2 = cs.n[i]
        t[:, i] = (c >= n0).astype(np.int64) + (c >= n1) + (c >= n2)
    return t


def random_coins(inst, n, rng):
    return rng.integers(0, 2, size=(n, inst.coins.n_coins), dtype=np.int64)


def all_coins(inst):
    """Every coin-register value, as bits (2^n_coins rows)."""
    n = inst.coins.n_coins
    w = np.arange(2 ** n, dtype=np.int64)
    return ((w[:, None] >> np.arange(n)) & 1).astype(np.int64)


def emulate(inst, tags):
    """Fixed-point decode of tag vectors (N, d), exactly as the circuit computes it.
    Returns x (signed, wi bits, N x d), the norm sum (N,), in_range (every x_i fits in wx bits)
    and the marked flags."""
    fx, d = inst.fx, inst.d
    tags = np.asarray(tags, dtype=np.int64)
    n = tags.shape[0]
    mask = (1 << fx.Wc) - 1
    C = np.full((n, d), 1 << (fx.F - 1), dtype=np.int64)
    x = np.zeros((n, d), dtype=np.int64)
    acc = np.zeros(n, dtype=np.int64)
    for i in range(d - 1, -1, -1):
        Ci = C[:, i] & mask
        S = (Ci >> (fx.F - 1)) & 1
        o = ZETA[np.minimum(tags[:, i], 3)] * np.where(S == 1, 1, -1)
        xi = _signed((Ci >> fx.F) + o, fx.wi)
        x[:, i] = xi
        acc += inst.tables[i][inst.table_index(i, tags[:, i], Ci)]
        if i:
            # the centre lookup is indexed by the low wx bits of x_i (exact while x_i is in range)
            C[:, :i] = (C[:, :i] - np.outer(_signed(xi, fx.wx), inst.M[i, :i])) & mask
    lim = 1 << (fx.wx - 1)
    in_range = ((x >= -lim) & (x < lim)).all(axis=1)
    marked = (acc <= inst.T) & (tags > 0).any(axis=1) & in_range
    return {"x": x, "acc": acc, "in_range": in_range, "marked": marked}


def encode(inst, x):
    """Tag vector the circuit assigns to coefficient vector x (inverse of the decode).
    Returns (t, ok); ok is False if x is outside the wx-bit range or needs a tag above 3."""
    fx, d = inst.fx, inst.d
    x = np.asarray(x, dtype=np.int64)
    lim = 1 << (fx.wx - 1)
    if (x < -lim).any() or (x >= lim).any():
        return None, False
    mask = (1 << fx.Wc) - 1
    t = np.zeros(d, dtype=np.int64)
    C = np.full(d, 1 << (fx.F - 1), dtype=np.int64)
    for i in range(d - 1, -1, -1):
        Ci = int(C[i]) & mask
        fl = Ci >> fx.F
        s = 1 if (Ci >> (fx.F - 1)) & 1 else -1
        k = int(_signed(int(x[i]) - fl, fx.wi)) * s
        ti = 2 * k - 1 if k > 0 else -2 * k
        if ti > 3:
            return None, False
        t[i] = ti
        if i:
            C[:i] = (C[:i] - int(x[i]) * inst.M[i, :i]) & mask
    return t, True


def coins_for_tags(inst, t):
    """One coin-register value (bits) that the sampler maps to tag vector t (lowest per level)."""
    cs, off = inst.coins, inst.coins.coin_offsets()
    bits = np.zeros(cs.n_coins, dtype=np.int64)
    for i in cs.active:
        lo = [0] + list(cs.n[i])
        v = lo[int(t[i])]
        for b in range(cs.m[i]):
            bits[off[i] + b] = (v >> b) & 1
    return bits


def classify(inst, vectors, R2):
    """Sampler mass of the listed vectors (both signs), split by what the circuit does.

    vectors: list of (x, norm2). Returns log2 masses of
      true   norm2 <= R2 and marked,  fp   norm2 > R2 and marked,
      fn     norm2 <= R2 and not marked (fixed-point error),
    the number of solutions the sampler cannot reach (tag above 3, or probability 0), the
    solution pairs +-x that it can reach but never marks, and the largest norm / R among marked
    vectors and smallest among missed solutions (1 if none)."""
    out = {"true": [], "fp": [], "fn": []}
    unreach, seen = 0, set()
    missed_pairs, max_marked, min_missed = 0, 0.0, 1.0
    for x, n2 in vectors:
        reach = marked = False
        for sgn in (1, -1):
            xx = sgn * np.asarray(x, dtype=np.int64)
            key = tuple(xx.tolist())
            if key in seen:
                continue
            seen.add(key)
            t, ok = encode(inst, xx)
            lp = inst.coins.log2_prob(t) if ok else -math.inf
            if lp == -math.inf:
                unreach += int(n2 <= R2)
                continue
            reach = True
            mk = bool(emulate(inst, t[None, :])["marked"][0])
            marked |= mk
            if mk:
                max_marked = max(max_marked, math.sqrt(n2 / R2))
            if mk and n2 <= R2:
                out["true"].append(lp)
            elif mk:
                out["fp"].append(lp)
            elif n2 <= R2:
                out["fn"].append(lp)
                min_missed = min(min_missed, math.sqrt(n2 / R2))
        if n2 <= R2 and reach and not marked:
            missed_pairs += 1

    def lse(v):
        if not v:
            return -math.inf
        m = max(v)
        return m + math.log2(sum(2 ** (a - m) for a in v))
    res = {k: lse(v) for k, v in out.items()}
    res.update({"n_true": len(out["true"]), "n_fp": len(out["fp"]), "n_fn": len(out["fn"]),
                "unreachable": unreach, "missed_pairs": missed_pairs,
                "max_marked_norm_over_R": max_marked, "min_missed_norm_over_R": min_missed})
    return res


def budget_coins(r, R2, max_coins, scale=0.85, m_caps=(4, 3, 2), p_active=2.0 ** -8):
    """A sampler with at most max_coins coins (for exhaustive checks and exact Grover runs).

    Takes the design_coins sampler with m capped at m_cap and keeps coins only on the levels
    most likely to need a nonzero tag (largest heuristic P(t >= 1)) until the budget is used.
    Yields one candidate per cap, most precise first."""
    d = len(r)
    pa = [1 - matched_probs(scale * math.sqrt(R2 / (d * ri)))[0] for ri in r]
    for m_cap in m_caps:
        full = design_coins(r, R2, scale=scale, m_max=m_cap, p_active=p_active)
        m, used = [0] * d, 0
        for i in sorted(full.active, key=lambda i: -pa[i]):
            if used + full.m[i] <= max_coins:
                m[i] = full.m[i]
                used += full.m[i]
        yield m_cap, CoinSpec(m=m, n=[full.n[i] if m[i] else (0, 0, 0) for i in range(d)])

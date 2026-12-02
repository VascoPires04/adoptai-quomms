"""QRAM-free quantum enumeration: the oracle circuit, its closed-form cost and a fast simulator.

A concrete circuit for Ludwig's quantum search reduction (ISAAC 2003; thesis 2005, Alg. 10-11) with
non-uniform tag weights (tags.py).

The oracle maps |coins>|0...0> to (-1)^f(coins) |coins>|0...0>, where f = 1 iff the coins
decode (tags.py) to a nonzero lattice vector of norm <= R. Every constant comes from the
reduced basis: d(d-1)/2 centre coefficients and d small norm tables. There is no QRAM and no
QROM over any data that grows with the search space.

One oracle call = forward pass, Z on the flag, inverse forward pass. The forward pass, from
the top level d-1 down to 0:
  1. tag     g0, g1, g2 = [coin_i >= n0], [coin_i >= n1], [coin_i >= n2]   constant comparators
  2. decode  o = s_i zeta(t_i) built from (g, S_i) with 2 Toffolis; C_i[top] += o (Cuccaro);
             o uncomputed. The top wi = wx + guard bits of C_i now hold x_i.
  3. norm    index (t, mirrored bin of C_i's fraction) -> unary-iteration lookup of the
             level's table into nt; acc += nt; lookup again to clear nt (or keep it: see
             `keep_norm`)
  4. centres lookup indexed by the low wx bits of x_i (2^wx entries) of the constants
             -x_i M[i, j], j < i, into L; C_j += L_j for every j < i (Cuccaro); lookup again
             to clear L
then nz = OR of the g0 bits (v != 0), ok_i = [x_i fits in wx bits] for every level (its top
guard + 1 bits are equal; tags.guard_bits makes this test exact), and
flag = sign(acc) AND nz AND every ok_i.

Gate set: X, CX, CCX (Toffoli), H, Z, so Toffoli counts are read off the circuit and the
oracle can be checked exactly by a classical bit simulator (`simulate`).

Simplifications, as in oracle.py: Cuccaro ripple-carry adders (2W Toffolis), reversible
uncomputation everywhere (no measurement-based uncompute), multi-controlled gates as Toffoli
V-chains. The unary iteration is the Babbush et al. (2018) construction with its ANDs
uncomputed by Toffolis (2 per internal node instead of 1 with measurement), and subtrees
whose entries are all equal are not descended.
"""
import math

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister

from .oracle import cdkm_add, counts, mcx, mcx_toffoli, to_bits


# ---------------------------------------------------------------- unary-iteration lookup

def _plan(table, lo, hi):
    """Nested description of the unary-iteration tree over entries [lo, hi).
    Returns ('const', value) when every entry in range is equal, else ('split', left, right)."""
    seg = table[lo:hi]
    if (seg == seg[0]).all():
        return ("const", int(seg[0]))
    mid = (lo + hi) // 2
    return ("split", _plan(table, lo, mid), _plan(table, mid, hi))


def _is_zero(node):
    return node[0] == "const" and node[1] == 0


def lookup(qc, index, table, out, anc):
    """XOR table[v] into `out` when the index register (MSB first) holds v. Self-inverse.
    `table` holds 2^len(index) non-negative integers (bits written little-endian into out)."""
    table = np.asarray(table, dtype=object)
    assert len(table) == 2 ** len(index)

    def emit(ctrl, value):
        for k, bit in enumerate(to_bits(int(value), len(out))):
            if bit:
                if ctrl is None:
                    qc.x(out[k])
                else:
                    qc.cx(ctrl, out[k])

    def rec(ctrl, depth, node):
        if _is_zero(node):
            return
        if node[0] == "const":
            emit(ctrl, node[1])
            return
        b, a = index[depth], anc[depth]
        left, right = node[1], node[2]
        zl, zr = _is_zero(left), _is_zero(right)
        if not zl:
            # a = ctrl AND NOT b
            if ctrl is None:
                qc.cx(b, a)
                qc.x(a)
            else:
                qc.x(b)
                qc.ccx(ctrl, b, a)
                qc.x(b)
            rec(a, depth + 1, left)
            if zr:                          # uncompute ctrl AND NOT b
                if ctrl is None:
                    qc.x(a)
                    qc.cx(b, a)
                else:
                    qc.x(b)
                    qc.ccx(ctrl, b, a)
                    qc.x(b)
                return
            # switch to a = ctrl AND b
            if ctrl is None:
                qc.x(a)
            else:
                qc.cx(ctrl, a)
        else:
            if ctrl is None:
                qc.cx(b, a)
            else:
                qc.ccx(ctrl, b, a)
        rec(a, depth + 1, right)
        if ctrl is None:
            qc.cx(b, a)
        else:
            qc.ccx(ctrl, b, a)

    rec(None, 0, _plan(table, 0, len(table)))


def lookup_toffoli(table):
    """Toffolis of `lookup` for this table (same recursion, no circuit)."""
    table = np.asarray(table, dtype=object)

    def rec(has_ctrl, node):
        if _is_zero(node) or node[0] == "const":
            return 0
        left, right = node[1], node[2]
        zl, zr = _is_zero(left), _is_zero(right)
        own = 2 if has_ctrl else 0
        return own + (0 if zl else rec(True, left)) + (0 if zr else rec(True, right))
    return rec(False, _plan(table, 0, len(table)))


# ---------------------------------------------------------------- small arithmetic blocks

def geq_const(qc, a, n, target, chain):
    """target ^= [a >= n] for the little-endian register a and a classical n (carry of a + 2^m - n)."""
    m = len(a)
    if n <= 0:
        qc.x(target)
        return
    if n >= 2 ** m:
        return
    K = 2 ** m - n
    k0 = (K & -K).bit_length() - 1
    if k0 == m - 1:
        qc.cx(a[m - 1], target)
        return
    steps, cur = [], a[k0]
    for k in range(k0 + 1, m):
        dst = target if k == m - 1 else chain[k - k0 - 1]
        steps.append((k, cur, dst))
        cur = dst

    def apply(k, c, dst):
        if (K >> k) & 1:                    # carry = a_k OR c
            qc.x(a[k])
            qc.x(c)
            qc.ccx(a[k], c, dst)
            qc.x(a[k])
            qc.x(c)
            qc.x(dst)
        else:                               # carry = a_k AND c
            qc.ccx(a[k], c, dst)
    for k, c, dst in steps:
        apply(k, c, dst)
    for k, c, dst in reversed(steps[:-1]):
        # inverse of apply: the same gates in reverse order
        if (K >> k) & 1:
            qc.x(dst)
            qc.x(c)
            qc.x(a[k])
            qc.ccx(a[k], c, dst)
            qc.x(c)
            qc.x(a[k])
        else:
            qc.ccx(a[k], c, dst)


def geq_toffoli(m, n):
    if n <= 0 or n >= 2 ** m:
        return 0
    K = 2 ** m - n
    k0 = (K & -K).bit_length() - 1
    if k0 == m - 1:
        return 0
    s = m - 1 - k0
    return 2 * s - 1


def build_offset(qc, g, S, o, tmp):
    """o <- s zeta(t) in two's complement (wx bits), t = g0 + g1 + g2, s = +1 iff S = 1."""
    g0, g1, g2 = g
    wx = len(o)
    for q in (g0, g1, g2, S):
        qc.cx(q, tmp)
    qc.ccx(g0, tmp, o[wx - 1])              # negative iff t > 0 and (t odd) xor S ... see tags.py
    for k in range(2, wx - 1):
        qc.cx(o[wx - 1], o[k])
    qc.cx(o[wx - 1], o[1])
    qc.cx(g2, o[1])
    qc.ccx(o[wx - 1], g2, o[1])             # o1 = neg OR g2
    qc.cx(g0, o[0])
    qc.cx(g2, o[0])                         # o0 = t odd
    for q in (S, g2, g1, g0):
        qc.cx(q, tmp)


def unbuild_offset(qc, g, S, o, tmp):
    g0, g1, g2 = g
    wx = len(o)
    for q in (g0, g1, g2, S):
        qc.cx(q, tmp)
    qc.cx(g2, o[0])
    qc.cx(g0, o[0])
    qc.ccx(o[wx - 1], g2, o[1])
    qc.cx(g2, o[1])
    qc.cx(o[wx - 1], o[1])
    for k in range(wx - 2, 1, -1):
        qc.cx(o[wx - 1], o[k])
    qc.ccx(g0, tmp, o[wx - 1])
    for q in (S, g2, g1, g0):
        qc.cx(q, tmp)


# ---------------------------------------------------------------- tables

def centre_table(inst, i):
    """Data of the level-i centre lookup: entry v (wx-bit index) concatenates, for j < i,
    the Wc-bit constant -signed(v) M[i, j] mod 2^Wc."""
    fx = inst.fx
    Wc, wx = fx.Wc, fx.wx
    tab = []
    for v in range(2 ** wx):
        sv = v - 2 ** wx if v >= 2 ** (wx - 1) else v
        word = 0
        for j in range(i):
            word |= ((-sv * int(inst.M[i, j])) % 2 ** Wc) << (j * Wc)
        tab.append(word)
    return tab


def norm_index_bits(inst, i):
    return (2 if inst.coins.m[i] > 0 else 0) + inst.Fn[i] - 1


# ---------------------------------------------------------------- circuit

class Layout:
    def __init__(self, inst, keep_norm=True):
        self.inst = inst
        d, fx, cs = inst.d, inst.fx, inst.coins
        self.keep_norm = keep_norm
        self.active = cs.active
        self.A = len(self.active)
        self.n_coins = cs.n_coins
        self.norm_levels = [i for i in range(d) if len(inst.tables[i]) > 1]
        self.chain = max([m - 1 for m in cs.m] + [1])
        self.ui = max([inst.fx.wx] + [norm_index_bits(inst, i) for i in range(d)])
        self.nt_width = inst.fx.G + 1
        self.n_nt = len(self.norm_levels) if keep_norm else 1
        self.nt_ext = inst.Wn - self.nt_width          # zero top bits, shared by every slot
        self.guard = fx.guard
        # V-chain ancillas: nz (A controls), diffusion (n_coins - 1), range test (guard),
        # and the final flag over sign, nz and the d range bits (d + 2 controls)
        self.anc = max(self.A - 2, self.n_coins - 3, (d if self.guard else 0), self.guard - 2, 0)

    def registers(self):
        inst, fx = self.inst, self.inst.fx
        regs = [QuantumRegister(self.n_coins, "coin"),
                QuantumRegister(inst.d * fx.Wc, "C"),
                QuantumRegister(max(3 * self.A, 1), "g"),
                QuantumRegister(max((inst.d - 1) * fx.Wc, 1), "L"),
                QuantumRegister(fx.wi, "o"),
                QuantumRegister(self.n_nt * self.nt_width + self.nt_ext, "nt"),
                QuantumRegister(inst.Wn, "acc"),
                QuantumRegister(3, "tmp"),
                QuantumRegister(1, "c0"),
                QuantumRegister(self.chain, "chain"),
                QuantumRegister(self.ui, "ui"),
                QuantumRegister(1, "nz"),
                QuantumRegister(1, "flag")]
        if self.guard:
            regs.append(QuantumRegister(inst.d, "ok"))
        if self.anc:
            regs.append(QuantumRegister(self.anc, "anc"))
        return regs


def new_circuit(lay, with_clbits=False):
    regs = lay.registers()
    qc = QuantumCircuit(*regs)
    if with_clbits:
        qc.add_register(ClassicalRegister(lay.n_coins, "m"))
    r = {reg.name: list(reg) for reg in regs}
    r.setdefault("anc", [])
    r.setdefault("ok", [])
    return qc, r


def forward(qc, r, lay):
    """Decode, norm and flag; leaves the flag set iff marked (everything else is a function
    of the coins and is undone by the inverse of this pass)."""
    inst = lay.inst
    fx, cs, d = inst.fx, inst.coins, inst.d
    F, Wc, wx, wi, Wn = fx.F, fx.Wc, fx.wx, fx.wi, inst.Wn
    off = cs.coin_offsets()
    C = [r["C"][i * Wc:(i + 1) * Wc] for i in range(d)]
    acc, c0 = r["acc"], r["c0"][0]
    odd, mir, tmp = r["tmp"]
    gidx = {i: k for k, i in enumerate(lay.active)}
    # constants: every centre starts at 2^(F-1); acc starts at const_norm - (T + 1)
    for i in range(d):
        qc.x(C[i][F - 1])
    for k, bit in enumerate(to_bits(inst.const_norm - inst.T - 1, Wn)):
        if bit:
            qc.x(acc[k])
    slot = 0
    for i in range(d - 1, -1, -1):
        S = C[i][F - 1]
        active = cs.m[i] > 0
        if active:
            k = gidx[i]
            g = r["g"][3 * k:3 * k + 3]
            coins = r["coin"][off[i]:off[i] + cs.m[i]]
            for q, n in zip(g, cs.n[i]):
                geq_const(qc, coins, n, q, r["chain"])
            build_offset(qc, g, S, r["o"], tmp)
            cdkm_add(qc, r["o"], C[i][F:F + wi], c0)
            unbuild_offset(qc, g, S, r["o"], tmp)
        # norm term
        if len(inst.tables[i]) > 1:
            Fn = inst.Fn[i]
            ub = [C[i][F - 2 - k] for k in range(Fn - 1)]          # MSB first
            if active:
                for q in g:
                    qc.cx(q, odd)
            qc.cx(odd, mir)
            qc.cx(S, mir)
            qc.x(mir)                                              # mirror = odd xor S xor 1
            for q in ub:
                qc.cx(mir, q)
            index = ([g[1], odd] if active else []) + ub
            w0 = lay.nt_width
            nt = r["nt"][slot * w0:(slot + 1) * w0] + r["nt"][lay.n_nt * w0:]
            lookup(qc, index, inst.tables[i], nt, r["ui"])
            cdkm_add(qc, nt, acc, c0)
            if lay.keep_norm:
                slot += 1
            else:
                lookup(qc, index, inst.tables[i], nt, r["ui"])
            for q in ub:
                qc.cx(mir, q)
            qc.x(mir)
            qc.cx(S, mir)
            qc.cx(odd, mir)
            if active:
                for q in g:
                    qc.cx(q, odd)
        # centre contributions to the levels below
        if i > 0:
            tab = centre_table(inst, i)
            index = [C[i][F + wx - 1 - k] for k in range(wx)]     # low wx bits of x_i, MSB first
            Lr = r["L"][:i * Wc]
            lookup(qc, index, tab, Lr, r["ui"])
            for j in range(i):
                if inst.M[i, j] != 0:
                    cdkm_add(qc, Lr[j * Wc:(j + 1) * Wc], C[j], c0)
            lookup(qc, index, tab, Lr, r["ui"])
    # nz = OR of the g0 bits; flag = (acc < 0) AND nz
    g0s = [r["g"][3 * k] for k in range(lay.A)]
    nz, flag = r["nz"][0], r["flag"][0]
    for q in g0s:
        qc.x(q)
    mcx(qc, g0s, nz, r["anc"])
    for q in g0s:
        qc.x(q)
    qc.x(nz)
    if not fx.guard:
        qc.ccx(acc[Wn - 1], nz, flag)
        return
    # ok_i = [x_i fits in wx bits]: bits wx-1 .. wi-1 of x_i (top of C_i) are all equal.
    # C_i no longer changes once level i is decoded, so every test can run here.
    ok = r["ok"]
    for i in range(d):
        top = C[i][F + wx - 1:F + wi]
        for q in top[1:]:
            qc.cx(top[0], q)
            qc.x(q)
        mcx(qc, top[1:], ok[i], r["anc"])
        for q in top[1:]:
            qc.x(q)
            qc.cx(top[0], q)
    mcx(qc, [acc[Wn - 1], nz] + ok, flag, r["anc"])


def oracle(qc, r, lay):
    sub, rs = new_circuit(lay)
    forward(sub, rs, lay)
    qc.compose(sub, inplace=True)
    qc.z(r["flag"][0])
    qc.compose(sub.inverse(), inplace=True)


def diffusion(qc, r, lay):
    """Reflection about the uniform superposition of the coin register (up to a global phase)."""
    coins, anc = r["coin"], r["anc"]
    for q in coins:
        qc.h(q)
        qc.x(q)
    if len(coins) == 1:
        qc.z(coins[0])
    else:
        qc.h(coins[-1])
        mcx(qc, coins[:-1], coins[-1], anc)
        qc.h(coins[-1])
    for q in coins:
        qc.x(q)
        qc.h(q)


def oracle_circuit(inst, keep_norm=True):
    lay = Layout(inst, keep_norm)
    qc, r = new_circuit(lay)
    oracle(qc, r, lay)
    return qc, lay


def forward_circuit(inst, keep_norm=True):
    lay = Layout(inst, keep_norm)
    qc, r = new_circuit(lay)
    forward(qc, r, lay)
    return qc, lay


def grover_circuit(inst, iterations, measure=True, keep_norm=True):
    lay = Layout(inst, keep_norm)
    qc, r = new_circuit(lay, with_clbits=measure)
    for q in r["coin"]:
        qc.h(q)
    if iterations:
        orc, ro = new_circuit(lay)
        oracle(orc, ro, lay)
        dif, rd = new_circuit(lay)
        diffusion(dif, rd, lay)
        for _ in range(iterations):
            qc.compose(orc, inplace=True)
            qc.compose(dif, inplace=True)
    if measure:
        qc.measure(r["coin"], qc.cregs[0])
    return qc, lay


# ---------------------------------------------------------------- closed-form counts

def formula(inst, keep_norm=True):
    """Toffoli counts of the circuit above, by component (checked exactly against built circuits
    in m8), plus the per-sample cost of the same arithmetic run classically (AND gates, table
    reads and coin sampling free, as reading memory is free in M4)."""
    fx, cs, d = inst.fx, inst.coins, inst.d
    Wc, wi, Wn = fx.Wc, fx.wi, inst.Wn
    comp = {"tags": 0, "decode": 0, "norm_lookup": 0, "norm_add": 0, "centre_lookup": 0,
            "centre_add": 0, "range": 0, "flag": 0}
    for i in range(d):
        if cs.m[i] > 0:
            comp["tags"] += sum(geq_toffoli(cs.m[i], n) for n in cs.n[i])
            comp["decode"] += 4 + 2 * wi
        if len(inst.tables[i]) > 1:
            comp["norm_lookup"] += (1 if keep_norm else 2) * lookup_toffoli(inst.tables[i])
            comp["norm_add"] += 2 * Wn
        if i > 0:
            comp["centre_lookup"] += 2 * lookup_toffoli(centre_table(inst, i))
            comp["centre_add"] += 2 * Wc * int(np.count_nonzero(inst.M[i, :i]))
    if fx.guard:
        comp["range"] = d * mcx_toffoli(fx.guard)
        comp["flag"] = mcx_toffoli(len(cs.active)) + mcx_toffoli(d + 2)
    else:
        comp["flag"] = mcx_toffoli(len(cs.active)) + 1
    fwd = sum(comp.values())
    n = cs.n_coins
    diff = mcx_toffoli(n - 1) if n > 1 else 0
    oracle_t = 2 * fwd
    classical = comp["decode"] - 4 * len(cs.active) + comp["norm_add"] + comp["centre_add"]
    return {"components_forward": comp, "forward_toffoli": fwd, "oracle_toffoli": oracle_t,
            "diffusion_toffoli": diff, "iteration_toffoli": oracle_t + diff,
            "classical_sample_and": classical}


# ---------------------------------------------------------------- bit-sliced exact simulator

def _ops(qc):
    index = {q: k for k, q in enumerate(qc.qubits)}
    out = []
    for inst in qc.data:
        out.append((inst.operation.name, [index[q] for q in inst.qubits]))
    return out


def simulate(qc, coin_qubits, coin_bits):
    """Run the X/CX/CCX/Z circuit on many basis inputs at once (64 per uint64 word).

    coin_bits: (N, n_coins) 0/1 array, the coin-register values (every other qubit starts at 0).
    Returns (out_state, phase): out_state[q] is the uint64 bit-slice of qubit q after the
    circuit, phase the bit-slice of the accumulated -1 sign. Exact."""
    coin_bits = np.asarray(coin_bits, dtype=np.uint64)
    n_in = coin_bits.shape[0]
    W = (n_in + 63) // 64
    S = np.zeros((qc.num_qubits, W), dtype=np.uint64)
    shifts = np.arange(64, dtype=np.uint64)
    for b, q in enumerate(coin_qubits):
        col = np.zeros(W * 64, dtype=np.uint64)
        col[:n_in] = coin_bits[:, b]
        S[q] = (col.reshape(W, 64) << shifts).sum(axis=1, dtype=np.uint64)
    phase = np.zeros(W, dtype=np.uint64)
    ones = np.uint64(0xFFFFFFFFFFFFFFFF)
    for name, qs in _ops(qc):
        if name == "ccx":
            S[qs[2]] ^= S[qs[0]] & S[qs[1]]
        elif name == "cx":
            S[qs[1]] ^= S[qs[0]]
        elif name == "x":
            S[qs[0]] ^= ones
        elif name == "z":
            phase ^= S[qs[0]]
        elif name == "barrier":
            continue
        else:
            raise ValueError("gate %s is not classical-reversible" % name)
    return S, phase


def unslice(words, n):
    """uint64 bit-slice -> bool array of the first n inputs."""
    bits = ((words[:, None] >> np.arange(64, dtype=np.uint64)) & np.uint64(1)).astype(bool)
    return bits.reshape(-1)[:n]


__all__ = ["Layout", "counts", "diffusion", "formula", "forward_circuit", "grover_circuit",
           "lookup", "lookup_toffoli", "oracle", "oracle_circuit", "simulate", "unslice"]


# ---------------------------------------------------------------- exact full-circuit Grover simulation

class BranchSim:
    """Exact simulation of circuits on the layout of a Grover search over the coin register.

    Every gate is applied, on every qubit. The state is kept as 2^n branches (n = number of
    coins): the bit-slices of all qubits over the branches, plus one complex amplitude per
    branch; branch c starts as |coins = c>|0...0> with amplitude [c = 0]. X/CX/CCX permute the
    basis state of each branch, Z multiplies amplitudes by -1, and H on a coin qubit mixes the
    two branches whose basis states differ only in that qubit. This is exact as long as, at every
    H, all work qubits are 0 in every branch: the branches then hold 2^n distinct values of the
    coin register (the gates so far are a permutation of basis states), so each branch has
    exactly one partner. Both conditions are checked at every H; the run stops otherwise."""

    def __init__(self, num_qubits, coin_qubits):
        self.coin_qubits = list(coin_qubits)
        self.n = len(coin_qubits)
        self.N = 2 ** self.n
        W = max(1, self.N // 64)
        self.S = np.zeros((num_qubits, W), dtype=np.uint64)
        labels = np.arange(self.N, dtype=np.int64)
        shifts = np.arange(64, dtype=np.uint64)
        for b, q in enumerate(coin_qubits):
            col = np.zeros(W * 64, dtype=np.uint64)
            col[:self.N] = ((labels >> b) & 1).astype(np.uint64)
            self.S[q] = (col.reshape(W, 64) << shifts).sum(axis=1, dtype=np.uint64)
        self.amp = np.zeros(self.N, dtype=complex)
        self.amp[0] = 1.0
        self.coin_pos = {q: b for b, q in enumerate(coin_qubits)}
        self.others = np.array([q for q in range(num_qubits) if q not in self.coin_pos])
        self.h_checks = 0

    def run(self, ops):
        S, N = self.S, self.N
        ones = np.uint64(0xFFFFFFFFFFFFFFFF)
        for name, qs in ops:
            if name == "ccx":
                S[qs[2]] ^= S[qs[0]] & S[qs[1]]
            elif name == "cx":
                S[qs[1]] ^= S[qs[0]]
            elif name == "x":
                S[qs[0]] ^= ones
            elif name == "z":
                self.amp *= np.where(unslice(S[qs[0]], N), -1.0, 1.0)
            elif name == "h":
                self._h(qs[0])
            elif name in ("barrier", "measure"):
                continue
            else:
                raise ValueError("gate %s not supported" % name)

    def coin_values(self):
        """Current coin-register value held by every branch."""
        v = np.zeros(self.N, dtype=np.int64)
        for b, q in enumerate(self.coin_qubits):
            v |= unslice(self.S[q], self.N).astype(np.int64) << b
        return v

    def work_clean(self):
        return not (self.others.size and np.any(self.S[self.others]))

    def _branch_of_value(self):
        if not self.work_clean():
            raise ValueError("work qubits are not clean")
        v = self.coin_values()
        pos = np.full(self.N, -1, dtype=np.int64)
        pos[v] = np.arange(self.N)
        if (pos < 0).any():
            raise ValueError("branches do not hold distinct coin values")
        return v, pos

    def _h(self, q):
        if q not in self.coin_pos:
            raise ValueError("H on a work qubit is not supported")
        v, pos = self._branch_of_value()
        bit = 1 << self.coin_pos[q]
        i0 = np.nonzero((v & bit) == 0)[0]
        i1 = pos[v[i0] | bit]
        a0, a1 = self.amp[i0].copy(), self.amp[i1].copy()
        self.amp[i0] = (a0 + a1) / math.sqrt(2)
        self.amp[i1] = (a0 - a1) / math.sqrt(2)
        self.h_checks += 1

    def probabilities(self):
        """Measurement distribution of the coin register, indexed by its value (needs clean work qubits)."""
        v, _ = self._branch_of_value()
        p = np.empty(self.N)
        p[v] = np.abs(self.amp) ** 2
        return p


def grover_parts(inst, keep_norm=True):
    """(prep, oracle, diffusion, layout): circuits on the same layout, to be concatenated."""
    lay = Layout(inst, keep_norm)
    prep, rp = new_circuit(lay)
    for q in rp["coin"]:
        prep.h(q)
    orc, ro = new_circuit(lay)
    oracle(orc, ro, lay)
    dif, rd = new_circuit(lay)
    diffusion(dif, rd, lay)
    return prep, orc, dif, lay

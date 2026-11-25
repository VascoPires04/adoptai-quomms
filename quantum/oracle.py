"""Grover oracle for one sieve step: "which list entry w reduces the classical vector v?"

Given a classical vector v (written into the circuit) and a classical list L of N vectors
(b-bit signed coordinates), the oracle maps |i>|0...0> to (-1)^{f(i)} |i>|0...0>, where
f(i) = 1 iff 2 |<v, L[i]>| > ||L[i]||^2, i.e. ||v - L[i]|| < ||v|| or ||v + L[i]|| < ||v||.

Gate set: X, CX, CCX (Toffoli), H, Z only, so Toffoli count and depth are read straight
off the circuit, and the oracle part can be checked exactly by a classical bit simulator.

Construction (per oracle call):
  1. QROM load   |i> -> |i>|L[i]>|‖L[i]‖²>        naive: one N-way multi-controlled flag per entry
  2. pass  -2v   acc = ‖w‖² - 2<v,w>   (T1)      controlled constant additions, one per bit of w
  3. Z on sign(acc)                              phase if ‖v - w‖ < ‖v‖
  4. pass  +4v   acc = ‖w‖² + 2<v,w>   (T2)
  5. Z on sign(acc)                              phase if ‖v + w‖ < ‖v‖ (T1, T2 cannot both be < 0)
  6. pass  -2v   acc = ‖w‖²
  7. QROM unload (same circuit as 1)
All arithmetic is modulo 2^W (two's complement); only the values read at steps 3 and 5
must fit in W bits, intermediate wrap-around is harmless.

Simplifications, stated in the README: naive QROM (not unary iteration), ripple-carry
(Cuccaro) adders, a fresh adder per bit of w, and multi-controlled gates as Toffoli V-chains
with clean ancillas.
"""
from dataclasses import dataclass
import math

import numpy as np
from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister


# ---------------------------------------------------------------- sizes

def acc_width(d, b):
    # |T| <= ‖w‖² + 2 |<v,w>| <= 3 d 4^(b-1) when |v_j|, |w_j| <= 2^(b-1); one more bit for the sign
    bound = 3 * d * 4 ** (b - 1)
    return math.ceil(math.log2(bound + 1)) + 1


@dataclass
class Layout:
    n: int          # index qubits, N = 2^n
    d: int          # dimension
    b: int          # bits per coordinate (two's complement)
    W: int          # accumulator width

    @property
    def n_anc(self):
        return max(self.n - 2, 0)

    def registers(self):
        regs = [QuantumRegister(self.n, "idx"),
                QuantumRegister(self.d * self.b, "w"),
                QuantumRegister(self.W, "acc"),
                QuantumRegister(self.W, "scr"),
                QuantumRegister(1, "c0"),
                QuantumRegister(1, "flag")]
        if self.n_anc:
            regs.append(QuantumRegister(self.n_anc, "anc"))
        return regs


def make_layout(N, d, b):
    n = max(1, math.ceil(math.log2(N)))
    return Layout(n=n, d=d, b=b, W=acc_width(d, b))


def new_circuit(lay, with_clbits=False):
    regs = lay.registers()
    qc = QuantumCircuit(*regs)
    if with_clbits:
        qc.add_register(ClassicalRegister(lay.n, "m"))
    r = {reg.name: reg for reg in regs}
    r.setdefault("anc", [])
    return qc, r


# ---------------------------------------------------------------- building blocks

def mcx(qc, controls, target, anc):
    # multi-controlled X as a Toffoli V-chain with clean ancillas: 2k - 3 Toffolis for k >= 3
    k = len(controls)
    if k == 0:
        qc.x(target)
    elif k == 1:
        qc.cx(controls[0], target)
    elif k == 2:
        qc.ccx(controls[0], controls[1], target)
    else:
        assert len(anc) >= k - 2, "not enough ancillas for the V-chain"
        ladder = [(controls[0], controls[1], anc[0])]
        for i in range(2, k - 1):
            ladder.append((controls[i], anc[i - 2], anc[i - 1]))
        for c1, c2, t in ladder:
            qc.ccx(c1, c2, t)
        qc.ccx(controls[k - 1], anc[k - 3], target)
        for c1, c2, t in reversed(ladder):
            qc.ccx(c1, c2, t)


def to_bits(x, width):
    # two's complement bits of integer x, little-endian
    x %= 2 ** width
    return [(x >> k) & 1 for k in range(width)]


def qrom(qc, r, lay, L):
    # XOR the data of entry i into (w, acc) when the index register holds i. Self-inverse.
    idx, flag, anc = list(r["idx"]), r["flag"][0], list(r["anc"])
    wq, acc = list(r["w"]), list(r["acc"])
    for i, w in enumerate(L):
        data = []
        for j in range(lay.d):
            data += to_bits(int(w[j]), lay.b)
        data += to_bits(int(w @ w), lay.W)
        targets = [q for q, bit in zip(wq + acc, data) if bit]
        if not targets:
            continue                      # an all-zero entry (padding) needs no gate
        zeros = [idx[k] for k in range(lay.n) if not (i >> k) & 1]
        for q in zeros:
            qc.x(q)
        mcx(qc, idx, flag, anc)
        for t in targets:
            qc.cx(flag, t)
        mcx(qc, idx, flag, anc)
        for q in zeros:
            qc.x(q)


def maj(qc, c, b, a):
    qc.cx(a, b)
    qc.cx(a, c)
    qc.ccx(c, b, a)


def uma(qc, c, b, a):
    qc.ccx(c, b, a)
    qc.cx(a, c)
    qc.cx(c, b)


def cdkm_add(qc, a, b, c0):
    # b <- a + b mod 2^W (Cuccaro et al. 2004 ripple-carry, no carry out): 2W Toffolis
    W = len(a)
    maj(qc, c0, b[0], a[0])
    for i in range(1, W):
        maj(qc, a[i - 1], b[i], a[i])
    for i in range(W - 1, 0, -1):
        uma(qc, a[i - 1], b[i], a[i])
    uma(qc, c0, b[0], a[0])


def controlled_add_const(qc, ctrl, K, acc, scr, c0):
    # acc <- acc + K * ctrl  (K a classical constant): load K into scr under ctrl, add, unload
    bits = to_bits(K, len(acc))
    if not any(bits):
        return
    for k, bit in enumerate(bits):
        if bit:
            qc.cx(ctrl, scr[k])
    cdkm_add(qc, scr, acc, c0)
    for k, bit in enumerate(bits):
        if bit:
            qc.cx(ctrl, scr[k])


def inner_product_pass(qc, r, lay, v, m):
    # acc <- acc + m <v, w>, with v classical and w the b-bit signed register.
    # w_j = -2^(b-1) w_j,b-1 + sum_{k<b-1} 2^k w_j,k, so each set bit adds a constant.
    wq, acc, scr, c0 = list(r["w"]), list(r["acc"]), list(r["scr"]), r["c0"][0]
    for j in range(lay.d):
        for k in range(lay.b):
            sign = -1 if k == lay.b - 1 else 1
            K = (m * int(v[j]) * sign * 2 ** k) % 2 ** lay.W
            controlled_add_const(qc, wq[j * lay.b + k], K, acc, scr, c0)


def oracle(qc, r, lay, v, L, both_signs=True):
    sign_bit = r["acc"][lay.W - 1]
    qrom(qc, r, lay, L)
    inner_product_pass(qc, r, lay, v, -2)       # acc = ‖w‖² - 2<v,w>
    qc.z(sign_bit)
    if both_signs:
        inner_product_pass(qc, r, lay, v, +4)   # acc = ‖w‖² + 2<v,w>
        qc.z(sign_bit)
        inner_product_pass(qc, r, lay, v, -2)   # acc = ‖w‖²
    else:
        inner_product_pass(qc, r, lay, v, +2)
    qrom(qc, r, lay, L)


def diffusion(qc, r, lay):
    # reflection about the uniform superposition on the index register (up to a global phase)
    idx, anc = list(r["idx"]), list(r["anc"])
    for q in idx:
        qc.h(q)
        qc.x(q)
    if lay.n == 1:
        qc.z(idx[0])
    else:
        qc.h(idx[-1])
        # n-1 controls need n-3 ancillas; the pool has n-2
        mcx(qc, idx[:-1], idx[-1], anc)
        qc.h(idx[-1])
    for q in idx:
        qc.x(q)
        qc.h(q)


def pad_list(L, N):
    # pad with zero vectors up to N entries; w = 0 is never a partner
    L = np.asarray(L, dtype=np.int64)
    if len(L) < N:
        L = np.vstack([L, np.zeros((N - len(L), L.shape[1]), dtype=np.int64)])
    return L


def grover_circuit(v, L, b, iterations, measure=True, both_signs=True):
    L = np.asarray(L, dtype=np.int64)
    N = 2 ** max(1, math.ceil(math.log2(len(L))))
    lay = make_layout(N, L.shape[1], b)
    L = pad_list(L, N)
    qc, r = new_circuit(lay, with_clbits=measure)
    for q in r["idx"]:
        qc.h(q)
    for _ in range(iterations):
        oracle(qc, r, lay, v, L, both_signs)
        diffusion(qc, r, lay)
    if measure:
        qc.measure(r["idx"], qc.cregs[0])
    return qc, lay


def oracle_circuit(v, L, b, both_signs=True):
    L = np.asarray(L, dtype=np.int64)
    N = 2 ** max(1, math.ceil(math.log2(len(L))))
    lay = make_layout(N, L.shape[1], b)
    qc, r = new_circuit(lay)
    oracle(qc, r, lay, v, pad_list(L, N), both_signs)
    return qc, lay


# ---------------------------------------------------------------- exact classical check

def run_reversible(qc, state, phase=1):
    # simulate a circuit made of X, CX, CCX, Z on one computational basis state (an int bitmask).
    # Returns the output basis state and the accumulated sign. Exact; used to verify the oracle.
    ops = []
    for inst in qc.data:
        name = inst.operation.name
        qs = [qc.find_bit(q).index for q in inst.qubits]
        ops.append((name, qs))
    for name, qs in ops:
        if name == "x":
            state ^= 1 << qs[0]
        elif name == "cx":
            if (state >> qs[0]) & 1:
                state ^= 1 << qs[1]
        elif name == "ccx":
            if (state >> qs[0]) & 1 and (state >> qs[1]) & 1:
                state ^= 1 << qs[2]
        elif name == "z":
            if (state >> qs[0]) & 1:
                phase = -phase
        else:
            raise ValueError("gate %s is not classical-reversible" % name)
    return state, phase


# ---------------------------------------------------------------- resource counts

def counts(qc):
    ops = qc.count_ops()
    return {"qubits": qc.num_qubits,
            "toffoli": int(ops.get("ccx", 0)),
            "cx": int(ops.get("cx", 0)),
            "x": int(ops.get("x", 0)),
            "h": int(ops.get("h", 0)),
            "z": int(ops.get("z", 0)),
            "depth": qc.depth(),
            "toffoli_depth": qc.depth(filter_function=lambda ci: ci.operation.name == "ccx")}


# ---------------------------------------------------------------- closed-form counts
# These reproduce the Toffoli counts of the circuits above (checked exactly in M3), so the
# cost can be extended to sizes too large to build. They assume every entry is non-zero and
# every coordinate of v is non-zero (otherwise some gates are skipped and counts are lower).

def mcx_toffoli(k):
    return 0 if k <= 1 else (1 if k == 2 else 2 * k - 3)


def formula(N, d, b, both_signs=True):
    n = max(1, math.ceil(math.log2(N)))
    N = 2 ** n
    W = acc_width(d, b)
    passes = 3 if both_signs else 2
    qrom_load = N * 2 * mcx_toffoli(n)            # per load (naive QROM)
    arith_pass = d * b * 2 * W                    # one inner-product pass
    diff = mcx_toffoli(n - 1)
    oracle_t = 2 * qrom_load + passes * arith_pass
    return {"n": n, "N": N, "W": W,
            "qubits": n + d * b + 2 * W + 2 + max(n - 2, 0),
            "qrom_load_toffoli": qrom_load,
            "arith_pass_toffoli": arith_pass,
            "arith_toffoli": passes * arith_pass,
            "diffusion_toffoli": diff,
            "oracle_toffoli": oracle_t,
            "iteration_toffoli": oracle_t + diff}

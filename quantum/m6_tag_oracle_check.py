"""M6 - the QRAM-free enumeration oracle is exact (measured).

For SVP instances from enum_instances.py (q-ary lattices, q = 3329, reduced with LLL or BKZ-beta,
target ||v|| <= R = 1.05 GH), this builds the oracle of tag_oracle.py and runs it, gate by
gate, with the exact bit-sliced simulator on many coin inputs at once. It checks:
  phase        the circuit's sign equals the emulator's "marked" flag (tags.emulate)
  clean        every work qubit returns to 0 and the coins are unchanged
  decode       the forward pass alone leaves x_i (top bits of C_i) equal to the emulator's x
  formula      the closed-form Toffoli count (tag_oracle.formula) equals the built circuit's
and, against the exact integer norm of the decoded vector:
  true / false positives / false negatives of the circuit's norm test.

Two input sets:
  exhaustive   every coin-register value, for samplers restricted to at most 20 coins
               (budget_coins): every instance of dimension <= 28 that such a sampler (<= 14
               coins) still solves, and the non-trivial instances of DEMOS (d = 36 to 48),
               which M7 runs through the full Grover circuit
  sampled      SAMPLES random coin values plus the coins of every listed solution (both signs),
               for the full sampler (design_coins, up to 8 coins per level) on every instance
               with a solution

Run:  qpython -m quantum.m6_tag_oracle_check      (after `python -m quantum.enum_instances`)
Writes results/quantum/m6_tag_oracle_check.csv
"""
import csv
import json
import math
import os
import time

import numpy as np

from .instances import OUT
from .tag_oracle import formula, forward_circuit, oracle_circuit, simulate, unslice
from .tags import (all_coins, budget_coins, coins_for_tags, emulate, encode, gso, make_instance,
                   random_coins, tags_from_coins)

INST = os.path.join(OUT, "enum_instances.json")
SMALL_COINS = 14
SAMPLES = 4096
# non-trivial instances that a sampler of at most 20 coins still solves (found by scanning every
# non-trivial instance with budget_coins); value = coin budget
DEMOS = {"d36_s5_b10": 18, "d36_s1_b20": 16, "d40_s5_b10": 16, "d40_s4_b20": 16, "d40_s7_b20": 16,
         "d40_s2_b10": 20, "d48_s3_b20": 16}


def load_instances():
    with open(INST) as f:
        return json.load(f)


def nontrivial(e):
    """True if no basis vector already satisfies ||b_i|| <= R (the search has work to do)."""
    B = np.array(e["basis"])
    return bool((np.einsum("ij,ij->i", B, B) > e["R2"]).all())


def demo_instance(e, max_coins):
    """Sampler restricted to at most max_coins coins (budget_coins, coin caps 4, 3, 2 tried in
    turn) that still reaches a listed solution, or None. The choice uses the solution list, so
    these samplers serve to check and demonstrate the circuit; cost claims (M9) use the default
    sampler, chosen without it."""
    from .tags import classify
    B = np.array(e["basis"])
    r, _ = gso(B)
    for _, cs in budget_coins(r, e["R2"], max_coins):
        inst = make_instance(B, e["R2"], coins=cs)
        c = classify(inst, [(s["x"], s["norm2"]) for s in e["solutions"]], e["R2"])
        if c["true"] > -math.inf:
            return inst
    return None


def solution_coins(inst, e):
    rows = []
    for s in e["solutions"]:
        for sg in (1, -1):
            t, ok = encode(inst, sg * np.array(s["x"]))
            if ok and inst.coins.log2_prob(t) > -math.inf:
                rows.append(coins_for_tags(inst, t))
    return np.array(rows, dtype=np.int64).reshape(-1, inst.coins.n_coins)


def check(inst, coins, keep_norm=True):
    N = coins.shape[0]
    qc, lay = oracle_circuit(inst, keep_norm=keep_norm)
    coin_q = [qc.find_bit(q).index for q in qc.qregs[0]]
    S, ph = simulate(qc, coin_q, coins)
    em = emulate(inst, tags_from_coins(inst, coins))
    cq = set(coin_q)
    dirty = sum(int(unslice(S[q], N).sum()) for q in range(qc.num_qubits) if q not in cq)
    coin_err = sum(int((unslice(S[q], N) != coins[:, b].astype(bool)).sum()) for b, q in enumerate(coin_q))
    phase_err = int((unslice(ph, N) != em["marked"]).sum())
    # forward pass alone: read x from the top bits of each centre register, and the flag
    fq, _ = forward_circuit(inst, keep_norm=keep_norm)
    fcoin = [fq.find_bit(q).index for q in fq.qregs[0]]
    S2, _ = simulate(fq, fcoin, coins)
    regs = {reg.name: [fq.find_bit(q).index for q in reg] for reg in fq.qregs}
    fx = inst.fx
    x = np.zeros((N, inst.d), dtype=np.int64)
    for i in range(inst.d):
        val = np.zeros(N, dtype=np.int64)
        for k in range(fx.wi):
            q = regs["C"][i * fx.Wc + fx.F + k]
            val |= unslice(S2[q], N).astype(np.int64) << k
        x[:, i] = np.where(val >= 2 ** (fx.wi - 1), val - 2 ** fx.wi, val)
    decode_err = int((x != em["x"]).any(axis=1).sum())
    flag_err = int((unslice(S2[regs["flag"][0]], N) != em["marked"]).sum())
    # the circuit's norm test against the exact integer norm
    v = em["x"] @ inst.B
    n2 = np.einsum("ij,ij->i", v, v)
    nonzero = (em["x"] != 0).any(axis=1)
    short = (n2 <= inst.R2) & nonzero
    mk = em["marked"]
    tof = int(qc.count_ops().get("ccx", 0))
    f = formula(inst, keep_norm=keep_norm)
    return {"inputs": N, "qubits": qc.num_qubits, "toffoli": tof,
            "formula_toffoli": f["oracle_toffoli"], "formula_ok": tof == f["oracle_toffoli"],
            "phase_errors": phase_err, "dirty_bits": dirty, "coin_errors": coin_err,
            "decode_errors": decode_err, "flag_errors": flag_err,
            "guard_bits": inst.fx.guard, "out_of_range": int((~em["in_range"]).sum()),
            "marked": int(mk.sum()), "true_pos": int((mk & short).sum()),
            "false_pos": int((mk & ~short).sum()), "false_neg": int((~mk & short).sum())}


def main():
    db = load_instances()
    rng = np.random.default_rng(6)
    rows = []

    def record(e, inst, mode, res, secs):
        row = {"key": e["key"], "d": e["d"], "beta": e["beta"], "seed": e["seed"],
               "nontrivial": nontrivial(e), "mode": mode, "coins": inst.coins.n_coins,
               "active_levels": len(inst.coins.active)}
        row.update(res)
        row["seconds"] = round(secs, 1)
        row["label"] = "measured"
        rows.append(row)
        print({k: row[k] for k in ("key", "mode", "coins", "inputs", "qubits", "toffoli", "formula_ok",
                                    "phase_errors", "dirty_bits", "coin_errors", "decode_errors",
                                    "flag_errors", "marked", "true_pos", "false_pos", "false_neg")}, flush=True)

    # exhaustive: small instances and the non-trivial demos (budgeted samplers)
    for e in db:
        if e["n_solutions_R"] == 0 or (e["d"] > 28 and e["key"] not in DEMOS):
            continue
        inst = demo_instance(e, DEMOS.get(e["key"], SMALL_COINS))
        if inst is None:
            continue
        t0 = time.time()
        res = check(inst, all_coins(inst))
        record(e, inst, "exhaustive", res, time.time() - t0)
    # sampled: full sampler on every instance with a solution
    for e in db:
        if e["n_solutions_R"] == 0 or e["d"] < 16:
            continue
        inst = make_instance(np.array(e["basis"]), e["R2"])
        coins = np.vstack([random_coins(inst, SAMPLES, rng), solution_coins(inst, e)])
        t0 = time.time()
        res = check(inst, coins)
        record(e, inst, "sampled", res, time.time() - t0)

    path = os.path.join(OUT, "m6_tag_oracle_check.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tot = {k: sum(r[k] for r in rows) for k in ("inputs", "phase_errors", "dirty_bits", "coin_errors",
                                                 "decode_errors", "flag_errors", "false_neg")}
    print("circuits %d, inputs %d, formula mismatches %d, totals %s" % (
        len(rows), tot["inputs"], sum(not r["formula_ok"] for r in rows), tot))
    print("wrote", path)


if __name__ == "__main__":
    main()

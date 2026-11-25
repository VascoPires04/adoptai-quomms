# M5 - classical vs quantum sieving cost models in the lattice-estimator (sourced).
# Primal uSVP attack on ML-KEM-512/768/1024, with the same attack under classical and
# quantum versions of the published sieving cost models:
#   ADPS16         core-SVP, 2^(0.292 beta) classical vs 2^(0.265 beta) quantum
#   ChaLoy21       2^(0.257 beta), quantum random walks (Chailloux-Loyer 2021); no classical twin
#   Kyber / MATZOV gate-count fits of AGPS20 (Albrecht-Gheorghiu-Postlethwaite-Schanck 2020),
#                  list-decoding sieve: classical, and quantum under four metrics
#                  (naive_quantum: no QRAM/depth cost; g: gates; t_count: T gates;
#                  dw: depth x width, the estimator's default "quantum")
# Run from the repository root:
#   sage estimator/quantum_sieve_models.sage
# Writes results/quantum/m5_estimator_quantum.csv

import os, sys
sys.path.insert(0, os.path.abspath("external/lattice-estimator"))
from estimator import *
from estimator.reduction import ADPS16, ChaLoy21, Kyber, MATZOV

ESTIMATOR_COMMIT = "7d59f866655362ea8eab803dbc833710c2bc362a"
OUT = "results/quantum/m5_estimator_quantum.csv"

variants = [("ML-KEM-512", schemes.Kyber512),
            ("ML-KEM-768", schemes.Kyber768),
            ("ML-KEM-1024", schemes.Kyber1024)]

# (family, model name, setting, cost model)
models = [("ADPS16", "ADPS16", "classical", ADPS16("classical")),
          ("ADPS16", "ADPS16", "quantum", ADPS16("quantum")),
          ("ChaLoy21", "ChaLoy21", "quantum", ChaLoy21())]
for fam, cls in [("Kyber", Kyber), ("MATZOV", MATZOV)]:
    models.append((fam, fam, "classical", cls("list_decoding-classical")))
    for nn in ["naive_quantum", "g", "t_count", "dw"]:
        models.append((fam, fam, "quantum:" + nn, cls("list_decoding-" + nn)))

os.makedirs("results/quantum", exist_ok=True)
with open(OUT, "w") as f:
    f.write("variant,family,setting,attack,beta,log2_operations,gain_vs_classical_bits,label,estimator_commit\n")
    for vname, params in variants:
        base = {}
        for fam, name, setting, model in models:
            res = LWE.primal_usvp(params, red_cost_model=model)
            bits = float(log(res["rop"], 2))
            if setting == "classical":
                base[fam] = bits
            # ChaLoy21 is compared with the ADPS16 classical exponent (both core-SVP style)
            ref = base.get("ADPS16" if fam == "ChaLoy21" else fam)
            gain = "%.1f" % (ref - bits) if ref is not None else ""
            f.write("%s,%s,%s,usvp,%d,%.1f,%s,sourced,%s\n"
                    % (vname, fam, setting, int(res["beta"]), bits, gain, ESTIMATOR_COMMIT))
            f.flush()
            print(vname, fam, setting, int(res["beta"]), "%.1f" % bits, gain)
print("wrote " + OUT)

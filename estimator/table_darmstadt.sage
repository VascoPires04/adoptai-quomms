import sys
sys.path.insert(0, "external/lattice-estimator")
from estimator import *

ALPHA = 0.005
# n -> (q, m used by G6K); fill in 70 from: grep Chose results/g6k_lwe_n70_a005.log
INST = {40: (1601, 89), 50: (2503, 147), 60: (3607, 198), 70: (4903, 234)}
MODELS = {"ADPS16": RC.ADPS16, "MATZOV": RC.MATZOV}

lines = []
for n, (q, mg) in INST.items():
    sigma = ALPHA * q   # G6K convention, checked against the recovered error vectors
    for xs_label, Xs in [("secret uniform", ND.UniformMod(q)),
                         ("secret = error (normal form)", ND.DiscreteGaussian(sigma))]:
        for m_label, m in [("m free", oo), ("m = G6K's", mg)]:
            if m is None:
                continue
            for mname, model in MODELS.items():
                try:
                    p = LWE.Parameters(n=n, q=q, Xs=Xs, Xe=ND.DiscreteGaussian(sigma), m=m)
                    r = LWE.primal_usvp(p, red_cost_model=model)
                    line = f"n={n} q={q} sigma={sigma:.2f} | {xs_label} | {m_label} | {mname} | {r}"
                except Exception as ex:
                    line = f"n={n} {xs_label} {m_label} {mname} | ERROR {ex}"
                print(line)
                lines.append(line)

open("results/estimates_darmstadt.txt", "w").write("\n".join(lines) + "\n")

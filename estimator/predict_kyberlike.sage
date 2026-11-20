import sys
sys.path.insert(0, "/work/external/lattice-estimator")
from estimator import *

# Kyber-like toy instances: q = 3329, secret and error CBD(3), m = n samples (as in ML-KEM).
q = 3329
print("n, model, beta, d")
for n in range(90, 221, 10):
    params = LWE.Parameters(n=n, q=q, Xs=ND.CenteredBinomial(3), Xe=ND.CenteredBinomial(3), m=n)
    for name, model in [("ADPS16", RC.ADPS16), ("MATZOV", RC.MATZOV)]:
        try:
            r = LWE.primal_usvp(params, red_cost_model=model)
            print(n, name, r["beta"], r["d"])
        except Exception as ex:
            print(n, name, "error:", ex)

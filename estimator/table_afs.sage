import sys
sys.path.insert(0, "external/lattice-estimator")
from estimator import *

# AFS-MLKEM parameter sets: (name, k, eta1), q = 7681 (Table 2 of the paper)
sets = [("AFS-MLKEM-1", 2, 5), ("AFS-MLKEM-3", 3, 4), ("AFS-MLKEM-5", 4, 3)]
models = [("MATZOV", RC.MATZOV), ("ADPS16", RC.ADPS16)]

lines = []
for name, k, eta in sets:
    p = LWE.Parameters(n=k*256, q=7681, Xs=ND.CenteredBinomial(eta), Xe=ND.CenteredBinomial(eta), m=k*256, tag=name)
    for mname, model in models:
        try:
            r = LWE.primal_usvp(p, red_cost_model=model)
            line = "%s | %s | log2_ops=%.1f | %s" % (name, mname, float(log(r["rop"], 2)), r)
        except Exception as ex:
            line = "%s | %s | ERROR %s" % (name, mname, ex)
        print(line); lines.append(line)
open("results/estimates_afs.txt", "w").write("\n".join(lines) + "\n")

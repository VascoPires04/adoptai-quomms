# Estimate the cost of every classical attack on ML-KEM-512/768/1024
# with the lattice-estimator, under five reduction cost models.
# Run from the repository root:
#   sage estimator/table_all.sage
# The CSV is written to results/estimates.csv. The estimator also prints its
# own progress to the terminal; that output is not part of the CSV.

import os, sys
sys.path.insert(0, os.path.abspath("external/lattice-estimator"))
from estimator import *

ESTIMATOR_COMMIT = "7d59f866655362ea8eab803dbc833710c2bc362a"
OUT = "results/estimates.csv"

variants = [("ML-KEM-512", schemes.Kyber512),
            ("ML-KEM-768", schemes.Kyber768),
            ("ML-KEM-1024", schemes.Kyber1024)]

models = [("MATZOV", RC.MATZOV),
          ("ADPS16", RC.ADPS16),
          ("BDGL16", RC.BDGL16),
          ("Kyber", RC.Kyber),
          ("GJ21", RC.GJ21)]

os.makedirs("results", exist_ok=True)
with open(OUT, "w") as f:
    f.write("variant,model,attack,log2_operations,label,estimator_commit\n")
    for vname, params in variants:
        for mname, model in models:
            res = LWE.estimate(params, red_cost_model=model)   # runs all attacks
            for attack, cost in res.items():
                bits = float(log(cost["rop"], 2))
                f.write("%s,%s,%s,%.1f,estimated,%s\n"
                        % (vname, mname, attack, bits, ESTIMATOR_COMMIT))
                f.flush()
print("wrote " + OUT)

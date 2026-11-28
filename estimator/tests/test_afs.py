"""Fast tests for estimator/afs_params.py (stdlib only) and the security-estimates Core-SVP run.

Run in the container from the repo root:
  bash scripts/in-docker.sh python -m pytest estimator/tests/test_afs*.py -q
Slow tests run only with AFS_SLOW=1 (they re-run security-estimates, minutes at levels 3 and 5):
  bash scripts/in-docker.sh env AFS_SLOW=1 python -m pytest estimator/tests/test_afs.py -q
Published numbers asserted: AFS-KEM 2026/1581 Table 2, p. 25 (sourced): (C, Q) = (112,102),
(179,162), (243,220); failure 2^-140, 2^-167, 2^-191; parameters k, (eta1, eta2), (du, dv).
Nothing else is asserted: the distribution behind the printed numbers is not stated in the paper.
"""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "estimator"))
import afs_params as AP  # noqa: E402

SE = os.path.join(ROOT, "external", "security-estimates")
SLOW = os.environ.get("AFS_SLOW") == "1"


def test_table2_parameters_sourced():
    # Table 2, p. 25.
    got = {n: (p["k"], p["q"], p["eta1"], p["eta2"], p["du"], p["dv"]) for n, p in AP.AFS.items()}
    assert got == {"AFS-MLKEM-1": (2, 7681, 5, 3, 11, 4),
                   "AFS-MLKEM-3": (3, 7681, 4, 2, 11, 5),
                   "AFS-MLKEM-5": (4, 7681, 3, 2, 11, 5)}


def test_table2_printed_security_and_failure_sourced():
    assert [(p["printed_c"], p["printed_q"], p["failure_log2"]) for p in AP.AFS.values()] == [
        (112, 102, -140), (179, 162, -167), (243, 220, -191)]


def test_shape():
    assert AP.lwe_shape("AFS-MLKEM-1") == (512, 7681, 512)
    assert AP.lwe_shape("AFS-MLKEM-5") == (1024, 7681, 1024)


def test_sigma():
    assert AP.sigma_cb(5) == pytest.approx(1.5811, abs=1e-4)


def test_core_svp_rows_reproduce_printed_numbers():
    # Floor of the Core-SVP bits from the stored block sizes (primal) equals Table 2's (C, Q).
    rows = {(r["scheme"], r["attack"], r["cost_model"]): r for r in AP.core_svp_rows()}
    for name, p in AP.AFS.items():
        assert int(rows[(name, "primal", "Core-SVP classical")]["log2_rop"]) == p["printed_c"]
        assert int(rows[(name, "primal", "Core-SVP quantum")]["log2_rop"]) == p["printed_q"]


def test_core_svp_rows_columns_and_count():
    rows = AP.core_svp_rows()
    assert len(rows) == 3 * 3 * 3  # schemes x cost models x (primal, dual, min_of_two)
    assert all(set(r) == set(AP.CSV_COLUMNS) for r in rows)
    assert all(r["label"] == "estimated" for r in rows)


def _run_se(name):
    """Run security-estimates (MLWE_security.py) on one AFS-MLKEM set. Returns
    {"primal": (beta, C, Q, P), "dual": (beta, C, Q, P)} parsed from the printed table rows
    ("Primal & m & beta & C & Q & P"), bits floored by the script.
    ke_ct = eta2 (Table 2, p. 25). Kyber_to_MLWE (Kyber.py line 28) refuses a parameter set whose
    ciphertext error variance eta2/2 + rounding variance is below the key error variance eta1/2.
    With ke_ct = 2 at level 1 (eta1 = 5) that guard fails, so eta2 must be the sourced value.
    The security part itself uses only n, k, eta1 and q (MLWEParameterSet(n, k, k+1, eta1, q))."""
    p = AP.AFS[name]
    code = (
        "import sys, warnings; sys.dont_write_bytecode = True; warnings.filterwarnings('ignore');"
        "sys.path.insert(0, %r);"
        "from Kyber import *;"
        "ps = KyberParameterSet(256, %d, %d, %d, %d, %d, 2**%d, 2**%d, ke_ct=%d);"
        "MLWE_summarize_attacks(Kyber_to_MLWE(ps))"
    ) % (SE, p["k"], p["eta1"], p["eta1"], p["q"], p["q"], p["du"], p["dv"], p["eta2"])
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    res = {}
    for line in out.splitlines():
        parts = [x.strip() for x in line.split("&")]
        if parts[0] in ("Primal", "Dual") and len(parts) == 6:
            res[parts[0].lower()] = tuple(int(x) for x in parts[2:])
            res[parts[0].lower() + "_m"] = int(parts[1])
    assert {"primal", "dual"} <= set(res), out[-500:]
    return res


@pytest.mark.skipif(not SLOW, reason="slow (minutes); set AFS_SLOW=1")
@pytest.mark.parametrize("name", list(AP.AFS))
def test_security_estimates_matches_stored_beta_and_bits(name):
    """Confirms the CORE_SVP_BETA constants (primal, dual) and the printed Table 2 C, Q (primal)."""
    r = _run_se(name)
    bp, bd = AP.CORE_SVP_BETA[name]
    assert r["primal"][0] == bp and r["dual"][0] == bd
    assert r["primal"][1:3] == (AP.AFS[name]["printed_c"], AP.AFS[name]["printed_q"])
    # The script chooses m up to 256 (k+1) samples (Thm 7.3 shape); print it for the meta record.
    k = AP.AFS[name]["k"]
    assert 0 < r["primal_m"] <= 256 * (k + 1) and 0 < r["dual_m"] <= 256 * (k + 1)
    print(f"{name}: primal m={r['primal_m']}, dual m={r['dual_m']}")


def test_smoke_generated_parameter_objects():
    # Needs Sage; skipped where sage is not on PATH. Builds the objects of afs_lattice.sage, no estimate.
    import shutil
    if shutil.which("sage") is None:
        pytest.skip("sage not available")
    r = subprocess.run(["sage", "estimator/afs_lattice.sage"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr[-500:]
    assert r.stdout == ""  # without AFS_SLOW=1 no CSV
    lines = [l for l in r.stderr.splitlines() if l.startswith("# AFS-MLKEM")]
    assert len(lines) == 6
    assert "n=512, q=7681" in lines[0] and "m=512" in lines[0] and "σ=1.58" in lines[0]
    assert "σ=2.24" in lines[1]  # composite B_{2 eta1}: variance 5


def test_noise_label_assumed_everywhere():
    # AFS does not state its noise model for Table 2; B_eta1 is inferred because it reproduces
    # Table 2 (p. 25). So noise_label is "assumed" on every row, as in results/maul_security.csv.
    assert {r["noise_label"] for r in AP.core_svp_rows()} == {"assumed"}
    src = open(os.path.join(ROOT, "estimator", "afs_lattice.sage"), encoding="utf-8").read()
    assert 'noise_label="assumed"' in src and '"sourced" if nrole' not in src
    assert "variance %g" in src  # short variance text, not a Sage RealNumber

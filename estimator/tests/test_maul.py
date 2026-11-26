"""Tests for estimator/maul_params.py and estimator/maul_lattice.sage.

Run in the container from the repo root:
  scripts/in-docker.sh python -m pytest -q estimator/tests     # fast tests + Maul512 (about 90 s)
Slow tests (Maul768, Maul1024 through Maul.py, minutes each) run only if MAUL_SLOW=1.
in-docker.sh does not pass env vars, so run them with: scripts/in-docker.sh env MAUL_SLOW=1 python -m pytest -q estimator/tests
Published numbers reproduced: DAKE Table 5 (eprint 2025/1755, p. 20): bikz 337 / 557 / 766.
"""
import csv, io, os, subprocess, sys
from math import sqrt, log2

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "estimator"))
import maul_params as MP  # noqa: E402

DAKE_T5 = os.path.join(ROOT, "external", "dake_estimator", "size_security_scripts", "Table_5")
SLOW = os.environ.get("MAUL_SLOW") == "1"


def test_sigma_mapping_is_one_for_b4():
    # Sec. 5.4 Heuristics 2-3: sigma = sigma_1 / sqrt(2); B4 has sigma_1 = sqrt(2), so sigma = 1.
    assert MP.sigma1(4) == pytest.approx(sqrt(2))
    assert MP.sigma_mlwe(4) == pytest.approx(1.0)


def test_harmonic_identity():
    # 1/sigma^2 = 1/sigma_1^2 + n sigma_1^2 / sigma_2^2 with sigma_2 = sqrt(n) sigma_1^2 = 2/sigma_1^2.
    s1, n = MP.sigma1(4), MP.N
    s2 = sqrt(n) * s1 ** 2
    assert 1 / s1 ** 2 + n * s1 ** 2 / s2 ** 2 == pytest.approx(2 / s1 ** 2)


def test_table5_sizes_sourced():
    # Table 5, p. 20: |pk| + |ct| = 1722 / 2680 / 3547 bytes.
    tot = {k: v["pk"] + v["ct"] for k, v in MP.MAUL.items()}
    assert tot == {"Maul512": 1722, "Maul768": 2680, "Maul1024": 3547}


def test_shape():
    assert MP.mlwe_shape("Maul512") == (512, 7681, 768)
    assert MP.mlwe_shape("Maul1024") == (1024, 9473, 1280)


def _maul_py(name, k, q, rqc, rq2):
    # Run in a subprocess: Maul.py imports modules named like the security-estimates ones.
    code = (
        "import sys, warnings; sys.dont_write_bytecode = True; warnings.filterwarnings('ignore');"
        "sys.path.insert(0, %r);"
        "from Maul import *;"
        "ps = MaulParameterSet(256, %d, 4, 4, %d, %d, %d, %d);"
        "print('RESULT', MLWE_summarize_attacks(Maul_to_MLWE(ps)))"
    ) % (DAKE_T5, k, q, q, rqc, rq2)
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    line = [l for l in out.splitlines() if l.startswith("RESULT")][0]
    return eval(line[len("RESULT"):])  # summarize returns the Dual row: (bikz, classical, quantum, paranoid)


def test_maul512_reproduces_table5_bikz_337():
    # Table 5: bikz 337. Maul.py prints the dual last; summarize returns (bikz, c, q, p) of the dual.
    bikz, c, q, p = _maul_py("Maul512", 2, 7681, 2 ** 10, 2 ** 4)
    assert bikz == 337
    assert (c, q, p) == (98, 89, 69)  # floor of 0.292, 0.265, 0.2075 times 337


@pytest.mark.skipif(not SLOW, reason="slow (minutes); set MAUL_SLOW=1")
@pytest.mark.parametrize("name,k,q,rqc,rq2,bikz", [
    ("Maul768", 3, 7681, 2 ** 11, 2 ** 6, 557),
    ("Maul1024", 4, 9473, 2 ** 12, 2 ** 5, 766),
])
def test_maul_slow_levels(name, k, q, rqc, rq2, bikz):
    assert _maul_py(name, k, q, rqc, rq2)[0] == bikz


def test_lattice_estimator_maul512_close_to_core_svp():
    # Mapped instance (sigma = 1, n = 512, q = 7681) in lattice-estimator 7d59f86, ADPS16 classical.
    # Expected beta near Table 5's 337 (observed 339: different uSVP model and sample choice).
    code = (
        "import sys; sys.path.insert(0, 'external/lattice-estimator'); sys.path.insert(0, 'estimator')\n"
        "from estimator import *\n"
        "import maul_params as MP\n"
        "n, q, m = MP.mlwe_shape('Maul512')\n"
        "nd = ND.DiscreteGaussian(float(MP.sigma_mlwe(4)))\n"
        "r = LWE.primal_usvp(LWE.Parameters(n=n, q=q, Xs=nd, Xe=nd, m=m), red_cost_model=RC.ADPS16)\n"
        "print('BETA', int(r['beta']), float(log(r['rop'], 2)))\n"
    )
    tmp = os.path.join(ROOT, "estimator", "tests", "_tmp_probe.sage")
    open(tmp, "w").write(code)
    try:
        out = subprocess.run(["sage", tmp], capture_output=True, text=True, cwd=ROOT).stdout
    finally:
        os.remove(tmp)
    _, beta, bits = [l for l in out.splitlines() if l.startswith("BETA")][0].split()
    assert abs(int(beta) - 337) <= 5
    assert float(bits) == pytest.approx(0.292 * int(beta), abs=0.1)  # ADPS16 classical is 0.292 beta


# ---- primal + dual rows of maul_lattice.sage (lattice-estimator 7d59f86) ----------------

def _sage(code, tag):
    tmp = os.path.join(ROOT, "estimator", "tests", "_tmp_%s.sage" % tag)
    open(tmp, "w").write(code)
    try:
        return subprocess.run(["sage", tmp], capture_output=True, text=True, cwd=ROOT).stdout
    finally:
        for f in (tmp, tmp + ".py"):
            if os.path.exists(f):
                os.remove(f)


@pytest.fixture(scope="module")
def maul_rows():
    out = subprocess.run(["sage", "estimator/maul_lattice.sage"], capture_output=True, text=True,
                         cwd=ROOT, check=True).stdout
    return list(csv.DictReader(io.StringIO(out)))


T5 = {"Maul512": 337, "Maul768": 557, "Maul1024": 766}


def test_default_is_min_of_primal_and_dual(maul_rows):
    # Rule for every scheme: default_min = argmin over {primal_usvp, dual} of log2_rop, per cost model.
    by = {}
    for r in maul_rows:
        by.setdefault((r["scheme"], r["cost_model"]), {})[r["attack"]] = r
    assert len(by) == 3 * 6
    for key, d in by.items():
        p, du, df = d["primal_usvp"], d["dual"], d["default_min"]
        best = "primal_usvp" if float(p["log2_rop"]) <= float(du["log2_rop"]) else "dual"
        assert df["attack_min"] == best, key
        assert df["log2_rop"] == d[best]["log2_rop"] and df["beta"] == d[best]["beta"], key


def test_primal_beta_near_table5(maul_rows):
    # Table 5 bikz is the Core-SVP dual block size; the primal differs by 2 to 3 in Maul.py itself
    # (339 / 561 / 773) and by up to 5 here (339 / 560 / 771). Tolerance 6 covers both.
    for r in maul_rows:
        if r["attack"] == "primal_usvp" and r["cost_model"] == "ADPS16":
            assert abs(int(r["beta"]) - T5[r["scheme"]]) <= 6, r["scheme"]


def test_dual_beta_vs_table5_regression_bound(maul_rows):
    # lattice-estimator LWE.dual minimises total rop with sieve repetitions and its own sample
    # choice, so its beta is NOT the Core-SVP dual beta. Observed gap to Table 5: +17 / +23 / +30
    # (354 / 580 / 796). Bound: never below Table 5 and at most 35 above. This is a regression
    # bound, not agreement; the gap itself is a result to report.
    for r in maul_rows:
        if r["attack"] == "dual" and r["cost_model"] == "ADPS16":
            gap = int(r["beta"]) - T5[r["scheme"]]
            assert 0 <= gap <= 35, (r["scheme"], gap)


def test_noise_shape_irrelevant():
    # Primal and dual read only stddev (see NOISE comment in maul_lattice.sage), so a
    # centered binomial eta = 2 (variance 1) equals DiscreteGaussian(1). Checked on Maul512, 2 models.
    code = (
        "import sys; sys.path.insert(0, 'external/lattice-estimator')\n"
        "from estimator import *\n"
        "for nd in (ND.DiscreteGaussian(1.0), ND.CenteredBinomial(2)):\n"
        "    for model in (RC.ADPS16, RC.MATZOV):\n"
        "        P = LWE.Parameters(n=512, q=7681, Xs=nd, Xe=nd, m=768)\n"
        "        a = LWE.primal_usvp(P, red_cost_model=model); b = LWE.dual(P, red_cost_model=model)\n"
        "        print('S', a['beta'], round(float(log(a['rop'], 2)), 3), b['beta'], round(float(log(b['rop'], 2)), 3))\n"
    )
    lines = [l for l in _sage(code, "shape").splitlines() if l.startswith("S ")]
    assert len(lines) == 4
    assert lines[:2] == lines[2:]

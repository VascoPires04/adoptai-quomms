"""Tests for estimator/maul_params.py and estimator/maul_lattice.sage.

Run in the container from the repo root:
  scripts/in-docker.sh python -m pytest -q estimator/tests     # fast tests only (seconds)
Slow tests run only if MAUL_SLOW=1: Maul.py Maul512/768/1024, the full maul_lattice.sage
fixture (about 19.5 min) and every test using it.
in-docker.sh does not pass env vars, so run them with: scripts/in-docker.sh env MAUL_SLOW=1 python -m pytest -q estimator/tests
Published numbers reproduced: DAKE Table 5 (eprint 2025/1755, p. 20): bikz 337 / 557 / 766.
"""
import csv, io, os, shutil, subprocess, sys
from math import sqrt, log2

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "estimator"))
import maul_params as MP  # noqa: E402

DAKE_T5 = os.path.join(ROOT, "external", "dake_estimator", "size_security_scripts", "Table_5")
SLOW = os.environ.get("MAUL_SLOW") == "1"
NEEDS_SAGE = pytest.mark.skipif(shutil.which("sage") is None, reason="needs SageMath (run in the Docker image)")
SLOWMARK = pytest.mark.skipif(not SLOW, reason="slow (full maul_lattice.sage, about 19.5 min); set MAUL_SLOW=1")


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


def _maul_py_full(name, k, q, rqc, rq2):
    """Rows Maul.py prints: 'Primal & m & beta & classical & quantum & paranoid' (and 'Dual & ...').
    Format from MLWE_security.MLWE_summarize_attacks, lines 105 and 114. Returns
    {"primal": (beta, classical, quantum, paranoid), "dual": (...)}."""
    code = (
        "import sys, warnings; sys.dont_write_bytecode = True; warnings.filterwarnings('ignore');"
        "sys.path.insert(0, %r);"
        "from Maul import *;"
        "ps = MaulParameterSet(256, %d, 4, 4, %d, %d, %d, %d);"
        "MLWE_summarize_attacks(Maul_to_MLWE(ps))"
    ) % (DAKE_T5, k, q, q, rqc, rq2)
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    res = {}
    for l in out.splitlines():
        f = [x.strip() for x in l.split("&")]
        if f[0] in ("Primal", "Dual") and len(f) == 6:
            res[f[0].lower()] = (int(f[2]), int(f[3]), int(f[4]), int(f[5]))
    assert set(res) == {"primal", "dual"}, out
    return res


def _maul_py_all(name, k, q, rqc, rq2):
    """Block sizes of both attacks, parsed from the rows Maul.py prints: 'Primal & m & beta & ...'."""
    return {a: v[0] for a, v in _maul_py_full(name, k, q, rqc, rq2).items()}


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


@pytest.mark.skipif(not SLOW, reason="slow (about 80 s); set MAUL_SLOW=1")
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


@pytest.mark.skipif(not SLOW, reason="slow (minutes); set MAUL_SLOW=1")
@pytest.mark.parametrize("name,k,q,rqc,rq2,primal,dual", [
    ("Maul512", 2, 7681, 2 ** 10, 2 ** 4, 339, 337),
    ("Maul768", 3, 7681, 2 ** 11, 2 ** 6, 561, 557),
    ("Maul1024", 4, 9473, 2 ** 12, 2 ** 5, 773, 766),
])
def test_maul_py_primal_and_dual_beta(name, k, q, rqc, rq2, primal, dual):
    # Maul.py prints primal then dual (see _maul_py); the constants in maul_params must match both.
    assert MP.CORE_SVP_BETA[name] == (primal, dual)
    out = _maul_py_all(name, k, q, rqc, rq2)
    assert out["primal"] == primal and out["dual"] == dual


@pytest.mark.skipif(not SLOW, reason="slow (minutes); set MAUL_SLOW=1")
@pytest.mark.parametrize("name,k,q,rqc,rq2", [
    ("Maul512", 2, 7681, 2 ** 10, 2 ** 4),
    ("Maul768", 3, 7681, 2 ** 11, 2 ** 6),
    ("Maul1024", 4, 9473, 2 ** 12, 2 ** 5),
])
def test_maul_py_core_svp_bits_match_core_svp_rows(name, k, q, rqc, rq2):
    # Bits Maul.py prints (classical, quantum, paranoid; primal and dual) against core_svp_rows().
    out = _maul_py_full(name, k, q, rqc, rq2)
    rows = {(r["attack"], r["cost_model"]): r for r in MP.core_svp_rows() if r["scheme"] == name}
    for attack in ("primal", "dual"):
        beta, c, qu, p = out[attack]
        for cm, bits in (("Core-SVP classical", c), ("Core-SVP quantum", qu), ("Core-SVP paranoid", p)):
            r = rows[(attack, cm)]
            assert (int(r["beta"]), int(r["log2_rop"])) == (beta, bits), (name, attack, cm)


@pytest.mark.skipif(not SLOW, reason="slow; set MAUL_SLOW=1")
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


def _fast_usvp_dual():
    code = (
        "import sys; sys.path.insert(0, 'external/lattice-estimator')\n"
        "from estimator import *\n"
        "nd = ND.DiscreteGaussian(1.0)\n"
        "P = LWE.Parameters(n=512, q=7681, Xs=nd, Xe=nd, m=768)\n"
        "u = LWE.primal_usvp(P, red_cost_model=RC.ADPS16); d = LWE.dual(P, red_cost_model=RC.ADPS16)\n"
        "print('U', u['beta'], float(log(u['rop'], 2)))\n"
        "print('D', d['beta'], float(log(d['rop'], 2)))\n"
    )
    out = _sage(code, "fast")
    got = {}
    for l in out.splitlines():
        if l[:2] in ("U ", "D "):
            _, b, bits = l.split()
            got[l[0]] = (int(b), float(bits))
    return got


@NEEDS_SAGE
def test_fast_maul512_usvp_dual_adps16():
    # Maul512 mapped instance, ADPS16 classical, lattice-estimator 7d59f86 only (seconds).
    # Known values: usvp beta 339, 99.0 bits; dual beta 354, 103.4 bits.
    # Tolerance: beta +-2 (deterministic, covers minor Sage version drift); bits +-0.6
    # (bits = 0.292 beta plus a small log term, so beta +-2 moves bits by about 0.6 at most).
    # The +-2 on beta is a regression tolerance, not a sourced bound.
    got = _fast_usvp_dual()
    assert abs(got["U"][0] - 339) <= 2 and abs(got["U"][1] - 99.0) <= 0.6
    assert abs(got["D"][0] - 354) <= 2 and abs(got["D"][1] - 103.4) <= 0.6


T5 = {"Maul512": 337, "Maul768": 557, "Maul1024": 766}


ATTACKS = ["arora-gb", "bkw", "usvp", "bdd", "bdd_hybrid", "bdd_mitm_hybrid", "dual", "dual_hybrid"]
DEFAULT_NOISE = "assumed_default"


def _by_key(rows, noise_role=DEFAULT_NOISE):
    by = {}
    for r in rows:
        if r["noise_role"] == noise_role:
            by.setdefault((r["scheme"], r["cost_model"]), {})[r["attack"]] = r
    return by


def _val(r):
    return float(r["log2_rop"]) if r["log2_rop"] not in ("", "inf") else float("inf")


@SLOWMARK
def test_attack_set_matches_estimates_csv(maul_rows):
    # Same attack set as the ML-KEM rows of results/estimates.csv (made by table_all.sage).
    seen = {r["attack"] for r in maul_rows} - {"default_min"}
    assert seen == set(ATTACKS)
    ref = {r["attack"] for r in csv.DictReader(open(os.path.join(ROOT, "results", "estimates.csv")))
           if r["model"] == "ADPS16"}
    assert ref == set(ATTACKS)


@SLOWMARK
def test_default_is_min_over_all_attacks(maul_rows):
    # Rule for every scheme: default_min = argmin over the whole set of log2_rop, per cost model and noise.
    for role in ("assumed_default", "assumed_alt"):
        by = _by_key(maul_rows, role)
        assert len(by) == 3 * 6
        for key, d in by.items():
            best = min(ATTACKS, key=lambda a: _val(d[a]))
            df = d["default_min"]
            assert _val(df) == _val(d[best]), key
            assert _val(d[df["attack_min"]]) == _val(df), key
            assert df["beta"] == d[df["attack_min"]]["beta"], key
            assert df["usvp_bits"] == d["usvp"]["log2_rop"] != "", key


@SLOWMARK
def test_dual_hybrid_present_and_no_silent_drop(maul_rows):
    # dual_hybrid must run for every scheme, model, noise; any failure shows up as an error text.
    for r in maul_rows:
        if r["attack"] == "dual_hybrid":
            assert r["log2_rop"] != "" or r["error"], (r["scheme"], r["cost_model"])
    adps = _by_key(maul_rows)
    for name in T5:
        d = adps[(name, "ADPS16")]
        assert _val(d["dual_hybrid"]) <= _val(d["dual"]), name  # hybrid never worse than plain dual


@SLOWMARK
def test_primal_beta_near_table5(maul_rows):
    # Table 5 bikz is the Core-SVP dual block size; the primal differs by 2 to 3 in Maul.py itself
    # (339 / 561 / 773) and by up to 5 here (339 / 560 / 771). Tolerance 6 covers both.
    for r in maul_rows:
        if r["attack"] == "usvp" and r["cost_model"] == "ADPS16":
            assert abs(int(r["beta"]) - T5[r["scheme"]]) <= 6, r["scheme"]


@SLOWMARK
def test_dual_beta_vs_table5_regression_bound(maul_rows):
    # lattice-estimator LWE.dual minimises total rop with sieve repetitions and its own sample
    # choice, so its beta is NOT the Core-SVP dual beta. Observed gap to Table 5: +17 / +23 / +30
    # (354 / 580 / 796). Bound: never below Table 5 and at most 35 above. This is a regression
    # bound, not agreement; the gap itself is a result to report (known issue 25).
    for r in maul_rows:
        if r["attack"] == "dual" and r["cost_model"] == "ADPS16" and r["noise_role"] == DEFAULT_NOISE:
            gap = int(r["beta"]) - T5[r["scheme"]]
            assert 0 <= gap <= 35, (r["scheme"], gap)


@SLOWMARK
def test_columns_and_tool_separation(maul_rows):
    # Schema: both blocks use CSV_COLUMNS; tools never share a cost_model value.
    assert list(maul_rows[0]) == MP.CSV_COLUMNS
    core = MP.core_svp_rows()
    assert list(core[0]) == MP.CSV_COLUMNS
    assert {r["tool"] for r in core} == {"dake_estimator Maul.py"}
    assert {r["tool"] for r in maul_rows} == {"lattice-estimator"}
    assert not {r["cost_model"] for r in core} & {r["cost_model"] for r in maul_rows}


def test_core_svp_constants_match_table5():
    # Table 5 bikz = Core-SVP dual beta (sourced, p. 20); Maul512 classical 98 bits (floor of 0.2925 * 337).
    core = MP.core_svp_rows()
    dual = {r["scheme"]: int(r["beta"]) for r in core
            if r["attack"] == "dual" and r["cost_model"] == "Core-SVP classical"}
    assert dual == {k: v["bikz"] for k, v in MP.MAUL.items()}
    primal = {r["scheme"]: int(r["beta"]) for r in core
              if r["attack"] == "primal" and r["cost_model"] == "Core-SVP classical"}
    assert primal == {"Maul512": 339, "Maul768": 561, "Maul1024": 773}
    r = [r for r in core if r["scheme"] == "Maul512" and r["attack"] == "dual"
         and r["cost_model"] == "Core-SVP classical"][0]
    assert (r["log2_rop"],) == (98,)


@NEEDS_SAGE
def test_noise_shape_irrelevant_for_primal_and_dual():
    # Primal and plain dual read only stddev (lwe_primal.py:98, lwe_dual.py:84), so a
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


def test_core_svp_block_schema_fast():
    # Fast schema check (no sage): Core-SVP rows use CSV_COLUMNS, including the notes column.
    core = MP.core_svp_rows()
    assert list(core[0]) == MP.CSV_COLUMNS and "notes" in MP.CSV_COLUMNS
    assert {r["tool"] for r in core} == {"dake_estimator Maul.py"}


def test_kyber_model_excluded_and_noted():
    # Known issue 23: no Kyber cost model in the Maul block; the note travels in the notes column.
    src = open(os.path.join(ROOT, "estimator", "maul_lattice.sage")).read()
    assert "RC.Kyber" not in src.replace("# The Kyber cost model (RC.Kyber)", "")
    assert "known issue 23" in MP.KYBER_COST_MODEL_NOTE.lower() or "issue 23" in MP.KYBER_COST_MODEL_NOTE
    assert "notes=MP.KYBER_COST_MODEL_NOTE" in src


def test_tie_break_core_svp_maul512_quantum_names_dual():
    # primal 339 and dual 337 both give 89 quantum bits; the smaller beta (dual) must win.
    rows = [r for r in MP.core_svp_rows() if r["scheme"] == "Maul512"
            and r["cost_model"] == "Core-SVP quantum"]
    by = {r["attack"]: r for r in rows}
    assert by["primal"]["log2_rop"] == by["dual"]["log2_rop"] == 89
    assert by["min_of_two"]["attack_min"] == "dual" and by["min_of_two"]["beta"] == 337


def test_argmin_attack_ties_ignore_dict_order():
    order = MP.ATTACK_ORDER
    a = {"dual": (100.0, 300), "usvp": (100.0, 300)}
    b = {"usvp": (100.0, 300), "dual": (100.0, 300)}
    assert MP.argmin_attack(a, order) == MP.argmin_attack(b, order) == "usvp"  # order breaks full ties
    assert MP.argmin_attack({"usvp": (100.0, 340), "dual": (100.0, 339)}, order) == "dual"  # beta first
    assert MP.argmin_attack({"usvp": (100.0, ""), "dual": (100.0, 400)}, order) == "dual"  # empty beta last
    src = open(os.path.join(ROOT, "estimator", "maul_lattice.sage"), encoding="utf-8").read()
    assert "MP.argmin_attack" in src and "min(ok" not in src


def test_mode_strings():
    q = "Core-SVP 0.265\u00b7\u03b2, logical cost, asymptotic, QRAM access at unit cost, no error correction, not physical cost"
    assert MP.MODE_QUANTUM == MP.LE_MODE_QUANTUM == q  # lattice-estimator block (raw Sage file)
    tail = "logical cost, asymptotic, QRAM access at unit cost, no error correction, not physical cost"
    modes = {r["cost_model"]: r["cost_model_mode"] for r in MP.core_svp_rows()}
    assert modes["Core-SVP classical"] == "Core-SVP log2 sqrt(3/2) \u2248 0.2925\u00b7\u03b2, classical, asymptotic"
    assert modes["Core-SVP quantum"] == "Core-SVP log2 sqrt(13/9) \u2248 0.2653\u00b7\u03b2, " + tail
    assert modes["Core-SVP paranoid"] == "Core-SVP log2 sqrt(4/3) \u2248 0.2075\u00b7\u03b2, paranoid, lower bound, not an attack"
    # The two blocks cannot share a mode text, and the Core-SVP texts match the constants used.
    assert not {MP.LE_MODE_CLASSICAL, MP.LE_MODE_QUANTUM} & set(modes.values())
    for name, ratio, _ in MP.CORE_SVP_MODELS:
        assert abs(log2(sqrt(ratio)) - {"Core-SVP classical": 0.2925, "Core-SVP quantum": 0.2653,
                                          "Core-SVP paranoid": 0.2075}[name]) < 5e-5
    assert "0.292" in MP.MODE_CLASSICAL and "0.2075" in MP.MODE_PARANOID
    for s in (MP.MODE_CLASSICAL, MP.MODE_PARANOID, MP.MODE_QUANTUM):
        assert "QRAM free" not in s
    src = open(os.path.join(ROOT, "estimator", "maul_lattice.sage"), encoding="utf-8").read()
    assert "QRAM free" not in src and "MP.MODE_QUANTUM" in src


def test_dake_commit_full_and_failure_columns():
    assert MP.DAKE_ESTIMATOR_COMMIT == "883bf0f0ae7a227d9ed3cd7dd3574411077d1ce1"
    assert {r["tool_commit"] for r in MP.core_svp_rows()} == {MP.DAKE_ESTIMATOR_COMMIT}
    assert [MP.MAUL[n]["failure_log2"] for n in MP.MAUL] == [-150, -196, -257]
    src = open(os.path.join(ROOT, "estimator", "maul_lattice.sage"), encoding="utf-8").read()
    assert "failure_log2=p[" in src and "MP.INSTANCE_TEXT" in src

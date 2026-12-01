"""Fast tests for estimator/frodo_params.py (stdlib only), plus slow tests behind FRODO_SLOW=1.

Run in the container from the repo root:
  bash scripts/in-docker.sh python -m pytest -q estimator/tests/test_frodo*.py
Slow tests (phase 2, minutes; they run security-estimates and the authors' scripts):
  bash scripts/in-docker.sh env FRODO_SLOW=1 python -m pytest -q -s estimator/tests/test_frodo.py
The authors' wrapper test also needs FRODO_LE_DIR and `sage` (see estimator/frodo_authors.sage;
needs a plain `docker run` with a mount, so it is skipped inside in-docker.sh).
Published numbers: FrodoKEM (Glabush et al., 2025-10-07) Tables 1, 3, 4, 6 (docs/context/frodo-sourced.md).
"""
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "estimator"))
import frodo_params as FP  # noqa: E402

SE = os.path.join(ROOT, "external", "security-estimates")
SLOW = os.environ.get("FRODO_SLOW") == "1"
NAMES = list(FP.FRODO)


def test_table1_table3_table4_sourced():
    got = {n: (p["level"], p["n"], p["q"], p["nbar"], p["sigma"], p["failure_log2"])
           for n, p in FP.FRODO.items()}
    assert got == {"FrodoKEM-640": ("1", 640, 2 ** 15, 8, 2.8, -138.7),
                   "FrodoKEM-976": ("3", 976, 2 ** 16, 8, 2.3, -199.6),
                   "FrodoKEM-1344": ("5", 1344, 2 ** 16, 8, 1.4, -252.5)}


def test_shape_m_is_n_plus_8():
    assert FP.lwe_shape("FrodoKEM-640") == (640, 32768, 648)
    assert FP.lwe_shape("FrodoKEM-976") == (976, 65536, 984)
    assert FP.lwe_shape("FrodoKEM-1344") == (1344, 65536, 1352)


def test_table6_has_36_cells_and_spot_values():
    assert len(FP.TABLE6) == 36
    assert FP.TABLE6[("FrodoKEM-640", "c_lsf", "usvp")] == 138.5
    assert FP.TABLE6[("FrodoKEM-976", "c_lsf", "usvp")] == 199.8
    assert FP.TABLE6[("FrodoKEM-1344", "c_lsf", "usvp")] == 261.8
    assert FP.TABLE6[("FrodoKEM-640", "q_grover", "usvp")] == 126.5
    assert FP.TABLE6[("FrodoKEM-976", "q_grover", "usvp")] == 182.2
    assert FP.TABLE6[("FrodoKEM-1344", "q_grover", "usvp")] == 238.5
    assert FP.TABLE6[("FrodoKEM-1344", "q_rw", "dual_fft")] == 227.6
    assert FP.TABLE6[("FrodoKEM-1344", "c_lsf", "dual_fft")] == 254.8


def test_table6_consistent_with_table4():
    # Table 4 (p.20) IND-CPA C = floor(min over Table 6 C-LSF - 4); Q = same for Q-RW (sourced 119/173/223).
    for name, c, q in (("FrodoKEM-640", 134, 119), ("FrodoKEM-976", 195, 173), ("FrodoKEM-1344", 250, 223)):
        mc = min(FP.TABLE6[(name, "c_lsf", a)] for a in FP.TABLE6_ATTACKS)
        mq = min(FP.TABLE6[(name, "q_rw", a)] for a in FP.TABLE6_ATTACKS)
        assert int(mc - 4) == c and int(mq - 4) == q


def test_columns_shared_with_maul_afs():
    import afs_params as AP
    assert FP.CSV_COLUMNS == AP.CSV_COLUMNS and FP.MERGED_COLUMNS == AP.MERGED_COLUMNS
    assert FP.MERGED_COLUMNS.index("failure_label") == FP.MERGED_COLUMNS.index("failure_source") + 1
    assert FP.argmin_attack({"usvp": (100, 400), "bdd": (100, 390)}, FP.ATTACK_ORDER) == "bdd"


def test_core_svp_unset_raises(monkeypatch):
    monkeypatch.setattr(FP, "CORE_SVP_BETA", None)
    with pytest.raises(RuntimeError, match="Evidence insufficient"):
        FP.core_svp_rows()


def test_core_svp_filled_from_security_estimates():
    # Filled 2026-12-01 from the slow test on code 47b9ec0 (security-estimates 75c2694).
    assert FP.CORE_SVP_BETA == {"FrodoKEM-640": (486, 483), "FrodoKEM-976": (707, 703),
                                "FrodoKEM-1344": (931, 925)}
    assert FP.CORE_TOOL == "security-estimates MLWE_security.py"
    assert FP.CORE_TOOL_COMMIT == FP.SECURITY_ESTIMATES_COMMIT
    rows = {(r["scheme"], r["cost_model"], r["attack"]): r for r in FP.core_svp_rows()}
    # floor(0.2925 beta), floor(0.2653 beta) with the exact constants (maul_params.core_bits)
    assert [rows[(n, "Core-SVP classical", "primal")]["log2_rop"] for n in FP.FRODO] == [142, 206, 272]
    assert [rows[(n, "Core-SVP classical", "min_of_two")]["log2_rop"] for n in FP.FRODO] == [141, 205, 270]
    assert [rows[(n, "Core-SVP quantum", "min_of_two")]["log2_rop"] for n in FP.FRODO] == [128, 186, 245]


def _set_core(monkeypatch):
    monkeypatch.setattr(FP, "CORE_SVP_BETA", {"FrodoKEM-640": (400, 405), "FrodoKEM-976": (600, 590),
                                              "FrodoKEM-1344": (800, 810)})
    monkeypatch.setattr(FP, "CORE_TOOL", "test tool")
    monkeypatch.setattr(FP, "CORE_TOOL_COMMIT", "abc")


def test_core_rows_shape_like_afs(monkeypatch):
    _set_core(monkeypatch)
    import afs_params as AP
    rows = FP.core_svp_rows()
    assert len(rows) == 3 * 3 * 3
    assert all(set(r) == set(FP.CSV_COLUMNS) for r in rows)
    assert {r["label"] for r in rows} == {"estimated"} and {r["role"] for r in rows} == {"core_svp"}
    assert {r["noise_label"] for r in rows} == {"assumed"} and {r["noise_role"] for r in rows} == {""}
    assert {r["cost_model"] for r in rows} == {"Core-SVP classical", "Core-SVP quantum", "Core-SVP paranoid"}
    assert {r["attack"] for r in rows} == {"primal", "dual", "min_of_two"}
    assert set(AP.core_svp_rows()[0]) == set(rows[0])
    r = next(x for x in rows if x["scheme"] == "FrodoKEM-640" and x["attack"] == "min_of_two"
             and x["cost_model"] == "Core-SVP classical")
    assert r["attack_min"] == "primal" and r["log2_rop"] == FP.core_bits(3 / 2.0, 400)  # floored
    assert r["m_max"] == 648 and r["failure_log2"] == -138.7


def test_q_rw_never_in_quantum_column(monkeypatch):
    _set_core(monkeypatch)
    for r in FP.core_svp_rows():
        assert "Q-RW" not in r["cost_model"] and "0.257" not in r["cost_model_mode"]
    # the quantum column uses the 0.265 (Grover) exponent, as for the other schemes
    q = [r for r in FP.core_svp_rows() if r["cost_model"] == "Core-SVP quantum"]
    assert q and all("0.2653" in r["cost_model_mode"] for r in q)


def test_noise_text_assumed():
    assert FP.NOISE_LABEL == "assumed"
    assert "approximated by its sigma" in FP.NOISE_TEXT
    assert "n + 8" in FP.INSTANCE_TEXT


def test_sage_dry_run_prints_three_parameter_objects():
    if shutil.which("sage") is None:
        pytest.skip("sage not available")
    env = {k: v for k, v in os.environ.items() if k != "FRODO_SLOW"}
    r = subprocess.run(["sage", "estimator/frodo_lattice.sage"], capture_output=True, text=True,
                       cwd=ROOT, env=env)
    assert r.returncode == 0, r.stderr[-500:]
    assert r.stdout == ""
    lines = [l for l in r.stderr.splitlines() if l.startswith("# FrodoKEM")]
    assert len(lines) == 3
    assert "n=640, q=32768" in lines[0] and "m=648" in lines[0] and "σ=2.80" in lines[0]
    assert "n=976, q=65536" in lines[1] and "m=984" in lines[1] and "σ=2.30" in lines[1]
    assert "n=1344, q=65536" in lines[2] and "m=1352" in lines[2] and "σ=1.40" in lines[2]


def test_authors_wrapper_dry_run_does_not_estimate():
    if shutil.which("sage") is None:
        pytest.skip("sage not available")
    env = {k: v for k, v in os.environ.items() if k != "FRODO_SLOW"}
    r = subprocess.run(["sage", "estimator/frodo_authors.sage"], capture_output=True, text=True,
                       cwd=ROOT, env=env)
    assert r.returncode == 0, r.stderr[-500:]
    assert r.stdout == "" and "no estimate run" in r.stderr


# ---------------------------------------------------------------- slow tests (phase 2)
def _run_se(name):
    """security-estimates (MLWE_security.py) on the Frodo ciphertext instance: dimension n, up to
    n + 8 samples, Gaussian sigma. Returns {"primal": {model: (m, beta, bits)}, "dual": {...}} for
    models classical, quantum, plausible (floored bits as the script prints them)."""
    p = FP.FRODO[name]
    n, q, m = FP.lwe_shape(name)
    script = ("import sys, warnings\nsys.dont_write_bytecode = True\nwarnings.filterwarnings('ignore')\n"
              "sys.path.insert(0, %r)\nfrom MLWE_security import *\n"
              "for an, f in (('primal', LWE_primal_cost), ('dual', LWE_dual_cost)):\n"
              "    for mn, svp in (('classical', svp_classical), ('quantum', svp_quantum),"
              " ('plausible', svp_plausible)):\n"
              "        r = MLWE_optimize_attack(%d, %d, %d, %r, cost_attack=f, cost_svp=svp, verbose=False)\n"
              "        print(an, mn, r[0], r[1], r[2])\n") % (SE, q, n, m, p["sigma"])
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True).stdout
    res = {}
    for line in out.splitlines():
        a, mn, mm, b, c = line.split()
        res.setdefault(a, {})[mn] = (int(mm), int(b), float(c))
    return res


@pytest.mark.skipif(not SLOW, reason="slow (minutes); set FRODO_SLOW=1")
@pytest.mark.parametrize("name", NAMES)
def test_security_estimates_core_svp_block_sizes(name):
    """Block sizes for the Core-SVP column (security-estimates 75c2694, plain constant x beta).
    Decision (João, 2026-11-30): this tool sets the column even if it misses Table 6, because
    Table 6 adds d4f and a log2(beta') term (p.24). So there is NO Table 6 assertion here. The test
    prints primal and dual beta and the gap of the floored bits to Table 6 primal uSVP, and checks
    that beta is the same under the three SVP models (as for AFS) and, once filled, equals
    frodo_params.CORE_SVP_BETA."""
    r = _run_se(name)
    bp = {mn: r["primal"][mn][1] for mn in r["primal"]}
    bd = {mn: r["dual"][mn][1] for mn in r["dual"]}
    assert len(set(bp.values())) == 1 and len(set(bd.values())) == 1, (bp, bd)
    pb, db = bp["classical"], bd["classical"]
    c, q = FP.core_bits(3 / 2.0, pb), FP.core_bits(13 / 9.0, pb)
    t_c = FP.TABLE6[(name, "c_lsf", "usvp")]
    t_q = FP.TABLE6[(name, "q_grover", "usvp")]
    print(f"{name}: primal beta={pb} m={r['primal']['classical'][0]} C={c} (Table 6 {t_c}, gap {c - t_c:+.1f}) "
          f"Q={q} (Table 6 {t_q}, gap {q - t_q:+.1f}); dual beta={db} m={r['dual']['classical'][0]} "
          f"C={FP.core_bits(3 / 2.0, db)} Q={FP.core_bits(13 / 9.0, db)}")
    if FP.CORE_SVP_BETA is not None:
        assert FP.CORE_SVP_BETA[name] == (pb, db)


@pytest.mark.skipif(not SLOW, reason="slow; set FRODO_SLOW=1")
def test_authors_wrapper_reproduces_table6():
    """Runs estimator/frodo_authors.sage (needs sage and FRODO_LE_DIR). Published-number test
    (brief F1): primal uSVP C-LSF and Q-Grover within 1 bit of Table 6. Prints the largest
    deviation over all 36 cells."""
    import csv
    import io
    if shutil.which("sage") is None or not os.environ.get("FRODO_LE_DIR"):
        pytest.skip("needs sage and FRODO_LE_DIR (docker run with a mount, see frodo_authors.sage)")
    r = subprocess.run(["sage", "estimator/frodo_authors.sage"], capture_output=True, text=True,
                       cwd=ROOT, env=dict(os.environ, FRODO_SLOW="1"))
    assert r.returncode == 0, r.stderr[-800:]
    rows = list(csv.DictReader(io.StringIO(r.stdout)))
    assert len(rows) == 36
    worst = prim = 0.0
    for x in rows:
        want = FP.TABLE6[(x["scheme"], x["svp_model"], x["attack"])]
        d = abs(float(x["log2_cost"]) - want)
        worst = max(worst, d)
        if x["attack"] == "usvp" and x["svp_model"] in ("c_lsf", "q_grover"):
            prim = max(prim, d)
    print(f"authors wrapper: primal C-LSF/Q-Grover deviation {prim:.2f}, all 36 cells {worst:.2f} bits")
    assert prim <= 1.0, "evidence insufficient: authors' scripts miss Table 6 primal by more than 1 bit"

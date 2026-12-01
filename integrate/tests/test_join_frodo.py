"""FrodoKEM join logic on a small fixture (brief F1, step D). Stdlib only. Fast.

The fixture numbers are made up for the test. They are NOT results and NOT the paper's values.
The real join is tested in test_join.py once results/frodo_security.csv exists (phase 2).

Host run (no pytest installed):
    python3 -c "import integrate.tests.test_join_frodo as m; [getattr(m, n)() for n in dir(m) if n.startswith('test_')]"
"""
from integrate import join_security as J

FAIL = {"1": "-138.7", "3": "-199.6", "5": "-252.5"}   # Table 4, p.20 (sourced); carried through
SRC = "FrodoKEM (Glabush et al., 2025-10-07), Table 4, p.20"
# Fixture Core-SVP bits (classical primal, dual; quantum primal, dual) and lattice-estimator values.
CORE = {"1": (140, 145, 127, 132), "3": (201, 207, 183, 188), "5": (263, 255, 239, 232)}
LE = {"1": ("141.0", "150.0", "158.0"), "3": ("200.0", "210.0", "219.0"), "5": ("259.0", "268.0", "277.0")}


def _row(**kw):
    base = dict(tool="fixture-core", tool_commit="0000000", noise_role="", failure_label="sourced",
                failure_source=SRC, cost_model_mode="fixture mode")
    base.update(kw)
    return base


def fixture_rows():
    rows = []
    for lvl, (cp, cd, qp, qd) in CORE.items():
        name = {"1": "FrodoKEM-640", "3": "FrodoKEM-976", "5": "FrodoKEM-1344"}[lvl]
        for model, p, d in (("Core-SVP classical", cp, cd), ("Core-SVP quantum", qp, qd)):
            best = "primal" if p <= d else "dual"
            for attack, v in (("primal", p), ("dual", d), ("min_of_two", min(p, d))):
                rows.append(_row(scheme=name, level=lvl, role="core_svp", cost_model=model,
                                 attack=attack, attack_min=best if attack == "min_of_two" else "",
                                 log2_rop=str(v), failure_log2=FAIL[lvl]))
        adps, m1, m2 = LE[lvl]
        for model, role, v in (("ADPS16", "default", adps), ("MATZOV", "band", m1),
                               ("BDGL16", "band", m2), ("GJ21", "band", m1)):
            rows.append(_row(tool="lattice-estimator", tool_commit="7d59f86", scheme=name, level=lvl,
                             role=role, cost_model=model, attack="default_min",
                             noise_role="assumed_default", log2_rop=v, failure_log2=FAIL[lvl]))
        # An authors' reproduction row must be ignored by the join (role is not core_svp/default/band).
        rows.append(_row(tool="PQCrypto-LWEKE estimates.py", scheme=name, level=lvl,
                         role="authors_reproduction", cost_model="Q-RW-Sieve", attack="primal",
                         log2_rop="1.0", failure_log2=FAIL[lvl]))
    return rows


def _mlkem_record():
    # A stand-in ML-KEM component record, same keys as mlkem_security() returns.
    return {"name": "ML-KEM-512", "c_primal": "118", "c_dual": "117", "c": "117", "q": "106",
            "q_mode": "x", "adps": "115.5", "lo": "137.0", "hi": "143.0", "failure_log2": "-139.1",
            "failure_label": "estimated", "failure_source": "fixture", "source": "fixture ML-KEM"}


def tables():
    return {"ML-KEM": {"1": _mlkem_record()}, "AFS-MLKEM": {}, "Maul": {},
            "FrodoKEM": J.scheme_security(fixture_rows(), "FrodoKEM", "frodo_security.csv")}


def link(protocol, params, level):
    return {"protocol": protocol, "params": params, "level": level, "setting": "post-id",
            "auth": "mutual", "variant": "base"}


def test_frodo_rows_join_to_frodo_component():
    t = tables()
    for lvl, (cp, cd, qp, qd) in CORE.items():
        for proto in ("FRODO-AKE", "FRODO-AKE-salted", "FRODO-UAKE", "FRODO-UAKE-salted"):
            s = J.security_for("FrodoKEM", lvl, t)
            s = J._apply_pmake_override(s, proto, "FrodoKEM", lvl)
            assert s["sec_components"] == "FrodoKEM-L" + lvl
            assert s["sec_binding"] == s["sec_binding_q"] == "FrodoKEM"
            assert s["core_svp_c"] == str(min(cp, cd))
            assert (s["core_svp_c_primal"], s["core_svp_c_dual"]) == (str(cp), str(cd))
            assert s["core_svp_q"] == str(min(qp, qd))
            assert s["le_adps16_min"] == LE[lvl][0]
            assert (s["le_band_lo"], s["le_band_hi"]) == (LE[lvl][1], LE[lvl][2])
            assert s["failure_log2"] == FAIL[lvl] and s["failure_label"] == "sourced"
            assert s["failure_source"] == SRC
            assert s["caveat"] == ""                      # no static-key caveat for Frodo
            assert s["lattice_structure"] == "unstructured"
            assert s["sec_label"] == "estimated"


def test_min_of_primal_and_dual_at_level_5_takes_dual():
    s = J.security_for("FrodoKEM", "5", tables())
    assert s["core_svp_c"] == "255" and s["core_svp_q"] == "232"


def test_authors_rows_ignored():
    # The authors' row has log2_rop "1.0" and tool "PQCrypto-LWEKE": neither may reach the output.
    s = J.security_for("FrodoKEM", "1", tables())
    assert "1.0" not in s.values()
    assert "PQCrypto" not in s["sec_source"]


def test_lattice_structure_per_params():
    assert J.LATTICE_STRUCTURE == {"ML-KEM": "module", "AFS-MLKEM": "module", "Maul": "module",
                                   "Maul+ML-KEM": "module", "FrodoKEM": "unstructured"}
    assert set(J.LATTICE_STRUCTURE) == set(J.COMPONENT_NAME)
    assert J.SEC_COLS[-1] == "lattice_structure"   # appended, so older columns keep their place


def test_join_leaves_other_rows_unchanged_by_frodo_table():
    rows = [link("MLKEM-AKE", "ML-KEM", "1"), link("FRODO-AKE", "FrodoKEM", "1")]
    t_with = tables()
    t_without = {k: v for k, v in t_with.items() if k != "FrodoKEM"}
    f1, with_ = J.join(rows, t_with)
    f2, without = J.join(rows, t_without)
    assert f1 == f2
    assert with_[0] == without[0]
    assert with_[0]["lattice_structure"] == "module"
    # Without the Frodo table the Frodo row is unknown, never filled from another component.
    assert without[1]["sec_label"] == "unknown" and without[1]["core_svp_c"] == ""
    assert without[1]["lattice_structure"] == "unstructured"
    assert with_[1]["core_svp_c"] == "140"


def test_build_tables_without_frodo_rows():
    t = J.build_tables([], [], [], [], None)
    assert "FrodoKEM" not in t
    t = J.build_tables([], [], [], [], fixture_rows())
    assert set(t["FrodoKEM"]) == {"1", "3", "5"}


def test_skip_full_flag_present():
    import inspect
    src = inspect.getsource(J.main)
    assert "--skip-full" in src


def test_frodo_rows_carry_table6_note():
    t = tables()
    for lvl, want in (("1", "138.5"), ("3", "199.8"), ("5", "254.8")):
        src = J.security_for("FrodoKEM", lvl, t)["sec_source"]
        assert "plain Core-SVP" in src and ("Table 6 minimum (C-LSF-Sieve, p.25) is " + want) in src
    rows = [link("MLKEM-AKE", "ML-KEM", "1")]
    assert "Table 6" not in J.join(rows, t)[1][0]["sec_source"]

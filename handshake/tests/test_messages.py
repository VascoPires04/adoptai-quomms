"""Per-message sums against printed totals. Settings are never mixed."""
import pytest

from handshake import messages as M
from handshake import sizes as S

L = [1, 3, 5]
POSTID = [p for p in M.all_protocols() if p.setting == "post-id" and p.params != "FrodoKEM"]
PREDIST = [p for p in M.all_protocols() if p.setting == "predistributed"]


def _id(p):
    return f"{p.name}-{p.params}-L{p.level}"


# ---- AFS-KEM Table 1 (post-id). Totals typed here from the PDF, p.6.
AFS_PRINTED = {
    ("MLKEM-UAKE", "ML-KEM"): (3168, 4576, 6304),
    ("DUAKE", "Maul"): (2580, 3952, 5270),
    ("pUAKE", "AFS-MLKEM"): (1728, 2528, 3296),
    ("pUAKE", "ML-KEM"): (1600, 2304, 3168),
    ("MLKEM-AKE", "ML-KEM"): (4768, 6880, 9472),
    ("DAKE", "Maul+ML-KEM"): (4180, 6256, 8438),
    ("pMAKE", "AFS-MLKEM"): (3456, 5056, 6592),
    ("pMAKE", "ML-KEM"): (3200, 4608, 6336),
}


@pytest.mark.parametrize("p", POSTID, ids=_id)
def test_afs_table1_total(p):
    printed = AFS_PRINTED[(p.name, p.params)][L.index(p.level)]
    assert p.printed_total == printed
    assert p.total == printed  # per-message (or per-item) sum


@pytest.mark.parametrize("p", [p for p in POSTID if p.split_known], ids=_id)
def test_afs_message_sizes_add_up(p):
    assert sum(m.nbytes for m in p.messages) == p.printed_total


@pytest.mark.parametrize("p", PREDIST, ids=_id)
def test_dake_table3_per_message(p):
    tab = {"DAKE": (S.DAKE_MSG1, S.DAKE_MSG2, S.DAKE_MSG3),
           "DUAKE": (S.DUAKE_MSG1, S.DUAKE_MSG2, S.DUAKE_MSG3)}[p.name]
    for m, col in zip(p.messages, tab):
        assert m.nbytes == col[p.level]


@pytest.mark.parametrize("lvl", L)
def test_dake_table3_totals(lvl):
    p = M.dake_predist(lvl)
    assert p.total_with_optional == S.DAKE_TABLE3_TOTAL_WITH_MSG3[lvl]
    assert p.total == S.DAKE_TABLE3_TOTAL_NO_MSG3[lvl]
    assert M.dake_predist(5).total == 5243  # DAKE p.7 text
    assert M.duake_predist(5).total == S.DUAKE_TEXT_TOTAL_NO_MSG3[5]  # 3,675


def test_settings_kept_apart():
    # The AFS post-id DAKE and the DAKE Table 3 DAKE differ by design.
    for lvl in L:
        assert M.dake_postid(lvl).total != M.dake_predist(lvl).total_with_optional
        assert M.dake_postid(lvl).setting != M.dake_predist(lvl).setting


# ---- counts, flights, key confirmation
def test_message_counts_and_flights():
    for lvl in L:
        assert M.pmake(lvl, "ML-KEM").n_messages == 4
        assert M.pmake(lvl, "ML-KEM").flights == 4
        assert M.pmake(lvl, "ML-KEM").round_trips == 2.0
        assert M.puake(lvl, "AFS-MLKEM").flights == 3
        assert M.puake(lvl, "AFS-MLKEM").round_trips == 1.5
        assert M.mlkem_ake(lvl).flights == 4
        assert M.dake_postid(lvl).flights == 4
        assert M.duake_postid(lvl).flights == 3
        assert M.mlkem_uake(lvl).flights == 3
        # DAKE Table 3 without the optional msg 3: two messages
        assert M.dake_predist(lvl).flights == 2
        assert len(M.dake_predist(lvl).messages) == 3


def test_key_confirmation():
    assert M.pmake(1, "ML-KEM").key_confirm_msgs == (3, 4)
    assert M.puake(1, "ML-KEM").key_confirm_msgs == (3,)
    assert M.mlkem_uake(1).key_confirm_msgs == (3,)
    assert M.dake_predist(1).key_confirm_msgs == (2, 3)
    assert M.duake_predist(1).key_confirm_msgs == (3,)
    assert M.mlkem_ake(1).key_confirm_msgs is None  # split unknown


# ---- failure rates (AFS Table 2, p.25)
def test_failure_rates():
    assert [M.pmake(l, "AFS-MLKEM").failure.log2 for l in L] == [-140.0, -167.0, -191.0]
    assert [M.pmake(l, "ML-KEM").failure.log2 for l in L] == [-71.0, -84.0, -88.0]
    assert [M.puake(l, "ML-KEM").failure.log2 for l in L] == [-71.0, -84.0, -88.0]
    for p in M.all_protocols():
        assert isinstance(p.failure.log2, float), _id(p)


CAVEAT = ("static keys: failure boosting is studied for fixed keys only at rates <= 2^-120 "
          "(2021/193, Table 3, p.26); risk at this rate not quantified; AFS argues "
          "per-session re-randomization blocks it (Sec 7.3, pp.25 to 26, informal)")


def test_boosting_caveat_on_all_mlkem_param_rows():
    for l in L:
        assert M.pmake(l, "ML-KEM").failure.caveat == CAVEAT
        assert M.puake(l, "ML-KEM").failure.caveat == CAVEAT
        assert M.pmake(l, "AFS-MLKEM").failure.caveat == ""
        assert M.puake(l, "AFS-MLKEM").failure.caveat == ""


TWO_KEM = ("DAKE",)   # DUAKE runs no ML-KEM (AFS Table 1 fn.2, p.6)
FIPS_RATES = (-138.8, -164.8, -174.8)
MAUL_RATES = (-150.0, -196.0, -257.0)


def test_no_unknown_failure_rates():
    for p in M.all_protocols():
        assert p.failure.log2 is not None, _id(p)
        if p.name in TWO_KEM:
            assert p.failure.label == "estimated", _id(p)
        else:
            assert p.failure.label == "sourced", _id(p)
            assert "not a handshake failure rate" in p.failure.source or p.params == "AFS-MLKEM" \
                or p.name in ("pMAKE", "pUAKE")


def test_underlying_kem_failure_rates():
    for i, l in enumerate(L):
        for p in (M.mlkem_ake(l), M.mlkem_uake(l)):
            assert p.failure.log2 == FIPS_RATES[i]
            assert "FIPS 203, Table 1, p.15" in p.failure.source
            assert p.failures == ()


def test_two_kem_rows_carry_both_rates_and_delta():
    for i, l in enumerate(L):
        for p in (M.dake_postid(l), M.dake_predist(l)):
            ml, maul = p.failures
            assert (ml.kem, maul.kem) == (f"ML-KEM-{(512, 768, 1024)[i]}", "Maul")
            assert ml.log2 == FIPS_RATES[i] and ml.label == "sourced"
            assert "FIPS 203, Table 1, p.15" in ml.source
            assert maul.log2 == MAUL_RATES[i] and maul.label == "sourced"
            assert "Table 5, p.20" in maul.source
            # delta_handshake = max, labelled estimated, rule in inputs
            assert p.failure.log2 == max(ml.log2, maul.log2) == ml.log2
            assert p.failure.label == "estimated"
            assert "max of the two KEM failure rates" in p.failure.inputs
            assert "+1 bit" in p.failure.inputs and "not from the paper" in p.failure.inputs


def test_duake_maul_rate_only():
    # DUAKE runs no ML-KEM (AFS Table 1 fn.2, p.6; DAKE Fig. 2, p.4).
    # So: Maul rate only (DAKE Table 5, p.20), sourced, no delta_handshake.
    for i, l in enumerate(L):
        for p in (M.duake_postid(l), M.duake_predist(l)):
            assert all("ML-KEM" not in f.name for m in p.messages for f in m.fields)
            assert all("ML-KEM" not in f.name for _, f in p.aggregate)
            assert p.failures == ()
            assert p.failure.log2 == MAUL_RATES[i]
            assert p.failure.label == "sourced" and p.failure.kem == "Maul"
            assert "Table 5, p.20" in p.failure.source
            assert p.failure.inputs == ""


def test_no_claim_that_maul_is_worse():
    for p in M.all_protocols():
        for f in (p.failure,) + p.failures:
            assert "worse" not in (f.source + f.inputs + f.caveat).lower()


def test_cpk_label_honest():
    for p in (M.pmake(1, "ML-KEM"), M.puake(3, "AFS-MLKEM")):
        cpks = [f for m in p.messages for f in m.fields if f.name.startswith("cpk")]
        assert cpks
        for f in cpks:
            assert f.label == "estimated"
            assert "p.24" in f.source and "p.25" in f.source and "p.8" in f.source
            assert "inferred" in f.source


# ---- hygiene: label and source on every field
@pytest.mark.parametrize("p", M.all_protocols(), ids=lambda p: f"{p.setting}-{_id(p)}")
def test_labels_and_sources(p):
    ok = {"sourced", "estimated", "assumed", "unknown"}
    fields = [f for m in p.messages for f in m.fields] + [f for _, f in p.aggregate]
    assert fields
    for f in fields:
        assert f.label in ok and f.source
    for m in p.messages:
        assert m.label in ok and m.source
    assert p.failure.label in ok and p.failure.source

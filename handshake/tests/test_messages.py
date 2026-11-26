"""Per-message sums against printed totals. Settings are never mixed."""
import pytest

from handshake import messages as M
from handshake import sizes as S

L = [1, 3, 5]
POSTID = [p for p in M.all_protocols() if p.setting == "post-id"]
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
    assert [M.pmake(l, "AFS-MLKEM").failure.log2 for l in L] == [-140, -167, -191]
    assert [M.pmake(l, "ML-KEM").failure.log2 for l in L] == [-71, -84, -88]
    assert [M.puake(l, "ML-KEM").failure.log2 for l in L] == [-71, -84, -88]


def test_boosting_caveat_on_2_84_row():
    assert M.pmake(3, "ML-KEM").failure.caveat == "static keys: failure boosting risk, 2021/193"
    assert M.pmake(1, "ML-KEM").failure.caveat == ""
    assert M.pmake(3, "AFS-MLKEM").failure.caveat == ""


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

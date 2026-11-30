"""FrodoKEM rows. Sizes from FrodoKEM (Glabush et al., 2025-10-07), Table 5, p.20."""
import pytest

from handshake import messages as M
from handshake import sizes as S

L = [1, 3, 5]
PK = {1: 9616, 3: 15632, 5: 21520}
CT = {1: 9752, 3: 15792, 5: 21696}
ECT = {1: 9720, 3: 15744, 5: 21632}
SALT = {1: 32, 3: 48, 5: 64}   # Table 2, p.19
FAIL = {1: -138.7, 3: -199.6, 5: -252.5}
FRODO = [p for p in M.all_protocols() if p.params == "FrodoKEM"]


def test_table5_sizes_exact():
    assert S.FRODO_PK == PK and S.FRODO_CT == CT and S.EFRODO_CT == ECT
    for l in L:
        assert S.FRODO_CT[l] - S.EFRODO_CT[l] == SALT[l]


def test_registry_order_and_count():
    allp = M.all_protocols()
    assert len(allp) == 42 and len(FRODO) == 12
    assert all(p.params != "FrodoKEM" for p in allp[:30])
    assert all(p.params == "FrodoKEM" for p in allp[30:])


@pytest.mark.parametrize("l", L)
def test_ake_totals(l):
    mixed, salted = M.frodo_ake(l), M.frodo_ake(l, salted=True)
    assert mixed.name == "FRODO-AKE" and salted.name == "FRODO-AKE-salted"
    assert mixed.total == 3 * PK[l] + 2 * CT[l] + ECT[l] + 2 * 32
    assert salted.total == 3 * PK[l] + 3 * CT[l] + 2 * 32
    assert salted.total - mixed.total == SALT[l]


def test_ake_l1_value():
    assert M.frodo_ake(1).total == 58136


@pytest.mark.parametrize("l", L)
def test_uake_messages(l):
    for salted in (False, True):
        p = M.frodo_uake(l, salted)
        ct_e = CT[l] if salted else ECT[l]
        assert [m.nbytes for m in p.messages] == [2 * PK[l], ct_e + CT[l], 32]
        assert p.total == 2 * PK[l] + ct_e + CT[l] + 32


@pytest.mark.parametrize("l", L)
def test_same_flow_as_mlkem(l):
    for f, ml in ((M.frodo_ake(l), M.mlkem_ake(l)), (M.frodo_uake(l), M.mlkem_uake(l)),
                  (M.frodo_ake(l, True), M.mlkem_ake(l)), (M.frodo_uake(l, True), M.mlkem_uake(l))):
        assert (f.flights, f.round_trips, f.key_confirm_msgs, f.n_messages, f.split_known,
                f.setting, f.auth) == (ml.flights, ml.round_trips, ml.key_confirm_msgs,
                                       ml.n_messages, ml.split_known, ml.setting, ml.auth)
        assert f.tag_convention == "AFS: 32 B MAC tag"


@pytest.mark.parametrize("p", FRODO, ids=lambda p: f"{p.name}-L{p.level}")
def test_labels_failure_no_printed(p):
    assert p.printed_total is None and p.printed_total_source.startswith("not printed")
    assert p.total_label == "estimated" and p.total_inputs
    assert p.failure.label == "sourced" and p.failure.log2 == FAIL[p.level]
    assert "Table 4, p.20" in p.failure.source and "not a handshake failure rate" in p.failure.source
    assert p.failure.caveat == ""
    for m in p.messages:
        assert m.label == "estimated"
        assert all(f.label == "sourced" for f in m.fields)
        assert all("Table 5, p.20" in f.source for f in m.fields if "tag" not in f.name)


def test_old_rows_keep_sourced_total():
    for p in M.all_protocols()[:30]:
        assert p.total_label == "sourced" and p.printed_total is not None


def test_frodo_never_compared_to_afs_printed():
    # No Frodo row has an AFS printed total to compare with.
    assert all(p.printed_total is None for p in FRODO)

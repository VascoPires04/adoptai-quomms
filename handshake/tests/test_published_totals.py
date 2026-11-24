"""Rebuild published handshake totals from primitive sizes (bytes)."""
import pytest

from handshake import sizes as S

LEVELS_AFS = [1, 3, 5]  # AFS-KEM Table 1 prints L1, L3, L5 (task requires L1, L3)


@pytest.mark.parametrize("lvl", LEVELS_AFS)
def test_afs_table1_mlkem_ake(lvl):
    # AFS-KEM Table 1 fn.1, p.6: standard KEM-based AKE = 3 ML-KEM pk
    # + 3 ML-KEM ct + 2 MAC tags of 32 B.
    total = (3 * S.MLKEM_PK[lvl] + 3 * S.MLKEM_CT[lvl]
             + S.AFS_TAGS_PER_AKE * S.AFS_TAG_BYTES)
    assert total == S.AFS_T1_MLKEM_AKE[lvl]


@pytest.mark.parametrize("lvl", LEVELS_AFS)
def test_afs_table1_dake(lvl):
    # AFS-KEM Table 1 fn.2, p.6: DAKE = 2 Maul pk + 1 Maul ct + 1 ML-KEM pk
    # + 1 ML-KEM ct + 2 MAC tags (one tag + one additional tag). Maul sizes
    # from DAKE Table 5 (rounded-up pk, e.g. 1240 at L3).
    total = (2 * S.MAUL_PK[lvl] + S.MAUL_CT[lvl]
             + S.MLKEM_PK[lvl] + S.MLKEM_CT[lvl]
             + S.AFS_TAGS_PER_AKE * S.AFS_TAG_BYTES)
    assert total == S.AFS_T1_DAKE[lvl]


@pytest.mark.parametrize("lvl", LEVELS_AFS)
def test_afs_table1_pmake_afs_params(lvl):
    # AFS-KEM Fig. 2, p.6 (4 messages): cpkA | cpkB, ctA | idA, ctB, cseedA |
    # idB, cseedB = 2 cpk + 2 ct + 2 cseed (each cseed 32 B, fn.4). The flow
    # has no separate static pk. Each cpk combines static and ephemeral keys
    # and is an ML-KEM-style pk (p.5, p.8), counted at the Table 2 pk size.
    # Identities omitted (fn.4). The "2 x 32 B" here are seed encryptions,
    # not MAC tags.
    total = (2 * S.AFS_MLKEM_PK[lvl] + 2 * S.AFS_MLKEM_CT[lvl]
             + S.AFS_CSEEDS_PER_PMAKE * S.AFS_CSEED_BYTES)
    assert total == S.AFS_T1_PMAKE_AFS[lvl]


@pytest.mark.parametrize("lvl", LEVELS_AFS)
def test_afs_table1_pmake_mlkem_params(lvl):
    # Same flow as above with the original ML-KEM parameter sets (fn.3).
    total = (2 * S.MLKEM_PK[lvl] + 2 * S.MLKEM_CT[lvl]
             + S.AFS_CSEEDS_PER_PMAKE * S.AFS_CSEED_BYTES)
    assert total == S.AFS_T1_PMAKE_MLKEM[lvl]


@pytest.mark.parametrize("lvl", [1, 3, 5])
def test_dake_table3_total_with_msg3(lvl):
    # DAKE Table 3, p.7: sum of the printed msg1 + msg2 + msg3 columns.
    # Composition (Fig. 1, p.3): msg1 = id_A + ephemeral Maul pk_R + ML-KEM ct,
    # msg2 = Maul ct + tag_R, msg3 = tag_I. Arithmetic check only: the
    # expected totals are estimated (hand sums of the same columns).
    total = S.DAKE_MSG1[lvl] + S.DAKE_MSG2[lvl] + S.DAKE_MSG3[lvl]
    assert total == S.DAKE_TABLE3_TOTAL_WITH_MSG3[lvl]


@pytest.mark.parametrize("lvl", [1, 3, 5])
def test_dake_table3_messages_from_primitives(lvl):
    # DAKE Fig. 1, p.3 (also external/dake_estimator@883bf0f com_cost.py):
    #   msg1 = id_A + ephemeral Maul pk_R + ML-KEM ct
    #   msg2 = Maul ct + tag_R
    #   msg3 = tag_I
    # Each item is 2*lambda/8 B (p.6). Maul sizes: DAKE Table 5, p.20.
    # Checked per message against the printed DAKE Table 3 columns, p.7.
    # L3: (48 + 1240 + 1088) + (1440 + 48) + 48 = 3912.
    item = S.DAKE_ITEM_BYTES[lvl]
    msg1 = item + S.MAUL_PK[lvl] + S.MLKEM_CT[lvl]
    msg2 = S.MAUL_CT[lvl] + item
    msg3 = item
    assert msg1 == S.DAKE_MSG1[lvl]
    assert msg2 == S.DAKE_MSG2[lvl]
    assert msg3 == S.DAKE_MSG3[lvl]


@pytest.mark.parametrize("lvl", [1, 3, 5])
def test_dake_table3_total_without_msg3(lvl):
    # DAKE p.7 text: totals exclude the optional full-PFS msg 3
    # (L5 = 5,243). L3 = 3,864 is derived, not printed.
    total = S.DAKE_MSG1[lvl] + S.DAKE_MSG2[lvl]
    assert total == S.DAKE_TABLE3_TOTAL_NO_MSG3[lvl]
    if lvl in S.DAKE_TEXT_TOTAL_NO_MSG3:
        assert total == S.DAKE_TEXT_TOTAL_NO_MSG3[lvl]


def test_dake_text_mlkem_ake_l5():
    # DAKE p.6: ML-KEM AKE = 1 pk + 3 ct at L5 (no tags) = 6,272.
    assert S.MLKEM_PK[5] + 3 * S.MLKEM_CT[5] == S.DAKE_TEXT_MLKEM_AKE_L5

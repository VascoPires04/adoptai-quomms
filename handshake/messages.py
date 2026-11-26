"""Per-message accounting for the handshake module (bytes). Input for the link model.

Every Field has a label (sourced / estimated / assumed / unknown) and a source.
Sizes come from handshake/sizes.py. This file adds no new size constant.

SETTINGS ARE KEPT APART. Never compare totals across settings.
  "post-id"          AFS-KEM Table 1 (2026/1581, p.6). Static keys are sent or
                     folded into cpk. Identities omitted (fn.4). Tags 32 B.
  "predistributed"   DAKE Table 3 (2025/1755, p.7). Static keys known in
                     advance. Identity id_A counted in msg 1. Tags 32/48/64 B.

Excluded everywhere: protocol headers, certificates, transport framing.

Labels used here:
  Field.label  "sourced"   the byte count is a paper or standard constant.
  Message.label "sourced"  the paper prints the per-message size (DAKE Table 3).
                "estimated" we add up sourced fields along a sourced figure
                            (AFS Fig. 2, 3, 4 give the flow; no per-message size
                            is printed).
  Protocol.split_known False: the paper gives only item counts and the number of
                rounds, not which item goes in which message. Per-message sizes are
                then "unknown" and `messages` is empty. Open question, not guessed.
"""
from dataclasses import dataclass, field
from typing import Optional, Tuple

from . import sizes as S

LEVELS = (1, 3, 5)

AFS_T1 = "AFS-KEM 2026/1581, Table 1, p.6"
AFS_T2 = "AFS-KEM 2026/1581, Table 2, p.25"
FIPS = "FIPS 203, Table 3, p.39"
DAKE_T5 = "DAKE 2025/1755, Table 5, p.20"
DAKE_T3 = "DAKE 2025/1755, Table 3, p.7"


@dataclass(frozen=True)
class Field:
    name: str
    nbytes: int
    label: str
    source: str


@dataclass(frozen=True)
class Message:
    index: int                      # 1-based, protocol order
    sender: str                     # "initiator" or "responder"
    fields: Tuple[Field, ...]
    label: str                      # see module docstring
    source: str                     # where the flow comes from
    optional: bool = False          # DAKE msg 3 (full PFS) is optional
    confirms_key_to: Optional[str] = None   # "initiator" / "responder" / None
    confirm_source: str = ""

    @property
    def nbytes(self) -> int:
        return sum(f.nbytes for f in self.fields)


@dataclass(frozen=True)
class Failure:
    log2: Optional[int]             # decryption failure, log2 of probability
    label: str
    source: str
    caveat: str = ""


@dataclass(frozen=True)
class Protocol:
    name: str
    setting: str                    # "post-id" or "predistributed"
    auth: str                       # "mutual" or "unilateral"
    level: int
    params: str                     # "ML-KEM" / "AFS-MLKEM" / "Maul+ML-KEM"
    messages: Tuple[Message, ...]   # empty when split unknown
    n_messages: int                 # rounds as stated by the paper
    n_messages_source: str
    split_known: bool
    aggregate: Tuple[Tuple[int, Field], ...]  # (count, item); used if split unknown
    printed_total: int              # paper total, sourced
    printed_total_source: str
    tag_convention: str
    failure: Failure
    total_excludes: str = "headers, certificates, transport framing, identities (AFS fn.4)"

    @property
    def total(self) -> int:
        if self.split_known:
            return sum(m.nbytes for m in self.messages if not m.optional)
        return sum(n * f.nbytes for n, f in self.aggregate)

    @property
    def total_with_optional(self) -> int:
        return sum(m.nbytes for m in self.messages)

    @property
    def flights(self) -> int:
        """Direction changes. All protocols here alternate, so flights = messages."""
        n = self.n_messages
        if self.split_known:
            msgs = [m for m in self.messages if not m.optional]
            n = 1 + sum(a.sender != b.sender for a, b in zip(msgs, msgs[1:]))
        return n

    @property
    def round_trips(self) -> float:
        """Half the flights. 1.5 means the last message has no reply."""
        return self.flights / 2

    @property
    def key_confirm_msgs(self) -> Optional[Tuple[int, ...]]:
        if not self.split_known:
            return None
        return tuple(m.index for m in self.messages if m.confirms_key_to)


# ------------------------------------------------------------- field makers
def _mlkem_pk(l, name="ML-KEM pk"):
    return Field(name, S.MLKEM_PK[l], "sourced", FIPS)

def _mlkem_ct(l, name="ML-KEM ct"):
    return Field(name, S.MLKEM_CT[l], "sourced", FIPS)

def _maul_pk(l, name="Maul pk"):
    return Field(name, S.MAUL_PK[l], "sourced", DAKE_T5)

def _maul_ct(l, name="Maul ct"):
    return Field(name, S.MAUL_CT[l], "sourced", DAKE_T5)

def _afs_tag(name="MAC tag"):
    return Field(name, S.AFS_TAG_BYTES, "sourced", "AFS-KEM 2026/1581, Table 1 fn.4, p.6")

def _cseed(name="cseed"):
    return Field(name, S.AFS_CSEED_BYTES, "sourced", "AFS-KEM 2026/1581, Table 1 fn.4, p.6")

def _dake_item(l, name):
    return Field(name, S.DAKE_ITEM_BYTES[l], "sourced",
                 "DAKE 2025/1755, p.6 text under Table 3 (2*lambda/8 bytes)")


# ---------------------------------------------------------------- failure
# AFS-KEM Table 2, p.25, column delta. These are the AFS-KEM-ML failure
# probabilities. They are NOT the FIPS 203 ML-KEM values (2^-139 etc.).
_PMAKE_FAIL_AFS = {1: -140, 3: -167, 5: -191}
_PMAKE_FAIL_MLKEM = {1: -71, 3: -84, 5: -88}
# Caveat text was given by the main session (brief C1). It is not in the AFS PDF
# and 2021/193 is not in docs/papers/. Source-checker should confirm.
_BOOST_CAVEAT = "static keys: failure boosting risk, 2021/193"


def _fail_pmake(params, l):
    if params == "AFS-MLKEM":
        return Failure(_PMAKE_FAIL_AFS[l], "sourced", AFS_T2)
    caveat = _BOOST_CAVEAT if _PMAKE_FAIL_MLKEM[l] == -84 else ""
    return Failure(_PMAKE_FAIL_MLKEM[l], "sourced", AFS_T2, caveat)


_FAIL_UNKNOWN = Failure(
    None, "unknown",
    "not read for this protocol; estimator-runner (Kyber_failure.py) or FIPS 203 Table 2 would resolve it")


# ----------------------------------------------------------- AFS protocols
def pmake(l: int, params: str) -> Protocol:
    """pMAKE, AFS-KEM Fig. 2, p.6. Four messages, identities omitted (fn.4).
    m1 A->B cpkA | m2 B->A cpkB, ctA | m3 A->B ctB, cseedA | m4 B->A cseedB.
    Key confirmation: Init-explicit (m3) and Resp-explicit (m4), Sec. 5.3, p.20.
    """
    if params == "AFS-MLKEM":
        pk, ct = S.AFS_MLKEM_PK[l], S.AFS_MLKEM_CT[l]
        total = S.AFS_T1_PMAKE_AFS[l]
    else:
        pk, ct = S.MLKEM_PK[l], S.MLKEM_CT[l]
        total = S.AFS_T1_PMAKE_MLKEM[l]
    pk_src = AFS_T2 + " (cpk has the pk size, see sizes.py comment)"
    cpk = lambda n: Field(n, pk, "sourced", pk_src)
    ctf = lambda n: Field(n, ct, "sourced", AFS_T2)
    fig = "AFS-KEM 2026/1581, Fig. 2, p.6"
    msgs = (
        Message(1, "initiator", (cpk("cpkA"),), "estimated", fig),
        Message(2, "responder", (cpk("cpkB"), ctf("ctA")), "estimated", fig),
        Message(3, "initiator", (ctf("ctB"), _cseed("cseedA")), "estimated", fig,
                confirms_key_to="responder",
                confirm_source="AFS-KEM Sec. 5.3, p.20 (Init-explicit authentication)"),
        Message(4, "responder", (_cseed("cseedB"),), "estimated", fig,
                confirms_key_to="initiator",
                confirm_source="AFS-KEM Sec. 5.3, p.20 (Resp-explicit authentication)"),
    )
    return Protocol("pMAKE", "post-id", "mutual", l, params, msgs, 4,
                    "AFS-KEM Table 1 fn.1, p.6 and Fig. 2, p.6", True, (),
                    total, AFS_T1, "AFS: 2 x 32 B seed encryptions (cseed), no MAC tag",
                    _fail_pmake(params, l))


def puake(l: int, params: str) -> Protocol:
    """pUAKE, AFS-KEM Fig. 4, p.8 and App. D.1, p.52. Three messages.
    m1 I->R cpkA | m2 R->I ctA | m3 I->R cseedA.
    Key confirmation: m3 acts like a MAC, Init-explicit (p.9, Sec. 5.3 p.20).
    """
    if params == "AFS-MLKEM":
        pk, ct = S.AFS_MLKEM_PK[l], S.AFS_MLKEM_CT[l]
        total = AFS_T1_PUAKE_AFS[l]
    else:
        pk, ct = S.MLKEM_PK[l], S.MLKEM_CT[l]
        total = AFS_T1_PUAKE_MLKEM[l]
    fig = "AFS-KEM 2026/1581, Fig. 4, p.8"
    msgs = (
        Message(1, "initiator", (Field("cpkA", pk, "sourced", AFS_T2),),
                "estimated", fig),
        Message(2, "responder", (Field("ctA", ct, "sourced", AFS_T2),),
                "estimated", fig),
        Message(3, "initiator", (_cseed("cseedA"),), "estimated", fig,
                confirms_key_to="responder",
                confirm_source="AFS-KEM p.9 (cseed acts like a MAC) and Sec. 5.3, p.20"),
    )
    return Protocol("pUAKE", "post-id", "unilateral", l, params, msgs, 3,
                    "AFS-KEM Table 1 fn.1, p.6 and Fig. 4, p.8", True, (),
                    total, AFS_T1, "AFS: 1 x 32 B seed encryption (cseed), no MAC tag",
                    _fail_pmake(params, l))


# Printed Table 1 unilateral totals (AFS-KEM Table 1, p.6). Not in sizes.py,
# which this task must not edit. Verified against the PDF text.
AFS_T1_MLKEM_UAKE = {1: 3168, 3: 4576, 5: 6304}
AFS_T1_DUAKE = {1: 2580, 3: 3952, 5: 5270}
AFS_T1_PUAKE_AFS = {1: 1728, 3: 2528, 5: 3296}
AFS_T1_PUAKE_MLKEM = {1: 1600, 3: 2304, 5: 3168}


# ------------------------------------------------- post-id baselines (AFS)
def mlkem_uake(l: int) -> Protocol:
    """MLKEM-UAKE = UAKE2KEM, AFS-KEM Fig. 3, p.7. Three messages.
    m1 I->R pk_e, pkA | m2 R->I ct_e, ctA | m3 I->R tag (idA omitted, fn.4).
    The responder verifies the MAC in m3. The initiator accepts after m2
    without confirmation from the responder.
    """
    fig = "AFS-KEM 2026/1581, Fig. 3, p.7"
    msgs = (
        Message(1, "initiator", (_mlkem_pk(l, "pk_e"), _mlkem_pk(l, "pkA")),
                "estimated", fig),
        Message(2, "responder", (_mlkem_ct(l, "ct_e"), _mlkem_ct(l, "ctA")),
                "estimated", fig),
        Message(3, "initiator", (_afs_tag("tagMAC"),), "estimated", fig,
                confirms_key_to="responder", confirm_source=fig),
    )
    return Protocol("MLKEM-UAKE", "post-id", "unilateral", l, "ML-KEM", msgs, 3,
                    "AFS-KEM Table 1 fn.1, p.6 and Fig. 3, p.7", True, (),
                    AFS_T1_MLKEM_UAKE[l], AFS_T1, "AFS: 32 B MAC tag", _FAIL_UNKNOWN)


def mlkem_ake(l: int) -> Protocol:
    """MLKEM-AKE, post-id. AFS Table 1 fn.1, p.6: 3 pk, 3 ct, 2 tags, four rounds.
    The message split is NOT stated in the PDF. Open question."""
    agg = ((3, _mlkem_pk(l)), (3, _mlkem_ct(l)), (2, _afs_tag()))
    return Protocol("MLKEM-AKE", "post-id", "mutual", l, "ML-KEM", (), 4,
                    "AFS-KEM Table 1 fn.1, p.6 (four rounds)", False, agg,
                    S.AFS_T1_MLKEM_AKE[l], AFS_T1, "AFS: 32 B MAC tag", _FAIL_UNKNOWN)


def duake_postid(l: int) -> Protocol:
    """DUAKE, AFS post-id version. Fn.2, p.6: 2 Maul pk, 1 Maul ct, 1 tag.
    Three rounds. Message split NOT stated. Open question."""
    agg = ((2, _maul_pk(l)), (1, _maul_ct(l)), (1, _afs_tag()))
    return Protocol("DUAKE", "post-id", "unilateral", l, "Maul", (), 3,
                    "AFS-KEM Table 1 fn.1-2, p.6 (three rounds)", False, agg,
                    AFS_T1_DUAKE[l], AFS_T1, "AFS: 32 B MAC tag", _FAIL_UNKNOWN)


def dake_postid(l: int) -> Protocol:
    """DAKE, AFS post-id version. Fn.2, p.6: DUAKE items + 1 ML-KEM pk,
    1 ML-KEM ct, 1 extra tag. Four rounds. Message split NOT stated."""
    agg = ((2, _maul_pk(l)), (1, _maul_ct(l)), (1, _mlkem_pk(l)),
           (1, _mlkem_ct(l)), (2, _afs_tag()))
    return Protocol("DAKE", "post-id", "mutual", l, "Maul+ML-KEM", (), 4,
                    "AFS-KEM Table 1 fn.1-2, p.6 (four rounds)", False, agg,
                    S.AFS_T1_DAKE[l], AFS_T1, "AFS: 32 B MAC tag", _FAIL_UNKNOWN)


# ---------------------------------------- DAKE Table 3 (pre-distributed keys)
def dake_predist(l: int) -> Protocol:
    """DAKE3, DAKE Fig. 1, p.3 and Table 3, p.7. Msg 3 optional (full PFS).
    m1 I->R id_A, pk_R (Maul), ct~ (ML-KEM) | m2 R->I ct (Maul), tag_R | m3 I->R tag_I.
    """
    fig = "DAKE 2025/1755, Fig. 1, p.3"
    msgs = (
        Message(1, "initiator",
                (_dake_item(l, "id_A"), _maul_pk(l, "pk_R (Maul)"),
                 _mlkem_ct(l, "ct~ (ML-KEM)")),
                "sourced", DAKE_T3),
        Message(2, "responder", (_maul_ct(l, "ct (Maul)"), _dake_item(l, "tag_R")),
                "sourced", DAKE_T3, confirms_key_to="initiator",
                confirm_source=fig),
        Message(3, "initiator", (_dake_item(l, "tag_I"),), "sourced", DAKE_T3,
                optional=True, confirms_key_to="responder", confirm_source=fig),
    )
    return Protocol("DAKE", "predistributed", "mutual", l, "Maul+ML-KEM", msgs, 3,
                    "DAKE Table 3, p.7 (msg 3 optional)", True, (),
                    S.DAKE_TABLE3_TOTAL_WITH_MSG3[l],
                    DAKE_T3 + " (sum is estimated, not printed)",
                    "DAKE: one 32/48/64 B item per message",
                    _FAIL_UNKNOWN,
                    "headers, certificates, transport framing (id_A is counted)")


def duake_predist(l: int) -> Protocol:
    """DUAKE3, DAKE Fig. 2, p.4 and Table 3, p.7. Msg 3 optional.
    m1 I->R id_A, pk_R | m2 R->I ct, h | m3 I->R tag_I.
    h is an unkeyed hash, so m2 does not confirm the key. m3 does.
    """
    fig = "DAKE 2025/1755, Fig. 2, p.4"
    msgs = (
        Message(1, "initiator", (_dake_item(l, "id_A"), _maul_pk(l, "pk_R (Maul)")),
                "sourced", DAKE_T3),
        Message(2, "responder", (_maul_ct(l, "ct (Maul)"), _dake_item(l, "h")),
                "sourced", DAKE_T3),
        Message(3, "initiator", (_dake_item(l, "tag_I"),), "sourced", DAKE_T3,
                optional=True, confirms_key_to="responder", confirm_source=fig),
    )
    tot = (S.DUAKE_MSG1[l] + S.DUAKE_MSG2[l] + S.DUAKE_MSG3[l])
    return Protocol("DUAKE", "predistributed", "unilateral", l, "Maul", msgs, 3,
                    "DAKE Table 3, p.7 (msg 3 optional)", True, (),
                    tot, DAKE_T3 + " (sum is estimated, not printed)",
                    "DAKE: one 32/48/64 B item per message", _FAIL_UNKNOWN,
                    "headers, certificates, transport framing (id_A is counted)")


# ------------------------------------------------------------------ registry
def all_protocols():
    out = []
    for l in LEVELS:
        out += [mlkem_ake(l), dake_postid(l), pmake(l, "ML-KEM"), pmake(l, "AFS-MLKEM"),
                mlkem_uake(l), duake_postid(l), puake(l, "ML-KEM"), puake(l, "AFS-MLKEM"),
                dake_predist(l), duake_predist(l)]
    return out

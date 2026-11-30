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
ML_NAME = {1: 512, 3: 768, 5: 1024}

AFS_T1 = "AFS-KEM 2026/1581, Table 1, p.6"
AFS_T2 = "AFS-KEM 2026/1581, Table 2, p.25"
FIPS = "FIPS 203, Table 3, p.39"
DAKE_T5 = "DAKE 2025/1755, Table 5, p.20"
DAKE_T3 = "DAKE 2025/1755, Table 3, p.7"
FRODO_T5 = "FrodoKEM (Glabush et al., 2025-10-07), Table 5, p.20"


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
    log2: Optional[float]           # decryption failure, log2 of probability
    label: str
    source: str
    caveat: str = ""
    kem: str = ""                   # which KEM the rate belongs to ("" = the protocol's only KEM)
    inputs: str = ""                # rule or inputs, for estimated values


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
    printed_total: Optional[int]    # paper total, sourced; None if no paper prints it
    printed_total_source: str
    tag_convention: str
    failure: Failure                # the rate to report; for two-KEM rows this is delta_handshake
    total_excludes: str = "headers, certificates, transport framing, identities (AFS fn.4)"
    # Two-KEM rows (DAKE, DUAKE): both component rates, each with label and source.
    # failure is then delta_handshake (estimated). Empty for single-KEM rows.
    failures: Tuple[Failure, ...] = ()
    # Label of the total. "estimated" when we compose it ourselves (Frodo rows).
    total_label: str = "sourced"
    total_inputs: str = ""          # composition text for composed totals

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

def _frodo_pk(l, name="FrodoKEM pk"):
    return Field(name, S.FRODO_PK[l], "sourced", FRODO_T5)

def _frodo_ct(l, name="FrodoKEM ct (salted)"):
    return Field(name, S.FRODO_CT[l], "sourced", FRODO_T5)

def _efrodo_ct(l, name="eFrodoKEM ct"):
    return Field(name, S.EFRODO_CT[l], "sourced", FRODO_T5)

def _dake_item(l, name):
    return Field(name, S.DAKE_ITEM_BYTES[l], "sourced",
                 "DAKE 2025/1755, p.6 text under Table 3 (2*lambda/8 bytes)")


# ---------------------------------------------------------------- failure
# AFS-KEM Table 2, p.25, column delta. These are the AFS-KEM-ML failure
# probabilities. They are NOT the FIPS 203 ML-KEM values (2^-139 etc.).
_PMAKE_FAIL_AFS = {1: -140.0, 3: -167.0, 5: -191.0}   # printed as integers
_PMAKE_FAIL_MLKEM = {1: -71.0, 3: -84.0, 5: -88.0}   # printed as integers
# Caveat text given by the main session. Checked in the PDFs:
#  2021/193 Table 3, p.26: the highest tabulated P[F] is 2^-120 (LightSaber).
#  AFS-KEM Remark 1.1 p.5 and Sec 7.3 pp.25 to 26: per-session re-randomization argument,
#  informal (the Sec 7.3 text says "we suggest ... remain reasonable").
_BOOST_CAVEAT = ("static keys: failure boosting is studied for fixed keys only at "
                 "rates <= 2^-120 (2021/193, Table 3, p.26); risk at this rate not "
                 "quantified; AFS argues per-session re-randomization blocks it "
                 "(Sec 7.3, pp.25 to 26, informal)")


def _fail_pmake(params, l):
    if params == "AFS-MLKEM":
        return Failure(_PMAKE_FAIL_AFS[l], "sourced", AFS_T2)
    return Failure(_PMAKE_FAIL_MLKEM[l], "sourced", AFS_T2, _BOOST_CAVEAT)


# Failure rate of the underlying KEM, NOT a handshake failure rate.
_FIPS_FAIL = {1: -138.8, 3: -164.8, 5: -174.8}   # exactly as printed in FIPS 203 Table 1
_FIPS_FAIL_SRC = ("FIPS 203, Table 1, p.15 (PDF p.24): decapsulation failure rate of "
                  "the underlying ML-KEM, as printed; not a handshake failure rate")
_MAUL_FAIL = {1: -150.0, 3: -196.0, 5: -257.0}   # printed as integers
_MAUL_FAIL_SRC = ("DAKE 2025/1755, Table 5, p.20: delta of the underlying Maul KEM, "
                  "as printed (integers); not a handshake failure rate")
# Which ML-KEM level goes with each DAKE level is NOT stated in the DAKE text.
# It is inferred from sizes: Table 2, p.6 (ML-KEM column 800/1184/1568 pk) and
# Table 3, p.7 (DAKE msg 1 = 32 + 826 + 768 at level 1, i.e. an ML-KEM-512 ct).
# So level 1/3/5 uses ML-KEM-512/768/1024.
_DELTA_RULE = ("max of the two KEM failure rates (larger probability, larger log2); "
               "a union bound would give at most 2x, i.e. +1 bit; rule chosen, not "
               "from the paper. ML-KEM level = DAKE level (512/768/1024), inferred "
               "from sizes in DAKE Tables 2 and 3, not stated")


def _fail_mlkem(l, kem=""):
    return Failure(_FIPS_FAIL[l], "sourced", _FIPS_FAIL_SRC, kem=kem)


def _fail_maul(l, kem=""):
    return Failure(_MAUL_FAIL[l], "sourced", _MAUL_FAIL_SRC, kem=kem)


def _fail_two_kem(l):
    """Both component rates and delta_handshake = max. Returns (delta, components)."""
    comps = (_fail_mlkem(l, f"ML-KEM-{ML_NAME[l]}"), _fail_maul(l, "Maul"))
    d = max(c.log2 for c in comps)
    delta = Failure(d, "estimated", "max of the two sourced rates above",
                    kem="handshake", inputs=_DELTA_RULE)
    return delta, comps


# FrodoKEM (Glabush et al., 2025-10-07), Table 4, p.20: failure rate of the
# underlying (e)FrodoKEM. The brief said Table 1, but Table 1 prints no rate.
_FRODO_FAIL = {1: -138.7, 3: -199.6, 5: -252.5}
_FRODO_FAIL_SRC = ("FrodoKEM (Glabush et al., 2025-10-07), Table 4, p.20: failure rate of "
                   "the underlying (e)FrodoKEM, same for eFrodoKEM (p.15); not a "
                   "handshake failure rate")


def _fail_frodo(l):
    return Failure(_FRODO_FAIL[l], "sourced", _FRODO_FAIL_SRC)


# cpk has the structure of an ML-KEM-style pk. The structure is stated in the
# paper. The byte size (= |pk|) is inferred from the Table 1 totals, not printed.
_CPK_SRC = ("cpk = (seed_pk, t_s + t_e mod q): AFS-KEM 2026/1581, Sec 7.2, p.24; "
            "valid ML-KEM-style key pair: Sec 1.2, p.8; fn.19, p.25: 'the combined "
            "public key cpk follows the same structure as a valid ML-KEM public key'. "
            "Structure is stated; byte size = |pk| (Table 2, p.25) is inferred from "
            "the Table 1 totals, p.6")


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
    cpk = lambda n: Field(n, pk, "estimated", _CPK_SRC)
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
        Message(1, "initiator", (Field("cpkA", pk, "estimated", _CPK_SRC),),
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
                    AFS_T1_MLKEM_UAKE[l], AFS_T1, "AFS: 32 B MAC tag", _fail_mlkem(l))


def mlkem_ake(l: int) -> Protocol:
    """MLKEM-AKE, post-id. AFS Table 1 fn.1, p.6: 3 pk, 3 ct, 2 tags, four rounds.
    The message split is NOT stated in the PDF. Open question."""
    agg = ((3, _mlkem_pk(l)), (3, _mlkem_ct(l)), (2, _afs_tag()))
    return Protocol("MLKEM-AKE", "post-id", "mutual", l, "ML-KEM", (), 4,
                    "AFS-KEM Table 1 fn.1, p.6 (four rounds)", False, agg,
                    S.AFS_T1_MLKEM_AKE[l], AFS_T1, "AFS: 32 B MAC tag", _fail_mlkem(l))


def duake_postid(l: int) -> Protocol:
    """DUAKE, AFS post-id version. Fn.2, p.6: 2 Maul pk, 1 Maul ct, 1 tag.
    Three rounds. Message split NOT stated. Open question."""
    agg = ((2, _maul_pk(l)), (1, _maul_ct(l)), (1, _afs_tag()))
    return Protocol("DUAKE", "post-id", "unilateral", l, "Maul", (), 3,
                    "AFS-KEM Table 1 fn.1-2, p.6 (three rounds)", False, agg,
                    AFS_T1_DUAKE[l], AFS_T1, "AFS: 32 B MAC tag",
                    # DUAKE runs no ML-KEM (AFS Table 1 fn.2, p.6): Maul rate only.
                    _fail_maul(l, "Maul"))


def dake_postid(l: int) -> Protocol:
    """DAKE, AFS post-id version. Fn.2, p.6: DUAKE items + 1 ML-KEM pk,
    1 ML-KEM ct, 1 extra tag. Four rounds. Message split NOT stated."""
    agg = ((2, _maul_pk(l)), (1, _maul_ct(l)), (1, _mlkem_pk(l)),
           (1, _mlkem_ct(l)), (2, _afs_tag()))
    return Protocol("DAKE", "post-id", "mutual", l, "Maul+ML-KEM", (), 4,
                    "AFS-KEM Table 1 fn.1-2, p.6 (four rounds)", False, agg,
                    S.AFS_T1_DAKE[l], AFS_T1, "AFS: 32 B MAC tag",
                    _fail_two_kem(l)[0], failures=_fail_two_kem(l)[1])


# ------------------------------------------------ FrodoKEM post-id protocols
# Same constructions as MLKEM-AKE and MLKEM-UAKE. Only the KEM sizes change.
# No paper prints a Frodo AKE, so the total is our composition.
_FRODO_NO_PRINT = ("not printed: no paper prints a Frodo AKE; total is our composition, "
                   "same formula as AFS fn.1 / Fig. 3")
_FRODO_PARAMS = "FrodoKEM"


def frodo_ake(l: int, salted: bool = False) -> Protocol:
    """FRODO-AKE, post-id. Same as mlkem_ake (AFS Table 1 fn.1, p.6): 3 pk, 3 ct,
    2 tags, four rounds, split not stated. Mixed: 2 salted ct (static keys) and
    1 eFrodo ct (ephemeral key). Salted: 3 salted ct."""
    ct_part = ((3, _frodo_ct(l)),) if salted else \
        ((2, _frodo_ct(l, "FrodoKEM ct (salted, to static key)")),
         (1, _efrodo_ct(l, "eFrodoKEM ct (to ephemeral key)")))
    agg = ((3, _frodo_pk(l)),) + ct_part + ((2, _afs_tag()),)
    variant = "all 3 ct salted" if salted else "2 salted ct (static) + 1 eFrodo ct (ephemeral)"
    inputs = (f"3 pk + 3 ct + 2 x 32 B tags (AFS fn.1, p.6); {variant}; "
              "sizes FrodoKEM Table 5, p.20")
    return Protocol("FRODO-AKE-salted" if salted else "FRODO-AKE", "post-id", "mutual", l,
                    _FRODO_PARAMS, (), 4, "AFS-KEM Table 1 fn.1, p.6 (four rounds), same as MLKEM-AKE",
                    False, agg, None, _FRODO_NO_PRINT, "AFS: 32 B MAC tag",
                    _fail_frodo(l), total_label="estimated", total_inputs=inputs)


def frodo_uake(l: int, salted: bool = False) -> Protocol:
    """FRODO-UAKE, post-id. Same flow as mlkem_uake (AFS Fig. 3, p.7).
    m1 I->R pk_e, pkA | m2 R->I ct_e, ctA | m3 I->R tag. Mixed: ctA (static key)
    salted, ct_e (ephemeral key) eFrodo. Salted: both salted."""
    fig = "AFS-KEM 2026/1581, Fig. 3, p.7"
    ct_e = _frodo_ct(l, "ct_e (salted)") if salted else _efrodo_ct(l, "ct_e (eFrodo)")
    msgs = (
        Message(1, "initiator", (_frodo_pk(l, "pk_e"), _frodo_pk(l, "pkA")),
                "estimated", fig),
        Message(2, "responder", (ct_e, _frodo_ct(l, "ctA (salted)")), "estimated", fig),
        Message(3, "initiator", (_afs_tag("tagMAC"),), "estimated", fig,
                confirms_key_to="responder", confirm_source=fig),
    )
    variant = "ct_e and ctA salted" if salted else "ctA salted, ct_e eFrodo"
    inputs = (f"m1 = 2 pk, m2 = 2 ct, m3 = 32 B tag (AFS Fig. 3, p.7); {variant}; "
              "sizes FrodoKEM Table 5, p.20")
    return Protocol("FRODO-UAKE-salted" if salted else "FRODO-UAKE", "post-id",
                    "unilateral", l, _FRODO_PARAMS, msgs, 3,
                    "AFS-KEM Table 1 fn.1, p.6 and Fig. 3, p.7, same as MLKEM-UAKE",
                    True, (), None, _FRODO_NO_PRINT, "AFS: 32 B MAC tag",
                    _fail_frodo(l), total_label="estimated", total_inputs=inputs)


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
                    _fail_two_kem(l)[0],
                    "headers, certificates, transport framing (id_A is counted)",
                    failures=_fail_two_kem(l)[1])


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
                    "DAKE: one 32/48/64 B item per message",
                    # DUAKE runs no ML-KEM (DAKE Fig. 2, p.4): Maul rate only.
                    _fail_maul(l, "Maul"),
                    "headers, certificates, transport framing (id_A is counted)")


# ------------------------------------------------------------------ registry
def all_protocols():
    out = []
    for l in LEVELS:
        out += [mlkem_ake(l), dake_postid(l), pmake(l, "ML-KEM"), pmake(l, "AFS-MLKEM"),
                mlkem_uake(l), duake_postid(l), puake(l, "ML-KEM"), puake(l, "AFS-MLKEM"),
                dake_predist(l), duake_predist(l)]
    # FrodoKEM rows come last, so the order of the 30 older rows is unchanged.
    for l in LEVELS:
        out += [frodo_ake(l), frodo_ake(l, salted=True),
                frodo_uake(l), frodo_uake(l, salted=True)]
    return out

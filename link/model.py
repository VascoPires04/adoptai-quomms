"""Link model v1 (module 5, brief C2 in docs/context/briefs-2026-11-27.md).

Turns handshake bytes (handshake/messages.py) into packets, airtime and time to key.
All link inputs are `assumed` (see profiles.json). All outputs are `estimated`,
model name "link-model v1". No security numbers live here.

Equations (brief C2, section "Model"), message i of B_i bytes:
    n_i = ceil(B_i / P)
    W_i = B_i + n_i h          framing `variable` (default): last packet short
    W_i = n_i (P + h)          framing `fixed`: every packet padded to P
    a_i = 8 W_i / R * s_i      airtime of message i (fixed: 8 n_i (P+h)/R * s_i)
    T_i = t_p + a_i
  resend unit `packet`  : s_i = 1/(1-p)          (expected sends n_i/(1-p))
  resend unit `message` : s_i = 1/(1-p)^n_i      (expected sends n_i/(1-p)^n_i)
Both agree when n_i = 1.
    T_key = sum_{i <= c} T_i, c = last key-confirming message among the counted ones
            (None when no counted message confirms a key)
    T_hs  = sum over all counted messages
    A = sum a_i;  airtime per day = A r;  duty cycle = A r / 86400
Constraint mode:
    R_min = 8 sum_i W_i s_i / (T_max - n t_p),  valid only if T_max > n t_p.
  fixed framing : numerator 8 sum n_i (P+h) s_i  (the brief's formula)
  variable      : numerator 8 sum (B_i + n_i h) s_i  (same derivation, W_i from above)
  n = number of messages inside T_key (target "key") or all counted (target "hs").

LIMITS (state them with every result):
  * Framing is an assumed input. `variable` ignores padding. `fixed` pads. `wire_bytes`
    is always the unpadded count B + n h, `padded_bytes` is n (P+h).
  * 1/(1-p) is the expected number of sends. It ignores retransmit timeouts and ACK
    delay. Track E measures the timeout effect.
  * Half duplex: messages go one after the other, each waits for the previous one.
  * Loss is independent per packet. Headers h are the same on every packet.
  * Rows without a per-message split use the total (see `_unsplit`). They are a
    lower bound.

Choices made where the brief is silent (open questions, reported to the caller):
  * Optional messages (DAKE msg 3) are out by default. A flag includes them.
  * Key confirmation. Key-confirming messages are looked up among the counted messages
    only. If none is left (DUAKE predist without msg 3), t_key is None (empty in CSV)
    and t_key_note is "no key confirmation". `link_rows` adds the with-msg-3 variant
    as its own row (column `variant`) where the base row has no key confirmation
    (DUAKE predist). DAKE predist already confirms at msg 2, so no extra row unless
    `with_msg3="all"`. In `fits`, a row with t_key None FAILS max_t_key_s
    ("max_t_key_s (no key confirmation)"): it gives no key, so it has no time to key.
  * Unsplit rows (MLKEM-AKE, post-id DAKE, post-id DUAKE) use the `packet` formula
    for both resend units (the `message` formula on the total is not a lower bound).
    Packets = max(n, ceil(total / P)). Wire bytes: variable total + packets h,
    fixed packets (P+h). Both are lower bounds on the real sum over messages
    (sum ceil(B_i/P) >= max(n, ceil(total/P)); sum B_i = total). T_key = T_hs there
    because the key-confirming index is unknown. `resend_unit_applied` shows the unit.
  * max_packets counts the whole counted handshake, not only the part up to T_key.
"""
import json
import math
import os
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Tuple

from handshake.messages import all_protocols

MODEL = "link-model v1"
INPUT_LABEL = "assumed"
OUTPUT_LABEL = "estimated"
RESEND_UNITS = ("packet", "message")
FRAMINGS = ("variable", "fixed")
DAY_S = 86400.0
_HERE = os.path.dirname(os.path.abspath(__file__))


@dataclass(frozen=True)
class Profile:
    name: str
    R: float            # bit/s
    t_p: float          # one-way delay, s
    P: int              # payload bytes per packet
    h: int              # header bytes per packet
    p: float            # packet loss, 0 <= p < 1
    r: float = 24.0     # rekeys per day
    resend_unit: str = "packet"
    framing: str = "variable"
    why: str = ""

    def __post_init__(self):
        if not (0 <= self.p < 1):
            raise ValueError("p must satisfy 0 <= p < 1")
        if self.R <= 0 or self.P <= 0 or self.h < 0 or self.t_p < 0:
            raise ValueError("need R > 0, P > 0, h >= 0, t_p >= 0")
        if self.resend_unit not in RESEND_UNITS:
            raise ValueError("resend_unit must be 'packet' or 'message'")
        if self.framing not in FRAMINGS:
            raise ValueError("framing must be 'variable' or 'fixed'")

    def inputs(self) -> dict:
        return {"profile": self.name, "R_bps": self.R, "t_p_s": self.t_p, "P": self.P,
                "h": self.h, "p": self.p, "r_per_day": self.r,
                "resend_unit": self.resend_unit, "framing": self.framing, "input_label": INPUT_LABEL}


def load_profiles(path: Optional[str] = None) -> Dict[str, Profile]:
    with open(path or os.path.join(_HERE, "profiles.json")) as f:
        d = json.load(f)
    out = {}
    for e in d["profiles"]:
        out[e["name"]] = Profile(e["name"], e["R"], e["t_p"], e["P"], e["h"], e["p"],
                                 e.get("r", 24), e.get("resend_unit", "packet"),
                                 e.get("framing", "variable"), e.get("why", ""))
    return out


# ------------------------------------------------------------ primitives
def n_packets(nbytes: int, P: int) -> int:
    """n_i = ceil(B_i / P)."""
    return -(-nbytes // P)


def send_factor(n: int, p: float, unit: str) -> float:
    """s_i: 1/(1-p) for 'packet', 1/(1-p)^n for 'message'."""
    if unit == "packet":
        return 1.0 / (1.0 - p)
    if unit == "message":
        return 1.0 / (1.0 - p) ** n
    raise ValueError(unit)


def expected_sends(n: int, p: float, unit: str) -> float:
    """Expected packet sends for a message of n packets (brief, 'Resend unit')."""
    return n * send_factor(n, p, unit)




def send_bytes(nbytes: int, n: int, prof: Profile) -> int:
    """W_i, bytes on the air for one send of an n-packet, nbytes message.
    variable: nbytes + n h. fixed: n (P + h)."""
    if prof.framing == "variable":
        return nbytes + n * prof.h
    return n * (prof.P + prof.h)


def airtime(nbytes: int, prof: Profile, unit: Optional[str] = None) -> float:
    """a_i = 8 W_i / R * s_i (W_i by framing, s_i by resend unit)."""
    n = n_packets(nbytes, prof.P)
    return 8.0 * send_bytes(nbytes, n, prof) / prof.R * send_factor(n, prof.p, unit or prof.resend_unit)


# ------------------------------------------------------------ forward model
def _plan(proto, include_optional: bool):
    """Split protocols: (counted messages, c or None, note).
    c = max key-confirming index among the counted messages, None if there is none."""
    counted = [m for m in proto.messages if include_optional or not m.optional]
    conf = [i for i in (proto.key_confirm_msgs or ()) if i in {m.index for m in counted}]
    if conf:
        return counted, max(conf), "T_key up to last key-confirming message"
    return counted, None, "no key confirmation"


def _unsplit_items(proto, prof: Profile):
    """One pseudo item for the total. Packets = max(n, ceil(total/P)). Lower bound.
    Always the `packet` resend formula. Returns (npk, W, n_messages)."""
    npk = max(proto.n_messages, n_packets(proto.total, prof.P))
    return npk, send_bytes(proto.total, npk, prof), proto.n_messages


def forward(proto, prof: Profile, include_optional: bool = False) -> dict:
    """One output row for one protocol and one profile (brief C2, 'Model').

    Keys: protocol identity, variant, link inputs (prof.inputs()), n_messages_counted,
    packets (whole counted handshake), wire_bytes (unpadded B + n h), padded_bytes
    n (P+h), framed_bytes (bytes per send under the profile framing), airtime_s (A),
    t_key_s (None if no key confirmation), t_hs_s, airtime_per_day_s, duty_cycle,
    split_known, bound, resend_unit_applied, t_key_note, label, model.
    """
    P, h = prof.P, prof.h
    has_opt = any(m.optional for m in proto.messages)
    row = {
        "protocol": proto.name, "setting": proto.setting, "auth": proto.auth,
        "level": proto.level, "params": proto.params,
        "variant": "with msg 3" if (include_optional and has_opt) else "base",
        "payload_bytes": proto.total_with_optional if include_optional and proto.split_known else proto.total,
        "include_optional": include_optional,
    }
    row.update(prof.inputs())
    if proto.split_known:
        counted, c, note = _plan(proto, include_optional)
        ns, ts, wire, framed = [], [], 0, 0
        for m in counted:
            n = n_packets(m.nbytes, P)
            ns.append(n)
            ts.append(airtime(m.nbytes, prof))
            wire += m.nbytes + h * n
            framed += send_bytes(m.nbytes, n, prof)
        a_tot = sum(ts)
        t_hs = sum(prof.t_p + a for a in ts)
        t_key = None if c is None else sum(prof.t_p + a for m, a in zip(counted, ts) if m.index <= c)
        row.update(n_messages_counted=len(counted), packets=sum(ns),
                   wire_bytes=wire, padded_bytes=sum(ns) * (P + h), framed_bytes=framed,
                   bound="exact", resend_unit_applied=prof.resend_unit, t_key_note=note)
    else:
        # Unsplit: total and n_messages only (messages.py: split_known False).
        npk, W, n_msg = _unsplit_items(proto, prof)
        a_tot = 8.0 * W / prof.R * send_factor(npk, prof.p, "packet")
        t_hs = t_key = n_msg * prof.t_p + a_tot
        row.update(n_messages_counted=n_msg, packets=npk, wire_bytes=proto.total + h * npk,
                   padded_bytes=npk * (P + h), framed_bytes=W, bound="lower bound",
                   resend_unit_applied="packet",
                   t_key_note="no split: n_messages * t_p + airtime of the total; "
                              "key confirmation index unknown, T_key = T_hs")
    row.update(split_known=proto.split_known, airtime_s=a_tot, t_key_s=t_key, t_hs_s=t_hs,
               airtime_per_day_s=a_tot * prof.r, duty_cycle=a_tot * prof.r / DAY_S,
               label=OUTPUT_LABEL, model=MODEL)
    return row


def link_rows(prof: Profile, protocols=None, include_optional: bool = False,
              with_msg3: str = "auto") -> List[dict]:
    """All rows for one profile. Adds the with-msg-3 variant as its own row.

    with_msg3 "auto": only where the base row has no key confirmation (DUAKE predist).
    "all": for every protocol with an optional message (adds DAKE predist). "none": never.
    Ignored when include_optional is True (every optional message is already in).
    """
    out = []
    for proto in (protocols if protocols is not None else all_protocols()):
        base = forward(proto, prof, include_optional)
        out.append(base)
        if include_optional or with_msg3 == "none" or not any(m.optional for m in proto.messages):
            continue
        if with_msg3 == "all" or base["t_key_s"] is None:
            out.append(forward(proto, prof, True))
    return out


# ------------------------------------------------------------ constraint mode
def min_bitrate(proto, prof: Profile, t_max: float, include_optional: bool = False,
                target: str = "key") -> dict:
    """R_min = 8 sum_i W_i s_i / (T_max - n t_p) (brief C2, constraint mode 2).

    W_i = n_i (P+h) for fixed framing (the brief's formula), B_i + n_i h for variable
    framing (same derivation). n = number of messages inside T_key (target "key") or
    all counted messages (target "hs"). Returns {"R_min_bps": float, "reason": ""} or
    {"R_min_bps": None, "reason": ...}. Never inf or a negative rate. Target "key" on a
    row with no key confirmation returns None and "no key confirmation".
    """
    if proto.split_known:
        counted, c, _ = _plan(proto, include_optional)
        if target == "key":
            if c is None:
                return {"R_min_bps": None, "reason": "no key confirmation"}
            sel = [m for m in counted if m.index <= c]
        else:
            sel = counted
        work = 0.0
        for m in sel:
            n = n_packets(m.nbytes, prof.P)
            work += send_bytes(m.nbytes, n, prof) * send_factor(n, prof.p, prof.resend_unit)
        n_msg = len(sel)
    else:
        npk, W, n_msg = _unsplit_items(proto, prof)
        work = W * send_factor(npk, prof.p, "packet")
    floor = n_msg * prof.t_p
    if not t_max > floor:
        return {"R_min_bps": None,
                "reason": f"delay floor n t_p = {floor:g} s exceeds T_max = {t_max:g} s"}
    return {"R_min_bps": 8.0 * work / (t_max - floor), "reason": ""}


def _security_lookup(security, row):
    """security[(key, level)] -> bits or dict(bits, label, source).
    key is tried as 'name/setting/auth/params', then as the bare protocol name."""
    if not security:
        return None
    for k in (f'{row["protocol"]}/{row["setting"]}/{row["auth"]}/{row["params"]}', row["protocol"]):
        if (k, row["level"]) in security:
            v = security[(k, row["level"])]
            return v if isinstance(v, dict) else {"bits": v, "label": "", "source": ""}
    return None


def fits(limits: dict, prof: Profile, protocols=None, security=None,
         include_optional: bool = False, with_msg3: str = "auto") -> List[dict]:
    """Rows that meet every limit given, with the failed limits listed (brief, mode 1).

    limits keys (all optional): max_t_key_s, max_airtime_per_day_s, max_packets
    (packets of the whole counted handshake), min_security_bits.
    Returns every row from `link_rows` with `fits` (bool) and `failed` (list of names).
    A row with t_key None (no key confirmation) fails max_t_key_s, listed as
    "max_t_key_s (no key confirmation)": it never confirms a key, so no time to key
    can be claimed. A missing security entry gives security_bits "unknown" and fails
    min_security_bits. It is never a pass.
    """
    out = []
    for row in link_rows(prof, protocols, include_optional, with_msg3):
        failed = []
        if "max_t_key_s" in limits:
            if row["t_key_s"] is None:
                failed.append("max_t_key_s (no key confirmation)")
            elif not row["t_key_s"] <= limits["max_t_key_s"]:
                failed.append("max_t_key_s")
        if "max_airtime_per_day_s" in limits and not row["airtime_per_day_s"] <= limits["max_airtime_per_day_s"]:
            failed.append("max_airtime_per_day_s")
        if "max_packets" in limits and not row["packets"] <= limits["max_packets"]:
            failed.append("max_packets")
        sec = _security_lookup(security, row)
        row["security_bits"] = sec["bits"] if sec else "unknown"
        row["security_label"] = sec["label"] if sec else "unknown"
        row["security_source"] = sec["source"] if sec else ""
        if "min_security_bits" in limits and not (sec and sec["bits"] >= limits["min_security_bits"]):
            failed.append("min_security_bits" if sec else "min_security_bits (unknown)")
        row["fits"] = not failed
        row["failed"] = failed
        out.append(row)
    return out

"""Link model v1 (module 5, brief C2 in docs/context/briefs-2026-11-27.md).

Turns handshake bytes (handshake/messages.py) into packets, airtime and time to key.
All link inputs are `assumed` (see profiles.json). All outputs are `estimated`,
model name "link-model v1". No security numbers live here.

Wording that applies to every time in this module:
  * t_key and t_hs are an expected value, no ARQ timeout. They are a lower bound
    when p > 0.
  * R is the net information rate (after any FEC).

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
            (None when no counted message confirms a key, or when the split is unknown)
    T_hs  = sum over all counted messages
    A = sum a_i;  airtime per day = A r;  duty cycle = A r / 86400
Constraint mode:
    R_min = 8 sum_i W_i s_i / (T_max - n t_p),  valid only if T_max > n t_p.
  fixed framing : numerator 8 sum n_i (P+h) s_i  (the brief's formula)
  variable      : numerator 8 sum (B_i + n_i h) s_i  (same derivation, W_i from above)
  n = number of messages inside T_key (target "key") or all counted (target "hs").

LIMITS (state them with every result):
  * Framing is an assumed input. `variable` has no padding by assumption. `fixed` pads. `unpadded_bytes`
    is always the unpadded count B + n h, `padded_bytes` is n (P+h).
  * 1/(1-p) is the expected number of sends. It ignores retransmit timeouts and ACK
    delay. Track E measures the timeout effect.
  * Half duplex: messages go one after the other, each waits for the previous one.
  * Loss is independent per packet. Headers h are the same on every packet.
  * Rows without a per-message split use the total (see `_unsplit_items`). Their
    `bound` is "lower bound". The bound applies to t_hs, packets and airtime (and so
    to everything derived from them: airtime per day, duty cycle, R_min with target
    "hs"). Their t_key is empty: the key confirming message is unknown.

Choices made where the brief is silent (open questions, reported to the caller):
  * Optional messages (DAKE msg 3) are out by default. A flag includes them.
  * Key confirmation. Key-confirming messages are looked up among the counted messages
    only. If none is left (DUAKE predist without msg 3), t_key is None (empty in CSV)
    and t_key_note is "no key confirmation". `link_rows` adds the with-msg-3 variant
    as its own row (column `variant`) where the base row has no key confirmation
    (DUAKE predist). DAKE predist already confirms at msg 2, so no extra row unless
    `with_msg3="all"`. Split row with t_key None: `fits` gives max_t_key_s "fail"
    (it gives no key, so it has no time to key).
  * Unsplit rows (MLKEM-AKE, post-id DAKE, post-id DUAKE) use the `packet` formula
    for both resend units (the `message` formula on the total is not a lower bound).
    Packets = max(n, ceil(total / P)). Unpadded bytes: total + packets h.
    Both are lower bounds on the real sum over messages
    (sum ceil(B_i/P) >= max(n, ceil(total/P)); sum B_i = total). t_key is None with
    t_key_note "key confirmation index unknown" (T_key is not T_hs: it may be smaller).
    t_hs = n_messages t_p + airtime of the total, a lower bound. `fits` gives
    max_t_key_s "unknown" on these rows. `resend_unit_applied` shows the unit.
  * max_packets counts the whole counted handshake, not only the part up to T_key.
  * `fits` status rules: see `fits`.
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
    packets (whole counted handshake), unpadded_bytes (B + n h), padded_bytes
    n (P+h), framed_bytes (bytes per send under the profile framing), airtime_s (A),
    t_key_s (None if no key confirmation or split unknown), t_hs_s (expected value, no ARQ
    timeout, lower bound when p > 0, and when bound is "lower bound"), airtime_per_day_s, duty_cycle,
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
        ns, ts, unpadded, framed = [], [], 0, 0
        for m in counted:
            n = n_packets(m.nbytes, P)
            ns.append(n)
            ts.append(airtime(m.nbytes, prof))
            unpadded += m.nbytes + h * n
            framed += send_bytes(m.nbytes, n, prof)
        a_tot = sum(ts)
        t_hs = sum(prof.t_p + a for a in ts)
        t_key = None if c is None else sum(prof.t_p + a for m, a in zip(counted, ts) if m.index <= c)
        row.update(n_messages_counted=len(counted), packets=sum(ns),
                   unpadded_bytes=unpadded, padded_bytes=sum(ns) * (P + h), framed_bytes=framed,
                   bound="exact", resend_unit_applied=prof.resend_unit, t_key_note=note)
    else:
        # Unsplit: total and n_messages only (messages.py: split_known False).
        npk, W, n_msg = _unsplit_items(proto, prof)
        a_tot = 8.0 * W / prof.R * send_factor(npk, prof.p, "packet")
        t_hs, t_key = n_msg * prof.t_p + a_tot, None
        row.update(n_messages_counted=n_msg, packets=npk, unpadded_bytes=proto.total + h * npk,
                   padded_bytes=npk * (P + h), framed_bytes=W, bound="lower bound",
                   resend_unit_applied="packet",
                   t_key_note="key confirmation index unknown")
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
    all counted messages (target "hs"). Returns
    {"R_min_bps": float or None, "reason": str, "bound": "exact" or "lower bound"}.
    Never inf or a negative rate.
    Target "key": None with reason "no key confirmation" (split row, none counted) or
    "key confirmation index unknown" (unsplit row).
    Target "hs" on an unsplit row works. The work term is a lower bound (see the
    module LIMITS) and the delay floor n t_p is exact, so R_min is a LOWER bound on the
    rate needed: `bound` is "lower bound". Rates, like times, are for an expected
    value with no ARQ timeout, and R is the net information rate (after any FEC).
    """
    bound = "exact" if proto.split_known else "lower bound"
    if proto.split_known:
        counted, c, _ = _plan(proto, include_optional)
        if target == "key":
            if c is None:
                return {"R_min_bps": None, "reason": "no key confirmation", "bound": bound}
            sel = [m for m in counted if m.index <= c]
        else:
            sel = counted
        work = 0.0
        for m in sel:
            n = n_packets(m.nbytes, prof.P)
            work += send_bytes(m.nbytes, n, prof) * send_factor(n, prof.p, prof.resend_unit)
        n_msg = len(sel)
    else:
        if target == "key":
            return {"R_min_bps": None, "reason": "key confirmation index unknown", "bound": bound}
        npk, W, n_msg = _unsplit_items(proto, prof)
        work = W * send_factor(npk, prof.p, "packet")
    floor = n_msg * prof.t_p
    if not t_max > floor:
        return {"R_min_bps": None, "bound": bound,
                "reason": f"delay floor n t_p = {floor:g} s exceeds T_max = {t_max:g} s"}
    return {"R_min_bps": 8.0 * work / (t_max - floor), "reason": "", "bound": bound}


# ------------------------------------------------------------ fits
PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"
LOWER_BOUND, NO_LIMITS = "lower bound", "no limits"
LABELS = ("measured", "sourced", "estimated", "assumed", "unknown")
SEC_FIELDS = ("bits", "label", "source")


def row_id(row) -> tuple:
    """Full row id used as the security key: (protocol, params, setting, auth, level)."""
    return (row["protocol"], row["params"], row["setting"], row["auth"], row["level"])


def _check_security(security, ids):
    """Validate security = {(protocol, params, setting, auth, level): {bits, label, source}}.
    Raises ValueError for a key that is not a 5-tuple or matches no row, an entry that
    is not a dict, a bits value that is not a number, or an empty or missing label or
    source. No name-only or partial lookups."""
    for k, v in (security or {}).items():
        if not (isinstance(k, tuple) and len(k) == 5):
            raise ValueError(f"security key {k!r} must be (protocol, params, setting, auth, level)")
        if k not in ids:
            raise ValueError(f"security key {k!r} matches no row")
        if not isinstance(v, dict):
            raise ValueError(f"security entry for {k!r} must be a dict with bits, label, source")
        bits = v.get("bits")
        if isinstance(bits, bool) or not isinstance(bits, (int, float)):
            raise ValueError(f"security entry for {k!r}: bits must be a number")
        if not math.isfinite(bits):
            raise ValueError(f"security entry for {k!r}: bits must be finite")
        if v.get("label") not in LABELS:
            raise ValueError(f"security entry for {k!r}: label must be one of {LABELS}")
        if v["label"] == "unknown":
            raise ValueError(f"security entry for {k!r}: label unknown cannot carry bits")
        for f in ("label", "source"):
            if not (isinstance(v.get(f), str) and v[f].strip()):
                raise ValueError(f"security entry for {k!r}: {f} is missing or empty")


_LB_TIME = "time ignores the ARQ timeout (p > 0): lower bound"
_LB_PACKETS = "packets count first sends only (p > 0): lower bound"


def _max_status(value, limit, exact, lb_reason=None):
    """Status of `value <= limit`. value is exact: pass or fail. value is only a lower
    bound on the true value: value > limit is a definite fail (the true value is at
    least as large), value <= limit is unknown (the true value may be larger).
    lb_reason set (exact row, p > 0, value a lower bound by construction): value > limit
    is fail, else "lower bound" with that reason, never pass."""
    if exact:
        if lb_reason and value > limit:
            return FAIL, "lower bound already exceeds the limit"
        if lb_reason:
            return LOWER_BOUND, lb_reason
        return (PASS if value <= limit else FAIL), ""
    if value > limit:
        return FAIL, "lower bound already exceeds the limit"
    return UNKNOWN, "lower bound is within the limit, the true value may be higher"


def fits(limits: dict, prof: Profile, protocols=None, security=None,
         include_optional: bool = False, with_msg3: str = "auto") -> List[dict]:
    """Rows against every limit given. Compare only rows of one (setting, auth): callers
    must group the output by (setting, auth) first (settings are never ranked together).

    limits keys (all optional): max_t_key_s, max_t_hs_s, max_airtime_per_day_s,
    max_packets (packets of the whole counted handshake), min_security_bits.
    Times are expected values, no ARQ timeout (lower bound when p > 0).

    Each row of `link_rows` is returned with:
      limit_status  {limit name: "pass" | "fail" | "unknown" | "lower bound"} for the
                    limits given
      limit_reason  {limit name: text} (empty text for a plain pass or fail)
      result        "no limits" if `limits` is empty. Else "fail" if any limit fails, else
                    "unknown" if any is unknown, else "lower bound" if any is a lower
                    bound, else "pass".
      failed, unknown, lower_bound   lists of limit names with that status
      security_bits, security_label, security_source ("unknown", "unknown", "" if no entry)

    Per-limit rules:
      Time limits (max_t_key_s, max_t_hs_s) on an exact row with p > 0: times ignore
        the ARQ timeout, so they are lower bounds. value > limit: fail. Else status
        "lower bound", never pass. With p = 0 the rules below apply unchanged.
      max_packets on an exact row with p > 0: packets count first sends only, so the
        same rule applies (fail if above, else "lower bound"). max_airtime_per_day_s
        already includes expected resends (via s_i), so it keeps pass or fail.
      max_t_key_s: split row with t_key None (no key confirmation): fail ("no key
        confirmation"). Unsplit row (t_key empty, index unknown): unknown. Otherwise
        exact: pass if t_key <= limit, else fail.
      max_t_hs_s, max_airtime_per_day_s, max_packets: exact row: pass or fail. Unsplit
        row (bound "lower bound"): the value is a lower bound, so value > limit is fail
        and value <= limit is unknown, never pass.
      min_security_bits: entry present: pass if bits >= limit else fail. No entry:
        unknown.

    security: {(protocol, params, setting, auth, level): {"bits", "label", "source"}}.
    The key is the full row id (see `row_id`). Raises ValueError for a missing or empty
    label or source, a label not in LABELS (measured, sourced, estimated, assumed,
    unknown), label "unknown" (it cannot carry bits), a non-numeric, NaN or infinite bits, or a key that matches no row.
    """
    rows = link_rows(prof, protocols, include_optional, with_msg3)
    _check_security(security, {row_id(r) for r in rows})
    out = []
    for row in rows:
        exact = row["bound"] == "exact"
        lossy = row["p"] > 0
        lb_t = _LB_TIME if lossy else None
        lb_p = _LB_PACKETS if lossy else None
        st, why = {}, {}

        def put(name, res):
            st[name], why[name] = res

        if "max_t_key_s" in limits:
            if row["t_key_s"] is not None:
                put("max_t_key_s", _max_status(row["t_key_s"], limits["max_t_key_s"], True, lb_t))
            elif row["split_known"]:
                put("max_t_key_s", (FAIL, "no key confirmation"))
            else:
                put("max_t_key_s", (UNKNOWN, "key confirmation index unknown"))
        if "max_t_hs_s" in limits:
            put("max_t_hs_s", _max_status(row["t_hs_s"], limits["max_t_hs_s"], exact, lb_t))
        if "max_airtime_per_day_s" in limits:
            put("max_airtime_per_day_s",
                _max_status(row["airtime_per_day_s"], limits["max_airtime_per_day_s"], exact))
        if "max_packets" in limits:
            put("max_packets", _max_status(row["packets"], limits["max_packets"], exact, lb_p))
        sec = (security or {}).get(row_id(row))
        row["security_bits"] = sec["bits"] if sec else "unknown"
        row["security_label"] = sec["label"] if sec else "unknown"
        row["security_source"] = sec["source"] if sec else ""
        if "min_security_bits" in limits:
            if sec:
                put("min_security_bits", (PASS if sec["bits"] >= limits["min_security_bits"] else FAIL, ""))
            else:
                put("min_security_bits", (UNKNOWN, "no security entry for this row"))
        row["limit_status"], row["limit_reason"] = st, why
        row["failed"] = [k for k, v in st.items() if v == FAIL]
        row["unknown"] = [k for k, v in st.items() if v == UNKNOWN]
        row["lower_bound"] = [k for k, v in st.items() if v == LOWER_BOUND]
        if not limits:
            row["result"] = NO_LIMITS
        elif row["failed"]:
            row["result"] = FAIL
        elif row["unknown"]:
            row["result"] = UNKNOWN
        elif row["lower_bound"]:
            row["result"] = LOWER_BOUND
        else:
            row["result"] = PASS
        out.append(row)
    return out

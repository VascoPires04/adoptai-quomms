"""Tests for link/model.py. Stdlib only. See brief C2, tests 1 to 11."""
import math
from dataclasses import replace

from handshake.messages import all_protocols
from link.model import (Profile, airtime, expected_sends, fits, forward, load_profiles,
                        min_bitrate, n_packets, link_rows, send_bytes)

BIG = 10 ** 7
PROTOS = all_protocols()


def prof(**kw):
    d = dict(name="t", R=2400, t_p=0.27, P=1000, h=28, p=0.0, r=24, resend_unit="packet",
             framing="variable")
    d.update(kw)
    return Profile(**d)


def get(name, level, setting, auth, params=None):
    for q in PROTOS:
        if (q.name, q.level, q.setting, q.auth) == (name, level, setting, auth) and \
           (params is None or q.params == params):
            return q
    raise KeyError((name, level, setting, auth, params))


def test_1_sanity_4s():
    # variable framing: any P >= 1200 gives 4.0 s. fixed framing: only P = 1200.
    for P in (1200, 1472, 5000):
        assert abs(airtime(1200, prof(P=P, h=0, t_p=0)) - 4.0) < 1e-12
    assert abs(airtime(1200, prof(P=1200, h=0, t_p=0, framing="fixed")) - 4.0) < 1e-12
    assert airtime(1200, prof(P=1472, h=0, t_p=0, framing="fixed")) > 4.0


def test_2_wire_bytes_equal_printed_totals():
    p = prof(P=BIG, h=0)
    assert len(PROTOS) == 30
    for q in PROTOS:
        r = forward(q, p)
        assert r["wire_bytes"] == q.total, (q.name, q.level, q.setting, q.auth)
        if q.setting == "predistributed":   # DAKE Table 3, with the optional msg 3
            assert forward(q, p, include_optional=True)["wire_bytes"] == q.printed_total
        if q.setting == "post-id":   # AFS Table 1, 24 rows
            assert r["wire_bytes"] == q.printed_total


def test_3_packets():
    assert n_packets(1568, 1000) == 2
    assert n_packets(1000, 1000) == 1 and n_packets(1001, 1000) == 2


def test_4_inverse_both_units_both_framings():
    for framing in ("variable", "fixed"):
        for unit in ("packet", "message"):
            for q in PROTOS:
                for opt in (False, True):
                    for t_p in (0.0, 0.02, 0.27):
                        pr = prof(p=0.05, t_p=t_p, resend_unit=unit, framing=framing)
                        row = forward(q, pr, opt)
                        if row["t_key_s"] is None:       # no key confirmation
                            assert min_bitrate(q, pr, 30.0, opt)["reason"] == "no key confirmation"
                            continue
                        tmax = row["n_messages_counted"] * t_p + 30.0
                        n_key = row["n_messages_counted"] if not q.split_known else None
                        if q.split_known:
                            c = max(i for i in q.key_confirm_msgs
                                    if opt or not q.messages[i - 1].optional)
                            n_key = c
                            tmax = n_key * t_p + 30.0
                        rm = min_bitrate(q, pr, tmax, opt)["R_min_bps"]
                        assert abs(forward(q, replace(pr, R=rm), opt)["t_key_s"] - tmax) < 1e-9
                        # target hs: T_hs at R_min equals T_max
                        tm2 = row["n_messages_counted"] * t_p + 30.0
                        r2 = min_bitrate(q, pr, tm2, opt, target="hs")["R_min_bps"]
                        assert abs(forward(q, replace(pr, R=r2), opt)["t_hs_s"] - tm2) < 1e-9
    q = get("pMAKE", 1, "post-id", "mutual", "ML-KEM")
    pr = prof()
    for tmax in (1.08, 0.5, 0.0):
        res = min_bitrate(q, pr, tmax)
        assert res["R_min_bps"] is None and "delay floor" in res["reason"]


def test_5_geo_floor():
    q = get("pMAKE", 1, "post-id", "mutual", "ML-KEM")
    for R in (2400, 1e6, 1e12):
        assert forward(q, prof(R=R))["t_key_s"] >= 1.08 - 1e-9


def test_6_loss_doubles_airtime_not_delay():
    for q in PROTOS:
        a = forward(q, prof(p=0.0, t_p=0.27))
        b = forward(q, prof(p=0.5, t_p=0.27, resend_unit="packet"))
        assert abs(b["airtime_s"] - 2 * a["airtime_s"]) < 1e-9
        # delay part: take R very large, airtime vanishes
        fa = forward(q, prof(p=0.0, R=1e15))["t_hs_s"]
        fb = forward(q, prof(p=0.5, R=1e15))["t_hs_s"]
        assert abs(fa - fb) < 1e-6


def test_7_unsplit_rows_are_lower_bound():
    n_un = 0
    for q in PROTOS:
        r = forward(q, prof())
        assert r["split_known"] == q.split_known
        assert r["bound"] == ("exact" if q.split_known else "lower bound")
        n_un += not q.split_known
    assert n_un == 9   # MLKEM-AKE, DAKE post-id, DUAKE post-id at 3 levels


def test_8_resend_unit():
    assert abs(expected_sends(8, 0.1, "packet") - 8 / 0.9) < 1e-12
    assert abs(expected_sends(8, 0.1, "message") - 8 / 0.9 ** 8) < 1e-12
    assert round(expected_sends(8, 0.1, "packet"), 1) == 8.9
    assert round(expected_sends(8, 0.1, "message"), 1) == 18.6
    for nb in (1, 500, 1000):
        a = airtime(nb, prof(p=0.1, resend_unit="packet"))
        b = airtime(nb, prof(p=0.1, resend_unit="message"))
        assert abs(a - b) < 1e-12
    assert airtime(8000, prof(p=0.1, resend_unit="message")) > airtime(8000, prof(p=0.1))


def test_9_framing():
    v, f = prof(h=28), prof(h=28, framing="fixed")
    assert send_bytes(32, 1, v) == 60 and send_bytes(32, 1, f) == 1028
    assert abs(airtime(32, v) - 8 * 60 / 2400) < 1e-12
    assert abs(airtime(32, f) - 8 * 1028 / 2400) < 1e-12
    a = forward(get("pMAKE", 1, "post-id", "mutual", "AFS-MLKEM"), v)["airtime_s"]
    b = forward(get("pMAKE", 1, "post-id", "mutual", "ML-KEM"), v)["airtime_s"]
    assert a > b


def test_10_unsplit_lower_bound_packets():
    q = get("MLKEM-AKE", 1, "post-id", "mutual")
    assert q.n_messages == 4 and q.total == 4768 and not q.split_known
    assert forward(q, prof(P=1000))["packets"] == 5      # max(4, 5)
    assert forward(q, prof(P=2000))["packets"] == 4      # max(4, 3)
    for unit in ("packet", "message"):
        assert forward(q, prof(resend_unit=unit))["resend_unit_applied"] == "packet"
    # variable wire bytes: total + packets h
    assert forward(q, prof(P=2000))["wire_bytes"] == 4768 + 4 * 28


def test_key_confirmation_rows():
    pr = prof()
    u = get("DUAKE", 1, "predistributed", "unilateral")
    r = forward(u, pr)
    assert r["t_key_s"] is None and r["t_key_note"] == "no key confirmation"
    assert r["t_hs_s"] > 0
    rows = [x for x in link_rows(pr) if x["protocol"] == "DUAKE" and x["level"] == 1
            and x["setting"] == "predistributed"]
    assert [x["variant"] for x in rows] == ["base", "with msg 3"]
    assert rows[1]["t_key_s"] is not None
    assert len(link_rows(pr)) == 30 + 3                   # one extra DUAKE row per level
    assert len(link_rows(pr, with_msg3="all")) == 36      # DAKE predist too
    # fits: a row without key confirmation fails a T_key limit, not a pass
    res = fits({"max_t_key_s": 1e9}, pr)
    base = [x for x in res if x["protocol"] == "DUAKE" and x["variant"] == "base"
            and x["setting"] == "predistributed"]
    assert all((not x["fits"]) and x["failed"] == ["max_t_key_s (no key confirmation)"] for x in base)
    # max_packets counts the whole handshake
    d = get("DAKE", 1, "predistributed", "mutual")
    assert forward(d, pr)["packets"] == sum(n_packets(m.nbytes, 1000) for m in d.messages if not m.optional)


def test_11_settings_kept_apart():
    # Each protocol identity is unique. The model never ranks across settings.
    ids = {(q.name, q.level, q.setting, q.auth, q.params) for q in PROTOS}
    assert len(ids) == len(PROTOS)
    for q in PROTOS:
        r = forward(q, prof())
        assert (r["setting"], r["auth"]) == (q.setting, q.auth)


def test_optional_and_key_confirm_choices():
    d = get("DAKE", 1, "predistributed", "mutual")
    off, on = forward(d, prof()), forward(d, prof(), include_optional=True)
    assert off["n_messages_counted"] == 2 and on["n_messages_counted"] == 3
    assert off["t_key_s"] < on["t_key_s"] + 1e-12
    u = get("DUAKE", 1, "predistributed", "unilateral")
    assert forward(u, prof())["t_key_s"] is None


def test_fits_and_security_unknown():
    pr = load_profiles()["2.4kbps-GEO"]
    rows = fits({"max_t_key_s": 20, "min_security_bits": 100}, pr)
    assert all(not r["fits"] for r in rows)                 # unknown is never a pass
    assert all(r["security_bits"] == "unknown" for r in rows)
    sec = {("pMAKE/post-id/mutual/ML-KEM", 1): {"bits": 120, "label": "assumed", "source": "test"}}
    ok = [r for r in fits({"min_security_bits": 100}, pr, security=sec) if r["fits"]]
    assert len(ok) == 1 and ok[0]["protocol"] == "pMAKE"
    r0 = fits({"max_packets": 3}, pr)
    assert any(not r["fits"] and r["failed"] == ["max_packets"] for r in r0)


def test_profiles_and_row_columns():
    P = load_profiles()
    assert "2.4kbps-GEO" in P
    r = forward(PROTOS[0], P["2.4kbps-GEO"])
    for k in ("label", "model", "resend_unit", "R_bps", "t_p_s", "P", "h", "p", "r_per_day",
              "split_known", "bound", "input_label", "framing", "variant"):
        assert k in r
    assert r["label"] == "estimated" and r["model"] == "link-model v1"

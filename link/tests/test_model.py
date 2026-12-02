"""Tests for link/model.py. Stdlib only. See brief C2, tests 1 to 11.

Host run (no pytest installed): host python3 3.12.3, plain function calls:
    python3 -c "import link.tests.test_model as m; [getattr(m, n)() for n in dir(m) if n.startswith('test_')]"
"""
import math
from dataclasses import replace

from handshake.messages import all_protocols
from link.model import (link_rows, Profile, airtime, expected_sends, fits, forward, load_profiles,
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
    assert len(PROTOS) == 42
    for q in PROTOS:
        r = forward(q, p)
        assert r["unpadded_bytes"] == q.total, (q.name, q.level, q.setting, q.auth)
        if q.setting == "predistributed":   # DAKE Table 3, with the optional msg 3
            assert forward(q, p, include_optional=True)["unpadded_bytes"] == q.printed_total
        if q.setting == "post-id" and q.printed_total is not None:   # AFS Table 1, 24 rows
            assert r["unpadded_bytes"] == q.printed_total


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
                        if not q.split_known:
                            assert min_bitrate(q, pr, 30.0, opt)["reason"] == \
                                "key confirmation index unknown"
                            assert min_bitrate(q, pr, 30.0, opt)["R_min_bps"] is None
                        elif row["t_key_s"] is None:       # no key confirmation
                            assert min_bitrate(q, pr, 30.0, opt)["reason"] == "no key confirmation"
                        else:
                            c = max(i for i in q.key_confirm_msgs
                                    if opt or not q.messages[i - 1].optional)
                            tmax = c * t_p + 30.0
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
        if not q.split_known:   # t_key empty, t_hs kept as a lower bound
            assert r["t_key_s"] is None and r["t_key_note"] == "key confirmation index unknown"
            assert r["t_hs_s"] > 0
        n_un += not q.split_known
    assert n_un == 15   # MLKEM-AKE, DAKE, DUAKE post-id, 2 FRODO-AKE, at 3 levels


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
    assert forward(q, prof(P=2000))["unpadded_bytes"] == 4768 + 4 * 28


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
    assert len(link_rows(pr)) == 42 + 3                   # one extra DUAKE row per level
    assert len(link_rows(pr, with_msg3="all")) == 48      # DAKE predist too
    # fits: a known row without key confirmation still fails a T_key limit
    res = fits({"max_t_key_s": 1e9}, pr)
    base = [x for x in res if x["protocol"] == "DUAKE" and x["variant"] == "base"
            and x["setting"] == "predistributed"]
    assert len(base) == 3
    assert all(x["result"] == "fail" and x["failed"] == ["max_t_key_s"]
               and x["limit_reason"]["max_t_key_s"] == "no key confirmation" for x in base)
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


def sid(name, level, setting, auth, params):
    return (name, params, setting, auth, level)


def test_unsplit_t_key_empty_and_note():
    pr = prof()
    rows = [forward(q, pr) for q in PROTOS if not q.split_known]
    assert len(rows) == 15
    for r in rows:
        assert r["t_key_s"] is None and r["t_key_note"] == "key confirmation index unknown"
        assert r["bound"] == "lower bound" and r["t_hs_s"] > 0
    q = get("MLKEM-AKE", 1, "post-id", "mutual")
    assert min_bitrate(q, pr, 100.0)["reason"] == "key confirmation index unknown"
    assert min_bitrate(q, pr, 100.0)["R_min_bps"] is None
    hs = min_bitrate(q, pr, 100.0, target="hs")
    assert hs["R_min_bps"] > 0 and hs["bound"] == "lower bound"
    # the rate is a lower bound: at R_min the (lower bound) T_hs equals T_max
    assert abs(forward(q, replace(pr, R=hs["R_min_bps"]))["t_hs_s"] - 100.0) < 1e-9


def test_fits_unsplit_t_key_unknown():
    pr = prof()
    rows = fits({"max_t_key_s": 1e9}, pr)
    for r in rows:
        if r["split_known"] and r["t_key_s"] is not None:
            assert r["result"] == "pass" and r["limit_status"] == {"max_t_key_s": "pass"}
        elif r["split_known"]:
            assert r["result"] == "fail"
        else:
            assert r["result"] == "unknown" and r["unknown"] == ["max_t_key_s"] and r["failed"] == []
            assert r["limit_reason"]["max_t_key_s"] == "key confirmation index unknown"
    # a tiny limit: unsplit stays unknown (no t_key), never pass or fail
    assert all(r["result"] == "unknown" for r in fits({"max_t_key_s": 0.001}, pr) if not r["split_known"])


def test_fits_t_hs_lower_bound_rule():
    pr = prof()
    q = get("MLKEM-AKE", 1, "post-id", "mutual")
    lb = forward(q, pr)["t_hs_s"]
    ex = get("pMAKE", 1, "post-id", "mutual", "ML-KEM")
    ex_t = forward(ex, pr)["t_hs_s"]

    def status(limit, proto):
        rows = fits({"max_t_hs_s": limit}, pr, protocols=[proto])
        assert len(rows) == 1
        return rows[0]["limit_status"]["max_t_hs_s"], rows[0]["result"]
    assert status(lb - 1e-6, q) == ("fail", "fail")        # lower bound above the limit
    assert status(lb, q) == ("unknown", "unknown")         # lower bound within the limit
    assert status(lb * 10, q) == ("unknown", "unknown")    # never pass
    assert status(ex_t, ex) == ("pass", "pass")             # exact rows pass or fail
    assert status(ex_t - 1e-6, ex) == ("fail", "fail")
    # same rule for packets and airtime on a lower bound row
    assert fits({"max_packets": 1}, pr, protocols=[q])[0]["limit_status"]["max_packets"] == "fail"
    assert fits({"max_packets": 99}, pr, protocols=[q])[0]["limit_status"]["max_packets"] == "unknown"
    assert fits({"max_packets": 99}, pr, protocols=[ex])[0]["limit_status"]["max_packets"] == "pass"


def test_fits_row_result_combination():
    pr = prof()
    q = get("MLKEM-AKE", 1, "post-id", "mutual")
    lb = forward(q, pr)["t_hs_s"]
    r = fits({"max_t_hs_s": lb * 10, "max_t_key_s": 1e9}, pr, protocols=[q])[0]
    assert r["result"] == "unknown" and sorted(r["unknown"]) == ["max_t_hs_s", "max_t_key_s"]
    r = fits({"max_t_hs_s": lb - 1e-3, "max_t_key_s": 1e9}, pr, protocols=[q])[0]
    assert r["result"] == "fail" and r["failed"] == ["max_t_hs_s"] and r["unknown"] == ["max_t_key_s"]
    assert fits({}, pr, protocols=[q])[0]["result"] == "no limits"


def test_fits_security_validation_and_lookup():
    pr = load_profiles()["2.4kbps-GEO"]
    rows = fits({"min_security_bits": 100}, pr)
    assert all(r["result"] == "unknown" and r["security_bits"] == "unknown" for r in rows)
    key = sid("pMAKE", 1, "post-id", "mutual", "ML-KEM")
    good = {"bits": 120, "label": "assumed", "source": "test"}
    res = fits({"min_security_bits": 100}, pr, security={key: good})
    assert [(r["protocol"], r["level"]) for r in res if r["result"] == "pass"] == [("pMAKE", 1)]
    assert sum(r["result"] == "unknown" for r in res) == len(res) - 1
    low = fits({"min_security_bits": 130}, pr, security={key: good})
    assert [r["result"] for r in low if r["protocol"] == "pMAKE" and r["params"] == "ML-KEM"
            and r["level"] == 1] == ["fail"]
    # validation raises
    import copy
    for bad_entry in ({"bits": 120, "source": "t"}, {"bits": 120, "label": "", "source": "t"},
                      {"bits": 120, "label": "x", "source": ""}, {"bits": 120, "label": "x"},
                      {"label": "x", "source": "t"}, {"bits": "120", "label": "x", "source": "t"}, 120):
        try:
            fits({}, pr, security={key: bad_entry})
            raise AssertionError(f"accepted {bad_entry!r}")
        except ValueError:
            pass
    for bad_key in (sid("pMAKE", 2, "post-id", "mutual", "ML-KEM"),      # no such level
                    ("pMAKE", 1), "pMAKE", ("pMAKE", "ML-KEM", "post-id", "mutual", 9),
                    ("nope", "ML-KEM", "post-id", "mutual", 1)):
        try:
            fits({}, pr, security={bad_key: good})
            raise AssertionError(f"accepted key {bad_key!r}")
        except ValueError:
            pass
    # name-only lookups are gone: the old name-only tuple key is rejected, not matched
    try:
        fits({}, pr, security={("pMAKE", 1): good})
        raise AssertionError("name-only key accepted")
    except ValueError:
        pass
    # a key valid for the full protocol list but outside the protocols given: no row, raises
    try:
        fits({}, pr, protocols=[get("DAKE", 1, "predistributed", "mutual")], security={key: good})
        raise AssertionError("key outside the rows accepted")
    except ValueError:
        pass


def test_fits_counts_and_packets():
    pr = load_profiles()["2.4kbps-GEO"]
    r0 = fits({"max_packets": 3}, pr)
    assert any(r["result"] == "fail" and r["failed"] == ["max_packets"] for r in r0)


def test_profiles_and_row_columns():
    P = load_profiles()
    assert "2.4kbps-GEO" in P
    r = forward(PROTOS[0], P["2.4kbps-GEO"])
    for k in ("label", "model", "resend_unit", "R_bps", "t_p_s", "P", "h", "p", "r_per_day",
              "split_known", "bound", "input_label", "framing", "variant"):
        assert k in r
    assert r["label"] == "estimated" and r["model"] == "link-model v1"


# ---- fits fix round (results-reviewer round 2)
import json
import os

import pytest


def _sec(**kw):
    d = {"bits": 128, "label": "sourced", "source": "x"}
    d.update(kw)
    return d


def _key(proto):
    return (proto["protocol"], proto["params"], proto["setting"], proto["auth"], proto["level"])


def test_fits_label_whitelist():
    pr = prof()
    key = _key(link_rows(pr)[0])
    for ok in ("measured", "sourced", "estimated", "assumed"):
        fits({"min_security_bits": 1}, pr, security={key: _sec(label=ok)})
    for bad in ("Sourced", "guess", "paper", " sourced", "unknown"):
        with pytest.raises(ValueError):
            fits({"min_security_bits": 1}, pr, security={key: _sec(label=bad)})


def test_fits_rejects_nan_inf():
    pr = prof()
    key = _key(link_rows(pr)[0])
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            fits({"min_security_bits": 1}, pr, security={key: _sec(bits=bad)})


def test_fits_time_limit_exact_row_lossy_is_lower_bound():
    ex = get("pMAKE", 1, "post-id", "mutual", "ML-KEM")
    p0, p5 = prof(p=0.0), prof(p=0.05)
    t0 = forward(ex, p0)["t_hs_s"]
    t5 = forward(ex, p5)["t_hs_s"]
    assert fits({"max_t_hs_s": t0}, p0, protocols=[ex])[0]["limit_status"]["max_t_hs_s"] == "pass"
    r = fits({"max_t_hs_s": t5 * 10}, p5, protocols=[ex])[0]
    assert r["limit_status"]["max_t_hs_s"] == "lower bound" and r["result"] == "lower bound"
    assert r["lower_bound"] == ["max_t_hs_s"]
    r = fits({"max_t_hs_s": t5 - 1e-6}, p5, protocols=[ex])[0]
    assert r["limit_status"]["max_t_hs_s"] == "fail" and r["result"] == "fail"
    # t_key too, on a split row
    r = [x for x in fits({"max_t_key_s": 1e9}, p5, protocols=[ex]) if x["t_key_s"] is not None]
    assert r and all(x["limit_status"]["max_t_key_s"] == "lower bound" for x in r)
    # airtime already includes expected resends: plain pass
    assert fits({"max_airtime_per_day_s": 1e9}, p5,
                protocols=[ex])[0]["limit_status"]["max_airtime_per_day_s"] == "pass"
    # unsplit rows keep their handling: within the limit is unknown
    q = get("MLKEM-AKE", 1, "post-id", "mutual")
    lb = forward(q, p5)["t_hs_s"]
    assert fits({"max_t_hs_s": lb * 10}, p5, protocols=[q])[0]["limit_status"]["max_t_hs_s"] == "unknown"
    assert fits({"max_t_hs_s": lb - 1e-6}, p5, protocols=[q])[0]["limit_status"]["max_t_hs_s"] == "fail"


def test_fits_packets_lossy_is_lower_bound():
    # packets count first sends only, so with p > 0 the count is a lower bound
    ex = get("pMAKE", 1, "post-id", "mutual", "ML-KEM")
    p0, p5 = prof(p=0.0), prof(p=0.05)
    n = forward(ex, p5)["packets"]
    assert forward(ex, p0)["packets"] == n
    assert fits({"max_packets": n}, p0, protocols=[ex])[0]["limit_status"]["max_packets"] == "pass"
    r = fits({"max_packets": n}, p5, protocols=[ex])[0]
    assert r["limit_status"]["max_packets"] == "lower bound" and r["result"] == "lower bound"
    assert r["lower_bound"] == ["max_packets"] and "first sends" in r["limit_reason"]["max_packets"]
    r = fits({"max_packets": n - 1}, p5, protocols=[ex])[0]
    assert r["limit_status"]["max_packets"] == "fail" and r["result"] == "fail"
    # unsplit rows keep their handling: within the limit is unknown
    q = get("MLKEM-AKE", 1, "post-id", "mutual")
    assert fits({"max_packets": 10**6}, p5, protocols=[q])[0]["limit_status"]["max_packets"] == "unknown"


def test_fits_no_limits_status():
    pr = prof()
    rows = fits({}, pr)
    assert rows and all(r["result"] == "no limits" for r in rows)
    assert all(r["result"] != "no limits" for r in fits({"max_packets": 10**6}, pr))


def test_variable_framing_docstring_wording():
    import link.model as m
    assert "no padding by assumption" in m.__doc__
    assert "ignores padding" not in m.__doc__

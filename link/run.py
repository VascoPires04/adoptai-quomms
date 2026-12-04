"""Link model sweep to CSV (module 5, brief C2 phase 2).

Sweep: every protocol row of link_rows (all levels, DUAKE predist with msg 3 variant,
no DAKE msg 3 row) times every combination of the `sweep` block of profiles.json:
R x t_p x p x P x h x r x resend_unit x framing.

Columns added here (not in link/model.py):
    orbit    GEO or LEO. Read from the key names of the sweep `t_p` block of
             profiles.json (t_p 0.27 is GEO, 0.02 is LEO). Unknown t_p: ValueError.
    profile  The name of the named profile (profiles.json "profiles") whose inputs
             (R, t_p, P, h, p, r, resend_unit, framing) all equal the sweep row.
             Otherwise "sweep".

Rounding (output only; the model keeps full precision). Every rule gives plain
decimal text, never scientific notation, with trailing zeros removed (0 prints
"0", 0.01 prints "0.01", 24.0 prints "24"):
    time columns     t_p_s, airtime_s, t_key_s, t_hs_s, airtime_per_day_s:
                     round to 1e-6 s (fixed 6 decimals, then strip zeros).
    bit rate         R_bps: round to 1e-3 bit/s (fixed 3 decimals, then strip zeros).
    dimensionless    p, duty_cycle, r_per_day: 6 significant figures, written in
                     plain decimal (so 0.000123456789 prints 0.000123457).
    integers         level, payload_bytes, P, h, n_messages_counted, packets,
                     unpadded_bytes, padded_bytes, framed_bytes: printed as int, no
                     rounding.
    empty            t_key_s None prints as an empty cell (no key confirmation, or
                     unsplit row with key confirmation index unknown).
    other            text and the two booleans (include_optional, split_known) as is.
A column in none of these groups makes write_csv raise, so a new model column
cannot slip in unrounded.

Phase 2 commands (run from the repo root, from the clean commit):
    python3 link/run.py results/link_model.csv
    PROV=$(mktemp)
    the provenance helper estimated "<description below>" > "$PROV"
    python3 link/meta.py "$PROV" results/link_model.csv results/link_model.meta.json
    rm "$PROV"
link/meta.py reads the provenance JSON, checks the description, adds csv_file,
csv_sha256, row_count, columns, runner, threads (1) and command (these commands, with
the real paths), and writes the meta file. Optional: --runner "<text>" when the runner
cannot be detected. It refuses to
overwrite, and it refuses unless the CSV is byte for byte what run.py produces now.

Description (give it in full to the provenance helper; it is the constant DESCRIPTION below,
and link/meta.py refuses a provenance file whose description differs):
    link-model v1 (link/model.py). Packets, airtime and time to key from the handshake
    byte accounting (handshake/messages.py). Sweep axes: R in {2400, 9600} bit/s; t_p in
    {0.27 GEO, 0.02 LEO} s (column orbit); p in {0, 0.01, 0.05, 0.10}; P in {200, 1000,
    1472} B; h in {0, 28} B; r in {1, 24, 96} per day; resend_unit in {packet, message};
    framing in {variable, fixed}. Rows whose link inputs equal a named profile of
    link/profiles.json carry its name in column profile, other rows carry 'sweep'. Every
    link input is assumed (why and range in link/profiles.json). Every output is
    estimated. R is the net information rate (after any FEC). t_key and t_hs are an
    expected value, no ARQ timeout, and a lower bound when p > 0. Output is rounded:
    times to 1e-6 s, bit rates to 1e-3 bit/s, dimensionless values to 6 significant
    figures. Limits: retransmit timeouts and ACK delay are ignored (Track E measures
    them); half duplex; loss independent per packet; unsplit rows (ML-KEM AKE, FrodoKEM
    AKE (both variants), post-id DAKE and DUAKE) have bound 'lower bound' for t_hs, packets and airtime, use the
    packet resend formula, and have t_key empty (key confirmation index unknown); DUAKE
    predist without msg 3 has no key confirmation (t_key empty); DAKE msg 3 is not
    counted. No security numbers.

Wording: t_key and t_hs are an expected value, no ARQ timeout, and a lower bound when
p > 0. R is the net information rate (after any FEC). For unsplit rows (bound
'lower bound') t_hs, packets and airtime are also lower bounds, and t_key_s is empty
with t_key_note "key confirmation index unknown".

Stdlib only. Output is deterministic: no timestamps, no machine info.
Refuses to overwrite an existing file.
"""
import csv
import io
import itertools
import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from link.model import Profile, link_rows, load_profiles  # noqa: E402
from handshake.messages import all_protocols  # noqa: E402

# The description given to the provenance helper. Single quotes only: the provenance helper turns every
# double quote into a single quote, and the meta description must equal this text.
DESCRIPTION = (
    'link-model v1 (link/model.py). Packets, airtime and time to key from the '
    'handshake byte accounting (handshake/messages.py). Sweep axes: R in {2400, 9600}'
    ' bit/s; t_p in {0.27 GEO, 0.02 LEO} s (column orbit); p in {0, 0.01, 0.05, '
    '0.10}; P in {200, 1000, 1472} B; h in {0, 28} B; r in {1, 24, 96} per day; '
    'resend_unit in {packet, message}; framing in {variable, fixed}. Rows whose link '
    'inputs equal a named profile of link/profiles.json carry its name in column '
    "profile, other rows carry 'sweep'. Every link input is assumed (why and range in"
    ' link/profiles.json). Every output is estimated. R is the net information rate '
    '(after any FEC). t_key and t_hs are an expected value, no ARQ timeout, and a '
    'lower bound when p > 0. Output is rounded: times to 1e-6 s, bit rates to 1e-3 '
    'bit/s, dimensionless values to 6 significant figures. Limits: retransmit '
    'timeouts and ACK delay are ignored (Track E measures them); half duplex; loss '
    'independent per packet; unsplit rows (ML-KEM AKE, FrodoKEM AKE (both variants), post-id DAKE and DUAKE) have '
    "bound 'lower bound' for t_hs, packets and airtime, use the packet resend "
    'formula, and have t_key empty (key confirmation index unknown); DUAKE predist '
    'without msg 3 has no key confirmation (t_key empty); DAKE msg 3 is not counted. '
    'No security numbers.'
)
SWEEP_NAME = "sweep"
_PROFILES = os.path.join(_ROOT, "link", "profiles.json")

# Column groups for rounding. See the module docstring.
TIME_COLS = ("t_p_s", "airtime_s", "t_key_s", "t_hs_s", "airtime_per_day_s")
RATE_COLS = ("R_bps",)
SIG_COLS = ("p", "duty_cycle", "r_per_day")
INT_COLS = ("level", "payload_bytes", "P", "h", "n_messages_counted", "packets",
            "unpadded_bytes", "padded_bytes", "framed_bytes")
TEXT_COLS = ("protocol", "setting", "auth", "params", "variant", "include_optional",
             "profile", "orbit", "resend_unit", "framing", "input_label", "bound",
             "resend_unit_applied", "t_key_note", "split_known", "label", "model")


def _strip(txt):
    if "." in txt:
        txt = txt.rstrip("0").rstrip(".")
    return "0" if txt in ("", "-0") else txt


def fmt_fixed(x, decimals):
    """Round to `decimals` decimals, plain decimal text, trailing zeros removed."""
    return _strip("%.*f" % (decimals, round(float(x), decimals) + 0.0))


def fmt_sig(x, sig=6):
    """Round to `sig` significant figures, plain decimal text (never 1e-05)."""
    from decimal import Decimal
    d = Decimal("%.*e" % (sig - 1, float(x)))
    return _strip(format(d, "f"))


def format_value(col, v):
    """Output text for one cell."""
    if v is None:
        return ""
    if col in TIME_COLS:
        return fmt_fixed(v, 6)
    if col in RATE_COLS:
        return fmt_fixed(v, 3)
    if col in SIG_COLS:
        return fmt_sig(v, 6)
    if col in INT_COLS:
        if int(v) != v:
            raise ValueError(f"column {col} must be an integer, got {v!r}")
        return str(int(v))
    if col in TEXT_COLS:
        return str(v)
    raise ValueError(f"no rounding rule for column {col!r}")


def orbit_map(path=None):
    """{t_p: orbit name} from the key names of the sweep t_p block."""
    with open(path or _PROFILES) as f:
        return {float(v): k for k, v in json.load(f)["sweep"]["t_p"].items()}


def orbit_of(t_p, omap):
    if float(t_p) not in omap:
        raise ValueError(f"unknown t_p {t_p!r}: not in the sweep t_p block {sorted(omap)}")
    return omap[float(t_p)]


def _link_key(prof):
    return (prof.R, prof.t_p, prof.P, prof.h, prof.p, prof.r, prof.resend_unit, prof.framing)


def named_index(path=None):
    """{link inputs: profile name} for the named profiles."""
    return {_link_key(p): n for n, p in load_profiles(path or _PROFILES).items()}


def sweep_profiles(path=None):
    """Yield one Profile per combination of the profiles.json sweep block.
    Order: R, t_p, p, P, h, r, resend_unit, framing (itertools.product, file order).
    The name is the named profile whose inputs all match, else "sweep"."""
    with open(path or _PROFILES) as f:
        sw = json.load(f)["sweep"]
    idx = named_index(path)
    for R, (_, tp), p, P, h, r, ru, fr in itertools.product(
            sw["R"], sw["t_p"].items(), sw["p"], sw["P"], sw["h"], sw["r"],
            sw["resend_unit"], sw["framing"]):
        prof = Profile(SWEEP_NAME, R, tp, P, h, p, r, ru, fr)
        yield Profile(idx.get(_link_key(prof), SWEEP_NAME), R, tp, P, h, p, r, ru, fr)


def sweep_rows(protocols=None, profiles_path=None):
    """Yield row dicts (full precision, orbit added after t_p_s). Profile loop outside,
    protocol rows inside. Deterministic."""
    protos = protocols if protocols is not None else all_protocols()
    omap = orbit_map(profiles_path)
    for prof in sweep_profiles(profiles_path):
        orbit = orbit_of(prof.t_p, omap)
        for row in link_rows(prof, protos):
            out = {}
            for k, v in row.items():
                out[k] = v
                if k == "t_p_s":
                    out["orbit"] = orbit
            yield out


def write_rows(f, protocols=None, profiles_path=None):
    """Write the rounded CSV to an open text file. Returns row count."""
    n = 0
    w = None
    for row in sweep_rows(protocols, profiles_path):
        if w is None:
            cols = list(row.keys())
            w = csv.writer(f, lineterminator="\n")
            w.writerow(cols)
        if list(row.keys()) != cols:
            raise RuntimeError("row keys differ from the first row")
        w.writerow([format_value(c, row[c]) for c in cols])
        n += 1
    return n


def write_csv(out_path, protocols=None, profiles_path=None):
    """Write the sweep. Mode "x": raises FileExistsError if out_path exists. Returns row count."""
    with open(out_path, "x", newline="") as f:
        return write_rows(f, protocols, profiles_path)


def csv_text(protocols=None, profiles_path=None):
    """The CSV as text, in memory. Returns (text, row_count)."""
    buf = io.StringIO(newline="")
    n = write_rows(buf, protocols, profiles_path)
    return buf.getvalue(), n


def main(argv):
    if len(argv) != 2:
        print("usage: python3 link/run.py <out.csv>", file=sys.stderr)
        return 2
    try:
        n = write_csv(argv[1])
    except FileExistsError:
        print(f"refusing to overwrite {argv[1]}", file=sys.stderr)
        return 1
    print(f"wrote {n} rows to {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

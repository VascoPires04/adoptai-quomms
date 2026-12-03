"""Tools the Lab can run. Each tool turns validated parameters into an argv list (never a
shell string), and parses the tool's output into a labelled result.

Interpreters are set by environment variables so the same code runs in the container
and on a laptop:
  QUOMMS_G6K_PYTHON  python with fpylll and G6K   (container: "python", the G6K venv)
  QUOMMS_SAGE        a python that can import Sage, as a command line
                     (container: "/opt/conda/bin/conda run --no-capture-output -n sage python";
                     Sage 10.10's `sage` no longer accepts -python)
  QUOMMS_QPYTHON     python with Qiskit            (container: "qpython")
"""
import csv
import json
import math
import os
import re
import shlex
import sys
from typing import Annotated, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import data

CPUS = os.cpu_count() or 1


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid")   # unknown keys are an error, not ignored


class Tool:
    name = ""
    title = ""
    label = ""            # evidence label of the outputs
    Params = Params
    command_hint = ""     # the same run as a terminal command, for the "copy" button

    def env(self) -> Dict[str, str]:
        return dict(os.environ)

    def validate(self, raw: dict) -> dict:
        return self.Params(**raw).model_dump()

    def command(self, p: dict, workdir: str) -> list:
        raise NotImplementedError

    def parse(self, p: dict, workdir: str, log: str, partial: bool) -> dict:
        raise NotImplementedError

    def max_seconds(self, p: dict) -> float:
        raise NotImplementedError

    def expected_seconds(self, p: dict) -> Optional[float]:
        return None

    def describe(self) -> dict:
        return {"name": self.name, "title": self.title, "label": self.label,
                "command_hint": self.command_hint, "schema": self.Params.model_json_schema()}


# ====================================================================== G6K
G6K_MAX_MINUTES = int(os.environ.get("QUOMMS_G6K_MAX_MINUTES", "120"))


class G6KParams(Params):
    n: int = Field(80, ge=10, le=160, description="LWE secret dimension")
    m: Optional[int] = Field(None, ge=10, le=320, description="number of samples; empty = the script's choice")
    q: int = Field(3329, ge=2, le=65537, description="modulus")
    eta: int = Field(3, ge=1, le=8, description="centered binomial parameter of secret and error")
    seed: int = Field(1, ge=1, le=1_000_000, description="instance seed")
    threads: int = Field(min(4, CPUS), ge=1, le=CPUS, description="sieving threads")
    max_minutes: int = Field(20, ge=1, le=G6K_MAX_MINUTES, description="stop after this many minutes")
    extra_dim4free: Literal[0, 12] = Field(12, description="G6K extra dim4free (12 default, 0 control)")


# Measured at q = 3329, eta = 3 (results/g6k_kyberlike_summary.csv, mean of 3 seeds): 16 threads from
# n = 120 up; the n = 50 point is one run on 4 threads (0.2 s, LLL alone). The Lab shows the seed range,
# from web/src/lab/data/estimator_saved.json; this mean is the job's progress estimate only.
_G6K_MEASURED = [(50, 0.2), (120, 351.7), (130, 1278.7), (140, 2844.1), (150, 10566.9)]
_STEP = re.compile(r"^(fpylll BKZ|pnjBKZ)-(\d+) done, r00 = ([\d.]+) \(target ([\d.]+)\), walltime ([\d.]+) s", re.M)
_HEAD = re.compile(r"Kyber-like instance: n=(\d+) m=(\d+) d=(\d+) q=(\d+) eta=(\d+) seed=(\d+)")
_DONE = re.compile(r"Finished! measured beta = (\d+), TT = ([\d.]+) s, secret recovered = (True|False)")
_FAIL = re.compile(r"FAILED: no solution up to beta = (\d+), TT = ([\d.]+) s")


class G6KTool(Tool):
    name = "g6k"
    title = "G6K primal attack on a small LWE instance"
    label = "measured"
    Params = G6KParams
    command_hint = "python kyberlike/g6k_kyberlike.py --n N --q Q --eta ETA --seed S --threads T"

    def python(self):
        return os.environ.get("QUOMMS_G6K_PYTHON", "python")

    def command(self, p, workdir):
        argv = [self.python(), "kyberlike/g6k_kyberlike.py",
                "--n", str(p["n"]), "--q", str(p["q"]), "--eta", str(p["eta"]),
                "--seed", str(p["seed"]), "--threads", str(p["threads"]),
                # the script stops itself a little before the hard cap, so it still writes its CSV
                "--max-hours", "%.6f" % (p["max_minutes"] * 0.95 / 60),
                "--extra-dim4free", str(p["extra_dim4free"]),
                "--csv", os.path.join(workdir, "summary.csv")]
        if p["m"] is not None:
            argv += ["--m", str(p["m"])]
        d = p["n"] + (p["m"] if p["m"] is not None else p["n"]) + 1
        argv += ["--beta-max", str(max(10, d))]   # no artificial ceiling: run until success or time
        return argv

    def max_seconds(self, p):
        return p["max_minutes"] * 60 + 30

    def expected_seconds(self, p):
        """Only for the instances we measured (q = 3329, eta = 3): log-interpolated, scaled by threads."""
        if p["q"] != 3329 or p["eta"] != 3 or p["extra_dim4free"] != 12:
            return None
        n, pts = p["n"], _G6K_MEASURED
        if n <= pts[0][0]:
            t = pts[0][1]
        elif n > pts[-1][0]:
            return None
        else:
            for (a, ta), (b, tb) in zip(pts, pts[1:]):
                if n <= b:
                    t = math.exp(math.log(ta) + (n - a) / (b - a) * (math.log(tb) - math.log(ta)))
                    break
        return t * 16 / p["threads"]

    def parse(self, p, workdir, log, partial):
        steps = [{"tour": k, "beta": int(b), "r00": float(r), "target": float(t), "walltime_s": float(w)}
                 for k, b, r, t, w in _STEP.findall(log)]
        out = {"label": self.label, "steps": steps, "instance": None, "measured_beta": None,
               "time_s": steps[-1]["walltime_s"] if steps else None, "secret_recovered": False,
               "success": False, "note": None}
        h = _HEAD.search(log)
        if h:
            n, m, d, q, eta, seed = map(int, h.groups())
            out["instance"] = {"n": n, "m": m, "d": d, "q": q, "eta": eta, "seed": seed}
        ok = _DONE.search(log)
        if ok:
            out.update(measured_beta=int(ok.group(1)), time_s=float(ok.group(2)),
                       secret_recovered=ok.group(3) == "True", success=True)
        elif _FAIL.search(log):
            f = _FAIL.search(log)
            out.update(time_s=float(f.group(2)), note=f"no solution up to block size {f.group(1)}")
        elif partial:
            out["note"] = "stopped before the end; the steps so far are shown"
        out["caveat"] = ("Measured on this machine for this toy instance only. Not extrapolated to "
                         "full-size parameters.")
        summ = os.path.join(workdir, "summary.csv")
        if os.path.exists(summ):
            with open(summ, newline="") as f:
                rows = list(csv.DictReader(f))
            out["summary_row"] = {k: data.cell(v) for k, v in rows[-1].items()} if rows else None
        return out


# ====================================================================== lattice-estimator
EST_MAX_MINUTES = int(os.environ.get("QUOMMS_ESTIMATOR_MAX_MINUTES", "30"))
EST_MODELS = ("MATZOV", "ADPS16", "BDGL16", "Kyber", "GJ21", "ADPS16-quantum", "LaaMosPol14", "ChaLoy21")


class CBD(Params):
    kind: Literal["cbd"]
    eta: int = Field(ge=1, le=64)


class Gaussian(Params):
    kind: Literal["gaussian"]
    sigma: float = Field(ge=0.1, le=2.0 ** 40)


class Uniform(Params):
    kind: Literal["uniform"]
    a: int = Field(ge=-(2 ** 20), le=2 ** 20)
    b: int = Field(ge=-(2 ** 20), le=2 ** 20)

    @model_validator(mode="after")
    def _order(self):
        if self.a >= self.b:
            raise ValueError("uniform needs a < b")
        return self


Dist = Annotated[Union[CBD, Gaussian, Uniform], Field(discriminator="kind")]


class EstimatorParams(Params):
    n: int = Field(512, ge=2, le=8192, description="LWE dimension (Module-LWE: rank x ring degree)")
    q: int = Field(3329, ge=2, le=2 ** 62, description="modulus")
    m: Optional[int] = Field(None, ge=1, le=2 ** 20, description="samples; empty = n")
    secret: Dist = Field(default_factory=lambda: CBD(kind="cbd", eta=3))
    error: Dist = Field(default_factory=lambda: CBD(kind="cbd", eta=3))
    models: List[Literal[EST_MODELS]] = Field(default_factory=lambda: ["MATZOV", "ADPS16"],
                                               min_length=1, max_length=len(EST_MODELS))
    mode: Literal["rough", "full"] = "full"
    include_slow: bool = False

    @model_validator(mode="after")
    def _unique(self):
        if len(set(self.models)) != len(self.models):
            raise ValueError("models listed twice")
        return self


class EstimatorTool(Tool):
    name = "estimator"
    title = "Lattice-estimator on your LWE / Module-LWE parameters"
    label = "estimated"
    Params = EstimatorParams
    command_hint = "conda run -n sage python estimator/run_custom.py params.json out.json"

    def sage(self) -> list:
        """The interpreter as an argv prefix (QUOMMS_SAGE may hold a whole command)."""
        return shlex.split(os.environ.get("QUOMMS_SAGE", "python"))

    def command(self, p, workdir):
        os.makedirs(workdir, exist_ok=True)
        path = os.path.join(workdir, "params.json")
        with open(path, "w") as f:
            json.dump(p, f)
        return self.sage() + ["estimator/run_custom.py", path, os.path.join(workdir, "out.json")]

    def max_seconds(self, p):
        return 300 if p["mode"] == "rough" else EST_MAX_MINUTES * 60

    # The first run after the server starts also loads Sage and the estimator from disk
    # (about 45 s measured in the jury review, 2026-12-01); later runs find them cached.
    warm = False
    LOAD_S = 45.0

    def expected_seconds(self, p):
        """Measured on ML-KEM-512 sizes: rough ~6 s; full ~10 s per model (more for large n or slow attacks)."""
        load = 0.0 if EstimatorTool.warm else self.LOAD_S
        if p["mode"] == "rough":
            return 6.0 + load
        per = 10.0 * max(1.0, p["n"] / 512) * (6 if p["include_slow"] else 1)
        return 5.0 + per * len(p["models"]) + load

    def parse(self, p, workdir, log, partial):
        EstimatorTool.warm = True
        path = os.path.join(workdir, "out.json")
        if not os.path.exists(path):
            if partial:
                return {"label": self.label, "results": [], "cheapest": {},
                        "note": "stopped before the estimator finished"}
            raise ValueError("the estimator wrote no output")
        with open(path) as f:
            return json.load(f)


# ====================================================================== quantum (Qiskit) toy
Q_MAX_MINUTES = int(os.environ.get("QUOMMS_QUANTUM_MAX_MINUTES", "15"))


class QuantumParams(Params):
    d: int = Field(8, ge=4, le=16, description="lattice dimension of the toy sieve")
    q: int = Field(31, ge=7, le=1021, description="modulus of the q-ary lattice")
    b: int = Field(5, ge=3, le=8, description="bits per coordinate in the circuit")
    N: Literal[4, 8, 16, 32] = Field(8, description="bucket size searched by Grover")
    seed: int = Field(0, ge=0, le=1_000_000, description="sieve seed")
    simulate: bool = Field(True, description="exact simulation; off = resource counts only")
    extra_iterations: int = Field(2, ge=0, le=6, description="iterations past the optimum")


# Measured with the Qiskit pins of quantum/requirements.txt on 1 core (simulation included).
_Q_MEASURED = {(8, 5, 8): 9.0, (12, 5, 16): 90.0}


class QuantumTool(Tool):
    name = "quantum"
    title = "Grover toy circuit on your sieve setting (Qiskit)"
    label = "measured"
    Params = QuantumParams
    command_hint = "qpython -m quantum.run_custom params.json out.json"

    def qpython(self):
        return os.environ.get("QUOMMS_QPYTHON", "qpython")

    def command(self, p, workdir):
        os.makedirs(workdir, exist_ok=True)
        path = os.path.join(workdir, "params.json")
        with open(path, "w") as f:
            json.dump(p, f)
        return [self.qpython(), "-m", "quantum.run_custom", path, os.path.join(workdir, "out.json")]

    def max_seconds(self, p):
        return Q_MAX_MINUTES * 60

    def expected_seconds(self, p):
        if not p["simulate"]:
            return 5.0
        return _Q_MEASURED.get((p["d"], p["b"], p["N"]))

    def parse(self, p, workdir, log, partial):
        path = os.path.join(workdir, "out.json")
        if not os.path.exists(path):
            if partial:
                return {"label": self.label, "note": "stopped before the circuit run finished"}
            raise ValueError("the quantum run wrote no output")
        with open(path) as f:
            return json.load(f)


# ====================================================================== self-test (tests only)
class SelfTestParams(Params):
    seconds: float = Field(0.1, ge=0, le=30)
    fail: bool = False
    lines: int = Field(3, ge=0, le=1000)


class SelfTestTool(Tool):
    name = "selftest"
    title = "Engine self-test (only with QUOMMS_TEST_TOOLS=1)"
    label = "measured"
    Params = SelfTestParams

    def command(self, p, workdir):
        code = ("import sys,time\n"
                f"for i in range({p['lines']}): print('line', i, flush=True)\n"
                f"time.sleep({p['seconds']!r})\n"
                f"open(sys.argv[1] + '/out.txt', 'w').write('ok')\n"
                f"sys.exit(3 if {p['fail']!r} else 0)\n")
        return [sys.executable, "-c", code, workdir]

    def max_seconds(self, p):
        return float(os.environ.get("QUOMMS_SELFTEST_CAP", "10"))

    def expected_seconds(self, p):
        return p["seconds"]

    def parse(self, p, workdir, log, partial):
        return {"label": self.label, "lines": log.count("line "), "partial": partial,
                "wrote": os.path.exists(os.path.join(workdir, "out.txt"))}


def registry() -> Dict[str, Tool]:
    tools = [EstimatorTool(), G6KTool(), QuantumTool()]
    if os.environ.get("QUOMMS_TEST_TOOLS") == "1":
        tools.append(SelfTestTool())
    return {t.name: t for t in tools}

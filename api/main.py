"""Dashboard API. Run from the repository root:

    uvicorn api.main:app --port 8000

Read-only in this version: GET /api/health, /api/protocols, /api/results,
/api/results/{module}. Nothing is computed that the repository does not already
produce; every value keeps its evidence label (see api/data.py).
"""
import os
import subprocess

from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware

from . import data

API_VERSION = "0.1.0"

app = FastAPI(title="Quomms dashboard API", version=API_VERSION,
              docs_url="/api/docs", openapi_url="/api/openapi.json")
# estimator results are ~750 kB of JSON (long notes columns); gzip brings them to a few tens of kB
app.add_middleware(GZipMiddleware, minimum_size=2048)


def _repo_commit():
    try:
        out = subprocess.run(["git", "-C", data.ROOT, "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=2)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


@app.get("/api/health")
def health():
    return {"status": "ok", "api_version": API_VERSION, "repo_commit": _repo_commit(),
            "repo_root": os.path.basename(data.ROOT)}


@app.get("/api/protocols")
def protocols():
    return data.protocols()


@app.get("/api/results")
def results_index():
    return {"modules": data.modules()}


@app.get("/api/results/{module}")
def results(module: str):
    if module not in data.RESULTS:
        raise HTTPException(status_code=404, detail=f"unknown module {module!r}; "
                            f"known: {', '.join(data.RESULTS)}")
    return data.results(module)

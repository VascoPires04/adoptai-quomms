"""Dashboard API. Run from the repository root:

    uvicorn api.main:app --port 8000

Read-only data: GET /api/health, /api/protocols, /api/results, /api/results/{module}.
Lab runs: GET /api/tools, POST /api/jobs, GET /api/jobs/{id}, GET /api/jobs/{id}/log,
DELETE /api/jobs/{id}, GET /api/queue (see api/jobs.py and api/tools.py).

Environment:
  QUOMMS_ACCESS_CODE   if set, POST/DELETE /api/jobs need the header X-Access-Code
  QUOMMS_PUBLIC        "1" on the public server: no /api/docs or /api/openapi.json
  QUOMMS_TRUST_PROXY   "1" behind a tunnel: take the client address from CF-Connecting-IP
                       or X-Forwarded-For (only set it when every request comes through it)
"""
import hmac
import os
import re
import subprocess

from fastapi import Body, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError

from . import data, jobs, security, tools

API_VERSION = "0.2.0"

# QUOMMS_PUBLIC=1 (the public server): no interactive API docs or schema
PUBLIC = os.environ.get("QUOMMS_PUBLIC") == "1"
app = FastAPI(title="Quomms dashboard API", version=API_VERSION,
              docs_url=None if PUBLIC else "/api/docs", redoc_url=None,
              openapi_url=None if PUBLIC else "/api/openapi.json")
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


# ====================================================================== Lab runs
TOOLS = tools.registry()
_JOB_ID = re.compile(r"^[0-9a-f]{32}$")


def _client(request: Request) -> str:
    if os.environ.get("QUOMMS_TRUST_PROXY") == "1":
        h = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for", "")
        if h:
            return h.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


# rate limits, body size limit and security headers (api/security.py)
app.add_middleware(security.SecurityMiddleware, client_of=_client)


def _check_code(code):
    want = os.environ.get("QUOMMS_ACCESS_CODE")
    if want and not hmac.compare_digest((code or "").encode(), want.encode()):
        raise HTTPException(status_code=401, detail="access code missing or wrong")


def _job(job_id: str):
    job = jobs.manager().get(job_id) if _JOB_ID.match(job_id) else None
    if job is None:
        raise HTTPException(status_code=404, detail="no such job")
    return job


@app.get("/api/tools")
def list_tools():
    return {"tools": [t.describe() for t in TOOLS.values()],
            "access_code_required": bool(os.environ.get("QUOMMS_ACCESS_CODE")),
            "max_running": jobs.MAX_RUNNING, "cpus": tools.CPUS}


@app.get("/api/queue")
def queue():
    m = jobs.manager()
    return {"running": m.running, "queued": len(m.queue), "max_running": jobs.MAX_RUNNING}


@app.post("/api/jobs", status_code=202)
def submit(request: Request, body: dict = Body(...), x_access_code: str = Header(None)):
    _check_code(x_access_code)
    tool = TOOLS.get(body.get("tool"))
    if tool is None:
        raise HTTPException(status_code=404, detail=f"unknown tool; known: {', '.join(TOOLS)}")
    try:
        params = tool.validate(body.get("params") or {})
    except ValidationError as ex:
        return JSONResponse(status_code=422, content={"detail": ex.errors(include_url=False, include_input=False)})
    try:
        job = jobs.manager().submit(tool, params, _client(request))
    except jobs.QueueFull as ex:
        raise HTTPException(status_code=429, detail=str(ex))
    return job.public(jobs.manager().position(job))


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    job = _job(job_id)
    return job.public(jobs.manager().position(job))


@app.get("/api/jobs/{job_id}/log")
def job_log(job_id: str, offset: int = Query(0, ge=0)):
    return jobs.manager().read_log(_job(job_id), offset)


@app.delete("/api/jobs/{job_id}")
def job_cancel(job_id: str, x_access_code: str = Header(None)):
    _check_code(x_access_code)
    job = _job(job_id)
    jobs.manager().cancel(job)
    return job.public()


# ====================================================================== built web front
# In the container the Vite build is at QUOMMS_WEB_DIST; every non-API path serves a file
# from it, or index.html so that client-side routes (/calculator, /lab/g6k) work on reload.
WEB_DIST = os.environ.get("QUOMMS_WEB_DIST", os.path.join(data.ROOT, "web", "dist"))


@app.get("/{path:path}", include_in_schema=False)
def web(path: str):
    if path.startswith("api/") or path == "api":
        raise HTTPException(status_code=404, detail="no such API endpoint")
    index = os.path.join(WEB_DIST, "index.html")
    if not os.path.exists(index):
        raise HTTPException(status_code=404, detail="web front not built (npm run build in web/)")
    root = os.path.realpath(WEB_DIST)
    target = os.path.realpath(os.path.join(root, path))
    if path and target.startswith(root + os.sep) and os.path.isfile(target):
        return FileResponse(target)
    return FileResponse(index)

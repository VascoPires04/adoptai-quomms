# Running the dashboard on the team PC

One container serves the site and the API on port 8000 and runs the Lab tools
(lattice-estimator in Sage, G6K, Qiskit) on this machine. Visitors' runs happen here.

## 1. Build (WSL, repository root, branch `dashboard`)

```bash
git submodule update --init --recursive      # external/ tools, once
docker build -t adoptai-quomms .              # research image (unchanged; skip if built)
docker build -f docker/dashboard.Dockerfile -t quomms-dashboard .
```

## 2. Run

```bash
docker run --rm -p 8000:8000 \
  -v "$PWD":/work -v quomms-runs:/runs \
  -e QUOMMS_ACCESS_CODE=choose-a-code \
  quomms-dashboard
```

- `-v "$PWD":/work`: the API runs the code of this checkout (no rebuild after `git pull`,
  just restart the container).
- `-v quomms-runs:/runs`: job folders (params, log, result) survive restarts and are not
  written into the repository.
- `QUOMMS_ACCESS_CODE`: optional; when set, starting or cancelling a run needs the code.

Open http://localhost:8000 (site) or http://localhost:8000/api/docs (API) on Windows.

Limits, all optional environment variables (`-e NAME=value`):

| Variable | Default | Meaning |
|---|---|---|
| `QUOMMS_MAX_RUNNING` | 1 | runs at the same time (G6K uses every core) |
| `QUOMMS_MAX_QUEUED` | 20 | runs waiting, all visitors |
| `QUOMMS_MAX_QUEUED_PER_CLIENT` | 3 | runs waiting or running per visitor address |
| `QUOMMS_G6K_MAX_MINUTES` | 120 | longest G6K run a visitor can ask for |
| `QUOMMS_ESTIMATOR_MAX_MINUTES` | 30 | cap on a full estimator run |
| `QUOMMS_QUANTUM_MAX_MINUTES` | 15 | cap on a quantum run |

## 3. Make it reachable from the internet (no router change)

A Cloudflare quick tunnel gives a public https address that forwards to port 8000:

```bash
# once, in WSL
curl -L -o cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
sudo dpkg -i cloudflared.deb
# each time (prints https://<random>.trycloudflare.com)
cloudflared tunnel --url http://localhost:8000
```

When the tunnel is used, start the container with `-e QUOMMS_TRUST_PROXY=1` so the
per-visitor limits use the visitor's address (from the tunnel header) instead of the
tunnel's. Only set it when every request comes through the tunnel.

The PC must stay on and awake, with Docker and the tunnel running.

## Development without Docker for the API

```bash
python3 -m venv .venv-api && .venv-api/bin/pip install -r api/requirements.txt
.venv-api/bin/uvicorn api.main:app --port 8000
```

Read-only endpoints work; Lab runs need the tools (set `QUOMMS_SAGE`, `QUOMMS_QPYTHON`,
`QUOMMS_G6K_PYTHON` to interpreters that have them; `QUOMMS_SAGE` may be a whole command,
e.g. `conda run --no-capture-output -n sage python`).

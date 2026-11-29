# Dashboard API

FastAPI backend for the dashboard (branch `dashboard`). It reads what the repository
already produced and serves it as JSON with its evidence label (measured, sourced,
estimated, assumed). It computes nothing new and it never runs Sage, G6K or the
quantum code in this version.

## Run (WSL, from the repository root)

```bash
python3 -m venv .venv-api
.venv-api/bin/pip install -r api/requirements.txt
.venv-api/bin/uvicorn api.main:app --port 8000
```

Then open http://localhost:8000/api/docs (interactive list of the endpoints).
WSL forwards localhost to Windows, so the Vite dev server on Windows reaches it
through its `/api` proxy.

## Endpoints

| Method | Path | What it returns |
|---|---|---|
| GET | `/api/health` | `status`, API version, repo commit |
| GET | `/api/protocols` | the 30 protocol rows (bytes from `handshake/messages.py`, security and failure from `results/headline.csv`), each number with its label, plus the sha256 of `headline.csv` |
| GET | `/api/results` | the Lab modules that have saved results |
| GET | `/api/results/{module}` | `join`, `link`, `estimator`, `g6k`, `quantum`: each file with path, sha256, label (per file or per row), meta and rows |

CSV cells become JSON numbers, booleans or text. `inf` and `nan` become `null`
(JSON has no infinity); the Lab shows them as a dash.

Not served on purpose: a "Core-SVP classical minus quantum" number (forbidden by
`results/headline.meta.json`), and `results/quantum/m5_estimator_quantum.csv`
(it has a `gain_vs_classical_bits` column; to be decided with the quantum team).

## Tests

```bash
.venv-api/bin/python -m pytest api
```

- `test_api.py`: endpoints, labels, hashes, and a contract test: `/api/protocols`
  gives the same numbers as the static prototype (`tests/fixtures/prototype_data.json`,
  copied from `claude/site/calculator.html`).
- `test_parity.py`: `web/src/lib/link-parity.json` is what `link/model.py` gives
  today. After changing `link/model.py`, run `python -m api.parity`, then `npm test`
  in `web/` to check the TypeScript port still agrees.

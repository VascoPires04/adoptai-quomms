# Dashboard web

Vite multi-page app, the four pages of the static prototypes without a redesign:

| Page | File | How it works |
|---|---|---|
| Landing | `index.html`, `src/pages/landing.*` | prototype markup, style and script |
| Calculator | `calculator.html`, `src/pages/calculator.*` | prototype markup and script; data from `GET /api/protocols`, link model from `src/lib/linkModel.ts` |
| Lab | `lab.html`, `src/lab/` | React. Server tools (lattice-estimator, G6K, Qiskit) run as jobs through `/api/jobs` with a live log; Handshake, Link and Mosca run in the browser |
| Evidence | `evidence.html`, `src/pages/evidence.css` | static |

Needs Node 22.12 or newer.

```bash
npm install
npm run dev        # http://localhost:5173, proxies /api to http://localhost:8000 (override: QUOMMS_API)
npm test           # parity: src/lib/linkModel.ts against link/model.py (540 cases)
npm run typecheck
npm run build      # dist/, served by the API in the container (docker/dashboard.Dockerfile)
```

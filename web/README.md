# Dashboard web

Vite + React + TypeScript front (the React pages come in phase 3). For now it holds
the TypeScript port of link model v1 (`src/lib/linkModel.ts`) and its parity test
against the Python model.

Needs Node 22.12 or newer.

```bash
npm install
npm test          # parity: src/lib/linkModel.ts against link/model.py (540 cases)
npm run typecheck
```

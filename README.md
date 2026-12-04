# adoptai-quomms

Team Quomms' repository for the Adopt AI Quantum Defense Hackathon (challenge T-2,
"Breaking Post-Quantum Codes").

## What Quomms is

Quomms is a decision tool for post-quantum key exchange on constrained links. The
**Calculator** compares protocols and security levels on a link you describe. The **Lab**
holds the analysis tools behind the numbers: Lattice estimator, Classical attack (G6K),
Quantum, Handshake, Link and Mosca. The **Evidence** page lists every source and the pinned
tools. The numbers rest on measured G6K attacks on small instances and on a quantum cost
estimate made with the Alice & Bob cat-qubit estimator
([anb-estimator](https://github.com/Alice-Bob-SW/anb-estimator), submodule `external/anb-estimator`).

## Labels

Every number carries one of four labels:

| Label | Meaning |
|---|---|
| Measured | We ran it and counted (a real attack, a simulated circuit, a counted gate) |
| Sourced | Printed in a cited standard or paper, copied and not recomputed |
| Estimated | Computed by a model from other numbers |
| Your input | Set by the user for their own system. Internal key: `assumed` |

They are explained on the Evidence page (`web/src/pages/evidence/Evidence.tsx`). The API
uses the keys `measured`, `sourced`, `estimated`, `assumed` (`api/data.py`).

## Layout

- `api/`: FastAPI backend. Serves the saved results with their labels and runs the Lab tools as jobs (see `api/README.md`)
- `web/`: Vite and React front end: `index.html` (landing), `calculator.html`, `lab.html`, `evidence.html` (see `web/README.md`)
- `docker/`: image and scripts for running the site, locally or public (`docker/README.md`, `docker/PUBLIC.md`)
- `Dockerfile`: the research environment (Sage, G6K, Qiskit, pinned tools)
- `dashboard/`: `build_quantum_page.py`, which builds `quantum_tag_search.html` from `results/quantum/`
- `estimator/`: lattice-estimator scripts (security estimates for ML-KEM, AFS-MLKEM, Maul and FrodoKEM)
- `handshake/`: bytes per handshake message for each protocol
- `link/`: link model (packets, airtime, time to key) and link profiles
- `integrate/`: joins link and security results (`headline.csv`, `use_cases.csv`)
- `quantum/`: Grover searches as simulated circuits and their cost on the Alice & Bob estimator (see `quantum/README.md`)
- `kyberlike/`: G6K attack on Kyber-like LWE instances, to compare the measured block size with the lattice-estimator
- `toy/`: small attack implementations written to understand the attacks (not used as evidence)
- `results/`: outputs of the scripts above, with a `.meta.json` next to each main file
- `docs/`: `anb/` (review notes and a plan for the cat-qubit work) and `pitch/` (pitch deck)
- `external/`: third-party tools as git submodules (lattice-estimator, G6K, security-estimates, dake_estimator, leaky-LWE-Estimator, anb-estimator, PQCrypto-LWEKE). Do not edit
- `.github/`: CI workflow (`ci.yml`)

## Requirements

You need Git and Docker. Check whether you already have them:

```bash
git --version
docker --version
docker run --rm hello-world
```

### Windows

Use WSL2 (a Linux environment inside Windows) and run every command from its terminal.

1. In PowerShell as administrator: `wsl --install`, then restart. Open "Ubuntu" from the
   Start menu and create a user. Git is already included in Ubuntu
   (if not: `sudo apt update && sudo apt install -y git`).
2. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and keep the
   "Use WSL 2 based engine" option enabled.
3. In Docker Desktop: Settings > Resources > WSL Integration, enable your Ubuntu distribution.
4. Keep the repository inside the WSL filesystem (for example `~/adoptai-quomms`),
   not under `/mnt/c`, which is much slower.

### Linux

- Git: `sudo apt install git` (Debian/Ubuntu) or the equivalent for your distribution.
- Docker Engine: follow the official guide for your distribution:
  https://docs.docker.com/engine/install/
  Then allow your user to run Docker without `sudo`, and log out and back in:
  ```bash
  sudo usermod -aG docker $USER
  ```

### macOS

- Git: run `xcode-select --install` (or `brew install git` if you use Homebrew).
- Docker: install [Docker Desktop for Mac](https://www.docker.com/products/docker-desktop/)
  (choose the Apple Silicon or Intel version to match your Mac) and start it.

## Setup

```bash
git clone --recursive <repository-url>
cd adoptai-quomms
docker build -t adoptai-quomms .
```

`--recursive` is required so the submodules are fetched at their pinned commits.
The first build takes a long time; later builds reuse Docker's cache.

Start a shell in the research environment, with the repository mounted at `/work`:

```bash
docker run --rm -it -v "$PWD":/work adoptai-quomms
```

Inside the container, `python` is the G6K / fpylll environment, `qpython` the Qiskit one and
`sage` runs SageMath (see `quantum/docs/running.md`). Files written under `/work` stay on the host.

## Run the site locally

API (Python 3, from the repository root):

```bash
python3 -m venv .venv-api
.venv-api/bin/pip install -r api/requirements.txt
.venv-api/bin/uvicorn api.main:app --port 8000
```

Web app (Node 22.12 or newer, in a second terminal):

```bash
cd web
npm install
npm run dev        # http://localhost:5173, proxies /api to http://localhost:8000
```

Saved results are served as they are. Lab runs need the research tools, so use Docker for those
(`docker/README.md`). `npm run build` writes `web/dist/`, which the API serves when present.

## Run it publicly (Docker)

From the repository root, in WSL or Linux with Docker running:

```bash
docker/public.sh            # update: git pull, rebuild, restart, print the link
docker/public.sh url        # print the link
docker/public.sh status     # containers and link
docker/public.sh logs       # follow the app log
docker/public.sh restart    # restart without rebuilding (new link)
docker/public.sh down       # stop the site
```

The link is a temporary Cloudflare quick tunnel: it changes whenever the tunnel restarts and
has no uptime guarantee. The first run creates `docker/.env` from `docker/.env.example`.
Details and limits: `docker/PUBLIC.md`.

## Tests

```bash
python3 -m pytest -q api link handshake integrate   # needs: pip install -r api/requirements.txt
cd web && npm test && npm run typecheck && npm run build
```

CI (`.github/workflows/ci.yml`) runs on pushes to `main` and on pull requests: the Python tests for
`api link handshake integrate` and for `quantum`, and `npm ci`, `typecheck`, `test` and `build` for `web`.
Estimator tests are in `estimator/tests/`; they need SageMath and the slow ones need the Docker image.

## Rebuild results

Each `results/*.meta.json` records how its file was made. The ones that run with plain Python:

```bash
python3 link/run.py results/link_model.csv      # sha256 must equal results/link_model.meta.json
python3 -m integrate.join_security --skip-full  # writes results/headline.csv
python3 -m integrate.use_cases                  # writes results/use_cases.csv
python3 dashboard/build_quantum_page.py         # rebuilds dashboard/quantum_tag_search.html
```

The Sage estimator scripts and the quantum experiments run in the Docker image (`sage`, `python` for G6K, `qpython` for Qiskit and `anbpython` for the Alice & Bob estimator) or, for the estimator, in a Python 3.11 `.venv-anb`.
Some result files record helper commands `scripts/in-docker.sh` and `scripts/provenance.sh`; those helpers are not part of this repository, and the plain `docker run` and Python commands in the files' `command` fields give the same runs. Commands for each experiment: `quantum/docs/running.md`. Overview of the quantum
work: [quantum/README.md](quantum/README.md).

## Branches

`main` is the official branch. The old `dashboard` branch is kept for history.

## Updating a pinned tool

```bash
git -C external/<tool> fetch
git -C external/<tool> checkout <commit>
git add external/<tool>
git commit -m "Bump <tool> to <commit>"
```

Rebuild the image afterwards.

## Contributing

- Do not commit generated environments or large outputs.

## License

The code in this repository is released under the MIT License (see `LICENSE`).
The tools under `external/` (lattice-estimator, G6K, security-estimates, dake_estimator,
leaky-LWE-Estimator) are separate projects included as git submodules; each keeps its own
license, found in its own folder.

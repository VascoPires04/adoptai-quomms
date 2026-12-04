# adoptai-quomms

Team Quomms' repository for the Adopt AI Quantum Defense Hackathon (challenge T-2,
"Breaking Post-Quantum Codes"). It holds the team's code and the shared, reproducible
environment everyone works in.

## Environment

The Docker image bundles the tools below, pinned to exact versions, so that everyone
runs the same setup.

| Tool | Provided as |
|---|---|
| [lattice-estimator](https://github.com/malb/lattice-estimator) | git submodule in `external/`, pinned commit |
| [G6K](https://github.com/fplll/g6k) (with fplll / fpylll) | git submodule in `external/`, pinned commit |
| SageMath | installed in the Docker image |

Other tools are added to the image as the project needs them.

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

## Usage

Start a shell in the environment, with the repository mounted at `/work`:

```bash
docker run --rm -it -v "$PWD":/work adoptai-quomms
```

Inside the container, `python` is the G6K / fpylll environment and `sage` runs SageMath.
Files written under `/work` stay on the host.

## Layout

- `external/`: third-party tools, as submodules (do not edit)
- `Dockerfile`: the environment definition
- `estimator/`: lattice-estimator scripts (security estimates for ML-KEM and for the protocol parameter sets)
- `kyberlike/`: G6K attack on Kyber-like LWE instances, to compare the measured block size with the lattice-estimator
- `quantum/`: toy quantum experiments (see `quantum/README.md`); their Qiskit dependencies are installed in the Docker image
  - sieve search (M1 to M5): a Grover search for a reducing partner in a stored list, one step of a lattice sieve, and the cost of the quantum memory (QRAM) it needs
  - enumeration search (M6 to M9, "tag search" in the code): a QRAM-free quantum enumeration (Grover over discrete-pruning cells: Ludwig's quantum search reduction, with a non-uniform sampler), verified exactly and run in full on SVP-challenge instances up to d = 48, and compared with measured classical enumeration
  - M10: the same tag search mapped to Alice & Bob's cat-qubit estimator and checked against their 2026–2034 roadmap (optional `anb-estimator`; see `quantum/requirements-anb.txt`)
  - M11 and M12: Grover sieving on the same estimator. M11 prices Doriguello et al.'s quantum sieves at ML-KEM sizes; M12 tests the sieve search's partner search against the roadmap under five memory models, including QRAM at unit cost, which fits only if the list sits outside the machine
- `results/`: outputs of the estimator scripts, of the G6K runs and of the quantum toy (`results/quantum/`)
- `toy/`: small attack implementations written to understand the attacks (not used as evidence)

Overview of the results: [Classical Attack Tables](https://claude.ai/artifact/Gp1Qrn72aTsfDiuDiW3gH3).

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

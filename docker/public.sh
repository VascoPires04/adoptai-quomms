#!/usr/bin/env bash
# Public server in one command (WSL, from anywhere in the repository).
#
#   docker/public.sh            update: git pull, rebuild, restart, print the public link
#   docker/public.sh url        print the public link
#   docker/public.sh status     containers and link
#   docker/public.sh logs       follow the app log (Ctrl+C to leave; the site keeps running)
#   docker/public.sh restart    restart without rebuilding (new link)
#   docker/public.sh down       stop the site
#
# See docker/PUBLIC.md for what the setup does.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
COMPOSE=(docker compose -f docker/compose.public.yml --env-file docker/.env --profile quick)

say()  { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31mxx\033[0m %s\n' "$*" >&2; exit 1; }

check() {
  command -v docker >/dev/null || die "docker not found. Install Docker Desktop and turn on WSL integration."
  docker info >/dev/null 2>&1 || die "Docker is not running. Open Docker Desktop and try again."
  if [ ! -f docker/.env ]; then
    cp docker/.env.example docker/.env
    warn "Created docker/.env from the example (runs open to everyone, 4 CPUs, 8 GB). Edit it to change that."
  fi
}

url() {
  # the newest trycloudflare address in the tunnel log, waiting up to 60 s for it
  # (with an argument: wait for an address different from that one)
  local old="${1:-}" u=""
  for _ in $(seq 30); do
    u=$("${COMPOSE[@]}" logs cloudflared-quick 2>/dev/null | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1 || true)
    [ -n "$u" ] && [ "$u" != "$old" ] && break
    u=""
    sleep 2
  done
  [ -n "$u" ] || die "No link yet. Check the tunnel with: docker compose -f docker/compose.public.yml logs cloudflared-quick"
  echo "$u"
}

health() {
  # ask the app from inside its own container (it has no published port)
  for _ in $(seq 30); do
    if "${COMPOSE[@]}" exec -T app /opt/api-env/bin/python -c \
      "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=3)" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  die "The app did not start. See: docker/public.sh logs"
}

update() {
  check
  say "Updating the code"
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    warn "You have local changes; skipping git pull."
  elif [ "$(git rev-parse --abbrev-ref HEAD)" != "main" ]; then
    warn "You are not on main; skipping git pull. Run: git switch main"
  else
    git pull --ff-only origin main || warn "git pull failed; building what is here."
  fi
  if ! docker image inspect adoptai-quomms:latest >/dev/null 2>&1; then
    say "Building the research image (first time only, this takes a while)"
    git submodule update --init --recursive
    docker build -t adoptai-quomms .
  fi
  say "Building the site image (a minute or two)"
  docker build -q -f docker/dashboard.Dockerfile -t quomms-dashboard . >/dev/null
  say "Starting"
  "${COMPOSE[@]}" up -d
  health
  say "Online at:"
  echo
  echo "    $(url)"
  echo
}

case "${1:-update}" in
  update|up) update ;;
  url)       check; url ;;
  status)    check; "${COMPOSE[@]}" ps; echo; url ;;
  logs)      check; "${COMPOSE[@]}" logs -f --tail 50 app ;;
  restart)   check; old=$(url 2>/dev/null || true); "${COMPOSE[@]}" restart; health
             say "Online at (new link):"; echo "    $(url "$old")" ;;
  down)      check; "${COMPOSE[@]}" down; say "Stopped." ;;
  *)         sed -n '2,10p' "$0"; exit 1 ;;
esac

# Dashboard image: the research image (Sage, lattice-estimator, G6K, Qiskit) plus the
# FastAPI backend and the built web front, served together on port 8000.
#
# Build the research image first (unchanged, from the repository root):
#   docker build -t adoptai-quomms .
# Then this one:
#   docker build -f docker/dashboard.Dockerfile -t quomms-dashboard .
# Run (repository mounted at /work, so the API runs the code of the current checkout):
#   docker run --rm -p 8000:8000 -v "$PWD":/work -v quomms-runs:/runs quomms-dashboard
# See docker/README.md.

# ---- web front (Vite build); skipped content-wise until web/ has an app
FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build --if-present && mkdir -p dist

# ---- research image + API
FROM adoptai-quomms:latest
COPY api/requirements.txt /tmp/api-requirements.txt
RUN /usr/bin/python3 -m venv /opt/api-env \
    && /opt/api-env/bin/pip install --no-cache-dir -r /tmp/api-requirements.txt \
    && rm /tmp/api-requirements.txt
COPY --from=web /web/dist /opt/web

# Which interpreter runs which tool (see api/tools.py)
ENV QUOMMS_G6K_PYTHON=/opt/g6k/g6k-env/bin/python \
    QUOMMS_SAGE="/opt/conda/bin/conda run --no-capture-output -n sage python" \
    QUOMMS_QPYTHON=qpython \
    QUOMMS_RUNS_DIR=/runs \
    QUOMMS_WEB_DIST=/opt/web

# Unprivileged user for the public setup (docker/compose.public.yml runs as it);
# /runs belongs to it so a fresh volume mounted there is writable.
RUN useradd --system --uid 10001 --no-create-home --home-dir /tmp --shell /usr/sbin/nologin quomms \
    && mkdir -p /runs && chown 10001:10001 /runs

WORKDIR /work
EXPOSE 8000
CMD ["/opt/api-env/bin/uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]

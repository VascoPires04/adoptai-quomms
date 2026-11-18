FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

# Build tools and libraries needed to compile fplll, fpylll and G6K
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git curl ca-certificates \
    python3 python3-pip python3-venv python3-virtualenv python3-dev \
    autoconf automake libtool pkg-config \
    libgmp-dev libmpfr-dev libqd-dev \
    && rm -rf /var/lib/apt/lists/*

# G6K, pinned by the git submodule (external/g6k at a fixed commit)
COPY external/g6k /opt/g6k
WORKDIR /opt/g6k
RUN PYTHON=python3 ./bootstrap.sh

# Use the G6K virtualenv by default and check that the install works
ENV PATH="/opt/g6k/g6k-env/bin:${PATH}"
ENV LD_LIBRARY_PATH="/opt/g6k/g6k-env/lib"
RUN python -c "import fpylll, g6k; print('g6k ok')"

WORKDIR /work
CMD ["bash"]

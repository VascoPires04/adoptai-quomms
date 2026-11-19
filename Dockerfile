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

# SageMath (needed by the lattice-estimator) in its own conda environment,
# kept separate from the G6K virtualenv so the two do not interfere
RUN curl -L -o /tmp/miniforge.sh \
      "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh" \
    && bash /tmp/miniforge.sh -b -p /opt/conda \
    && rm /tmp/miniforge.sh \
    && /opt/conda/bin/conda create -y -n sage -c conda-forge sage=10.10 python=3.12 \
    && /opt/conda/bin/conda clean -afy

# Wrapper so that `sage` works without activating the environment by hand
RUN printf '#!/bin/bash\nexec /opt/conda/bin/conda run --no-capture-output -n sage sage "$@"\n' \
      > /usr/local/bin/sage \
    && chmod +x /usr/local/bin/sage
RUN sage --version

# Make the g6k package importable from any directory, and check it from outside /opt/g6k
ENV PYTHONPATH="/opt/g6k"
RUN cd / && python -c "import fpylll, g6k; print('g6k importable from anywhere')"

# Dependencies that G6K's scripts import but its requirements do not install
RUN /opt/g6k/g6k-env/bin/pip install six==1.17.0 requests==2.34.2
RUN cd / && python -c "import six, requests; from g6k.algorithms.bkz import pump_n_jump_bkz_tour; print('g6k scripts importable')"

WORKDIR /work
CMD ["bash"]

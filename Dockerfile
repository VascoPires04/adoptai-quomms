FROM ubuntu:24.04@sha256:9c7f200c07e3d4a03e7249d2c16bf66a51120fb876aa2242cf31451412543289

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
# G6K includes <immintrin.h> unconditionally, which does not exist on ARM (e.g. Apple
# Silicon). Its AVX2 code is already behind HAVE_AVX2 with a portable fallback, so only
# the includes need guarding; this is a no-op on x86.
RUN sed -i 's|^#include <immintrin.h>|#if defined(__x86_64__) \|\| defined(__i386__)\n#include <immintrin.h>\n#endif|' \
      kernel/simd.h kernel/bdgl_sieve.cpp \
    && grep -B1 -A1 'immintrin' kernel/simd.h kernel/bdgl_sieve.cpp
RUN PYTHON=python3 ./bootstrap.sh

# Use the G6K virtualenv by default and check that the install works
ENV PATH="/opt/g6k/g6k-env/bin:${PATH}"
ENV LD_LIBRARY_PATH="/opt/g6k/g6k-env/lib"
RUN python -c "import fpylll, g6k; print('g6k ok')"

# SageMath (needed by the lattice-estimator) in its own conda environment,
# kept separate from the G6K virtualenv so the two do not interfere
# Miniforge pinned to a release (was releases/latest)
ARG MINIFORGE_VERSION=26.5.3-0
RUN curl -fL -o /tmp/miniforge.sh \
      "https://github.com/conda-forge/miniforge/releases/download/${MINIFORGE_VERSION}/Miniforge3-${MINIFORGE_VERSION}-$(uname)-$(uname -m).sh" \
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

# Quantum simulation (Qiskit) in its own virtualenv, so it cannot interfere with the G6K one
COPY quantum/requirements.txt /tmp/quantum-requirements.txt
RUN /usr/bin/python3 -m venv /opt/quantum-env \
    && /opt/quantum-env/bin/pip install --no-cache-dir -r /tmp/quantum-requirements.txt \
    && rm /tmp/quantum-requirements.txt

# `qpython` runs the quantum environment without touching PATH (python stays the G6K one)
RUN printf '#!/bin/bash\nexec /opt/quantum-env/bin/python "$@"\n' > /usr/local/bin/qpython \
    && chmod +x /usr/local/bin/qpython
RUN cd / && qpython -c "from qiskit import QuantumCircuit; from qiskit_aer import AerSimulator; qc = QuantumCircuit(2, 2); qc.h(0); qc.cx(0, 1); qc.measure([0, 1], [0, 1]); print(AerSimulator().run(qc, shots=100).result().get_counts())"

# Alice & Bob resource estimator (anb-estimator 0.4.0 ships CPython 3.11 wheels, Ubuntu 24.04 has 3.12),
# in its own Python 3.11 conda environment so it cannot interfere with the others
COPY quantum/requirements-anb.txt /tmp/quantum-requirements-anb.txt
RUN /opt/conda/bin/conda create -y -n anb -c conda-forge python=3.11 \
    && /opt/conda/bin/conda clean -afy \
    && /opt/conda/envs/anb/bin/pip install --no-cache-dir -r /tmp/quantum-requirements-anb.txt \
    && rm /tmp/quantum-requirements-anb.txt

# `anbpython` runs that environment (python stays the G6K one, qpython the Qiskit one)
RUN printf '#!/bin/bash\nexec /opt/conda/envs/anb/bin/python "$@"\n' > /usr/local/bin/anbpython \
    && chmod +x /usr/local/bin/anbpython
RUN cd / && anbpython -c "import anb_estimator; print('anb-estimator importable')"

WORKDIR /work
CMD ["bash"]

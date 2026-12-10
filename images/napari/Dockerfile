# syntax=docker/dockerfile:1.7
# Layer 1 — napari on the shared base.  Plugin images build FROM this (or napari-torch).
ARG BASE=biolaunch/base:latest
FROM ${BASE} AS napari

ARG NAPARI_VERSION=0.4.18
# TARGETARCH (amd64 | arm64) is set by BuildKit. PyPI has no PyQt5 (Qt 5.15) wheels
# for ARM Linux, so on arm64 Qt comes from conda-forge; Intel/AMD builds are unchanged.
ARG TARGETARCH
RUN if [ "$TARGETARCH" = arm64 ]; then \
        micromamba install -y -n base -c conda-forge "pyqt=5.15" && micromamba clean -afy \
     && pip install "napari==${NAPARI_VERSION}" ipykernel; \
    else \
        pip install "napari[pyqt5]==${NAPARI_VERSION}" ipykernel; \
    fi
CMD ["napari"]

# Layer 2 — the heavy, rarely-changing deep-learning stack, shared by every
# GPU plugin image so ~4 GB of CUDA wheels exist exactly once.
FROM napari AS napari-torch
ARG TORCH_VERSION=2.4.1
ARG TARGETARCH
ARG TORCH_INDEX=https://download.pytorch.org/whl/cu121
# ARM Linux: PyPI's processor-only (CPU) build, because this torch version has no
# CUDA wheels for arm64. Fine on Apple Silicon (no NVIDIA GPU in containers there);
# an ARM GPU server (e.g. Grace Hopper) needs its own CUDA build.
ARG TORCH_INDEX_ARM64=https://pypi.org/simple
RUN idx=$([ "$TARGETARCH" = arm64 ] && echo "$TORCH_INDEX_ARM64" || echo "$TORCH_INDEX") \
 && pip install --index-url "$idx" "torch==${TORCH_VERSION}" "torchvision"

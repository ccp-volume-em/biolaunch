# syntax=docker/dockerfile:1.7
# Layer 1 — napari on the shared base.  Plugin images build FROM this (or napari-torch).
ARG BASE=biolaunch/base:latest
FROM ${BASE} AS napari

ARG NAPARI_VERSION=0.4.18
RUN pip install "napari[pyqt5]==${NAPARI_VERSION}" ipykernel
CMD ["napari"]

# Layer 2 — the heavy, rarely-changing deep-learning stack, shared by every
# GPU plugin image so ~4 GB of CUDA wheels exist exactly once.
FROM napari AS napari-torch
ARG TORCH_VERSION=2.4.1
ARG TORCH_INDEX=https://download.pytorch.org/whl/cu121
RUN pip install --index-url "${TORCH_INDEX}" "torch==${TORCH_VERSION}" "torchvision"

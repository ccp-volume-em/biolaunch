# syntax=docker/dockerfile:1.7
# Layer 3 — only the plugins.  Everything below (OS, Qt, Python, napari, torch) is
# shared with every other napari tool image.
#
# This is an in-house rebuild template equivalent to
# quay.io/rosalindfranklininstitute/napari-clemreg-empanada; the upstream image can be
# used unmodified in the catalogue instead.
ARG BASE=biolaunch/napari-torch:latest
FROM ${BASE}

ARG CLEMREG_VERSION=0.2.1
ARG EMPANADA_VERSION=1.2
RUN pip install "napari-clemreg==${CLEMREG_VERSION}" "empanada-napari==${EMPANADA_VERSION}"

LABEL org.biolaunch.gui="qt" org.biolaunch.gpu="recommended"
CMD ["napari"]

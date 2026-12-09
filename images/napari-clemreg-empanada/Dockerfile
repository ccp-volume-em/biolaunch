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

ARG BUILD=0
# BioContainers label scheme + OCI annotations + biolaunch hints (docs/interoperability.md).
# Tag convention: <main software version>--<build>, e.g. 0.4.18--0, never moved.
LABEL software="napari-clemreg-empanada" \
      software.version="napari ${NAPARI_VERSION:-0.4.18}; napari-clemreg ${CLEMREG_VERSION}; empanada-napari ${EMPANADA_VERSION}" \
      version="${BUILD}" \
      base_image="biolaunch/napari-torch" \
      about.summary="napari with CLEM-Reg (CLEM registration) and Empanada (EM panoptic segmentation)" \
      about.home="https://github.com/ccp-volume-em/biolaunch" \
      about.license="SPDX:BSD-3-Clause" \
      about.tags="Imaging, Electron microscopy, CLEM, Segmentation" \
      extra.identifiers.biotools="napari" \
      org.opencontainers.image.source="https://github.com/ccp-volume-em/biolaunch" \
      org.opencontainers.image.licenses="BSD-3-Clause" \
      org.biolaunch.gui="qt" org.biolaunch.gpu="recommended"
CMD ["napari"]

# syntax=docker/dockerfile:1.7
#
# Layer 0 — shared GUI-capable Python base for in-house tool images.
#
# Contains ONLY slow-changing things every GUI tool needs (Qt/XCB/GL runtime libs,
# fonts, a conda-forge Python).  No display server, no Xpra, no Jupyter: those are
# supplied at run time by the display sidecar / add-on directory, so they never
# get duplicated into tool images.
#
# Hierarchy (each arrow = FROM, layers shared on disk, in registries and in pulls):
#   base ─► napari ─► napari-torch ─► napari-clemreg-empanada
#                                └─► (cellpose, stardist, … : plugin layer only)
#        └─► (fiji, ilastik, … built FROM base too)
ARG UBUNTU=ubuntu:24.04
ARG MICROMAMBA=mambaorg/micromamba:2.0
FROM ${MICROMAMBA} AS micromamba
FROM ${UBUNTU}

ARG DEBIAN_FRONTEND=noninteractive
# security.ubuntu.com is sometimes out of step with itself: mid-sync indexes, or a
# package listed before its file is there (a 404 that can last an hour or more).
# archive.ubuntu.com mirrors the same security updates, so if apt fails,
# apt_update and apt_install try again from there.
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    to_archive() { echo "apt failed: retrying with archive.ubuntu.com instead of security.ubuntu.com" >&2; \
        sed -i 's|//security.ubuntu.com/|//archive.ubuntu.com/|g' \
            /etc/apt/sources.list.d/ubuntu.sources /etc/apt/sources.list 2>/dev/null; \
        apt-get update; }; \
    apt_update() { apt-get update || to_archive; }; \
    apt_install() { apt-get install -y --no-install-recommends "$@" \
        || { to_archive && apt-get install -y --no-install-recommends "$@"; }; }; \
    apt_update && apt_install \
        ca-certificates tini \
        libgl1 libegl1 libgl1-mesa-dri libglib2.0-0 libfontconfig1 libdbus-1-3 \
        libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
        libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xfixes0 libxcb-cursor0 \
        libxrender1 libxi6 libsm6 libxext6 fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

ARG PYTHON_VERSION=3.11
COPY --from=micromamba /bin/micromamba /usr/local/bin/micromamba
ENV MAMBA_ROOT_PREFIX=/opt/conda PATH=/opt/conda/bin:$PATH \
    PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
RUN micromamba install -y -n base -c conda-forge "python=${PYTHON_VERSION}" pip \
 && micromamba clean -afy

# Writable, world-usable HOME for arbitrary --user UIDs (the launcher also bind-mounts
# a per-tool persistent home here).
RUN mkdir -p /home/biolaunch && chmod 1777 /home/biolaunch
ENV HOME=/home/biolaunch
WORKDIR /work
ENTRYPOINT ["/usr/bin/tini", "--"]

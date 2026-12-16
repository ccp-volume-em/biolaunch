# syntax=docker/dockerfile:1.7
#
# biolaunch display sidecar — ONE image shared by every tool and every GUI mode.
#
# It holds Xvfb + Xpra (+ HTML5 client).  Tool images never need any of this: the
# app container only receives the X socket + cookie via a private shared directory.
# Updating Xpra therefore never invalidates a single tool layer.
#
#   docker build -t localhost/biolaunch-display:latest images/display
#   apptainer build biolaunch-display.sif images/display/display.def      (HPC)
#
ARG UBUNTU=ubuntu:24.04
FROM ${UBUNTU}

ARG XPRA_CHANNEL=lts            # lts | stable  (xpra.org repositories)
# Xpra series to install, e.g. 7.0 (gets 7.0.x fixes, never a surprise 7.1 or 8).
# Change it on purpose, after the engine tests pass with the new series
# (the weekly "Newest Xpra" check). Empty = newest in the channel.
ARG XPRA_VERSION=7.0
ARG DEBIAN_FRONTEND=noninteractive

# xpra.org is a single server: retry downloads so a brief outage doesn't fail the build.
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
    echo 'Acquire::Retries "8";' > /etc/apt/apt.conf.d/80-retries \
 && apt_update && apt_install ca-certificates wget gnupg \
 && wget -q --tries=8 --retry-connrefused --waitretry=10 -O /usr/share/keyrings/xpra.asc https://xpra.org/xpra.asc \
 && . /etc/os-release \
 && suffix=$([ "$XPRA_CHANNEL" = lts ] && echo "-lts" || echo "") \
 && wget -q --tries=8 --retry-connrefused --waitretry=10 -O /etc/apt/sources.list.d/xpra.sources \
        "https://raw.githubusercontent.com/Xpra-org/xpra/master/packaging/repos/${VERSION_CODENAME}/xpra${suffix}.sources" \
 && if [ -n "$XPRA_VERSION" ]; then \
        printf 'Package: xpra*\nPin: version %s*\nPin-Priority: 1001\n\nPackage: xpra-html5\nPin: version *\nPin-Priority: 500\n' \
            "$XPRA_VERSION" > /etc/apt/preferences.d/xpra; \
    fi \
 && apt_update \
 && echo "xpra versions available from xpra.org (${XPRA_CHANNEL}):" \
 && (apt-cache madison xpra xpra-html5 || true) \
 && apt_install \
        xpra xpra-server xpra-x11 xpra-codecs xpra-html5 xvfb xauth x11-xserver-utils \
        python3-pil python3-cairo python3-gi-cairo \
        fonts-dejavu-core fonts-liberation libgl1-mesa-dri mesa-utils \
 && xpra --version \
 && { [ -z "$XPRA_VERSION" ] || xpra --version 2>&1 | grep -qE "^xpra v?${XPRA_VERSION}([.-]|$)" \
      || { echo "expected Xpra ${XPRA_VERSION}" >&2; exit 1; }; } \
 && apt-get purge -y wget gnupg && apt-get autoremove -y \
 && rm -rf /var/lib/apt/lists/*

COPY --chmod=0755 biolaunch-display /usr/local/bin/biolaunch-display

# Runs as whatever --user / --userns=keep-id the launcher passes; never as root.
ENV HOME=/tmp/xpra-home XDG_RUNTIME_DIR=/tmp/xdg-runtime
# Metadata: BioContainers label scheme (for registries and the BioContainers registry)
# plus the OCI standard annotations. See docs/interoperability.md.
ARG VERSION=0.0.0
ARG BUILD=0
LABEL software="biolaunch-display" \
      software.version="${VERSION}" \
      version="${BUILD}" \
      base_image="ubuntu:24.04" \
      xpra.version="${XPRA_VERSION}" \
      about.summary="Shared Xvfb + Xpra display sidecar for biolaunch GUI containers" \
      about.home="https://github.com/ccp-volume-em/biolaunch" \
      about.license="SPDX:BSD-3-Clause" \
      about.tags="Imaging, Visualisation" \
      org.opencontainers.image.title="biolaunch-display" \
      org.opencontainers.image.description="Shared Xvfb+Xpra display sidecar for biolaunch" \
      org.opencontainers.image.version="${VERSION}--${BUILD}" \
      org.opencontainers.image.source="https://github.com/ccp-volume-em/biolaunch" \
      org.opencontainers.image.licenses="BSD-3-Clause"
ENTRYPOINT ["/usr/local/bin/biolaunch-display"]

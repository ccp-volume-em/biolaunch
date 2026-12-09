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
ARG DEBIAN_FRONTEND=noninteractive

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends ca-certificates wget gnupg \
 && wget -qO /usr/share/keyrings/xpra.asc https://xpra.org/xpra.asc \
 && . /etc/os-release \
 && suffix=$([ "$XPRA_CHANNEL" = lts ] && echo "-lts" || echo "") \
 && wget -qO /etc/apt/sources.list.d/xpra.sources \
        "https://raw.githubusercontent.com/Xpra-org/xpra/master/packaging/repos/${VERSION_CODENAME}/xpra${suffix}.sources" \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
        xpra xpra-html5 xvfb xauth x11-xserver-utils \
        python3-pil python3-cairo python3-gi-cairo \
        fonts-dejavu-core fonts-liberation libgl1-mesa-dri mesa-utils \
 && apt-get purge -y wget gnupg && apt-get autoremove -y \
 && rm -rf /var/lib/apt/lists/*

COPY --chmod=0755 biolaunch-display /usr/local/bin/biolaunch-display

# Runs as whatever --user / --userns=keep-id the launcher passes; never as root.
ENV HOME=/tmp/xpra-home XDG_RUNTIME_DIR=/tmp/xdg-runtime
LABEL org.opencontainers.image.title="biolaunch-display" \
      org.opencontainers.image.description="Shared Xvfb+Xpra display sidecar for biolaunch"
ENTRYPOINT ["/usr/local/bin/biolaunch-display"]

"""Turn common error messages into plain-language explanations and fixes."""

from __future__ import annotations

import re

# (pattern in the error/log text, explanation with what to do). First match wins.
KNOWN_PROBLEMS: list[tuple[str, str]] = [
    (
        r"no space left on device|disk quota exceeded|not enough space",
        "The disk (or the container engine's virtual disk) is full. Open the Storage tab and "
        "clean up unused containers, or run `biolaunch storage --clean`. On Docker Desktop you can "
        "also raise the disk limit: Settings → Resources → Advanced.",
    ),
    (
        r"cannot connect to the docker daemon|is the docker daemon running|"
        r"cannot connect to podman|podman machine .* not running|connection refused.*sock",
        "The container engine isn't running. biolaunch normally starts it for you; if that "
        "failed, open Docker Desktop or Podman Desktop yourself and try again.",
    ),
    (
        r"permission denied.*docker\.sock|got permission denied while trying to connect",
        "Your account isn't allowed to use Docker on this computer. Ask IT to set up rootless "
        "Podman for you (recommended), or to give you Docker access.",
    ),
    (
        r"(mounts denied|path .* is not shared from the host|not shared from os x)",
        "The container engine isn't allowed to see one of the folders you chose. In Docker "
        "Desktop: Settings → Resources → File sharing → add the folder. With Podman on a Mac, "
        "keep the data under your home folder.",
    ),
    (
        r"error while creating mount source path|bind source path does not exist|"
        r"no such file or directory.*mount",
        "One of the folders you chose doesn't exist any more (or a drive was disconnected). "
        "Check the folders in the launch window.",
    ),
    (
        r"permission denied",
        "Permission denied: the tool couldn't read or write a folder. Data "
        "folders are read-only by default: save results in the work folder (/work), or make the "
        "folder read-write if you're sure.",
    ),
    (
        r"read-only file system",
        "The tool tried to write into a read-only place. Save results "
        "to /work (your work folder). If the tool insists on writing elsewhere, tell the "
        "maintainers so its catalogue entry can be fixed.",
    ),
    (
        r"pull access denied|manifest unknown|not found: manifest|repository does not exist",
        "The container image couldn't be found. The catalogue entry may be out of date, or you "
        "may need to be logged in to the registry.",
    ),
    (
        r"tls handshake timeout|i/o timeout|no such host|temporary failure in name resolution|"
        r"proxyconnect|x509: certificate",
        "The container image couldn't be downloaded: the network or your institute's proxy "
        "blocked it. Try on another network, or ask IT to allow quay.io and ghcr.io (see "
        "Troubleshooting → Proxies).",
    ),
    (
        r"toomanyrequests|rate limit",
        "The image registry is limiting downloads. Wait a few minutes and try again.",
    ),
    (
        r"could not select device driver.*gpu|nvidia-container-cli|unresolvable cdi devices|"
        r"libnvidia-ml",
        "The GPU couldn't be given to the container. Launch with GPU set to 'off', or ask IT to "
        "install the NVIDIA Container Toolkit.",
    ),
    (
        r"port is already allocated|address already in use",
        "A network port was taken at the last moment. Just launch again.",
    ),
    (
        r"exec format error|platform .* does not match",
        "This container is built for a different kind of processor (e.g. Intel images on an "
        "Apple Silicon Mac). Turn on Rosetta/x86 emulation in your engine's settings.",
    ),
    (
        r"\boom\b|oomkilled|out of memory|exit code 137",
        "The tool ran out of memory. Close other programs, or give the container engine more "
        "memory (Docker/Podman Desktop → Settings → Resources).",
    ),
    (
        r"timed out .*virtual display|virtual display didn't start",
        "The virtual display didn't start. Check the display image is installed "
        "(`biolaunch doctor`). If it is, send the log lines above to your administrator "
        "or open an issue: they show what Xpra reported.",
    ),
]


def explain_failure(text: str) -> str:
    """A plain-language explanation for an error or log text, or ``""`` if unknown."""
    low = text.lower()
    for pattern, advice in KNOWN_PROBLEMS:
        if re.search(pattern, low):
            return advice
    return ""

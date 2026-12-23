"""Turn common error messages into plain-language explanations and fixes."""

from __future__ import annotations

import re

# (pattern in the error/log text, explanation with what to do). First match wins.
KNOWN_PROBLEMS: list[tuple[str, str]] = [
    (
        r"no space left on device|disk quota exceeded|not enough (free )?space",
        "The disk (or the container engine's virtual disk) is full. Open the Storage tab and "
        "clean up unused containers, or run `biolaunch storage --clean`. On Docker Desktop you can "
        "also raise the disk limit: Settings → Resources → Advanced. If the disk has space, the "
        "tool's temporary folder may be full: see Troubleshooting → The disk is full.",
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
    # Before the general "permission denied": these say it too, but they're about the
    # GPU, not about folders, and the folder advice sent people the wrong way.
    (
        r"error executing hook.*nvidia-cdi-hook",
        "The GPU couldn't be set up in the container: NVIDIA's set-up steps need to add "
        "files, but the container's system disk was already read-only. On Ubuntu 24.04 "
        "this is Podman's crun; ask IT to switch Podman to runc (Troubleshooting → GPU). "
        "Until then, launch with GPU set to 'off'.",
    ),
    (
        r"error creating device nodes|create device inode",
        "The container couldn't be given one of this computer's devices (the GPU or the "
        "graphics card). With the GPU in 'Windows on this screen' mode, update biolaunch "
        "to 0.6.2 or later, or choose another display mode. Otherwise launch with GPU set "
        "to 'off', and send the log to your administrator.",
    ),
    (
        r"set environment variable 'agree_to_matlab_runtime_license'",
        "This tool uses the MATLAB Runtime and stops until you accept its licence. The "
        "standard Microscopy Image Browser entry asks you when you launch it, so update "
        "biolaunch if it didn't. If you added the tool yourself, give its catalogue entry a "
        "`licence:` (see Using biolaunch → Your own tools and plugins).",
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
        r"no matching manifest for|no image found in (the )?manifest list for architecture|"
        r"no match for platform in manifest",
        "This container has no build for this computer's processor type, and the engine "
        "wasn't told to emulate one. Launch again with biolaunch (it now asks for the "
        "Intel/AMD build and emulates it automatically), or choose a processor type under "
        "More options → Processor type (`--platform linux/amd64` on the command line).",
    ),
    (
        r"exec format error|platform .* does not match",
        "This container is built for a different kind of processor (e.g. Intel/AMD images "
        "on an Apple Silicon Mac or an ARM server), and emulation isn't working. On a Mac "
        "with Podman, delete the Podman machine in Podman Desktop (Settings → Resources): "
        "biolaunch creates one with Rosetta the next time you open a tool. With Docker "
        "Desktop, turn on Rosetta (Settings → General). "
        "On Linux, ask IT to install `qemu-user-static` (with "
        "binfmt support). `biolaunch doctor` checks this.",
    ),
    (
        r"docker exporter does not currently support exporting manifest lists|"
        r"multi-platform build is not supported for the docker driver",
        "Docker can't keep an image built for several processor types with its current "
        "settings. Turn on the containerd image store (Docker Desktop: Settings → General), "
        "build one --platform at a time, or use Podman.",
    ),
    (
        r"illegal instruction|sigill|cpu does not support (avx|x86-64-v)",
        "The tool used processor instructions that this computer can't emulate (common "
        "for deep-learning libraries running as Intel/AMD builds on ARM). Use a native "
        "build if the tool has one (More options → Processor type: Automatic), or run it "
        "on an Intel/AMD computer or the cluster.",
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


def out_of_memory_advice(engine_kind: str, limit: str | None = None) -> str:
    """What to say when a tool was killed without anyone asking biolaunch to stop it.

    The engine only reports that the tool was killed, not why, so this says "most
    likely": someone can also end a container from Podman or Docker Desktop.

    Parameters
    ----------
    engine_kind : str
        The renderer's kind: ``"oci"`` (Docker, Podman) or ``"apptainer"``.
    limit : str, optional
        The memory limit chosen for this launch, e.g. ``"8g"``.
    """
    if limit:
        more = f"raise this launch's memory limit ({limit}) under More options"
    elif engine_kind == "apptainer":
        more = "on a cluster, ask for more memory for your job (e.g. --mem=32G)"
    else:
        more = (
            "on Windows or a Mac, give the container engine more memory "
            "(Podman Desktop or Docker Desktop: Settings → Resources)"
        )
    return (
        "The tool was ended suddenly, most likely because it ran out of memory. Files "
        "already saved are kept, but unsaved work is lost. Try a smaller part of your "
        f"data, close other programs, or {more}."
    )


def explain_failure(text: str) -> str:
    """A plain-language explanation for an error or log text, or ``""`` if unknown."""
    low = text.lower()
    for pattern, advice in KNOWN_PROBLEMS:
        if re.search(pattern, low):
            return advice
    return ""

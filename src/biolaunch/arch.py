"""Processor types (CPU architectures): which image build to run or build, and what it costs.

Container images are built for one or more processor types, e.g. ``linux/amd64``
(Intel and AMD, also called x86-64) or ``linux/arm64`` (Apple Silicon, Snapdragon
laptops, AWS Graviton, NVIDIA Grace). A computer runs images for its own type
natively. Images for another type run only under *emulation* (Rosetta on Apple
Silicon, otherwise QEMU), which works but is slower.

Everything here is pure: it reads ``HostFacts`` and never
starts anything, so the command line, the desktop app, ``doctor`` and the
planner all give the same advice.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .detect import HostFacts, RuntimeInfo

AMD64, ARM64 = "amd64", "arm64"
KNOWN = (AMD64, ARM64)

# Rough speeds under emulation, relative to running natively. These are estimates
# from published comparisons, not measurements of our tools: real slowdowns depend
# on the workload (see docs/decisions.md, "Processor types and emulation").
SLOWDOWN = {
    "rosetta": "usually about 1.5–2× slower than a native build",
    "qemu": "usually about 3–10× slower than a native build, sometimes more",
    "rosetta-or-qemu": (
        "usually about 1.5–2× slower than a native build with Rosetta turned on, "
        "and 3–10× slower without it"
    ),
}

NAMES = {
    AMD64: "Intel/AMD (x86-64)",
    ARM64: "ARM (arm64, e.g. Apple Silicon)",
}


def normalise(arch: str) -> str:
    """The OCI name for a processor type: ``x86_64`` → ``amd64``, ``aarch64`` → ``arm64``.

    Accepts a bare architecture or a platform such as ``linux/arm64/v8``.
    """
    a = arch.lower().strip()
    if "/" in a:
        parts = a.split("/")
        a = parts[1] if len(parts) > 1 else parts[0]
    return {"x86_64": AMD64, "x86-64": AMD64, "x64": AMD64, "aarch64": ARM64, "arm64": ARM64}.get(
        a, a
    )


def platform_of(arch: str) -> str:
    """``linux/<arch>``: containers are always Linux, even on macOS and Windows."""
    return f"linux/{normalise(arch)}"


def host_arch(facts: HostFacts) -> str:
    """This computer's processor type (OCI name)."""
    return normalise(facts.arch)


def host_platform(facts: HostFacts) -> str:
    """The image platform that runs natively here, e.g. ``linux/arm64`` on an M-series Mac."""
    return platform_of(facts.arch)


def intel_mac(facts: HostFacts) -> bool:
    """An Intel Mac, which Podman stopped supporting in version 6."""
    return facts.os == "darwin" and host_arch(facts) == AMD64


def describe(arch: str) -> str:
    """A processor type in plain words."""
    a = normalise(arch)
    return NAMES.get(a, a)


def _a(phrase: str) -> str:
    """``phrase`` with "a" or "an" in front."""
    return ("an " if phrase[:1].lower() in "aeiou" else "a ") + phrase


def describe_host(facts: HostFacts) -> str:
    """This computer's processor type, with the most likely example."""
    a = host_arch(facts)
    if a == ARM64:
        example = {
            "darwin": "Apple Silicon",
            "windows": "Windows on ARM, e.g. Snapdragon",
        }.get(facts.os, "ARM server, e.g. Graviton, Ampere or Grace")
        return f"ARM (arm64, {example})"
    return describe(a)


@dataclass
class Emulation:
    """Can this computer's container engine run images built for ``target``?

    Attributes
    ----------
    available : bool or None
        True: set up. False: not set up, so emulated launches will fail. None: probably
        available, but biolaunch can't tell without starting a container.
    method : str
        ``rosetta``, ``qemu``, ``rosetta-or-qemu``, or ``""`` when not available.
    slowdown : str
        A plain-language estimate of the speed cost.
    fix : str
        How to set emulation up (or speed it up), or ``""``.
    """

    target: str
    available: bool | None
    method: str = ""
    slowdown: str = ""
    fix: str = ""


def _binfmt_handles(facts: HostFacts, target: str) -> str:
    """The emulation method registered with the Linux kernel for ``target``, or ``""``."""
    want = ("x86_64", "x86-64", "amd64") if target == AMD64 else ("aarch64", "arm64")
    for name in facts.binfmt:
        low = name.lower()
        if "rosetta" in low and target == AMD64:
            return "rosetta"
        if any(w in low for w in want):
            return "qemu"
    return ""


def emulation(facts: HostFacts, runtime: RuntimeInfo | None, target: str) -> Emulation:
    """How (and whether) images for ``target`` can run on this computer."""
    target = normalise(target)
    if target == host_arch(facts):
        return Emulation(target, True)
    linux_fix = (
        "Ask IT to install x86-64 emulation once (needs administrator rights): "
        "`sudo apt install qemu-user-static binfmt-support` (Ubuntu/Debian) or "
        "`sudo dnf install qemu-user-static` (Fedora/RHEL)."
        if target == AMD64
        else "Ask IT to install ARM emulation once (package `qemu-user-static`)."
    )
    if facts.os == "darwin" and target == AMD64:
        name = runtime.name if runtime else ""
        advice = {
            # Podman adds Rosetta only to machines it creates, and only with applehv.
            "podman": "If tools are very slow or close as they start, the Podman machine may "
            "have been created without Rosetta. Delete it in Podman Desktop (Settings → "
            "Resources): biolaunch creates one with Rosetta the next time you open a tool. "
            "The tools you downloaded go with it, and download again.",
            "docker": "Turn on Rosetta in Docker Desktop: Settings → General → 'Use Rosetta "
            "for x86_64/amd64 emulation' (with the Apple Virtualization framework).",
        }.get(name, "Turn on Rosetta in your container engine's settings.")
        return Emulation(
            target,
            True,
            "rosetta-or-qemu",
            SLOWDOWN["rosetta-or-qemu"],
            advice,
        )
    if runtime is not None and runtime.desktop_vm:
        # Docker Desktop (Windows on ARM, Linux) and the Podman machine bring QEMU
        # inside their own virtual machine; biolaunch can't look inside without
        # starting a container.
        return Emulation(target, None, "qemu", SLOWDOWN["qemu"], "")
    if facts.os == "linux":
        method = _binfmt_handles(facts, target)
        if method:
            return Emulation(target, True, method, SLOWDOWN[method], "")
        return Emulation(target, False, "", "", linux_fix)
    return Emulation(target, None, "qemu", SLOWDOWN["qemu"], "")


@dataclass
class PlatformChoice:
    """Which build of an image to use here, and what the person should know about it.

    Attributes
    ----------
    platform : str
        ``linux/<arch>`` to run.
    native : bool
        It matches this computer's processor (full speed).
    requested : str
        ``auto`` or the platform the person asked for.
    warnings : list of str
        Plain-language warnings to show before launching.
    advice : str
        One line on why this choice was made.
    """

    platform: str
    native: bool
    requested: str = "auto"
    emulation: Emulation | None = None
    warnings: list[str] = field(default_factory=list)
    advice: str = ""

    @property
    def arch(self) -> str:
        return normalise(self.platform)

    @property
    def forced(self) -> bool:
        """The engine must be told the platform explicitly (it would pick another)."""
        return not self.native


def tool_platforms(platforms: list[str]) -> list[str]:
    """A tool's platforms, normalised to ``linux/<arch>``, in catalogue order."""
    out: list[str] = []
    for p in platforms or [platform_of(AMD64)]:
        q = platform_of(p)
        if q not in out:
            out.append(q)
    return out


def emulation_warning(title: str, facts: HostFacts, emu: Emulation, built_for: str) -> list[str]:
    """The warning shown whenever an image will run under emulation."""
    msg = (
        f"{title} will run under emulation: this computer has {_a(describe_host(facts))} "
        f"processor, and the container is built for {describe(built_for)}. It should still "
        f"work, but expect it to be slower ({emu.slowdown or 'speed unknown'}): start-up, "
        f"segmentation, deep learning and 3D rendering are affected most. NVIDIA GPUs "
        f"can't be used under emulation."
    )
    out = [msg]
    if emu.available is False:
        out.append(
            "Emulation doesn't seem to be set up on this computer, so the launch will "
            f"probably fail with 'exec format error'. {emu.fix}"
        )
    elif emu.method == "rosetta-or-qemu" and emu.fix:
        out.append(f"For the best speed: {emu.fix}")
    return out


def choose_platform(
    title: str,
    platforms: list[str],
    facts: HostFacts,
    runtime: RuntimeInfo | None,
    requested: str = "auto",
) -> PlatformChoice:
    """Pick the image build to run: the native one when there is one.

    Parameters
    ----------
    title : str
        The tool's name, for messages.
    platforms : list of str
        Platforms the image is published for (the catalogue's ``platforms``).
    requested : str
        ``auto`` (recommended), or a platform/architecture the person chose
        under the advanced options.
    """
    available = tool_platforms(platforms)
    native = host_platform(facts)
    if requested and requested != "auto":
        want = platform_of(requested)
        choice = PlatformChoice(want, want == native, requested=want)
        if want not in available:
            choice.warnings.append(
                f"{title}'s catalogue entry doesn't list a {describe(want)} build "
                f"(it lists {', '.join(available)}), so the launch may fail."
            )
        choice.advice = f"You chose {want}" + (
            " (this computer's own type)." if choice.native else "."
        )
    elif native in available:
        choice = PlatformChoice(native, True)
        choice.advice = f"Using the native {native} build (full speed on this computer)."
    else:
        choice = PlatformChoice(available[0], False)
        choice.advice = (
            f"{title} has no {describe(native)} build, so the {available[0]} build runs "
            f"under emulation."
        )
    if not choice.native:
        choice.emulation = emulation(facts, runtime, choice.arch)
        choice.warnings += emulation_warning(title, facts, choice.emulation, choice.arch)
        if choice.requested != "auto" and native in available:
            choice.warnings.append(
                f"A native {native} build exists and would be faster: choose 'Automatic' "
                f"unless you need the {choice.platform} build (e.g. to compare results)."
            )
    return choice


# ---- building images --------------------------------------------------------
@dataclass
class BuildChoice:
    """Platforms to build for, and what the person should know first."""

    platforms: list[str]
    native: str
    messages: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def cross(self) -> bool:
        """At least one platform isn't this computer's own (built under emulation)."""
        return any(p != self.native for p in self.platforms)


def choose_build(
    facts: HostFacts, runtime: RuntimeInfo | None, requested: list[str] | None = None
) -> BuildChoice:
    """Platforms to build an image for. By default only this computer's own.

    Building for another processor type is an advanced option: it runs the build
    steps under emulation (slow), and the result won't run natively here.
    """
    native = host_platform(facts)
    wanted = [platform_of(p) for r in (requested or []) for p in r.split(",") if p.strip()]
    wanted = list(dict.fromkeys(wanted)) or [native]
    bad = [p for p in wanted if normalise(p) not in KNOWN]
    choice = BuildChoice(wanted, native)
    choice.messages.append(
        f"This computer has {_a(describe_host(facts))} processor: building for {', '.join(wanted)}."
    )
    if wanted == [native]:
        choice.messages.append(
            "That's the right choice for running here. To build for other computers too "
            f"(advanced), add --platform {platform_of(AMD64)},{platform_of(ARM64)}."
        )
    if bad:
        choice.warnings.append(
            f"biolaunch is only tested on {', '.join(platform_of(a) for a in KNOWN)}; "
            f"{', '.join(bad)} may not build."
        )
    for p in wanted:
        if p == native or normalise(p) not in KNOWN:
            continue
        emu = emulation(facts, runtime, p)
        choice.warnings.append(
            f"Building for {p} ({describe(p)}) on this computer runs every build step "
            f"under emulation, so it is much slower than a native build (often 5–20× for "
            f"steps that compile or install packages). The result is for other computers: "
            f"here it would also run under emulation."
        )
        if emu.available is False:
            choice.warnings.append(f"Emulation isn't set up, so this build will fail. {emu.fix}")
    if native not in wanted:
        choice.warnings.append(
            f"You're not building for this computer's own type ({native}), so the image "
            f"will run here only under emulation."
        )
    return choice

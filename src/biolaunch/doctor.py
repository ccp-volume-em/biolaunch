"""Setup checks: is this computer ready, and if not, exactly what to do.

Used by ``biolaunch doctor`` and the desktop app's *Setup check* tab. Each
problem comes with plain-language steps. Problems that need administrator
rights are collected into a ready-to-send request for the IT team.
"""

from __future__ import annotations

import contextlib
import os
import shlex
import shutil
import ssl
import subprocess
import urllib.error
import webbrowser
from dataclasses import dataclass
from pathlib import Path

from . import arch, catalog, display, engine, paths, storage
from .catalog import Settings, Tool, user_settings_file
from .detect import HostFacts, hidden_window, run_probe
from .net import urlopen

INSTALL = {
    "windows": (
        "Install Podman Desktop (free) from https://podman-desktop.io/downloads, open it once and "
        "follow its set-up (it creates the Podman 'machine'). It needs Windows Subsystem for "
        "Linux (WSL 2), which needs administrator rights the first time: if you can't install, "
        "send IT the request below. Docker Desktop also works if your institute has a licence."
    ),
    "darwin": (
        "Install Podman Desktop (free) from https://podman-desktop.io/downloads (or via your "
        "institute's Self Service app). Open it once and let it install Podman, but skip creating "
        "a Podman machine: biolaunch creates one that runs Intel/AMD tools properly. Docker "
        "Desktop also works if your institute has a licence."
    ),
    "intel-mac": (
        "Install Docker Desktop for Mac with Intel chip from "
        "https://docs.docker.com/desktop/setup/install/mac-install/ (or via your institute's "
        "Self Service app), open it once and accept its agreement. Podman no longer supports "
        "Intel Macs. Docker Desktop is free only for some uses: ask IT whether your institute "
        "needs, or already has, a licence."
    ),
    "linux": (
        "Ask IT to install Podman (package `podman`, plus `uidmap`) and to add your user to "
        "/etc/subuid and /etc/subgid. No administrator? Apptainer can be installed into your own "
        'account: see the Installation guide ("No administrator rights at all: Apptainer").'
    ),
}


def _major(version: str) -> int:
    first = version.split(".")[0]
    return int(first) if first.isdigit() else 0


@dataclass
class Check:
    """One check and its result."""

    name: str
    status: str  # ok | info | warn | fail
    summary: str
    fix: str = ""
    needs_admin: bool = False
    it_request: str = ""  # sentence for the IT request, when needs_admin


def _registry_status(host: str = "quay.io") -> str:
    """``ok``, ``unreachable``, or ``untrusted`` when its certificate isn't recognised."""
    try:
        urlopen(f"https://{host}/v2/", timeout=8)
        return "ok"
    except urllib.error.HTTPError:
        return "ok"  # 401 means we reached it
    except OSError as e:
        reason = getattr(e, "reason", e)
        return "untrusted" if isinstance(reason, ssl.SSLCertVerificationError) else "unreachable"


def arch_checks(
    facts: HostFacts, settings: Settings, tools: list[Tool] | None = None
) -> list[Check]:
    """This computer's processor type, which tools run natively, and the emulation cost."""
    from .decide import choose_runtime

    native = arch.host_platform(facts)
    try:
        rt = facts.runtimes.get(choose_runtime(facts, settings))
    except SystemExit:
        rt = None
    out = [
        Check(
            "Processor type",
            "ok",
            f"{arch.describe_host(facts)}: tools built for {native} run at full speed.",
        )
    ]
    emulated = [t for t in tools or [] if native not in arch.tool_platforms(t.platforms)]
    if not emulated:
        return out
    target = arch.normalise(arch.tool_platforms(emulated[0].platforms)[0])
    emu = arch.emulation(facts, rt, target)
    names = ", ".join(t.title for t in emulated[:6]) + (" …" if len(emulated) > 6 else "")
    summary = (
        f"{len(emulated)} tool{'s' * (len(emulated) != 1)} ({names}) "
        f"{'have' if len(emulated) != 1 else 'has'} no {native} build and will run under "
        f"emulation: {emu.slowdown or 'slower than native'}. NVIDIA GPUs can't be used "
        "under emulation."
    )
    if emu.available is False:
        out.append(
            Check(
                "Emulation",
                "fail",
                summary + " Emulation isn't set up, so these tools won't start.",
                emu.fix,
                needs_admin=True,
                it_request=f"install {arch.describe(target)} emulation for containers "
                "(qemu-user-static with binfmt_misc)",
            )
        )
    else:
        out.append(Check("Emulation", "warn", summary, emu.fix))
    return out


def display_sif_check(settings: Settings) -> Check:
    """Whether Apptainer's display image is set up, built and from the current recipe."""
    name = "Display image"
    without = "Until then, tools' windows open only directly on this computer's screen (X11)."
    if not settings.display_sif:
        return Check(
            name,
            "warn",
            f"No display image is set up for Apptainer. {without}",
            f"Whoever looks after biolaunch here: set `display_sif` in "
            f"{catalog.SITE_DIR / 'site.yaml'}, then run `biolaunch fetch`.",
        )
    sif = Path(settings.display_sif)
    rebuild = (
        "Whoever looks after biolaunch here: run `biolaunch fetch`, which also downloads any "
        "missing tools. For the display image alone, run "
        f"`biolaunch build-display --sif {shlex.quote(str(sif))}`."
    )
    if not os.path.exists(sif):
        return Check(name, "warn", f"{sif} hasn't been built yet. {without}", rebuild)
    ctx = display.recipe_dir()
    current = display.sif_is_current(sif, ctx) if ctx else None
    if current is False:
        return Check(
            name,
            "warn",
            f"{sif} was built by a different version of biolaunch, so tools' windows may not open.",
            rebuild,
        )
    if current is None and ctx:
        return Check(
            name,
            "info",
            f"{sif} is installed, but there's no record of which version of biolaunch built it. "
            "If tools' windows don't open, rebuild it with `biolaunch fetch`.",
        )
    return Check(name, "ok", "The shared display image (SIF) is installed.")


def run_checks(
    facts: HostFacts, settings: Settings, tools: list[Tool] | None = None, network: bool = True
) -> list[Check]:
    """Run every check for this computer."""
    out: list[Check] = []
    add = out.append
    rts = facts.runtimes
    osn = facts.os
    intel = arch.intel_mac(facts)

    # 1. engine --------------------------------------------------------------
    if not rts:
        add(
            Check(
                "Container engine",
                "fail",
                "No container engine is installed.",
                install_hint(osn, intel),
                needs_admin=True,
                it_request="install Docker Desktop for Mac with Intel chip "
                "(docs.docker.com/desktop), and check whether we need a licence for it"
                if intel
                else {
                    "windows": "install Podman Desktop and enable WSL 2 "
                    "(`wsl --install --no-distribution`, then restart)",
                    "darwin": "install Podman Desktop (podman-desktop.io)",
                    "linux": "install podman and uidmap, and add subuid/subgid "
                    "ranges for my account",
                }.get(osn, "install Podman"),
            )
        )
    for name, rt in rts.items():
        if intel and name == "podman" and _major(rt.version) >= 6 and not rt.usable:
            add(
                Check(
                    "Podman engine",
                    "info" if "docker" in rts else "fail",
                    f"Podman {rt.version} is installed, but Podman no longer supports Intel Macs.",
                    "" if "docker" in rts else INSTALL["intel-mac"],
                )
            )
        elif rt.usable:
            kind = (
                "rootless"
                if rt.rootless
                else ("in a virtual machine" if rt.desktop_vm else "rootful")
            )
            add(
                Check(
                    f"{name.capitalize()} engine", "ok", f"{name} {rt.version} is running ({kind})."
                )
            )
        else:
            act = engine.plan_start(rt)
            if act.can_start and settings.engine_autostart:
                add(
                    Check(
                        f"{name.capitalize()} engine",
                        "info",
                        f"{name} is installed but not running; biolaunch will {act.how} "
                        "when you launch a tool.",
                    )
                )
            else:
                add(
                    Check(
                        f"{name.capitalize()} engine",
                        "fail",
                        f"{name} isn't working.",
                        act.advice,
                        needs_admin=act.needs_admin,
                        it_request=f"make {name} work for my account: {act.advice}",
                    )
                )
        for note in rt.notes:
            if "rootful Docker" in note:
                add(
                    Check(
                        "Docker access",
                        "warn",
                        "Docker runs as administrator here.",
                        "On a shared computer this lets any Docker user control the whole "
                        "machine. Ask IT about rootless Podman.",
                    )
                )
        if rt.desktop_vm and rt.vm_memory:
            need = max([t.min_memory_gb for t in tools or []] or [4]) * 1e9
            if rt.vm_memory < need:
                add(
                    Check(
                        "Engine memory",
                        "warn",
                        f"The container engine may use only {paths.human_bytes(rt.vm_memory)}"
                        " of memory, which is too little for big volumes.",
                        "Podman Desktop: Settings → Resources → edit the machine's memory. "
                        "Docker Desktop: Settings → Resources → Memory limit.",
                    )
                )
    if osn == "linux" and "podman" in rts and not rts["podman"].usable:
        user = facts.user
        has = False
        with contextlib.suppress(OSError):
            has = any(line.split(":")[0] == user for line in open("/etc/subuid"))  # noqa: SIM115
        if not has:
            add(
                Check(
                    "Rootless Podman",
                    "fail",
                    "Your account has no subuid/subgid range.",
                    "Rootless Podman needs one. Send IT the request below.",
                    True,
                    f"run `usermod --add-subuids 100000-165535 --add-subgids 100000-165535 {user}`",
                )
            )
    if osn == "windows":
        wsl = run_probe(["wsl", "--status"], 15)
        if wsl is None:
            add(
                Check(
                    "WSL 2",
                    "fail",
                    "Windows Subsystem for Linux isn't set up.",
                    "It needs administrator rights once. Send IT the request below.",
                    True,
                    "enable WSL 2: run `wsl --install --no-distribution` as administrator and "
                    "restart",
                )
            )
        else:
            add(Check("WSL 2", "ok", "Windows Subsystem for Linux is available."))

    # 2. processor type -----------------------------------------------------
    out.extend(arch_checks(facts, settings, tools))

    # 3. GPU -----------------------------------------------------------------
    if facts.nvidia_gpu:
        if any(r.gpu_runtime for r in rts.values()):
            add(Check("GPU", "ok", "NVIDIA GPU found and the container engine can use it."))
        else:
            add(
                Check(
                    "GPU",
                    "warn",
                    "NVIDIA GPU found, but containers can't use it yet.",
                    "Ask IT to install the NVIDIA Container Toolkit (and run "
                    "`nvidia-ctk cdi generate` for Podman).",
                    True,
                    "install the NVIDIA Container Toolkit so containers can use the GPU",
                )
            )
    else:
        add(
            Check(
                "GPU",
                "info",
                "No NVIDIA GPU: tools run on the processor (deep-learning "
                "features will be slow or unavailable).",
            )
        )

    # 4. display -----------------------------------------------------------
    if facts.display_local:
        add(Check("Display", "ok", "Windows can open directly on this screen (X11)."))
    else:
        add(
            Check(
                "Display", "info", "Tools will open in your web browser (no extra software needed)."
            )
        )
    if not facts.host_xpra:
        add(
            Check(
                "Xpra client (optional)",
                "info",
                "Not installed. It's only needed if you prefer tools in their own windows "
                "instead of a browser tab.",
                "Install from https://xpra.org if wanted.",
            )
        )
    try:
        webbrowser.get()
        add(Check("Web browser", "ok", "A web browser is available."))
    except webbrowser.Error:
        if not facts.remote:
            add(Check("Web browser", "warn", "No web browser found to open tools in."))

    # 5. display image -------------------------------------------------------
    for name, rt in rts.items():
        if name == "apptainer":
            add(display_sif_check(settings))
        elif rt.usable:
            r = subprocess.run(
                display.labels_command(rt.path, settings.display_image),
                capture_output=True,
                text=True,
                **hidden_window(),
            )
            ctx = display.recipe_dir() if settings.display_image == display.MANAGED_IMAGE else None
            if r.returncode == 0 and ctx and not display.is_current(r.stdout, ctx):
                add(
                    Check(
                        "Display image",
                        "info",
                        f"{settings.display_image} was built by an earlier version of "
                        "biolaunch; it is rebuilt the next time you open a tool.",
                    )
                )
            elif r.returncode == 0:
                add(Check("Display image", "ok", f"{settings.display_image} is installed."))
            else:
                add(
                    Check(
                        "Display image",
                        "info",
                        f"{settings.display_image} isn't downloaded "
                        "yet; it is fetched (or built) the first time you open a tool.",
                    )
                )

    # 6. disk ---------------------------------------------------------------
    rep = storage.report(settings, storage_roots=storage.local_storage_roots(facts))
    for w in rep.warnings:
        add(
            Check(
                "Disk space",
                "fail" if w.level == "critical" else "warn",
                w.message,
                "Open the Storage tab, or run `biolaunch storage --clean`.",
            )
        )
    if not rep.warnings and rep.free:
        where = "; ".join(
            f"{label}: {paths.human_bytes(free)} free" for label, (free, _total) in rep.free.items()
        )
        add(Check("Disk space", "ok", f"{where}."))

    # 7. network -------------------------------------------------------------
    if network:
        status = _registry_status()
        if status == "untrusted":
            add(
                Check(
                    "Network",
                    "warn",
                    "quay.io, where the tools are downloaded from, answered with a security "
                    "certificate that biolaunch doesn't recognise.",
                    "Institute networks often cause this by inspecting traffic. If downloads fail, "
                    "try another network (e.g. at home), and send IT the request below.",
                    True,
                    "exempt quay.io and ghcr.io (container registries) from HTTPS inspection, or "
                    "add the institute's certificate to the container engine",
                )
            )
        elif status == "unreachable":
            add(
                Check(
                    "Network",
                    "warn",
                    "Can't reach quay.io, where the tools are downloaded from.",
                    "On an institute network a proxy may be needed: set it in Podman/Docker "
                    "Desktop → Settings → Proxy, and in the HTTPS_PROXY environment variable. "
                    "Ask IT for the proxy address.",
                    True,
                    "allow HTTPS access to quay.io and ghcr.io (container registries)",
                )
            )
        else:
            add(Check("Network", "ok", "The tool registry (quay.io) is reachable."))

    # 8. where things are ------------------------------------------------------
    add(
        Check(
            "Settings",
            "info",
            f"Your settings: {user_settings_file()}. Launch history and logs: {paths.state_dir()}.",
        )
    )
    return out


def it_request(checks: list[Check], facts: HostFacts) -> str:
    """A polite, specific request to send to the IT team, or ``""`` if none is needed."""
    items = [c.it_request for c in checks if c.needs_admin and c.it_request]
    if not items:
        return ""
    lines = "\n".join(f"  {i}. {item}" for i, item in enumerate(dict.fromkeys(items), 1))
    return (
        "Subject: Software set-up request: container engine for image analysis\n\n"
        "Hello,\n\n"
        "I need to run curated image-analysis tools (napari, Fiji, ilastik…) packaged as "
        "containers, using the open-source launcher biolaunch. On my computer "
        f"({facts.hostname}, {facts.os}, user {facts.user}) this needs, once, with "
        "administrator rights:\n\n"
        f"{lines}\n\n"
        "Day-to-day use needs no administrator rights: the containers run as my own user, "
        "without extra privileges, and only see the folders I choose.\n\n"
        "Thank you!"
    )


PODMAN_DESKTOP_URL = "https://podman-desktop.io/downloads"
DOCKER_DESKTOP_MAC_URL = "https://docs.docker.com/desktop/setup/install/mac-install/"
WINGET_PODMAN_DESKTOP = ["winget", "install", "--id", "RedHat.Podman-Desktop", "--exact"]
BREW_PODMAN_DESKTOP = ["brew", "install", "--cask", "podman-desktop"]
BREW_DOCKER_DESKTOP = ["brew", "install", "--cask", "docker-desktop"]


@dataclass
class EngineInstall:
    """How biolaunch can help install a container engine on this computer.

    ``command`` is shown to the person and run in a terminal window they can watch,
    so any question from the package manager (a licence, a password) reaches them.
    It is empty when the only help is the download page.
    """

    engine: str
    command: list[str]
    url: str
    after: str
    installed: bool = False  # the app is there, but its set-up hasn't been run
    why: str = "it's free"  # completes "We recommend <engine>: …"


def podman_desktop_app(osn: str) -> Path | None:
    """Where the Podman Desktop app is installed by default on ``osn``."""
    if osn == "darwin":
        return Path("/Applications/Podman Desktop.app")
    if osn == "windows":
        local = os.environ.get("LOCALAPPDATA", "")
        return Path(local, "Programs", "Podman Desktop", "Podman Desktop.exe") if local else None
    return None


# Podman Desktop may create a machine without Rosetta, which makes some tools crash.
MAC_PODMAN_SETUP = (
    "follow its set-up to install Podman. If it also offers to create a Podman machine, skip that: "
    "biolaunch creates one the first time you open a tool, set up to run Intel/AMD tools. "
)


def _docker_desktop_install(which, exists) -> EngineInstall:
    """Docker Desktop, for an Intel Mac."""
    first_run = (
        "accept its agreement, and wait until it says the engine is running. You can skip "
        "signing in. Then click Run checks again."
    )
    why = (
        "Podman no longer supports Intel Macs. Docker Desktop is free only for some uses, so "
        "ask IT whether your institute needs, or already has, a licence"
    )
    if exists(Path("/Applications/Docker.app")):
        return EngineInstall(
            "Docker Desktop",
            [],
            DOCKER_DESKTOP_MAC_URL,
            f"Docker Desktop is installed but not set up yet. Open it, {first_run}",
            installed=True,
            why=why,
        )
    return EngineInstall(
        "Docker Desktop",
        BREW_DOCKER_DESKTOP if which("brew") else [],
        DOCKER_DESKTOP_MAC_URL,
        f"When it has finished, open Docker Desktop once, {first_run}",
        why=why,
    )


def engine_install(
    osn: str, which=shutil.which, exists=lambda p: p.exists(), intel_mac: bool = False
) -> EngineInstall | None:
    """The recommended way to install a container engine here, or ``None``.

    Podman Desktop on Windows (with winget) and macOS (with Homebrew), otherwise its
    download page. On Linux installing Podman needs administrator rights, so there
    is no one-click option: ``INSTALL`` says what to ask IT for. When Podman
    Desktop is already installed, ``installed`` is set and there's nothing to run.
    An Intel Mac gets Docker Desktop, as Podman no longer supports those.
    """
    if intel_mac:
        return _docker_desktop_install(which, exists)
    app = podman_desktop_app(osn)
    if app is not None and exists(app):
        return EngineInstall(
            "Podman Desktop",
            [],
            PODMAN_DESKTOP_URL,
            "Podman Desktop is installed but not set up yet. Open it and "
            + (
                MAC_PODMAN_SETUP
                if osn == "darwin"
                else "follow its set-up: it creates the Podman 'machine' that runs the tools. "
            )
            + "Then click Run checks again.",
            installed=True,
        )
    if osn == "windows":
        after = (
            "When it has finished, open Podman Desktop once and follow its set-up: it creates "
            "the Podman 'machine' that runs the tools. Then click Run checks again."
        )
        cmd = WINGET_PODMAN_DESKTOP if which("winget") else []
        after += (
            " Podman needs Windows Subsystem for Linux (WSL 2), which needs administrator "
            "rights once: if you can't install it, use Copy request for IT."
        )
        return EngineInstall("Podman Desktop", cmd, PODMAN_DESKTOP_URL, after)
    if osn == "darwin":
        after = (
            f"When it has finished, open Podman Desktop once and {MAC_PODMAN_SETUP}"
            "Then click Run checks again."
        )
        cmd = BREW_PODMAN_DESKTOP if which("brew") else []
        return EngineInstall("Podman Desktop", cmd, PODMAN_DESKTOP_URL, after)
    return None


def terminal_argv(osn: str, command: list[str], which=shutil.which) -> list[str]:
    """Arguments that run ``command`` in a new terminal window the person can see.

    The window stays open afterwards, so the result (or an error) can be read.
    """
    exe = which(command[0]) or command[0]
    if osn == "windows":
        # `start` opens a new console window; the first quoted argument is its title.
        return ["cmd", "/c", "start", "biolaunch", "cmd", "/k", exe, *command[1:]]
    if osn == "darwin":
        line = shlex.join([exe, *command[1:]])
        return [
            "osascript",
            "-e",
            f'tell application "Terminal" to do script "{line}"',
            "-e",
            'tell application "Terminal" to activate',
        ]
    raise ValueError(f"no terminal window for {osn}")


def start_engine_install(osn: str, inst: EngineInstall) -> None:
    """Run ``inst.command`` in a terminal window, without waiting for it."""
    subprocess.Popen(terminal_argv(osn, inst.command), **hidden_window())  # noqa: S603


def install_hint(osn: str, intel_mac: bool = False) -> str:
    """How to get a container engine on this kind of computer, in plain words."""
    if intel_mac:
        return INSTALL["intel-mac"]
    return INSTALL.get(osn, INSTALL["linux"])


def has_command(name: str) -> bool:
    return shutil.which(name) is not None

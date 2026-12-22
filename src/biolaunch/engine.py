"""Start and stop the container engine for the user, so they never have to.

Docker Desktop and Podman on macOS/Windows run containers in a small virtual
machine that has to be running first. On Linux, rootless Docker runs as a user
service and Podman needs nothing started. Apptainer has no engine at all.

biolaunch remembers whether *it* started the engine, so that, by default, it
only stops what it started (setting ``engine_stop_on_exit``).

On macOS, biolaunch also sizes the Podman machine's memory whenever it creates or
starts the machine (setting ``podman_machine_memory``): see
[`suggested_machine_memory_mib`][biolaunch.engine.suggested_machine_memory_mib].
On an Apple Silicon Mac it creates the machine with Rosetta, so Intel/AMD tools run
well; an existing machine is never recreated, because that deletes its images.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import psutil

from . import paths
from .detect import (
    RuntimeInfo,
    detect_runtimes,
    hidden_window,
    intel_app_on_apple_silicon,
    run_probe,
)

Progress = Callable[[str], None]

_STARTED_FLAG = "engine-started-by-biolaunch.json"

_MIB = 1024**2
_GIB = 1024**3
# Podman's own default machine size; never suggest less.
_MIN_MACHINE_MIB = 2048


@dataclass
class EngineAction:
    """What it takes to make an engine usable."""

    can_start: bool
    how: str  # plain-language description of what will happen
    needs_admin: bool = False
    advice: str = ""  # what the user should do if biolaunch can't


def _os() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    return "darwin" if sys.platform == "darwin" else "linux"


def _apple_silicon() -> bool:
    if _os() != "darwin":
        return False
    return platform.machine().lower() in ("arm64", "aarch64") or intel_app_on_apple_silicon(
        run_probe
    )


def _docker_desktop_exe() -> str | None:
    for p in (
        r"C:\Program Files\Docker\Docker\Docker Desktop.exe",
        "/Applications/Docker.app",
    ):
        if Path(p).exists():
            return p
    return None


def plan_start(rt: RuntimeInfo) -> EngineAction:
    """Explain how biolaunch would get ``rt`` running (without doing it)."""
    if rt.usable:
        return EngineAction(True, "already running")
    osn = _os()
    if rt.name == "apptainer":
        return EngineAction(
            False,
            "",
            advice="Apptainer is installed but doesn't work: "
            "ask your administrator to check `apptainer --version`.",
        )
    if rt.name == "podman":
        if osn == "linux":
            return EngineAction(
                False,
                "",
                advice=(
                    "Podman is installed but not working for your account. The usual cause is "
                    "missing entries for your user in /etc/subuid and /etc/subgid: ask your "
                    "administrator to run `sudo usermod --add-subuids 100000-165535 "
                    "--add-subgids 100000-165535 <your username>`, then run "
                    "`podman system migrate`."
                ),
            )
        machines = _podman_machines()
        if not machines:
            return EngineAction(
                True,
                "create Podman's virtual machine (first time only, "
                "downloads about 1 GB) and start it",
            )
        return EngineAction(True, "start Podman's virtual machine")
    # docker
    if osn in ("darwin", "windows"):
        if _docker_desktop_exe():
            return EngineAction(True, "start Docker Desktop")
        return EngineAction(False, "", advice="Start Docker Desktop from your applications menu.")
    if shutil.which("systemctl"):
        if _systemctl_user_unit("docker-desktop"):
            return EngineAction(True, "start Docker Desktop")
        if _systemctl_user_unit("docker"):
            return EngineAction(True, "start your rootless Docker service")
    return EngineAction(
        False,
        "",
        needs_admin=True,
        advice=(
            "The Docker service isn't running and only an administrator can start it "
            "(`sudo systemctl start docker`). Consider rootless Podman instead, which needs "
            "no service."
        ),
    )


def _systemctl_user_unit(unit: str) -> bool:
    out = run_probe(["systemctl", "--user", "list-unit-files", f"{unit}.service", "--no-legend"])
    return bool(out)


def _podman_machines() -> list[dict]:
    raw = run_probe(["podman", "machine", "list", "--format", "json"])
    try:
        return json.loads(raw) if raw else []
    except ValueError:
        return []


def suggested_machine_memory_mib(total_bytes: int) -> int:
    """Memory to give the Podman machine: the computer's memory less a share for the OS.

    The machine is a virtual machine. If it may use all of the computer's memory, a
    big job pushes macOS into swapping and the whole computer stalls, instead of the
    tool stopping with a clear out-of-memory error. So a computer with 16 GB or less
    keeps 4 GB for macOS, and a bigger one keeps 6 GB.

    Parameters
    ----------
    total_bytes : int
        The computer's physical memory, in bytes.

    Returns
    -------
    int
        Memory for the machine in MiB (the unit ``podman machine`` takes), at least
        Podman's own default of 2 GB.
    """
    keep_gib = 4 if total_bytes <= 16 * _GIB else 6
    return max(total_bytes // _MIB - keep_gib * 1024, _MIN_MACHINE_MIB)


def _default_machine(machines: list[dict]) -> dict | None:
    default = [m for m in machines if m.get("Default")]
    if default:
        return default[0]
    return machines[0] if len(machines) == 1 else None


def _size_machine(policy: str, total_bytes: int, progress: Progress) -> list[str]:
    """Set the stopped Podman machine's memory, or return ``init`` arguments for a new one.

    Only on macOS: on Windows the usual WSL machine takes its memory from WSL itself.
    A failure is reported but doesn't stop the engine from starting.
    """
    if policy != "auto" or _os() != "darwin":
        return []
    want = suggested_machine_memory_mib(total_bytes)
    keep = total_bytes / _GIB - want / 1024
    reason = (
        f"up to {want / 1024:.0f} GB of memory, leaving {keep:.0f} GB for your computer "
        "(setting: podman_machine_memory)"
    )
    machines = _podman_machines()
    if not machines:
        progress(f"Podman's virtual machine will use {reason}.")
        return ["--memory", str(want)]
    machine = _default_machine(machines)
    if machine is None or machine.get("Running"):
        return []
    try:
        have = int(machine.get("Memory", 0)) // _MIB
    except (TypeError, ValueError):
        have = 0
    if have == want:
        return []
    progress(f"Setting Podman's virtual machine to use {reason}.")
    try:
        _run(["podman", "machine", "set", "--memory", str(want), machine["Name"]], progress)
    except (RuntimeError, TimeoutError) as e:
        progress(f"Couldn't change its memory ({e}); starting it as it is.")
    return []


_ROSETTA_CONF = "podman-rosetta.conf"


def _rosetta_init(progress: Progress) -> tuple[list[str], dict[str, str] | None]:
    """``init`` arguments and environment that give a new Podman machine Rosetta.

    Only on an Apple Silicon Mac. Most tool images are built only for Intel/AMD.
    Rosetta runs them on the ``applehv`` provider alone; Podman's other macOS
    provider, ``libkrun``, falls back to QEMU, which is several times slower and
    crashes some libraries (pyarrow, which napari imports, dies on loading).
    Podman leaves Rosetta off unless its configuration says ``rosetta = true``,
    and reads that only when it creates a machine. An override file passed
    through ``CONTAINERS_CONF_OVERRIDE`` turns it on for this one command,
    without changing the person's own ``containers.conf``.

    Returns
    -------
    tuple
        Extra ``podman machine init`` arguments, and the environment to run it
        with (``None``: unchanged).
    """
    if not _apple_silicon():
        return [], None
    progress("Podman's virtual machine will use Rosetta to run Intel/AMD tools.")
    if os.environ.get("CONTAINERS_CONF_OVERRIDE"):
        # Someone's own override wins; the check after init reports if it turns
        # Rosetta off.
        return ["--provider", "applehv"], None
    conf = paths.state_dir() / _ROSETTA_CONF
    conf.parent.mkdir(parents=True, exist_ok=True)
    conf.write_text("[machine]\nrosetta = true\n")
    return ["--provider", "applehv"], {**os.environ, "CONTAINERS_CONF_OVERRIDE": str(conf)}


def _warn_if_no_rosetta(progress: Progress) -> None:
    """Say so if a machine biolaunch just created came up without Rosetta."""
    if not _apple_silicon():
        return
    raw = run_probe(["podman", "machine", "inspect"])
    try:
        info = json.loads(raw) if raw else []
    except ValueError:
        return
    if info and info[0].get("Rosetta") is False:
        progress(
            "Podman's virtual machine was created without Rosetta, so Intel/AMD tools "
            "will be slow and some may crash. To fix it: in Podman Desktop, turn on "
            "Settings → Preferences → Rosetta, then delete the machine and create a new "
            "one (Settings → Resources). That deletes the tools you downloaded."
        )


def _flag_file() -> Path:
    return paths.state_dir() / _STARTED_FLAG


def _run(
    argv: list[str], progress: Progress, timeout: float = 900, env: dict[str, str] | None = None
) -> None:
    progress("$ " + " ".join(argv))
    proc = subprocess.Popen(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
        **hidden_window(),
    )
    assert proc.stdout is not None
    deadline = time.monotonic() + timeout
    for line in proc.stdout:
        if line.strip():
            progress(line.rstrip())
        if time.monotonic() > deadline:
            proc.kill()
            raise TimeoutError(f"{argv[0]} took too long")
    if proc.wait() != 0:
        raise RuntimeError(f"`{' '.join(argv)}` failed (exit code {proc.returncode})")


def ensure_running(
    name: str,
    progress: Progress = print,
    timeout: float = 300,
    machine_memory: str = "auto",
) -> RuntimeInfo:
    """Make sure engine ``name`` is usable, starting it if needed.

    Parameters
    ----------
    name : str
        ``docker``, ``podman`` or ``apptainer``.
    progress : callable
        Receives plain-language progress lines (shown in the GUI or terminal).
    timeout : float
        Seconds to wait for the engine to answer after starting it.
    machine_memory : str
        The ``podman_machine_memory`` setting: ``auto`` sizes a Podman machine on
        macOS as it is created or started; ``off`` leaves its memory alone.

    Returns
    -------
    RuntimeInfo
        Fresh information about the running engine.

    Raises
    ------
    RuntimeError
        If the engine can't be started; the message says what to do instead.
    """
    rt = detect_runtimes(_os()).get(name)
    if rt is None:
        raise RuntimeError(f"{name} isn't installed. Run `biolaunch doctor` for instructions.")
    if rt.usable:
        return rt
    action = plan_start(rt)
    if not action.can_start:
        raise RuntimeError(action.advice)
    progress(f"The container engine isn't running yet: going to {action.how}.")
    osn = _os()
    if name == "podman":
        memory_args = _size_machine(machine_memory, psutil.virtual_memory().total, progress)
        if not _podman_machines():
            rosetta_args, env = _rosetta_init(progress)
            _run(
                ["podman", "machine", "init", "--now", *memory_args, *rosetta_args],
                progress,
                env=env,
            )
            _warn_if_no_rosetta(progress)
        else:
            _run(["podman", "machine", "start"], progress)
    elif osn == "darwin":
        _run(["open", "-g", "-a", "Docker"], progress, timeout=60)
    elif osn == "windows":
        subprocess.Popen([_docker_desktop_exe()], **hidden_window())  # noqa: S603
    elif _systemctl_user_unit("docker-desktop"):
        _run(["systemctl", "--user", "start", "docker-desktop"], progress)
    else:
        _run(["systemctl", "--user", "start", "docker"], progress)
    _flag_file().parent.mkdir(parents=True, exist_ok=True)
    _flag_file().write_text(json.dumps({"engine": name, "time": time.time()}))

    progress("Waiting for the engine to be ready (this can take a minute the first time)…")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        rt = detect_runtimes(osn).get(name)
        if rt and rt.usable:
            progress("Container engine is ready.")
            return rt
        time.sleep(3)
    raise RuntimeError(
        f"{name} didn't become ready within {timeout:.0f} s. Open it from your applications "
        "menu to see what it says, or run `biolaunch doctor`."
    )


def started_by_us() -> str | None:
    """Name of the engine biolaunch started in this login, if any."""
    try:
        return json.loads(_flag_file().read_text()).get("engine")
    except (OSError, ValueError):
        return None


def stop_engine(name: str, progress: Progress = print) -> None:
    """Stop the engine's virtual machine / service. Running containers stop too."""
    osn = _os()
    try:
        if name == "podman" and osn != "linux":
            _run(["podman", "machine", "stop"], progress, timeout=120)
        elif name == "docker" and osn == "darwin":
            _run(["osascript", "-e", 'quit app "Docker"'], progress, timeout=60)
        elif name == "docker" and osn == "windows":
            _run(["docker", "desktop", "stop"], progress, timeout=120)
        elif name == "docker" and _systemctl_user_unit("docker-desktop"):
            _run(["systemctl", "--user", "stop", "docker-desktop"], progress, timeout=120)
    finally:
        _flag_file().unlink(missing_ok=True)


def maybe_stop_on_exit(policy: str, any_sessions_running: bool, progress: Progress = print) -> None:
    """Apply the ``engine_stop_on_exit`` setting when the launcher closes."""
    if any_sessions_running or policy == "never":
        return
    engine = started_by_us() if policy == "if-started" else None
    if policy == "always":
        engine = engine or next(iter(detect_runtimes(_os())), None)
    if engine and engine != "apptainer":
        progress(f"Stopping {engine} to free memory (setting: engine_stop_on_exit={policy})")
        stop_engine(engine, progress)

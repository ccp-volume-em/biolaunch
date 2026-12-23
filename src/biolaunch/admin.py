"""Administrator mode: see and stop every user's sessions on this computer.

Admin commands need administrator rights (``sudo biolaunch admin …``). To let
named staff use them, and the Admin tab in the desktop app, without a full
root shell, install the sudoers rule in ``examples/sudoers-biolaunch``.

Sessions are found three ways, so nothing is missed:

1. the machine-wide registry (``biolaunch.registry``);
2. each engine directly: containers labelled ``org.biolaunch.session``, in
   rootful Docker/Podman and in every user's rootless Podman;
3. processes carrying ``BIOLAUNCH_SESSION`` in their environment (Apptainer).
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field

import psutil

from . import registry
from .resources import oci_stats

LABEL = "org.biolaunch.session"
SUDO_SECONDS = 5  # sudo can take minutes, e.g. when a network directory is slow to answer


def is_admin() -> bool:
    """True when running with administrator rights."""
    if hasattr(os, "geteuid"):
        return os.geteuid() == 0
    try:  # Windows
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def can_sudo_admin() -> bool:
    """Can this user run ``biolaunch admin`` through sudo without a password prompt?

    No answer within ``SUDO_SECONDS`` counts as no: the desktop app can't quit until
    this returns.
    """
    if not shutil.which("sudo"):
        return False
    try:
        r = subprocess.run(
            ["sudo", "-n", "-l", shutil.which("biolaunch") or "biolaunch", "admin"],
            capture_output=True,
            timeout=SUDO_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return False
    return r.returncode == 0


@dataclass
class AdminSession:
    """A session seen from the administrator's side."""

    id: str
    user: str
    tool: str = "?"
    runtime: str = "?"
    containers: list[str] = field(default_factory=list)
    pids: list[int] = field(default_factory=list)
    started: float | None = None
    cpu_percent: float | None = None
    mem_used: int | None = None
    sources: list[str] = field(default_factory=list)
    prefix: list[str] | None = None  # engine command for this user's containers


def _rootless_users() -> list[tuple[str, int]]:
    import pwd  # POSIX only

    out = []
    for d in sorted(os.listdir("/run/user")) if os.path.isdir("/run/user") else []:
        if d.isdigit():
            with contextlib.suppress(KeyError):
                out.append((pwd.getpwuid(int(d)).pw_name, int(d)))
    return out


def _engine_containers() -> list[tuple[str, dict, list[str]]]:
    """``(engine, container json, command prefix)`` for every biolaunch container."""
    found = []
    targets: list[tuple[str, list[str]]] = []
    if shutil.which("docker"):
        targets.append(("docker", ["docker"]))
    if shutil.which("podman"):
        targets.append(("podman", ["podman"]))
        for user, uid in _rootless_users():
            if uid == 0:
                continue
            targets.append(
                (
                    "podman",
                    [
                        "runuser",
                        "-u",
                        user,
                        "--",
                        "env",
                        f"XDG_RUNTIME_DIR=/run/user/{uid}",
                        "podman",
                    ],
                )
            )
    for engine, prefix in targets:
        r = subprocess.run(
            [*prefix, "ps", "--filter", f"label={LABEL}", "--format", "{{json .}}"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        for line in r.stdout.splitlines():
            with contextlib.suppress(ValueError):
                found.append((engine, json.loads(line), prefix))
    return found


def _labels(c: dict) -> dict:
    lab = c.get("Labels") or {}
    if isinstance(lab, str):  # docker: "a=b,c=d"
        return dict(kv.split("=", 1) for kv in lab.split(",") if "=" in kv)
    return lab


def list_all(registry_dir: str | None = None) -> list[AdminSession]:
    """Every biolaunch session on this computer, from all three sources."""
    sessions: dict[str, AdminSession] = {}

    def get(sid: str, user: str) -> AdminSession:
        return sessions.setdefault(sid, AdminSession(sid, user))

    for e in registry.read_all(registry_dir):
        s = get(e["id"], e.get("user", "?"))
        s.tool, s.runtime, s.started = e.get("tool", "?"), e.get("runtime", "?"), e.get("created")
        s.containers = list(e.get("containers", []))
        s.pids += [p for p in (e.get("supervisor_pid"), e.get("app_pid")) if p]
        s.sources.append("registry")
    prefixes: dict[str, list[str]] = {}
    for engine, c, prefix in _engine_containers():
        lab = _labels(c)
        sid = lab.get(LABEL)
        if not sid:
            continue
        s = get(sid, lab.get("org.biolaunch.user", "?"))
        s.tool = lab.get("org.biolaunch.tool", s.tool)
        s.runtime = engine
        name = c.get("Names") or c.get("Name")
        name = name[0] if isinstance(name, list) else name
        if name and name not in s.containers:
            s.containers.append(name)
        if engine not in s.sources:
            s.sources.append(engine)
        prefixes[sid] = prefix
    for p in psutil.process_iter(["pid", "username", "environ"]):
        with contextlib.suppress(psutil.Error, TypeError):
            sid = (p.info.get("environ") or {}).get("BIOLAUNCH_SESSION")
            if sid:
                s = get(sid, p.info.get("username") or "?")
                if p.pid not in s.pids:
                    s.pids.append(p.pid)
                if "process" not in s.sources:
                    s.sources.append("process")
    # resource use, best effort
    for sid, s in sessions.items():
        s.prefix = prefixes.get(sid)
        if s.prefix and len(s.prefix) == 1:  # rootful engine: one stats call works
            with contextlib.suppress(Exception):
                u = oci_stats(s.prefix[0], s.containers)
                s.cpu_percent = sum((v.cpu_percent or 0) for v in u.values()) or None
                s.mem_used = sum((v.mem_used or 0) for v in u.values()) or None
        elif s.pids:
            mem = 0
            for pid in s.pids:
                with contextlib.suppress(psutil.Error):
                    proc = psutil.Process(pid)
                    for q in [proc, *proc.children(recursive=True)]:
                        mem += q.memory_info().rss
            s.mem_used = mem or None
    return sorted(sessions.values(), key=lambda s: (s.user, s.id))


def stop(s: AdminSession, force: bool = False) -> list[str]:
    """Stop (or with ``force``, kill) a session of any user. Returns what was done."""
    done = []
    prefix = s.prefix or ([s.runtime] if s.runtime in ("docker", "podman") else None)
    if prefix:
        for c in s.containers:
            argv = [*prefix, "rm", "-f", c] if force else [*prefix, "stop", "-t", "10", c]
            subprocess.run(argv, capture_output=True)
            done.append(" ".join(argv))
    for pid in s.pids:
        with contextlib.suppress(psutil.Error):
            proc = psutil.Process(pid)
            tree = [*proc.children(recursive=True), proc]
            for q in tree:
                q.kill() if force else q.terminate()
            done.append(
                f"{'killed' if force else 'asked to stop'} process {pid} "
                f"and {len(tree) - 1} children"
            )
    if not force:
        gone, alive = psutil.wait_procs(
            [psutil.Process(p) for p in s.pids if psutil.pid_exists(p)], timeout=15
        )
        for q in alive:
            with contextlib.suppress(psutil.Error):
                q.kill()
                done.append(f"process {q.pid} didn't stop in time: killed")
    return done


SETUP_STEPS = """\
Machine-wide set-up (run once, as root):
  install -d -m 1733 /var/lib/biolaunch/sessions   # session registry: users add, only admins list
  install -d -m 0755 /etc/biolaunch                # site policy: /etc/biolaunch/site.yaml
  groupadd -f biolaunch-admins                     # staff allowed to use admin mode
  install -m 0440 examples/sudoers-biolaunch /etc/sudoers.d/biolaunch
"""

"""Measure what sessions use: processor, memory, GPU memory, and the computer as a whole."""

from __future__ import annotations

import contextlib
import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field

import psutil

from .detect import hidden_window, run_probe
from .session import Session

_UNITS = {
    "b": 1,
    "kb": 1e3,
    "kib": 1024,
    "mb": 1e6,
    "mib": 1024**2,
    "gb": 1e9,
    "gib": 1024**3,
    "tb": 1e12,
    "tib": 1024**4,
}


def parse_size(text: str) -> int | None:
    """``'21.5MiB'`` → bytes. Returns None if unreadable."""
    m = re.match(r"\s*([\d.]+)\s*([kmgt]?i?b)\s*$", text.strip().lower())
    if not m:
        return None
    return int(float(m.group(1)) * _UNITS.get(m.group(2), 1))


def parse_percent(text: str) -> float | None:
    with contextlib.suppress(ValueError, AttributeError):
        return float(str(text).strip().rstrip("%"))
    return None


@dataclass
class Usage:
    """Resource use of one session (all its containers together)."""

    cpu_percent: float | None = None  # 100 = one full processor core
    mem_used: int | None = None
    mem_limit: int | None = None
    gpu_mem: int | None = None
    pids: int | None = None
    containers: list[str] = field(default_factory=list)

    def add(self, other: Usage) -> None:
        for k in ("cpu_percent", "mem_used", "gpu_mem", "pids"):
            a, b = getattr(self, k), getattr(other, k)
            if b is not None:
                setattr(self, k, (a or 0) + b)
        self.mem_limit = self.mem_limit or other.mem_limit


def oci_stats(exe: str, names: list[str]) -> dict[str, Usage]:
    """``docker/podman stats`` for the named containers (one call for all)."""
    if not names:
        return {}
    out = subprocess.run(
        [exe, "stats", "--no-stream", "--format", "{{json .}}", *names],
        capture_output=True,
        text=True,
        timeout=30,
        **hidden_window(),
    )
    result: dict[str, Usage] = {}
    for line in out.stdout.splitlines():
        try:
            d = {k.lower(): v for k, v in json.loads(line).items()}
        except ValueError:
            continue
        name = d.get("name") or d.get("names") or ""
        used, _, limit = str(d.get("memusage", "")).partition("/")
        result[name.lstrip("/")] = Usage(
            cpu_percent=parse_percent(d.get("cpuperc", "")),
            mem_used=parse_size(used) if used else None,
            mem_limit=parse_size(limit) if limit else None,
            pids=int(d["pids"]) if str(d.get("pids", "")).isdigit() else None,
        )
    return result


def oci_host_pids(exe: str, name: str, podman: bool) -> list[int]:
    """Host process ids of a container (to match GPU memory to sessions)."""
    argv = [exe, "top", name, "hpid"] if podman else [exe, "top", name, "-eo", "pid"]
    out = run_probe(argv, timeout=10) or ""
    return [int(x) for x in re.findall(r"^\s*(\d+)\s*$", out, re.MULTILINE)]


def process_tree_usage(root_pids: list[int]) -> tuple[Usage, list[int]]:
    """Total CPU and memory of processes and all their children (Apptainer sessions)."""
    procs: dict[int, psutil.Process] = {}
    for pid in root_pids:
        with contextlib.suppress(psutil.Error):
            p = psutil.Process(pid)
            procs[pid] = p
            for c in p.children(recursive=True):
                procs[c.pid] = c
    u = Usage(cpu_percent=0.0, mem_used=0, pids=len(procs))
    for p in procs.values():
        with contextlib.suppress(psutil.Error):
            u.cpu_percent += p.cpu_percent(interval=None)
            u.mem_used += p.memory_info().rss
    return u, list(procs)


def gpu_memory_by_pid() -> dict[int, int]:
    """GPU memory per process from ``nvidia-smi`` (empty without NVIDIA GPUs)."""
    if not shutil.which("nvidia-smi"):
        return {}
    out = (
        run_probe(
            ["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
            timeout=10,
        )
        or ""
    )
    res: dict[int, int] = {}
    for line in out.splitlines():
        with contextlib.suppress(ValueError):
            pid, mib = (x.strip() for x in line.split(","))
            res[int(pid)] = res.get(int(pid), 0) + int(mib) * 1024 * 1024
    return res


def apptainer_instance_pids() -> dict[str, int]:
    exe = shutil.which("apptainer") or shutil.which("singularity")
    if not exe:
        return {}
    out = run_probe([exe, "instance", "list", "--json"]) or "{}"
    with contextlib.suppress(ValueError, AttributeError):
        return {i["instance"]: int(i["pid"]) for i in json.loads(out).get("instances", [])}
    return {}


def session_usage(sessions: list[Session]) -> dict[str, Usage]:
    """Resource use for each running session, keyed by session id."""
    live = [s for s in sessions if s.status in ("starting", "running", "stopping")]
    result = {s.id: Usage(containers=list(s.containers)) for s in live}
    gpu = gpu_memory_by_pid()
    by_engine: dict[str, list[Session]] = {}
    for s in live:
        by_engine.setdefault(s.runtime, []).append(s)
    for engine, group in by_engine.items():
        if engine in ("docker", "podman"):
            exe = shutil.which(engine)
            if not exe:
                continue
            names = [c for s in group for c in s.containers]
            try:
                stats = oci_stats(exe, names)
            except (subprocess.SubprocessError, OSError):
                stats = {}
            for s in group:
                for c in s.containers:
                    if c in stats:
                        result[s.id].add(stats[c])
                if gpu:
                    pids = [
                        p for c in s.containers for p in oci_host_pids(exe, c, engine == "podman")
                    ]
                    result[s.id].gpu_mem = sum(gpu.get(p, 0) for p in pids) or None
        else:
            inst = apptainer_instance_pids()
            for s in group:
                roots = [p for p in (s.app_pid, *(inst.get(c) for c in s.containers)) if p]
                u, pids = process_tree_usage(roots)
                u.gpu_mem = sum(gpu.get(p, 0) for p in pids) or None
                u.containers = list(s.containers)
                result[s.id] = u
    return result


@dataclass
class HostUsage:
    cpu_percent: float
    cpus: int
    mem_used: int
    mem_total: int
    gpus: list[dict] = field(default_factory=list)  # name, util %, mem used/total


def host_usage() -> HostUsage:
    """The whole computer: processors, memory and (NVIDIA) GPUs."""
    vm = psutil.virtual_memory()
    gpus = []
    out = (
        run_probe(
            [
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            timeout=10,
        )
        if shutil.which("nvidia-smi")
        else None
    )
    for line in (out or "").splitlines():
        with contextlib.suppress(ValueError):
            name, util, used, total = (x.strip() for x in line.split(","))
            gpus.append(
                {
                    "name": name,
                    "util": float(util),
                    "mem_used": int(used) * 1024**2,
                    "mem_total": int(total) * 1024**2,
                }
            )
    return HostUsage(
        psutil.cpu_percent(interval=None),
        psutil.cpu_count() or 1,
        vm.total - vm.available,
        vm.total,
        gpus,
    )

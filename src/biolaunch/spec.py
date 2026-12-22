"""Runtime-neutral descriptions of what to run.

``biolaunch.runtimes`` turns a ``ContainerSpec`` into a docker,
podman or apptainer command; ``biolaunch.planner`` builds them.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass
class Mount:
    """A host folder (or engine volume) made visible inside the container."""

    src: str
    dst: str
    ro: bool = False
    kind: str = "bind"  # bind | volume


@dataclass
class Port:
    """A published network port: ``host_ip:host_port`` → ``container_port``."""

    host_ip: str
    host_port: int
    container_port: int


@dataclass
class ContainerSpec:
    """One container to run, independent of the engine."""

    name: str
    role: str  # app | display | helper
    image: str
    sif: str | None = None
    platform: str | None = None  # e.g. linux/amd64: set only to run a non-native build
    command: list[str] | None = None  # None: the image's default command
    entrypoint: list[str] | None = None  # None: the image's own; [""]: none
    env: dict[str, str] = field(default_factory=dict)
    env_file: str | None = None  # 0600 file with secrets (KEY=VALUE lines)
    mounts: list[Mount] = field(default_factory=list)
    ports: list[Port] = field(default_factory=list)
    network: bool = False
    gpu: bool = False
    dri: bool = False
    readonly_rootfs: bool = True
    shm_size: str | None = None
    memory: str | None = None
    cpus: str | None = None
    workdir: str | None = None
    detach: bool = False
    home: str | None = None
    tmp: str | None = None  # Apptainer: folder on this computer that holds the tool's /tmp
    labels: dict[str, str] = field(default_factory=dict)


@dataclass
class Step:
    """One action in a launch plan.

    ``kind`` is one of: ``prepare`` (run to completion first), ``start`` (a
    background sidecar), ``wait`` (until ``fn`` returns true), ``app`` (the
    tool itself), ``host`` (a helper on this computer, e.g. ``xpra attach``)
    and ``cleanup`` (always run at the end, even after Ctrl-C).
    """

    kind: str
    describe: str
    argv: list[str] | None = None
    argv_fn: Callable[[], list[str]] | None = None
    fn: Callable[[], object] | None = None
    spec: ContainerSpec | None = None
    timeout: float = 60


@dataclass
class Plan:
    """Everything needed to start a session, in order."""

    steps: list[Step] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    open_url: str | None = None  # opened in a browser automatically
    session_url: str | None = None  # what the Open button uses (contains a password)
    wait_tcp: tuple[str, int] | None = None
    platform: str = ""  # the tool image's platform, e.g. linux/arm64
    emulated: bool = False  # the tool runs under emulation (slower)

    def add(self, *a, **kw) -> Step:
        st = Step(*a, **kw)
        self.steps.append(st)
        return st

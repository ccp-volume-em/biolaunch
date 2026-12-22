"""Sessions: one running tool, its private folder, its status and its secrets.

A session's *status file* (in the state folder, no secrets) is how the GUI,
the CLI and administrators see what is running. Its *private folder* (in the
runtime folder, mode 0700) holds sockets, X11 cookies and passwords, and is
deleted when the session ends. With Apptainer, a second private folder holds the
tool's temporary files, which can be large, and is deleted with it.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import secrets
import shutil
import socket
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import paths

STATUSES = ("starting", "running", "stopping", "stopped", "failed", "killed")


def sessions_dir() -> Path:
    d = paths.state_dir() / "sessions"
    d.mkdir(parents=True, exist_ok=True)
    return d


_SAFE = re.compile(r"[^a-z0-9-]+")


def new_session_id(user: str, tool: str) -> str:
    """Short, unique, filesystem- and container-name-safe id.

    Kept short because unix socket paths are limited to ~100 characters.
    """
    u = _SAFE.sub("-", user.lower()).strip("-")[:10] or "user"
    t = _SAFE.sub("-", tool.lower()).strip("-")[:14] or "tool"
    return f"{u}-{t}-{secrets.token_hex(3)}"


def free_port(
    host: str = "127.0.0.1", lo: int = 20000, hi: int = 60999, avoid: set[int] | None = None
) -> int:
    """A random free TCP port.

    Random rather than sequential, so concurrent users on a shared node
    rarely collide; the bind test rules out ports in use now.
    """
    avoid = avoid or set()
    rng = secrets.SystemRandom()
    for _ in range(200):
        port = rng.randint(lo, hi)
        if port in avoid:
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, port))
            except OSError:
                continue
            return port
    raise RuntimeError("could not find a free network port")


@dataclass
class Session:
    """A launched tool, as seen by the GUI, CLI and admins."""

    id: str
    tool: str
    mode: str
    runtime: str
    user: str
    hostname: str
    dir: str
    status: str = "starting"
    message: str = ""
    created: float = field(default_factory=time.time)
    updated: float = field(default_factory=time.time)
    containers: list[str] = field(default_factory=list)
    supervisor_pid: int | None = None
    app_pid: int | None = None  # apptainer: the process tree to measure
    ports: dict[str, int] = field(default_factory=dict)
    endpoints: dict[str, str] = field(default_factory=dict)  # no secrets here
    binds: list[dict] = field(default_factory=list)
    record: str = ""  # path of the launch record
    log: str = ""
    detached: bool = False
    download: dict = field(default_factory=dict)  # done/total bytes while an image downloads
    tmp: str = ""  # apptainer: the tool's temporary files, on disk

    @classmethod
    def create(
        cls, tool: str, mode: str, runtime: str, user: str, hostname: str, sid: str | None = None
    ) -> Session:
        sid = sid or new_session_id(user, tool)
        d = paths.secure_dir(paths.runtime_dir() / sid)
        return cls(
            id=sid,
            tool=tool,
            mode=mode,
            runtime=runtime,
            user=user,
            hostname=hostname,
            dir=str(d),
            log=str(paths.state_dir() / "logs" / f"{sid}.log"),
        )

    @property
    def path(self) -> Path:
        return Path(self.dir)

    @property
    def status_file(self) -> Path:
        return sessions_dir() / f"{self.id}.json"

    @property
    def stop_request(self) -> Path:
        return sessions_dir() / f"{self.id}.stop"

    @property
    def alive(self) -> bool:
        return self.status in ("starting", "running", "stopping")

    def secret(self, name: str, nbytes: int = 24) -> str:
        """Create (once) and return a per-session secret, kept in a 0600 file."""
        p = self.path / f"{name}.secret"
        if p.exists():
            return p.read_text(encoding="utf-8")
        value = secrets.token_urlsafe(nbytes)
        paths.write_private(p, value)
        return value

    def make_tmp(self) -> str:
        """Create (once) and return a private folder on disk for the tool's temporary files.

        It goes in this computer's usual temporary folder (``$TMPDIR`` if set, else
        ``/tmp``), not beside the sockets: that folder is often kept in memory.
        """
        if not self.tmp:
            d = Path(tempfile.gettempdir()) / f"{paths.APP}-tmp-{self.id}"
            self.tmp = str(paths.secure_dir(d))
        return self.tmp

    def remove_files(self) -> None:
        """Delete the private folder (secrets, sockets, cookies) and temporary files."""
        shutil.rmtree(self.dir, ignore_errors=True)
        if self.tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)

    def set_open_url(self, url: str) -> None:
        """The URL the 'Open' button uses. It contains a password, so it's private."""
        p = self.path / "open-url"
        with contextlib.suppress(FileNotFoundError):
            p.unlink()
        paths.write_private(p, url)

    def open_url(self) -> str | None:
        try:
            return (self.path / "open-url").read_text(encoding="utf-8")
        except OSError:
            return None

    def save(self, **changes) -> None:
        for k, v in changes.items():
            setattr(self, k, v)
        self.updated = time.time()
        tmp = self.status_file.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        os.replace(tmp, self.status_file)

    def forget(self) -> None:
        for f in (self.status_file, self.stop_request):
            f.unlink(missing_ok=True)

    @classmethod
    def load(cls, sid: str) -> Session | None:
        f = sessions_dir() / f"{sid}.json"
        try:
            return cls(**json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            return None

    @staticmethod
    def load_all() -> list[Session]:
        out = []
        for f in sorted(sessions_dir().glob("*.json")):
            with contextlib.suppress(ValueError, TypeError, OSError):
                out.append(Session(**json.loads(f.read_text(encoding="utf-8"))))
        return out

"""A machine-wide list of running sessions, so administrators can see and stop them.

The administrator creates the registry folder once (``biolaunch admin setup``)
with mode ``1733``: every user can add files, but can't list the folder or
touch other people's entries. Entries hold no secrets: who, what, which
containers and processes. Without the folder, admins fall back to asking each
container engine directly (``biolaunch.admin``).
"""

from __future__ import annotations

import contextlib
import json
import os
from dataclasses import asdict
from pathlib import Path

from .session import Session

DEFAULT_DIR = "/var/lib/biolaunch/sessions"


def _dir(registry_dir: str | None) -> Path | None:
    d = Path(registry_dir or os.environ.get("BIOLAUNCH_REGISTRY") or DEFAULT_DIR)
    return d if d.is_dir() and os.access(d, os.W_OK | os.X_OK) else None


def register(sess: Session, registry_dir: str | None = None) -> None:
    """Add (or update) this session's public entry. Silently skipped if unavailable."""
    d = _dir(registry_dir)
    if d is None:
        return
    entry = {k: v for k, v in asdict(sess).items() if k not in ("dir", "log", "tmp")}
    entry["uid"] = os.getuid() if hasattr(os, "getuid") else None
    f = d / f"{sess.id}.json"
    with contextlib.suppress(OSError):
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o644)
        with os.fdopen(fd, "w") as fh:
            json.dump(entry, fh)


def unregister(sess: Session, registry_dir: str | None = None) -> None:
    d = _dir(registry_dir)
    if d is not None:
        with contextlib.suppress(OSError):
            (d / f"{sess.id}.json").unlink()


def read_all(registry_dir: str | None = None) -> list[dict]:
    """All entries (needs read access to the folder: administrators only)."""
    d = Path(registry_dir or DEFAULT_DIR)
    out = []
    with contextlib.suppress(OSError):
        for f in d.glob("*.json"):
            with contextlib.suppress(OSError, ValueError):
                out.append(json.loads(f.read_text()))
    return out

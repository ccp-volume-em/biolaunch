"""Where biolaunch keeps its files on each operating system, and safe ways to create them.

All locations are per user. Nothing here needs administrator rights.

=========  ==============================================  ==================================
What       Linux                                           macOS / Windows
=========  ==============================================  ==================================
config     ``~/.config/biolaunch``                         Application Support / ``%APPDATA%``
data       ``~/.local/share/biolaunch`` (SIFs, add-ons,    Application Support / ``%LOCALAPPDATA%``
           per-tool homes)
state      ``~/.local/state/biolaunch`` (sessions,         as data
           history, logs)
runtime    ``$XDG_RUNTIME_DIR/biolaunch`` or               ``<state>/run``
           ``/tmp/biolaunch-<uid>`` (sockets, secrets)
=========  ==============================================  ==================================
"""

from __future__ import annotations

import contextlib
import os
import stat
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

import platformdirs

APP = "biolaunch"
IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"


def _env_path(var: str) -> Path | None:
    value = os.environ.get(var)
    return Path(value) if value else None


def config_dir() -> Path:
    """Folder for the user's settings and favourites."""
    return _env_path("BIOLAUNCH_CONFIG_DIR") or Path(platformdirs.user_config_dir(APP, False))


def data_dir() -> Path:
    """Folder for large, re-creatable files: SIF images, add-ons, per-tool homes."""
    return _env_path("BIOLAUNCH_DATA_DIR") or Path(platformdirs.user_data_dir(APP, False))


def state_dir() -> Path:
    """Folder for session status, launch history and logs."""
    return _env_path("BIOLAUNCH_STATE_DIR") or Path(platformdirs.user_state_dir(APP, False))


class InsecureDirectory(RuntimeError):
    """A directory we need to be private is not (wrong owner, symlink or file)."""


def secure_dir(path: Path, mode: int = 0o700) -> Path:
    """Create ``path`` if needed and check that only the current user can use it.

    Protects against symlink and pre-creation attacks in shared locations such
    as ``/tmp`` on multi-user machines. On Windows, folders under the user
    profile are private by default, so only existence is checked.

    Parameters
    ----------
    path : Path
        Directory to create or check.
    mode : int
        Permission bits to enforce (POSIX only).

    Returns
    -------
    Path
        The same path, now known to be a private directory.
    """
    path = Path(path)
    if IS_WINDOWS:
        path.mkdir(parents=True, exist_ok=True)
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(FileExistsError):
        os.mkdir(path, mode)
    st = os.lstat(path)
    if not stat.S_ISDIR(st.st_mode):
        raise InsecureDirectory(f"{path} exists and is not a directory (possible symlink attack)")
    if st.st_uid != os.getuid():
        raise InsecureDirectory(f"{path} belongs to another user (uid {st.st_uid})")
    if stat.S_IMODE(st.st_mode) & 0o077:
        os.chmod(path, mode)
    return path


def runtime_dir() -> Path:
    """Private, preferably machine-local folder for sockets, cookies and secrets."""
    if override := _env_path("BIOLAUNCH_RUNTIME_DIR"):
        return secure_dir(override)
    if IS_WINDOWS or IS_MAC:
        return secure_dir(state_dir() / "run")
    xdg = os.environ.get("XDG_RUNTIME_DIR")
    if xdg and os.path.isdir(xdg) and os.access(xdg, os.W_OK):
        return secure_dir(Path(xdg) / APP)
    # HPC compute nodes often have no XDG_RUNTIME_DIR: use node-local /tmp, safely.
    return secure_dir(Path(tempfile.gettempdir()) / f"{APP}-{os.getuid()}")


def write_private(path: Path, text: str) -> Path:
    """Write ``text`` to a new file readable only by the current user.

    Fails if the file already exists, so a planted file or symlink is never
    followed.
    """
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


@contextlib.contextmanager
def file_lock(path: Path, timeout: float = 3600, poll: float = 1.0) -> Iterator[None]:
    """Hold an exclusive advisory lock on ``path`` for the duration of the block.

    Used so two jobs (or two users sharing a store) never convert the same SIF
    or install the same add-on at the same time.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as fh:
        deadline = time.monotonic() + timeout
        while True:
            try:
                _lock(fh)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise TimeoutError(f"timed out waiting for {path}") from None
                time.sleep(poll)
        try:
            yield
        finally:
            _unlock(fh)


if IS_WINDOWS:  # pragma: no cover - exercised on Windows CI
    import msvcrt

    def _lock(fh):
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)

    def _unlock(fh):
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _lock(fh):
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(fh):
        fcntl.flock(fh, fcntl.LOCK_UN)


def human_bytes(n: float | None) -> str:
    """Format a byte count for people, e.g. ``1.5 GB``."""
    if n is None:
        return "–"
    for unit in ("B", "kB", "MB", "GB", "TB"):
        if abs(n) < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "kB") else f"{n:.1f} {unit}"
        n /= 1000
    return f"{n:.1f} TB"


def dir_size(path: Path) -> int:
    """Total size in bytes of the files under ``path`` (0 if missing). Doesn't follow links."""
    total = 0
    if not path.exists():
        return 0
    for root, _dirs, files in os.walk(path, onerror=lambda e: None):
        for f in files:
            with contextlib.suppress(OSError):
                total += os.lstat(os.path.join(root, f)).st_size
    return total


def tail_text(path: Path, lines: int = 25) -> str:
    """The last ``lines`` lines of a text file, or ``""`` if it can't be read."""
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 64 * 1024))
            data = fh.read().decode("utf-8", "replace")
    except OSError:
        return ""
    return "\n".join(data.splitlines()[-lines:]).strip()

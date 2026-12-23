"""Is a newer biolaunch out, and how does this copy get it?

biolaunch only *says* that there is a new version. People install it the way they
installed this one, so nothing here downloads or replaces a program.

The answers come from the release pages' own web addresses, not GitHub's API: the API
allows 60 anonymous requests an hour from one address, which a whole institute can
share. A request carries nothing about the person or their computer.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import __version__, detect, paths
from .net import urlopen

RELEASES = "https://github.com/ccp-volume-em/biolaunch/releases"
GUIDE = "https://ccp-volume-em.github.io/biolaunch/updating/"
DAY = 24 * 3600

# Copies that can be updated by the person using them.
_FILES = {
    "windows": "biolaunch-{version}-windows-setup.exe",
    "macos": "biolaunch-{version}-macos-{arch}.dmg",
    "appimage": "biolaunch-{version}-linux-x86_64.AppImage",
    "uv": "biolaunch-{version}-py3-none-any.whl",
}


@dataclass(frozen=True)
class Update:
    """A newer version, and where to get it."""

    version: str
    download: str | None  # the installer for this computer; None: follow the guide

    @property
    def notes(self) -> str:
        """The web page saying what's new."""
        return f"{RELEASES}/tag/v{self.version}"


def install_kind() -> str:
    """How this copy was installed.

    Returns
    -------
    str
        ``windows``, ``macos``, ``appimage`` or ``uv`` (the one-line installer);
        ``shared`` for a group's copy, which only whoever installed it can update; or
        ``other``, e.g. a developer's checkout.
    """
    if os.environ.get("BIOLAUNCH_SITE_DIR"):  # set by install-shared.sh's start-up script
        return "shared"
    if getattr(sys, "frozen", False):
        if sys.platform.startswith("win"):
            return "windows"
        if sys.platform == "darwin":
            return "macos"
        return "appimage" if os.environ.get("APPIMAGE") else "other"
    return "uv" if (Path(sys.prefix) / "uv-receipt.toml").is_file() else "other"


def _parse(version: str) -> tuple[int, ...] | None:
    """``0.10.2`` → ``(0, 10, 2)``; None for anything that isn't a plain release."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        return None
    return tuple(int(n) for n in version.split("."))


def is_newer(version: str, than: str) -> bool:
    """Is release ``version`` newer than release ``than``? No if either isn't a release."""
    a, b = _parse(version), _parse(than)
    return a is not None and b is not None and a > b


def _head(url: str, timeout: float) -> str:
    """The address ``url`` leads to, without fetching the page or file itself."""
    req = urllib.request.Request(url, method="HEAD")  # noqa: S310 - https, from RELEASES
    with urlopen(req, timeout) as r:
        return r.geturl()


def latest_version(timeout: float = 5) -> str | None:
    """The newest release's version, or None if nothing has been released.

    Raises
    ------
    OSError
        GitHub couldn't be reached.
    """
    found = re.search(r"/releases/tag/v([^/?#]+)$", _head(f"{RELEASES}/latest", timeout))
    return found[1] if found and _parse(found[1]) else None


def _file_url(version: str, kind: str) -> str | None:
    if kind not in _FILES:
        return None
    arch = detect._arch() if kind == "macos" else ""
    return f"{RELEASES}/download/v{version}/" + _FILES[kind].format(version=version, arch=arch)


def _is_ready(url: str, timeout: float = 5) -> bool:
    """Is the file there? Installers are added some minutes after a release appears."""
    try:
        _head(url, timeout)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False
        raise
    return True


def _as_update(version: str | None, kind: str) -> Update | None:
    if not version or not is_newer(version, __version__):
        return None
    return Update(version, None if kind == "uv" else _file_url(version, kind))


# The app looks for updates in the background, so it may save its answer just as the
# person clicks Hide. Taking turns keeps both.
_notes_lock = threading.RLock()


def _notes_file() -> Path:
    return paths.state_dir() / "updates.json"


def _remembered() -> dict:
    try:
        with _notes_lock:
            data = json.loads(_notes_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _remember(**changes) -> None:
    # Failing to write only means asking again, or showing the notice again.
    with contextlib.suppress(OSError), _notes_lock:
        f = _notes_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(_remembered() | changes), encoding="utf-8")


def look_now() -> Update | None:
    """Ask GitHub for a newer version, whatever the settings say.

    Raises
    ------
    OSError
        GitHub couldn't be reached.
    """
    kind = install_kind()
    version = latest_version()
    if version and is_newer(version, __version__):
        url = _file_url(version, kind)
        if url and not _is_ready(url):
            return None  # not remembered, so the next look asks again
    _remember(checked=time.time(), latest=version)
    return _as_update(version, kind)


def daily_look(enabled: bool = True) -> Update | None:
    """The newer version to tell the person about, if any. Asks GitHub once a day at most.

    Parameters
    ----------
    enabled : bool
        The ``check_for_updates`` setting.

    Returns
    -------
    Update or None
        None if this is the newest version, the person hid this one, checking is off, or
        this copy isn't theirs to update.

    Raises
    ------
    OSError
        GitHub couldn't be reached.
    """
    kind = install_kind()
    if not enabled or kind not in _FILES:
        return None
    known = _remembered()
    checked = known.get("checked")
    # A time in the future (the clock was wrong) doesn't count.
    if isinstance(checked, (int, float)) and 0 <= time.time() - checked < DAY:
        latest = known.get("latest")
        update = _as_update(latest if isinstance(latest, str) else None, kind)
    else:
        update = look_now()
    return None if update and update.version == known.get("hidden") else update


def hide(version: str) -> None:
    """Don't mention ``version`` again. Later ones are still announced."""
    _remember(hidden=version)

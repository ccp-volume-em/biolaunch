"""Licences people must accept themselves before a tool can run.

Some containers refuse to start until an environment variable says the person agrees
to a licence. biolaunch asks once, remembers the answer in the person's settings
folder, and sets the variable only for people who said yes.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import paths


@dataclass(frozen=True)
class Licence:
    """A licence to accept, from a catalogue entry's ``licence:``.

    Attributes
    ----------
    name : str
        What it is called, e.g. ``MATLAB Runtime licence``.
    url : str
        Where its text can be read (``https://``).
    agree_env : str
        The environment variable the container expects to be ``yes``.
    """

    name: str
    url: str
    agree_env: str

    def __post_init__(self) -> None:
        if not str(self.url).startswith("https://"):
            raise ValueError(f"licence: url must start with https:// (got {self.url!r})")


def _file() -> Path:
    return paths.config_dir() / "licences.yaml"


def _accepted() -> list[dict]:
    try:
        data = yaml.safe_load(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError):
        return []  # unreadable: ask again rather than assume a yes
    items = data.get("accepted") if isinstance(data, dict) else None
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def is_accepted(licence: Licence) -> bool:
    """Whether this person has accepted ``licence``: the same name, at the same address."""
    return any(i.get("name") == licence.name and i.get("url") == licence.url for i in _accepted())


def accept(licence: Licence) -> None:
    """Remember that this person accepted ``licence``. Call only when they said so."""
    if is_accepted(licence):
        return
    entry = {
        "name": licence.name,
        "url": licence.url,
        "accepted": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(
        "# Licences you accepted in biolaunch. Delete an entry to be asked again.\n"
        + yaml.safe_dump({"accepted": [*_accepted(), entry]}, sort_keys=False),
        encoding="utf-8",
    )

"""Launch configurations: recorded for reproducibility, remembered, and favourited.

Every launch writes a small YAML text file describing exactly what ran: the
tool and the exact container version (digest), the engine and its version,
the folders shared and how, the mode, GPU and resource settings. It is saved

* in your launch history (so biolaunch can offer "same as last time"), and
* next to your results, in ``<work folder>/biolaunch-records/`` (so whoever
  reads the results later can see how they were produced).

A record can be launched again (``biolaunch run --config FILE``) and saved as a
favourite, which appears in the Quick Access menu.
"""

from __future__ import annotations

import platform
import re
import time
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

from . import __version__, paths
from .binds import Bind

SCHEMA = "biolaunch-launch/1"


@dataclass
class LaunchConfig:
    """Everything needed to repeat a launch.

    Fields that are only known once the container has started (``image_digest``,
    ``runtime_version``, ``session``) are filled in by the launcher.
    """

    tool: str
    mode: str = "auto"
    runtime: str = "auto"
    binds: list[Bind] = field(default_factory=list)
    gpu: str = "auto"
    command: list[str] | None = None
    memory: str | None = None
    cpus: str | None = None
    image: str = ""
    image_digest: str | None = None
    exact: bool = False  # relaunch with exactly image_digest
    version: str = ""  # chosen version (tag) of a tool with versions; "" = the recommended one
    platform: str = "auto"  # image build to run: auto (this computer's own) or linux/<arch>
    name: str = ""  # label for favourites
    notes: str = ""
    # filled in at launch time, for the record only:
    tool_title: str = ""
    runtime_version: str = ""
    display_image: str = ""
    image_platform: str = ""  # the build that actually ran, e.g. linux/amd64
    emulated: bool = False  # it ran under emulation (slower, results should not differ)
    biolaunch_version: str = __version__
    host: dict = field(default_factory=dict)
    created: str = ""
    session: str = ""
    schema: str = SCHEMA

    # ------------------------------------------------------------------
    def to_dict(self) -> dict:
        d = asdict(self)
        d["binds"] = [b.to_dict() for b in self.binds]
        return {k: v for k, v in d.items() if v not in (None, "", [], {})}

    @classmethod
    def from_dict(cls, d: dict) -> LaunchConfig:
        d = dict(d)
        if d.get("schema", SCHEMA).split("/")[0] != SCHEMA.split("/")[0]:
            raise ValueError(f"not a biolaunch launch record (schema {d.get('schema')!r})")
        d["binds"] = [Bind(**b) for b in d.get("binds", [])]
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in known})

    def dump(self) -> str:
        header = (
            "# biolaunch launch record: what ran, with which container version and folders.\n"
            "# Launch it again with:  biolaunch run --config <this file>\n"
        )
        return header + yaml.safe_dump(self.to_dict(), sort_keys=False, allow_unicode=True)

    @classmethod
    def load(cls, path: Path) -> LaunchConfig:
        return cls.from_dict(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})

    def summary(self) -> str:
        """One line for menus, e.g. ``napari · browser · 2 folders``."""
        folders = len(self.binds)
        mode = {
            "xpra-html5": "browser",
            "xpra-seamless": "windows",
            "x11": "windows",
            "jupyter": "Jupyter",
            "headless": "batch",
        }.get(self.mode, self.mode)
        return f"{self.tool_title or self.tool} · {mode} · {folders} folder{'s' * (folders != 1)}"

    def fingerprint(self) -> tuple:
        """What makes two configurations 'the same' for the recent list."""
        return (
            self.tool,
            self.mode,
            self.runtime,
            self.gpu,
            tuple(sorted((b.host, b.target, b.mode) for b in self.binds)),
            tuple(self.command or ()),
        )


def _history_dir() -> Path:
    return paths.state_dir() / "history"


def _favourites_file() -> Path:
    return paths.config_dir() / "favourites.yaml"


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")[:40] or "launch"


def save_record(cfg: LaunchConfig, workdir: Path | None = None, keep: int = 500) -> list[Path]:
    """Write the record to the history and (optionally) next to the results.

    Returns
    -------
    list of Path
        The files written.
    """
    cfg.created = cfg.created or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    cfg.host = cfg.host or {
        "os": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "hostname": platform.node(),
    }
    stamp = time.strftime("%Y%m%d-%H%M%S")
    name = f"{stamp}_{_slug(cfg.tool)}_{cfg.session[-6:] or 'x'}.yaml"
    written = []
    h = _history_dir()
    h.mkdir(parents=True, exist_ok=True)
    (h / name).write_text(cfg.dump(), encoding="utf-8")
    written.append(h / name)
    if workdir:
        try:
            d = Path(workdir) / "biolaunch-records"
            d.mkdir(exist_ok=True)
            (d / name).write_text(cfg.dump(), encoding="utf-8")
            written.append(d / name)
        except OSError:
            pass  # a read-only or full work folder mustn't stop the launch
    _prune_history(keep)
    return written


def _prune_history(keep: int) -> None:
    files = sorted(_history_dir().glob("*.yaml"))
    for f in files[:-keep] if keep > 0 else []:
        f.unlink(missing_ok=True)


def history(limit: int = 50, tool: str | None = None) -> list[tuple[Path, LaunchConfig]]:
    """Past launches, newest first."""
    out = []
    for f in sorted(_history_dir().glob("*.yaml"), reverse=True):
        try:
            cfg = LaunchConfig.load(f)
        except (OSError, ValueError, TypeError, yaml.YAMLError):
            continue
        if tool and cfg.tool != tool:
            continue
        out.append((f, cfg))
        if len(out) >= limit:
            break
    return out


def recent(limit: int = 8) -> list[tuple[Path, LaunchConfig]]:
    """Distinct recent configurations (repeats of the same setup shown once)."""
    seen, out = set(), []
    for f, cfg in history(limit * 10):
        fp = cfg.fingerprint()
        if fp not in seen:
            seen.add(fp)
            out.append((f, cfg))
        if len(out) >= limit:
            break
    return out


def last_config(tool: str | None = None) -> LaunchConfig | None:
    """The most recent configuration (for ``tool``, if given)."""
    h = history(1, tool)
    return h[0][1] if h else None


def last_used(tools: Iterable[str]) -> dict[str, datetime]:
    """When each tool was last launched; tools never launched are left out.

    Reads only the newest record of each tool, found by file name, so a long history
    doesn't slow the app down.
    """
    wanted = {_slug(t): t for t in tools}
    out: dict[str, datetime] = {}
    for f in sorted(_history_dir().glob("*.yaml"), reverse=True):
        tool = wanted.get(f.stem.partition("_")[2].rpartition("_")[0])
        if tool is None or tool in out:
            continue
        try:
            cfg = LaunchConfig.load(f)
            if cfg.tool == tool:
                out[tool] = datetime.strptime(cfg.created, "%Y-%m-%dT%H:%M:%S%z")
        except (OSError, ValueError, TypeError, yaml.YAMLError):
            continue
    return out


# --------------------------------------------------------------------------
# favourites
# --------------------------------------------------------------------------
def favourites() -> list[LaunchConfig]:
    """Saved favourites, in the order the person arranged them."""
    f = _favourites_file()
    if not f.is_file():
        return []
    data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    out = []
    for item in data.get("favourites", []):
        try:
            out.append(LaunchConfig.from_dict(item))
        except (ValueError, TypeError):
            continue
    return out


def _write_favourites(items: list[LaunchConfig]) -> None:
    f = _favourites_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(
        "# biolaunch Quick Access favourites (edit in the app, or here)\n"
        + yaml.safe_dump({"favourites": [c.to_dict() for c in items]}, sort_keys=False),
        encoding="utf-8",
    )


def add_favourite(cfg: LaunchConfig, name: str) -> None:
    """Save ``cfg`` as a favourite called ``name`` (replacing one with the same name)."""
    cfg = LaunchConfig.from_dict(cfg.to_dict())
    cfg.name = name.strip() or cfg.summary()
    for k in ("session", "created", "host"):  # a favourite is a template, not a past run
        setattr(cfg, k, "" if k != "host" else {})
    items = [c for c in favourites() if c.name != cfg.name]
    items.append(cfg)
    _write_favourites(items)


def remove_favourite(name: str) -> None:
    _write_favourites([c for c in favourites() if c.name != name])


def is_favourite(cfg: LaunchConfig) -> bool:
    fp = cfg.fingerprint()
    return any(c.fingerprint() == fp for c in favourites())

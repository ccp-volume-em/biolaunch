"""Disk space: what biolaunch and the container engine use, warnings, and safe clean-up.

Container images are large (napari with deep-learning plugins is ~10 GB) and
engines never delete them by themselves, so disks fill up quietly. On Docker
Desktop and Podman on macOS/Windows, images live in a virtual disk with its
own size limit, which can be "full" while the computer still has free space.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import paths
from .catalog import Settings
from .detect import hidden_window
from .records import favourites, history
from .resources import parse_size


@dataclass
class StorageItem:
    """One place that uses disk space, and whether biolaunch can tidy it."""

    key: str
    label: str
    location: str
    size: int | None
    reclaimable: int | None = None
    can_clean: bool = False
    clean_hint: str = ""


@dataclass
class SpaceWarning:
    level: str  # warn | critical
    message: str


@dataclass
class StorageReport:
    items: list[StorageItem] = field(default_factory=list)
    free: dict[str, tuple[int, int]] = field(default_factory=dict)  # label -> (free, total)
    warnings: list[SpaceWarning] = field(default_factory=list)


class NotEnoughSpace(RuntimeError):
    pass


def free_space(path: Path) -> tuple[int, int]:
    """``(free, total)`` bytes on the disk holding ``path`` (or its nearest parent)."""
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    u = shutil.disk_usage(p)
    return u.free, u.total


def _device(path: Path) -> int:
    """The disk (device) holding ``path`` or its nearest existing parent."""
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    return p.stat().st_dev


def local_storage_roots(facts) -> dict[str, str]:
    """Where each container engine keeps its images, if that's on this computer.

    Engines in a virtual machine (Docker Desktop, a Podman machine) keep images on
    the machine's own disk, which the free-space check can't see, so they're left out.

    Parameters
    ----------
    facts : HostFacts or None
        What ``detect()`` found.

    Returns
    -------
    dict
        A label such as ``"Podman images"``, mapped to the engine's storage folder.
    """
    roots = {}
    for name, rt in (getattr(facts, "runtimes", None) or {}).items():
        if rt.usable and rt.storage_root and not rt.desktop_vm:
            roots[f"{name.capitalize()} images"] = rt.storage_root
    return roots


# How each place reads at the start of a label, and later in one.
_MID_SENTENCE = {"Your home folder": "your home folder", "Tool home folders": "tool home folders"}


def _join(labels: list[str]) -> str:
    """``["Your home folder", "biolaunch data"]`` → ``"Your home folder and biolaunch data"``."""
    labels = [labels[0], *(_MID_SENTENCE.get(lab, lab) for lab in labels[1:])]
    return labels[0] if len(labels) == 1 else ", ".join(labels[:-1]) + " and " + labels[-1]


def require_space(path: Path, min_free_gb: float, doing: str) -> None:
    """Stop with a clear message before filling a disk completely."""
    free, _ = free_space(path)
    if free < min_free_gb * 1e9 / 4:  # below a quarter of the margin: refuse
        raise NotEnoughSpace(
            f"Only {paths.human_bytes(free)} free on the disk holding {path}, which isn't enough "
            f"for {doing}. Free up space (Storage tab, or `biolaunch storage --clean`)."
        )


def _engine_df(exe: str) -> list[StorageItem]:
    out = subprocess.run(
        [exe, "system", "df", "--format", "{{json .}}"],
        capture_output=True,
        text=True,
        timeout=60,
        **hidden_window(),
    )
    items = []
    for line in out.stdout.splitlines():
        with contextlib.suppress(ValueError):
            d = {k.lower(): v for k, v in json.loads(line).items()}
            kind = d.get("type", "?")
            size = parse_size(str(d.get("size", "")))
            recl = parse_size(str(d.get("reclaimable", "")).split(" ")[0])
            items.append(
                StorageItem(
                    f"{Path(exe).name}:{kind}",
                    f"{Path(exe).name.capitalize()} {kind.lower()}",
                    "inside the container engine",
                    size,
                    recl,
                    can_clean=kind.lower()
                    in ("images", "build cache", "containers", "local volumes"),
                    clean_hint="unused items only; what running or ★ tools need is kept",
                )
            )
    return items


def report(
    settings: Settings,
    engines: list[str] | None = None,
    storage_roots: dict[str, str] | None = None,
) -> StorageReport:
    """Measure everything biolaunch knows about. Can take a few seconds.

    Free space is measured once per disk, for the home folder, biolaunch's data, the
    tool home folders and each engine's image storage (``storage_roots``, from
    :func:`local_storage_roots`). Places on the same disk share one entry, named after
    all of them.
    """
    rep = StorageReport()
    data = paths.data_dir()
    places = [
        (
            "sif",
            "Apptainer images (SIF)",
            Path(settings.user_sif_store),
            True,
            "images not used for 30 days and not in favourites",
        ),
        (
            "addons",
            "Jupyter add-ons",
            Path(settings.user_addons_dir),
            True,
            "re-installed automatically when needed",
        ),
        (
            "homes",
            "Tool settings & caches (per-tool home folders)",
            Path(settings.homes_dir),
            False,
            "includes downloaded model weights; clean a tool's folder by hand if needed",
        ),
        ("logs", "Session logs", paths.state_dir() / "logs", True, "logs older than 30 days"),
        (
            "history",
            "Launch records (history)",
            paths.state_dir() / "history",
            False,
            "kept for reproducibility",
        ),
    ]
    cache = Path(
        settings.apptainer_cachedir
        or os.environ.get("APPTAINER_CACHEDIR")
        or Path.home() / ".apptainer" / "cache"
    )
    if cache.exists():
        places.append(
            (
                "apptainer-cache",
                "Apptainer download cache",
                cache,
                True,
                "safe to empty; only slows the next first-time download",
            )
        )
    for key, label, p, can, hint in places:
        size = paths.dir_size(p)
        rep.items.append(StorageItem(key, label, str(p), size, size if can else None, can, hint))
    for exe_name in engines or []:
        if exe := shutil.which(exe_name):
            with contextlib.suppress(subprocess.SubprocessError, OSError):
                rep.items += _engine_df(exe)

    places_to_check = [
        ("Your home folder", Path.home()),
        ("biolaunch data", data),
        ("Tool home folders", Path(settings.homes_dir)),
        *((label, Path(root)) for label, root in (storage_roots or {}).items()),
    ]
    disks: dict[int, tuple[list[str], Path]] = {}  # device -> (labels, a path on it)
    for label, p in places_to_check:
        with contextlib.suppress(OSError):
            disks.setdefault(_device(p), ([], p))[0].append(label)
    for labels, p in disks.values():
        with contextlib.suppress(OSError):
            rep.free[_join(labels)] = free_space(p)
    margin = settings.min_free_gb * 1e9
    for label, (free, total) in rep.free.items():
        if free < margin / 4:
            rep.warnings.append(
                SpaceWarning(
                    "critical",
                    f"{label}: only {paths.human_bytes(free)} "
                    "free. New tools can't be downloaded; clean up now.",
                )
            )
        elif free < margin or free < 0.05 * total:
            rep.warnings.append(
                SpaceWarning(
                    "warn",
                    f"{label}: {paths.human_bytes(free)} free. "
                    "Consider cleaning up unused containers.",
                )
            )
    return rep


def _protected_images() -> set[str]:
    """Images a favourite or a launch in the last 30 days used: never auto-removed."""
    keep = set()
    cutoff = time.time() - 30 * 86400
    for f, cfg in history(500):
        with contextlib.suppress(OSError):
            if f.stat().st_mtime >= cutoff:
                keep.update(filter(None, [cfg.image, cfg.image_digest]))
    for cfg in favourites():
        keep.update(filter(None, [cfg.image, cfg.image_digest]))
    return keep


def clean(
    settings: Settings, keys: list[str], dry_run: bool = True, engines: list[str] | None = None
) -> list[str]:
    """Tidy the chosen places. Returns what was (or, with ``dry_run``, would be) done.

    Never touches launch records, tool home folders, running sessions'
    containers, or images that favourites or recent launches use.
    """
    done: list[str] = []
    now = time.time()

    def rm(p: Path, why: str):
        done.append(f"{'would remove' if dry_run else 'removed'} {p} ({why})")
        if not dry_run:
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)

    if "sif" in keys:
        protected = _protected_images()
        for sif in Path(settings.user_sif_store).glob("*.sif"):
            used = any(sif.stem.split("_", 1)[0] in img for img in protected)
            if not used and now - sif.stat().st_atime > 30 * 86400:
                rm(sif, "not used for 30 days")
    if "addons" in keys:
        for d in Path(settings.user_addons_dir).glob("*"):
            rm(d, "re-installed when needed")
    if "logs" in keys:
        for f in (paths.state_dir() / "logs").glob("*.log"):
            if now - f.stat().st_mtime > 30 * 86400:
                rm(f, "older than 30 days")
    if "apptainer-cache" in keys:
        exe = shutil.which("apptainer") or shutil.which("singularity")
        done.append(("would run " if dry_run else "ran ") + f"{exe} cache clean --force")
        if exe and not dry_run:
            subprocess.run([exe, "cache", "clean", "--force"], capture_output=True)
    for engine in engines or []:
        exe = shutil.which(engine)
        if not exe or not any(k.startswith(f"{engine}:") for k in keys):
            continue
        cmds = [
            [exe, "container", "prune", "-f", "--filter", "label=org.biolaunch.session"],
            [exe, "volume", "prune", "-f", "--filter", "label=org.biolaunch.session"],
            [exe, "image", "prune", "-f"],  # dangling layers only
        ]
        if f"{engine}:Build Cache" in keys or f"{engine}:build cache" in keys:
            cmds.append([exe, "builder", "prune", "-f"])
        if f"{engine}:Images" in keys or f"{engine}:images" in keys:
            cmds += [[exe, "image", "rm", ref] for ref in _unused_tool_images(exe)]
        for c in cmds:
            done.append(("would run: " if dry_run else "ran: ") + " ".join(c[1:]))
            if not dry_run:
                subprocess.run(c, capture_output=True, **hidden_window())
    return done


def _unused_tool_images(exe: str) -> list[str]:
    """Tool images not used by running containers, favourites or recent launches."""
    out = subprocess.run(
        [exe, "images", "--format", "{{.Repository}}:{{.Tag}}"],
        capture_output=True,
        text=True,
        **hidden_window(),
    )
    running = subprocess.run(
        [exe, "ps", "--format", "{{.Image}}"], capture_output=True, text=True, **hidden_window()
    ).stdout.split()
    protected = _protected_images() | set(running)
    from .catalog import load_catalog

    catalogue = {t.repository for t in load_catalog().values()}
    unused = []
    for ref in out.stdout.split():
        repo = ref.rsplit(":", 1)[0]
        if repo in catalogue and not any(repo in p or ref == p for p in protected):
            unused.append(ref)
    return unused

"""The shared display image built on this computer: its recipe, and keeping it current.

The default display image (``localhost/biolaunch-display:latest``) is built from the
recipe that ships with biolaunch. The build labels the image with a fingerprint of
that recipe, so a newer biolaunch can tell an image built from an older recipe and
rebuild it, instead of running a display without the newer fixes.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from .catalog import Settings

RECIPE_LABEL = "org.biolaunch.display-recipe"
#: The image biolaunch builds and rebuilds itself. A different ``display_image`` is
#: the administrator's own, and is never rebuilt.
MANAGED_IMAGE = Settings.display_image


def recipe_dir() -> Path | None:
    """The display image recipe shipped with this installation, if there is one.

    Returns
    -------
    pathlib.Path or None
        The folder holding the Dockerfile: inside the package in an installed app,
        ``images/display`` in a source checkout, or None when neither exists.
    """
    here = Path(__file__).resolve().parent
    return next(
        (c for c in (here / "_display", here.parents[1] / "images" / "display") if c.exists()),
        None,
    )


def recipe_fingerprint(ctx: Path) -> str:
    """A fingerprint of every file in the recipe folder.

    Parameters
    ----------
    ctx : pathlib.Path
        The recipe folder.

    Returns
    -------
    str
        A SHA-256 hex digest over each file's path and contents. Hidden files and
        ``__pycache__`` are left out: they don't change the image.
    """
    h = hashlib.sha256()
    for f in sorted(p for p in ctx.rglob("*") if p.is_file()):
        rel = f.relative_to(ctx)
        if any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
            continue
        data = f.read_bytes()
        h.update(f"{rel.as_posix()}\0{len(data)}\0".encode())
        h.update(data)
    return h.hexdigest()


def labels_command(exe: str, ref: str) -> list[str]:
    """The command that prints an image's labels as JSON (fails if there's no image)."""
    return [exe, "image", "inspect", "--format", "{{json .Config.Labels}}", ref]


def is_current(labels_json: str, ctx: Path) -> bool:
    """Whether an image with these labels was built from the recipe in ``ctx``.

    Parameters
    ----------
    labels_json : str
        Output of ``labels_command``. An image built before biolaunch labelled
        its images has no recipe label, so it counts as out of date.
    ctx : pathlib.Path
        The recipe folder.
    """
    try:
        labels = json.loads(labels_json.strip() or "null") or {}
    except json.JSONDecodeError:
        return False
    return isinstance(labels, dict) and labels.get(RECIPE_LABEL) == recipe_fingerprint(ctx)


def sif_note(sif: Path) -> Path:
    """The small file beside an Apptainer display image that holds its recipe's fingerprint."""
    return sif.with_suffix(".recipe")


def write_sif_note(sif: Path, ctx: Path) -> Path:
    """Record that ``sif`` was built from the recipe in ``ctx``; return the file written."""
    note = sif_note(sif)
    note.write_text(recipe_fingerprint(ctx) + "\n")
    return note


def sif_is_current(sif: Path, ctx: Path) -> bool | None:
    """Whether an Apptainer display image was built from the recipe in ``ctx``.

    Returns
    -------
    bool or None
        None if there's no way to tell: nothing readable was recorded beside the image,
        e.g. because it was built with ``apptainer build``.
    """
    try:
        return sif_note(sif).read_text().strip() == recipe_fingerprint(ctx)
    except (OSError, UnicodeDecodeError):
        return None


def build_command(facts, settings, ctx: Path, platforms=None, sif: str | None = None, exe=None):
    """The command that builds the display image, and the processor-type advice for it.

    Parameters
    ----------
    facts : biolaunch.detect.HostFacts
    settings : biolaunch.catalog.Settings
    ctx : pathlib.Path
        The recipe folder.
    platforms : list of str, optional
        Processor types to build for; this computer's own by default.
    sif : str, optional
        Build an Apptainer SIF at this path instead of a container image.
    exe : str, optional
        The container engine to build with ("podman" or "docker"). By default
        Podman if it's on the PATH, else Docker.

    Returns
    -------
    (list of str, arch.BuildChoice)
    """
    from . import arch

    if sif:
        choice = arch.choose_build(facts, facts.runtimes.get("apptainer"), platforms)
        if choice.platforms != [choice.native]:
            raise SystemExit(
                f"Apptainer builds only for this computer's own processor type "
                f"({choice.native}). Build the SIF on a computer of the type you need."
            )
        return ["apptainer", "build", sif, str(ctx / "display.def")], choice
    exe = exe or ("podman" if shutil.which("podman") else "docker")
    info = facts.runtimes.get(exe)
    # The packaged desktop app may not have the engine's folder on its PATH.
    cmd = info.path if info and info.path else exe
    choice = arch.choose_build(facts, info, platforms)
    plats = ",".join(choice.platforms)
    label = ["--label", f"{RECIPE_LABEL}={recipe_fingerprint(ctx)}"]
    if exe == "podman" and len(choice.platforms) > 1:
        # A manifest list holds one image per processor type under a single name.
        return [
            cmd,
            "build",
            "--platform",
            plats,
            *label,
            "--manifest",
            settings.display_image,
            str(ctx),
        ], choice
    if exe == "docker" and len(choice.platforms) > 1:
        choice.messages.append(
            "Docker keeps a multi-platform image only with the containerd image store "
            "(Docker Desktop: Settings → General → 'Use containerd for pulling and storing "
            "images'). Otherwise build one platform at a time, or use Podman."
        )
        return [
            cmd,
            "buildx",
            "build",
            "--platform",
            plats,
            *label,
            "--load",
            "-t",
            settings.display_image,
            str(ctx),
        ], choice
    return [cmd, "build", "--platform", plats, *label, "-t", settings.display_image, str(ctx)], (
        choice
    )

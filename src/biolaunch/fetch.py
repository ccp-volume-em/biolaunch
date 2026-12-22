"""Download tools ahead of time, so a group shares one copy of each (Apptainer).

On a shared computer one person runs ``biolaunch fetch``. Everyone else then opens
the tools straight from the shared folder (``sif_store`` in the site settings),
without downloading or converting anything.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from . import arch, display, paths
from .catalog import Settings, Tool
from .detect import HostFacts
from .storage import require_space

# Members of the folder's group can use the file, and nobody but its owner can change it.
SHARED_FILE_MODE = 0o640


class FetchError(RuntimeError):
    """The tools can't be fetched here; the message says why."""


@dataclass
class Item:
    """One image to have in the store: where it comes from and where it goes."""

    title: str
    source: str
    dest: Path

    @property
    def present(self) -> bool:
        return self.dest.is_file()


def store_dir(settings: Settings) -> Path:
    """The shared store if the site has one, otherwise the person's own."""
    return Path(settings.sif_store or settings.user_sif_store)


def wanted(tools: Iterable[Tool], store: Path) -> list[Item]:
    """Every version of ``tools``, named as a launch looks for them in ``store``."""
    out = []
    for tool in tools:
        for t in [tool.with_version(v.tag) for v in tool.versions] or [tool]:
            title = f"{t.title} ({t.tag})" if tool.versions else t.title
            source = t.sif_url or f"docker://{t.ref}"
            out.append(Item(title, source, store / f"{t.cache_key}.sif"))
    return out


def leftovers(items: Iterable[Item], store: Path, display_sif: str | None = None) -> list[Path]:
    """Tools in ``store`` that none of ``items`` uses, e.g. earlier versions.

    The display image, which every windowed tool needs, and the ARM copies of current
    tools often share the folder. They are never listed.
    """
    keep = {i.dest.stem for i in items}
    display_path = Path(display_sif) if display_sif else None
    return sorted(
        f
        for f in store.glob("*.sif")
        if f.stem.removesuffix(f"_{arch.ARM64}") not in keep and f != display_path
    )


def _apptainer(facts: HostFacts) -> str:
    rt = facts.runtimes.get("apptainer")
    if rt is None:
        raise FetchError(
            "Fetching tools ahead of time needs Apptainer, which wasn't found on this "
            "computer. On a cluster you may need to load it first, e.g. `module load apptainer`."
        )
    if arch.host_arch(facts) != arch.AMD64:
        raise FetchError(
            "Fetching tools ahead of time works only on Intel/AMD computers for now. See the "
            "administrator guide for how to fill a shared store for ARM computers."
        )
    return rt.path


def _why(e: Exception) -> str:
    if isinstance(e, subprocess.CalledProcessError):
        return "Apptainer stopped with an error, shown above"
    return str(e)


def _make(argv: list[str], dest: Path, settings: Settings, placeholder: str, cwd=None) -> None:
    """Run ``argv`` to make ``dest``, which appears only once it's complete."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    require_space(dest.parent, settings.min_free_gb, "fetching a tool")
    env = dict(os.environ)
    if settings.apptainer_cachedir:
        env["APPTAINER_CACHEDIR"] = settings.apptainer_cachedir
    tmp = dest.with_name(f".{dest.stem}.{os.getpid()}.tmp.sif")
    try:
        subprocess.run(
            [str(tmp) if a == placeholder else a for a in argv], check=True, env=env, cwd=cwd
        )
        os.chmod(tmp, SHARED_FILE_MODE)
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)


def fetch(
    items: Iterable[Item],
    facts: HostFacts,
    settings: Settings,
    refresh: bool = False,
    say: Callable[[str], None] = print,
) -> list[Item]:
    """Download the missing ``items``; return those that failed.

    One failure doesn't stop the rest. A file is replaced in one step, so nobody can
    open a half-written one.

    Parameters
    ----------
    refresh : bool
        Download items that are already there again, for tools whose version isn't
        pinned and may have changed.
    """
    exe = _apptainer(facts)
    failed = []
    for item in items:
        if item.present and not refresh:
            say(f"✓ {item.title}: already there")
            continue
        say(f"» {item.title}: downloading and converting; big tools take a while")
        try:
            with paths.file_lock(item.dest.with_suffix(".lock")):
                _make([exe, "pull", "SIF", item.source], item.dest, settings, "SIF")
        except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
            say(f"✗ {item.title}: {_why(e)}")
            failed.append(item)
        else:
            say(f"✓ {item.title}: ready")
    return failed


def fetch_display(facts: HostFacts, settings: Settings, say: Callable[[str], None] = print) -> bool:
    """Build the site's display image if it's missing or from another recipe.

    The recipe's fingerprint is kept beside the SIF, so an update of biolaunch that
    changes the display rebuilds it, and one that doesn't leaves it alone.
    """
    exe = _apptainer(facts)
    ctx = display.recipe_dir()
    if not settings.display_sif or ctx is None:
        return True
    dest = Path(settings.display_sif)
    note = dest.with_suffix(".recipe")
    recipe = display.recipe_fingerprint(ctx)
    if dest.is_file() and note.is_file() and note.read_text().strip() == recipe:
        say("✓ Display image: up to date")
        return True
    say("» Display image: building")
    try:
        # The recipe names its files relative to its own folder.
        _make([exe, "build", "SIF", str(ctx / "display.def")], dest, settings, "SIF", cwd=ctx)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
        say(f"✗ Display image: {_why(e)}")
        say(
            "  If this computer doesn't let you build images, build it on another Linux computer "
            f"(`biolaunch build-display --sif FILE`) and copy it to {dest}"
        )
        return False
    note.write_text(recipe + "\n")
    note.chmod(SHARED_FILE_MODE)
    say("✓ Display image: ready")
    return True

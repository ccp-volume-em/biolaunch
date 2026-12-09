"""Use BioContainers images (thousands of bioinformatics tools) alongside the curated catalogue.

BioContainers' conventions, which biolaunch follows:

* **Docker/OCI images** live at ``quay.io/biocontainers/<tool>:<version>--<build>``
  (built automatically from Bioconda recipes; tags are never moved).
* **Apptainer/Singularity images** of the same containers are published at
  ``https://depot.galaxyproject.org/singularity/<tool>:<version>--<build>`` and
  mirrored over CVMFS at ``/cvmfs/singularity.galaxyproject.org/all/<tool>:<tag>``.
  On HPC that means *no download and no conversion*: biolaunch uses the CVMFS
  file directly when it is mounted, else downloads the ready-made SIF.
* The **BioContainers registry API** is a GA4GH Tool Registry Service (TRS v2) at
  ``https://api.biocontainers.pro/ga4gh/trs/v2``.

Most BioContainers are command-line tools, so they are added with ``gui: none``
and run in the *No window* (batch) mode, or from JupyterLab.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import yaml

from . import paths

API = "https://api.biocontainers.pro/ga4gh/trs/v2"
QUAY = "quay.io/biocontainers"
DEPOT = "https://depot.galaxyproject.org/singularity"
CVMFS = PurePosixPath("/cvmfs/singularity.galaxyproject.org/all")  # Linux-only
TAG_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.+-]*--[A-Za-z0-9_]+$")  # version--build


class BioContainersError(RuntimeError):
    pass


@dataclass
class BioContainer:
    """One BioContainers image, in every format biolaunch can use."""

    tool: str
    tag: str  # e.g. 0.12.1--hdfd78af_0
    description: str = ""
    license: str = ""
    home: str = ""
    sizes: dict[str, int] = field(default_factory=dict)

    @property
    def docker(self) -> str:
        return f"{QUAY}/{self.tool}:{self.tag}"

    @property
    def sif_url(self) -> str:
        return f"{DEPOT}/{self.tool}:{self.tag}"

    @property
    def cvmfs_path(self) -> PurePosixPath:
        return CVMFS / f"{self.tool}:{self.tag}"

    @property
    def cvmfs_present(self) -> bool:
        return Path(str(self.cvmfs_path)).is_file()

    def catalog_entry(self) -> dict:
        """A catalogue entry (see ``catalog.yaml``) for this container."""
        return {
            "title": f"{self.tool} {self.tag.split('--')[0]} (BioContainers)",
            "description": self.description[:300],
            "image": self.docker,
            "sif_url": self.sif_url,
            "cvmfs_path": str(self.cvmfs_path),
            "source": "biocontainers",
            "gui": "none",
            "gpu": "none",
            "jupyter": "no",
            "network": False,
            "docs": self.home or f"https://biocontainers.pro/tools/{self.tool}",
            "tags": ["biocontainers"],
        }


def _get(path: str, timeout: float = 20) -> object:
    url = f"{API}/{path.lstrip('/')}"
    req = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "biolaunch"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed https host
            return json.loads(r.read().decode("utf-8"))
    except (OSError, ValueError) as e:
        raise BioContainersError(
            f"Couldn't reach the BioContainers registry ({e}). Check the network or proxy, "
            "or give an exact version, e.g. `fastqc:0.12.1--hdfd78af_0`."
        ) from None


def parse_ref(ref: str) -> tuple[str, str | None]:
    """``'fastqc'`` / ``'fastqc:0.12.1--hdfd78af_0'`` / full quay or depot reference →
    ``(tool, tag or None)``."""
    ref = ref.strip()
    for prefix in (f"{QUAY}/", f"{DEPOT}/", "biocontainers/", "biocontainers:"):
        if ref.startswith(prefix):
            ref = ref[len(prefix) :]
    tool, _, tag = ref.partition(":")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", tool):
        raise BioContainersError(f"'{tool}' doesn't look like a BioContainers tool name")
    return tool, tag or None


def images_from_version(version: dict) -> list[dict]:
    """Normalise a TRS ToolVersion's ``images`` list to ``{type, name, size, updated}``."""
    out = []
    for im in version.get("images") or []:
        name = im.get("image_name") or im.get("image") or ""
        host = im.get("registry_host") or ""
        if host and not name.startswith(host) and "://" not in name:
            name = f"{host.rstrip('/')}/{name}"
        out.append(
            {
                "type": (im.get("image_type") or im.get("container_type") or "").lower(),
                "name": name,
                "size": im.get("size") or 0,
                "updated": im.get("updated") or "",
            }
        )
    return out


def _tag_of(image_name: str, tool: str) -> str | None:
    m = re.search(rf"(?:^|/){re.escape(tool)}:([^/\s]+)$", image_name)
    return m.group(1) if m and TAG_RE.match(m.group(1)) else None


def resolve(ref: str) -> BioContainer:
    """Find the exact image for ``tool`` or ``tool:tag``.

    With an exact ``version--build`` tag nothing is looked up (works offline).
    Otherwise the newest Docker image of the newest version is chosen.
    """
    tool, tag = parse_ref(ref)
    if tag and TAG_RE.match(tag):
        return BioContainer(tool, tag)
    info = _get(f"tools/{urllib.parse.quote(tool)}")
    versions = _get(f"tools/{urllib.parse.quote(tool)}/versions")
    if not isinstance(versions, list) or not versions:
        raise BioContainersError(f"BioContainers has no versions of '{tool}'")
    candidates = []
    for v in versions:
        vname = str(v.get("meta_version") or v.get("name") or "")
        if tag and not vname.startswith(tag):
            continue
        for im in images_from_version(v):
            t = _tag_of(im["name"], tool)
            if im["type"] == "docker" and t and "biocontainers" in im["name"]:
                candidates.append((im["updated"], t, im["size"]))
    if not candidates:
        raise BioContainersError(f"No BioContainers Docker image found for '{ref}'")
    updated, best, size = max(candidates)
    meta = info if isinstance(info, dict) else {}
    return BioContainer(
        tool,
        best,
        description=meta.get("description") or "",
        license=meta.get("license") or "",
        home=meta.get("tool_url") or meta.get("url") or "",
        sizes={"docker": size},
    )


def search(term: str, limit: int = 20) -> list[dict]:
    """Search the BioContainers registry by name. Returns ``[{name, description}]``."""
    q = urllib.parse.urlencode({"name": term, "limit": limit})
    tools = _get(f"tools?{q}")
    if not isinstance(tools, list):
        return []
    return [
        {
            "name": t.get("name") or t.get("id", ""),
            "description": t.get("description") or "",
            "versions": len(t.get("versions") or []),
        }
        for t in tools
    ][:limit]


def user_catalog_file() -> Path:
    return paths.config_dir() / "catalog.yaml"


def add_to_catalog(bc: BioContainer, name: str | None = None, path: Path | None = None) -> str:
    """Add ``bc`` to the user's catalogue (or ``path``); return its catalogue name."""
    path = path or user_catalog_file()
    data = (yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None) or {}
    tools = data.setdefault("tools", {})
    key = name or f"bc-{bc.tool}"
    tools[key] = bc.catalog_entry()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "# Your own catalogue additions (biolaunch merges them with the built-in "
        "catalogue).\n" + yaml.safe_dump(data, sort_keys=False),
        encoding="utf-8",
    )
    return key

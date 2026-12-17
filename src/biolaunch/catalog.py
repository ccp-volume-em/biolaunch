"""The curated tool catalogue and the merged site + user settings."""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

from . import paths

PKG_DIR = Path(__file__).parent
SITE_DIR = Path(os.environ.get("BIOLAUNCH_SITE_DIR", "/etc/biolaunch"))

GUI_KINDS = {"qt", "java", "gtk", "x11", "web", "none"}
GPU_LEVELS = {"none", "optional", "recommended", "required"}


@dataclass
class Tool:
    """One curated tool: a container image plus how to run it.

    Attributes
    ----------
    name : str
        Short identifier used on the command line.
    image : str
        Registry reference, ``registry/repo:tag``.
    digest : str or None
        ``sha256:…`` of the exact image; pins the version for reproducibility.
    gui : str
        ``qt``, ``java``, ``gtk``, ``x11``, ``web`` or ``none``.
    gpu : str
        ``none``, ``optional``, ``recommended`` or ``required`` (NVIDIA).
    platforms : list of str
        CPU architectures the image is built for, e.g. ``linux/amd64``.
    network : bool
        Whether the container may use the network. ``False`` runs it with
        ``--network=none`` (Docker/Podman only; Apptainer always shares it).
    """

    name: str
    title: str
    image: str
    description: str = ""
    digest: str | None = None
    gui: str = "qt"
    command: list[str] | None = None
    entrypoint: list[str] | None = None  # override the image's ENTRYPOINT ([""] clears it)
    headless_command: list[str] | None = None
    python: str = "auto"
    jupyter: str = "addon"
    gpu: str = "optional"
    network: bool = True  # tools often fetch remote data or model weights; `false` isolates one
    readonly_rootfs: bool = True
    shm_size: str = "2g"
    min_memory_gb: float = 4
    platforms: list[str] = field(default_factory=lambda: ["linux/amd64"])
    docs: str = ""
    tags: list[str] = field(default_factory=list)
    cosign_key: str | None = None
    source: str = "curated"  # curated | biocontainers | site | user
    sif_url: str | None = None  # ready-made SIF (https:// or oras://): no conversion on HPC
    cvmfs_path: str | None = None  # SIF on CVMFS, used in place when mounted

    @property
    def repository(self) -> str:
        """The image reference without tag or digest."""
        last = self.image.rsplit("/", 1)[-1]
        return self.image.rsplit(":", 1)[0] if ":" in last else self.image

    @property
    def tag(self) -> str:
        last = self.image.rsplit("/", 1)[-1]
        return self.image.rsplit(":", 1)[1] if ":" in last else "latest"

    @property
    def ref(self) -> str:
        """Image reference, pinned to the digest when known."""
        return f"{self.repository}@{self.digest}" if self.digest else self.image

    @property
    def pinned(self) -> bool:
        """Exact version known: a digest, or an immutable BioContainers ``version--build`` tag."""
        return bool(self.digest) or (self.source == "biocontainers" and "--" in self.tag)

    @property
    def cache_key(self) -> str:
        """Stable file-name-safe key for SIF files and add-on folders."""
        if self.digest:
            return f"{self.name}_{self.digest.split(':')[-1][:16]}"
        return f"{self.name}_{self.tag}"


@dataclass
class Settings:
    """Settings merged from the site file (admins) and the user's file.

    Site values listed in ``locked`` can't be changed by users. Users may only
    narrow ``allowed_modes`` and can never turn on ``allow_public``.
    """

    runtime: str = "auto"
    mode: str = "auto"
    allowed_modes: list[str] = field(
        default_factory=lambda: ["x11", "xpra-seamless", "xpra-html5", "jupyter", "headless"]
    )
    display_image: str = "localhost/biolaunch-display:latest"
    display_sif: str | None = None
    sif_store: str | None = None
    user_sif_store: str = ""
    addons_dir: str | None = None
    user_addons_dir: str = ""
    homes_dir: str = ""
    apptainer_cachedir: str | None = None
    allow_public: bool = False
    require_pinned: bool = False
    memory: str | None = None
    cpus: str | None = None
    pids_limit: int = 4096
    ssh_jump_host: str | None = None
    engine_autostart: bool = True
    engine_stop_on_exit: str = "if-started"  # never | if-started | always
    registry_dir: str = "/var/lib/biolaunch/sessions"
    admin_group: str = "biolaunch-admins"
    min_free_gb: float = 10.0
    records_in_workdir: bool = True
    history_keep: int = 500
    blocked_paths: list[str] = field(default_factory=list)
    sensitive_paths: list[str] = field(default_factory=list)
    locked: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        data = paths.data_dir()
        self.user_sif_store = self.user_sif_store or str(data / "sif")
        self.user_addons_dir = self.user_addons_dir or str(data / "addons")
        self.homes_dir = self.homes_dir or str(data / "homes")


def _load_yaml(path: Path) -> dict:
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def user_settings_file() -> Path:
    return paths.config_dir() / "config.yaml"


def load_settings() -> Settings:
    """Read the site settings, then the user's, honouring the site's locks."""
    s = Settings()
    known = {f.name for f in fields(Settings)}
    site = _load_yaml(SITE_DIR / "site.yaml")
    user = _load_yaml(user_settings_file())
    for k, v in site.items():
        if k in known:
            setattr(s, k, v)
    for k, v in user.items():
        if k not in known or k == "locked" or k in s.locked:
            continue
        if k == "allowed_modes":
            v = [m for m in v if m in s.allowed_modes]
        if k == "allow_public" and v and not site.get("allow_public", False):
            continue
        if k in ("blocked_paths",):  # users can add to, never remove from, the site list
            v = list(dict.fromkeys([*s.blocked_paths, *v]))
        setattr(s, k, v)
    return s


def save_user_setting(key: str, value) -> None:
    """Change one setting in the user's config file (used by the GUI)."""
    f = user_settings_file()
    data = _load_yaml(f)
    data[key] = value
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(yaml.safe_dump(data, sort_keys=True), encoding="utf-8")


def load_catalog(extra: Path | None = None) -> dict[str, Tool]:
    """Load the built-in catalogue, then site and user additions (later ones win)."""
    sources = [
        PKG_DIR / "catalog.yaml",
        SITE_DIR / "catalog.yaml",
        paths.config_dir() / "catalog.yaml",
    ]
    if env := os.environ.get("BIOLAUNCH_CATALOG"):
        sources.append(Path(env))
    if extra:
        sources.append(Path(extra))
    tools: dict[str, Tool] = {}
    for src in sources:
        for name, spec in (_load_yaml(src).get("tools") or {}).items():
            spec = dict(spec)
            spec.setdefault("title", name)
            tool = Tool(name=name, **spec)
            if tool.gui not in GUI_KINDS:
                raise ValueError(f"{src}: {name}: gui must be one of {sorted(GUI_KINDS)}")
            if tool.gpu not in GPU_LEVELS:
                raise ValueError(f"{src}: {name}: gpu must be one of {sorted(GPU_LEVELS)}")
            tools[name] = tool
    return tools

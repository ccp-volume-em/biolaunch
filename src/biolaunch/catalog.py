"""The curated tool catalogue and the merged site + user settings."""

from __future__ import annotations

import getpass
import os
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

from . import paths
from .licences import Licence

PKG_DIR = Path(__file__).parent
SITE_DIR = Path(os.environ.get("BIOLAUNCH_SITE_DIR", "/etc/biolaunch"))

GUI_KINDS = {"qt", "java", "gtk", "x11", "web", "none"}
GPU_LEVELS = {"none", "optional", "recommended", "required"}


def split_image(image: str) -> tuple[str, str]:
    """``(repository, tag)`` of ``registry/repo:tag``; the tag defaults to ``latest``.

    A colon in the registry part (``host:5000/repo``) is a port, not a tag.
    """
    last = image.rsplit("/", 1)[-1]
    return tuple(image.rsplit(":", 1)) if ":" in last else (image, "latest")


@dataclass
class Version:
    """One curated version of a tool: an image tag, pinned, plus any settings that differ.

    Attributes
    ----------
    tag : str
        The image tag, e.g. ``testing``. Unique within a tool.
    label : str
        What this version is, in plain words, for the launch window and ``biolaunch list``.
    digest : str or None
        ``sha256:…`` of the exact build, so the tag can't change under people.
    recommended : bool
        The default. At most one per tool; if none says so, the first listed is.
    settings : dict
        Tool settings that differ for this version (e.g. ``python``, ``platforms``).
    """

    tag: str
    label: str = ""
    digest: str | None = None
    recommended: bool = False
    settings: dict = field(default_factory=dict)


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
    versions : list of Version
        The curated versions people can choose between. Empty for a tool with one
        image. The other attributes describe the version in use: the recommended one,
        unless ``with_version`` chose another.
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
    tags: list[str] = field(default_factory=list)  # EDAM-bioimaging names, as on biii.eu
    keywords: list[str] = field(default_factory=list)  # other words the search should find
    cosign_key: str | None = None
    source: str = "curated"  # curated | biocontainers | site | user
    sif_url: str | None = None  # ready-made SIF (https:// or oras://): no conversion on HPC
    cvmfs_path: str | None = None  # SIF on CVMFS, used in place when mounted
    licence: Licence | None = None  # one the person must accept before the tool can run
    versions: list[Version] = field(default_factory=list)
    # The catalogue entry before any version was applied, so choosing another version
    # starts from it and doesn't inherit the recommended version's settings.
    spec: dict = field(default_factory=dict, repr=False, compare=False)

    def __post_init__(self) -> None:
        if isinstance(self.licence, dict):  # as written in a catalogue file
            try:
                self.licence = Licence(**self.licence)
            except TypeError:
                raise ValueError(
                    f"{self.name}: licence needs exactly: name, url and agree_env"
                ) from None

    @property
    def repository(self) -> str:
        """The image reference without tag or digest."""
        return split_image(self.image)[0]

    @property
    def tag(self) -> str:
        return split_image(self.image)[1]

    @property
    def recommended(self) -> Version | None:
        """The version used unless someone chooses another (``None``: one image only)."""
        return next((v for v in self.versions if v.recommended), None)

    @property
    def version(self) -> Version | None:
        """The curated version this tool is set up for, if it has versions."""
        return next((v for v in self.versions if v.tag == self.tag), None)

    def with_version(self, tag: str) -> Tool:
        """This tool set up for version ``tag``; ``""`` means the recommended one.

        Raises
        ------
        ValueError
            The tool has no version with that tag.
        """
        if not self.versions:
            if tag in ("", self.tag):
                return self
            raise ValueError(f"{self.title} has only one version ({self.tag}), not '{tag}'.")
        chosen = (
            self.recommended if not tag else next((v for v in self.versions if v.tag == tag), None)
        )
        if chosen is None:
            tags = ", ".join(v.tag for v in self.versions)
            raise ValueError(f"{self.title} has no version '{tag}'. Choose one of: {tags}.")
        return _apply_version(self.name, self.spec, chosen, self.versions)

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
    podman_machine_memory: str = "auto"  # auto | off (macOS: size the machine on start)
    registry_dir: str = "/var/lib/biolaunch/sessions"
    admin_group: str = "biolaunch-admins"
    min_free_gb: float = 10.0
    records_in_workdir: bool = True
    history_keep: int = 500
    check_for_updates: bool = True  # say in the desktop app when a new version is out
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


# Settings that name a folder or file, where `~` and `$USER` are filled in. That lets one
# site file give each person their own place, e.g. `homes_dir: /scratch/$USER/biolaunch`.
_PATH_SETTINGS = {
    "display_sif",
    "sif_store",
    "user_sif_store",
    "addons_dir",
    "user_addons_dir",
    "homes_dir",
    "apptainer_cachedir",
    "registry_dir",
}


def _expand(value: str) -> str:
    """Fill in ``~`` and ``$VARIABLES`` in a folder setting.

    Raises
    ------
    ValueError
        A variable isn't set. Using the text as it stands would make everyone share
        one folder that is really called ``$NAME``.
    """
    if "$USER" in value or "${USER}" in value:  # not always set, e.g. in some batch jobs
        user = os.environ.get("USER") or getpass.getuser()
        value = value.replace("${USER}", user).replace("$USER", user)
    out = os.path.expanduser(os.path.expandvars(value))
    if "$" in out:
        raise ValueError(f"'{value}' uses a variable that isn't set on this computer")
    return out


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
    for k in _PATH_SETTINGS:
        if isinstance(v := getattr(s, k), str):
            try:
                setattr(s, k, _expand(v))
            except ValueError as e:
                where = user_settings_file() if user.get(k) == v else SITE_DIR / "site.yaml"
                raise SystemExit(f"The setting `{k}` in {where} can't be used: {e}.") from None
    return s


def save_user_setting(key: str, value) -> None:
    """Change one setting in the user's config file (used by the GUI)."""
    f = user_settings_file()
    data = _load_yaml(f)
    data[key] = value
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(yaml.safe_dump(data, sort_keys=True), encoding="utf-8")


def load_catalog(extra: Path | None = None) -> dict[str, Tool]:
    """Load the built-in catalogue, then site and user additions (later ones win).

    A site's catalogue can list the built-in tools to offer, under ``builtin_tools:``.
    Names that no longer exist are ignored, so an update can't stop the app opening.
    """
    offered = _load_yaml(SITE_DIR / "catalog.yaml").get("builtin_tools")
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
            if src == PKG_DIR / "catalog.yaml" and offered is not None and name not in offered:
                continue
            spec = dict(spec)
            spec.setdefault("title", name)
            raw_versions = spec.pop("versions", None) or []
            tool = Tool(name=name, **spec)
            if raw_versions:
                versions = _parse_versions(src, name, raw_versions)
                rec = next(v for v in versions if v.recommended)
                tool = _apply_version(name, spec, rec, versions)
            if tool.gui not in GUI_KINDS:
                raise ValueError(f"{src}: {name}: gui must be one of {sorted(GUI_KINDS)}")
            if tool.gpu not in GPU_LEVELS:
                raise ValueError(f"{src}: {name}: gpu must be one of {sorted(GPU_LEVELS)}")
            tools[name] = tool
    return tools


# Settings a version may change. The rest (name, title, which repository) is the tool's.
_VERSION_KEYS = {"tag", "label", "digest", "recommended"}
_FIXED_KEYS = {"name", "title", "image", "versions", "spec", "source"}


def _parse_versions(src: Path, name: str, raw: list) -> list[Version]:
    """Check a catalogue entry's ``versions:`` list and mark the recommended one."""
    overridable = {f.name for f in fields(Tool)} - _FIXED_KEYS
    versions = []
    for item in raw:
        if not isinstance(item, dict) or not item.get("tag"):
            raise ValueError(f"{src}: {name}: every entry in versions needs a tag")
        item = dict(item)
        unknown = set(item) - _VERSION_KEYS - overridable
        if unknown:
            raise ValueError(
                f"{src}: {name}: version {item['tag']}: unknown settings {sorted(unknown)}"
            )
        top = {k: item.pop(k) for k in list(item) if k in _VERSION_KEYS}
        versions.append(Version(str(top.pop("tag")), settings=item, **top))
    tags = [v.tag for v in versions]
    if len(set(tags)) != len(tags):
        raise ValueError(f"{src}: {name}: versions lists a tag twice: {tags}")
    if sum(v.recommended for v in versions) > 1:
        raise ValueError(f"{src}: {name}: only one version can be recommended")
    if not any(v.recommended for v in versions):
        versions[0].recommended = True
    return versions


def _apply_version(name: str, spec: dict, version: Version, versions: list[Version]) -> Tool:
    """The tool from catalogue entry ``spec``, set up for ``version``."""
    repository = split_image(spec["image"])[0]
    merged = {**spec, **version.settings}
    merged.update(image=f"{repository}:{version.tag}", digest=version.digest)
    return Tool(name=name, versions=versions, spec=dict(spec), **merged)

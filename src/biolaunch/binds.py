"""Folders shared with a container ("binds"), and the safety checks on them.

A container only sees the folders it is given. Each is shared either
**read-only** (the tool can look but not change anything: the default) or
**read-write** (the tool can create, change and delete files there).

[`check_binds`][biolaunch.binds.check_binds] returns plain-language findings at
four levels:

- ``block``: never allowed (e.g. the whole disk, system folders, the container
  engine's control socket, your SSH keys read-write).
- ``confirm``: allowed only after the person explicitly agrees (e.g. your whole
  home folder read-write, which exposes keys and passwords to the tool).
- ``warn``: probably fine, but worth knowing (e.g. a cloud-synced folder, a
  folder the container engine can't see by default).
- ``info``: useful to know (e.g. a network drive will be slower).
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import psutil

from . import paths
from .detect import HostFacts, RuntimeInfo

LEVELS = ("block", "confirm", "warn", "info")
DATA_ROOT = "/data"
WORK_TARGET = "/work"


@dataclass
class Bind:
    """One host folder shared with the container.

    Attributes
    ----------
    host : str
        Folder (or file) on this computer.
    target : str
        Where it appears inside the container, e.g. ``/data/volume1``.
    mode : str
        ``ro`` (read-only) or ``rw`` (read-write).
    role : str
        ``data`` for inputs, ``work`` for the main read-write work folder.
    """

    host: str
    target: str = ""
    mode: str = "ro"
    role: str = "data"

    def __post_init__(self) -> None:
        if self.mode not in ("ro", "rw"):
            raise ValueError(f"access must be 'ro' or 'rw', not {self.mode!r}")
        self.host = str(Path(self.host).expanduser())
        if not self.target:
            self.target = WORK_TARGET if self.role == "work" else default_target(self.host)

    @property
    def read_only(self) -> bool:
        return self.mode == "ro"

    def to_dict(self) -> dict:
        return {"host": self.host, "target": self.target, "mode": self.mode, "role": self.role}


@dataclass
class Finding:
    """One thing the person should know about a bind.

    Attributes
    ----------
    level : str
        ``block``, ``confirm``, ``warn`` or ``info``.
    message : str
        What the problem is, in plain language.
    fix : str
        What to do about it, or ``""`` if there's nothing to suggest.
    bind : Bind or None
        The bind it is about, or None for the launch as a whole.
    """

    level: str
    message: str
    fix: str = ""
    bind: Bind | None = None

    def __str__(self) -> str:
        where = f"{self.bind.host}: " if self.bind else ""
        return f"[{self.level}] {where}{self.message}" + (f" — {self.fix}" if self.fix else "")


@dataclass
class BindReport:
    findings: list[Finding] = field(default_factory=list)

    def at(self, level: str) -> list[Finding]:
        return [f for f in self.findings if f.level == level]

    @property
    def blocked(self) -> bool:
        return bool(self.at("block"))

    @property
    def needs_confirmation(self) -> bool:
        return bool(self.at("confirm"))


def default_target(host: str) -> str:
    """``/data/<folder name>`` with characters that confuse tools replaced."""
    name = Path(host).name or "drive"
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "folder"
    return f"{DATA_ROOT}/{name}"


def parse_bind(spec: str, mode: str = "ro") -> Bind:
    """Parse ``PATH`` or ``PATH=NAME`` (``NAME`` becomes ``/data/NAME`` unless absolute).

    ``=`` is used rather than ``:`` because Windows paths contain colons.
    """
    host, sep, target = spec.partition("=")
    if sep and target and not target.startswith("/"):
        target = f"{DATA_ROOT}/{target}"
    return Bind(host=host, target=target if sep else "", mode=mode)


# --------------------------------------------------------------------------
# path classes
# --------------------------------------------------------------------------
def _home() -> Path:
    return Path.home().resolve()


def _system_dirs() -> list[Path]:
    if sys.platform.startswith("win"):
        sysroot = os.environ.get("SystemRoot", r"C:\Windows")
        return [
            Path(p)
            for p in (
                sysroot,
                os.environ.get("ProgramFiles", r"C:\Program Files"),
                os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                os.environ.get("ProgramData", r"C:\ProgramData"),
            )
        ]
    dirs = [
        "/etc",
        "/usr",
        "/bin",
        "/sbin",
        "/lib",
        "/lib64",
        "/boot",
        "/dev",
        "/proc",
        "/sys",
        "/run",
        "/var/lib",
        "/var/run",
        "/opt",
        "/srv",
        "/root",
        "/snap",
    ]
    if sys.platform == "darwin":
        dirs += [
            "/System",
            "/Library",
            "/Applications",
            "/private/etc",
            "/private/var/db",
            "/usr/local",
            "/opt/homebrew",
        ]
    return [Path(d) for d in dirs]


SECRET_NAMES = [
    ".ssh",
    ".gnupg",
    ".aws",
    ".azure",
    ".kube",
    ".docker",
    ".netrc",
    ".password-store",
    ".config/gcloud",
    ".config/gh",
    ".git-credentials",
    ".local/share/keyrings",
    "Library/Keychains",
    ".pki",
    ".vnc",
    ".Xauthority",
    ".mozilla",
    ".config/google-chrome",
    ".config/chromium",
    "Library/Application Support/Google/Chrome",
    "Library/Application Support/Firefox",
    "AppData/Roaming/Mozilla",
    "AppData/Local/Google/Chrome",
]

CLOUD_MARKERS = [
    "onedrive",
    "dropbox",
    "google drive",
    "googledrive",
    "my drive",
    "icloud",
    "mobile documents",
    "box",
    "nextcloud",
    "owncloud",
    "seadrive",
    "cloudstorage",
]

NETWORK_FS = {
    "nfs",
    "nfs4",
    "cifs",
    "smbfs",
    "smb3",
    "afpfs",
    "sshfs",
    "fuse.sshfs",
    "lustre",
    "gpfs",
    "beegfs",
    "fuse.gvfsd-fuse",
    "9p",
    "webdav",
    "davfs",
}

# What `podman machine init` shares on a Mac unless told otherwise. /tmp is a link into
# /private. /Volumes (external drives, lab servers) isn't among them.
PODMAN_MAC_SHARED = ["/Users", "/private", "/tmp", "/var/folders"]
DOCKER_DESKTOP_MAC_SHARED = ["/Users", "/Volumes", "/private", "/tmp", "/var/folders"]


def _hidden_from_podman_on_mac(p: Path, home: Path) -> str:
    """What to say if Podman's virtual machine on a Mac can't see ``p``, or ``""``."""
    if _is_within(p, home) or any(_is_within(p, Path(d)) for d in PODMAN_MAC_SHARED):
        return ""
    if _is_within(p, Path("/Volumes")):
        return "Podman on a Mac can't see external drives or lab servers (/Volumes)"
    return "Podman on a Mac can't see folders outside your home folder"


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _fs_type(path: Path) -> str:
    best, fstype = "", ""
    try:
        parts = psutil.disk_partitions(all=True)
    except Exception:  # noqa: BLE001
        return ""
    for p in parts:
        mp = p.mountpoint
        if str(path).startswith(mp) and len(mp) > len(best):
            best, fstype = mp, p.fstype.lower()
    return fstype


def _is_runtime_socket(p: Path) -> bool:
    name = p.name
    return name in ("docker.sock", "podman.sock", "containerd.sock") or str(p) in (
        "/var/run",
        "/run",
        "/run/user",
    )


# --------------------------------------------------------------------------
def check_binds(
    binds: list[Bind],
    facts: HostFacts | None = None,
    runtime: RuntimeInfo | None = None,
    extra_blocked: list[str] | None = None,
    extra_sensitive: list[str] | None = None,
) -> BindReport:
    """Check each bind and return what the person needs to know.

    Parameters
    ----------
    binds : list of Bind
        Folders the person wants to share.
    facts : HostFacts, optional
        This computer; enables engine-specific checks (e.g. Docker Desktop file sharing).
    runtime : RuntimeInfo, optional
        The engine that will run the container.
    extra_blocked : list of str, optional
        Site-configured paths that may never be shared, nor any folder inside
        or above them.
    extra_sensitive : list of str, optional
        Site-configured paths treated like keys and passwords. Sharing one
        (or a folder inside it) is blocked read-write and needs confirmation
        read-only; sharing a folder that contains one needs confirmation.

    Returns
    -------
    BindReport
        Every finding, with ``blocked`` and ``needs_confirmation`` summarising
        whether the launch can go ahead.
    """
    rep = BindReport()
    home = _home()
    state = {paths.config_dir().resolve(), paths.state_dir().resolve(), paths.data_dir().resolve()}
    targets: dict[str, Bind] = {}
    blocked_extra = [Path(p).expanduser().resolve() for p in extra_blocked or []]
    sensitive_extra = [Path(p).expanduser().resolve() for p in extra_sensitive or []]

    def add(level, msg, fix="", b=None):
        rep.findings.append(Finding(level, msg, fix, b))

    for b in binds:
        raw = Path(b.host)
        try:
            p = raw.resolve(strict=True)
        except (FileNotFoundError, OSError):
            add(
                "block",
                "this folder doesn't exist (or a drive isn't connected)",
                "check the spelling, or reconnect the drive / network share",
                b,
            )
            continue
        rw = not b.read_only

        # --- container side -------------------------------------------------
        t = PurePosixPath(b.target)
        if not t.is_absolute() or ".." in t.parts:
            add(
                "block",
                f"'{b.target}' isn't a valid place inside the container",
                "use a path such as /data/myfolder",
                b,
            )
        elif str(t) in ("/", "/etc", "/usr", "/bin", "/lib", "/tmp", "/home", "/proc", "/dev"):
            add(
                "block",
                f"can't replace the container's own {t} folder",
                "choose a name such as /data/myfolder",
                b,
            )
        if b.target in targets:
            add(
                "block",
                f"two folders would appear at the same place ({b.target})",
                "give one of them a different name",
                b,
            )
        targets[b.target] = b
        if "," in str(p) or "\n" in str(p):
            add(
                "block",
                "the folder's path contains a comma, which container engines can't share",
                "rename the folder or a parent folder without commas",
                b,
            )

        # --- never allowed -------------------------------------------------
        if p == Path(p.anchor):
            add(
                "block",
                "this is a whole drive, which would expose everything on it",
                "share only the folder with your data",
                b,
            )
            continue
        if _is_runtime_socket(p):
            add(
                "block",
                "this would give the tool full control of the container engine "
                "(equivalent to administrator rights)",
                "",
                b,
            )
            continue
        hit = next(
            (d for d in _system_dirs() if _is_within(p, d.resolve() if d.exists() else d)), None
        )
        if hit and not _is_within(p, home):
            if rw:
                add(
                    "block",
                    f"this is a system folder ({hit}); changing it could break this computer",
                    "share it read-only, or copy what you need",
                    b,
                )
            else:
                add(
                    "confirm",
                    f"this is a system folder ({hit}); the tool could read system settings",
                    "share only what you need",
                    b,
                )
        if any(_is_within(p, d) or _is_within(d, p) for d in blocked_extra):
            add("block", "your administrator has blocked sharing this folder", "", b)
        if any(_is_within(p, s) for s in state) and rw:
            add("block", "this is biolaunch's own folder (settings, secrets)", "", b)

        # --- secrets ---------------------------------------------------------
        secrets_inside = [
            home / s
            for s in SECRET_NAMES
            if (home / s).exists() and (_is_within(home / s, p) or _is_within(p, home / s))
        ]
        secrets_inside += [s for s in sensitive_extra if _is_within(s, p) or _is_within(p, s)]
        if secrets_inside:
            names = ", ".join(
                sorted(
                    {
                        str(s.relative_to(home)) if _is_within(s, home) else str(s)
                        for s in secrets_inside
                    }
                )[:5]
            )
            inside_secret = any(_is_within(p, s) for s in secrets_inside)
            if inside_secret:
                add(
                    "block" if rw else "confirm",
                    "this folder holds passwords or keys; the tool doesn't need it",
                    "",
                    b,
                )
            else:
                add(
                    "confirm",
                    f"this folder contains private keys or passwords ({names}). "
                    f"A {'read-write' if rw else 'read-only'} share lets the tool "
                    f"{'read, change or delete' if rw else 'read'} them",
                    "share a sub-folder with just your data instead",
                    b,
                )
        elif p == home:
            add(
                "confirm" if rw else "warn",
                "this is your whole home folder"
                + (": the tool could change or delete any of your files" if rw else ""),
                "share only the folder with your data",
                b,
            )

        # --- access rights -------------------------------------------------
        if not os.access(p, os.R_OK):
            add(
                "block",
                "you don't have permission to read this folder",
                "ask the folder's owner or your IT team for access",
                b,
            )
        elif rw and not os.access(p, os.W_OK):
            add(
                "block",
                "you can't write to this folder, so the tool couldn't save results there",
                "share it read-only and choose a different work folder for results",
                b,
            )
        elif p.is_file():
            add("info", "this is a single file, not a folder", "", b)

        # --- where it lives ----------------------------------------------------
        low = str(p).lower()
        if any(m in low for m in CLOUD_MARKERS):
            if rw:
                add(
                    "warn",
                    "this folder is synced to the cloud: files the tool writes or "
                    "deletes are synced too, and large outputs can fill your cloud quota",
                    "write results to a local folder and copy them afterwards",
                    b,
                )
            else:
                add(
                    "info",
                    "cloud-synced folder: files kept 'online only' may not open",
                    "mark the folder 'Always keep on this device' first",
                    b,
                )
        fstype = _fs_type(p)
        if fstype in NETWORK_FS or low.startswith(("\\\\", "//")):
            add(
                "info",
                f"network drive ({fstype or 'SMB'}): reading big volumes will be slower",
                "for heavy work, copy the data to a local disk first",
                b,
            )
            if facts and facts.os == "windows":
                add(
                    "warn",
                    "mapped network drives are often invisible to the container engine",
                    "use the full \\\\server\\share path, or copy data locally",
                    b,
                )

        # --- engine-specific ---------------------------------------------------
        if facts and runtime and runtime.desktop_vm:
            if (
                facts.os == "darwin"
                and runtime.name == "docker"
                and not any(_is_within(p, Path(d)) for d in DOCKER_DESKTOP_MAC_SHARED)
            ):
                add(
                    "warn",
                    "Docker Desktop can't see this folder by default",
                    "Docker Desktop → Settings → Resources → File sharing → add it",
                    b,
                )
            if (
                facts.os == "darwin"
                and runtime.name == "podman"
                and (hidden := _hidden_from_podman_on_mac(p, home))
            ):
                add(
                    "warn",
                    hidden + " unless its virtual machine was set up to share them, so the tool "
                    "probably won't start",
                    "copy the data into your home folder and choose the copy",
                    b,
                )
        if facts and facts.selinux and b.role != "work":
            add(
                "info",
                "SELinux is on: biolaunch turns off SELinux labelling for this "
                "container rather than relabelling your files",
                "",
                b,
            )

    if sum(1 for b in binds if not b.read_only) > 1:
        add(
            "info",
            "more than one folder is read-write; consider making data folders "
            "read-only so the tool can't change your originals",
        )
    if not any(b.role == "work" for b in binds):
        add(
            "warn",
            "no work folder: the tool has nowhere to save results",
            "add a read-write work folder",
        )
    return rep

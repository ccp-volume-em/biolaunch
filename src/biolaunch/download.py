"""Download container images with progress the person can see.

A tool's container image is often several gigabytes. It is downloaded once, the
first time a tool (or a new version of it) is launched, and the engine keeps it
for later launches. Without a terminal, the engines' command lines print no byte
counts (Podman says only when each layer starts), so where it can, biolaunch pulls
through the engine's own API: Docker's, which Podman also offers, reports bytes
per layer. Otherwise the command line pulls the image, and only the total size,
read from the registry beforehand, and the time so far can be shown.
"""

from __future__ import annotations

import contextlib
import http.client
import json
import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .detect import hidden_window
from .paths import human_bytes

FIRST_TIME_NOTE = (
    "This happens only the first time you use this tool (or a new version of it): "
    "the container image is then kept on this computer, so next time it starts "
    "without downloading."
)

_LAYER_ID = re.compile(r"[0-9a-f]{12}")
_MANIFEST_TYPES = ", ".join(
    [
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    ]
)


class PullError(RuntimeError):
    """The engine's API couldn't download the image (the command line is tried next)."""


# ----------------------------------------------------------------------
# What to download: image references and their sizes in the registry


def split_ref(ref: str) -> tuple[str, str, str]:
    """Split an image reference into registry, repository and tag or digest.

    Parameters
    ----------
    ref : str
        e.g. ``quay.io/org/fiji:2.16``, ``napari@sha256:…`` or ``localhost:5000/x``.

    Returns
    -------
    tuple of str
        ``(registry, repository, tag_or_digest)``. Docker Hub names get their
        implied parts: ``python:3.12`` → ``("docker.io", "library/python", "3.12")``.
    """
    name, sep, digest = ref.partition("@")
    tag = digest if sep else "latest"
    if not sep:
        slash, colon = name.rfind("/"), name.rfind(":")
        if colon > slash:  # a colon before the last slash is a registry's port
            name, tag = name[:colon], name[colon + 1 :]
    first, _, rest = name.partition("/")
    if rest and ("." in first or ":" in first or first == "localhost"):
        registry, repo = first, rest
    else:
        registry, repo = "docker.io", name
    if registry == "docker.io" and "/" not in repo:
        repo = f"library/{repo}"
    return registry, repo, tag


def _registry_get(url: str, token: str | None, timeout: float) -> tuple[dict, dict]:
    headers = {"Accept": _MANIFEST_TYPES}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)  # noqa: S310 - https only, below
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
        return json.loads(r.read()), dict(r.headers)


def _anonymous_token(challenge: str, timeout: float) -> str | None:
    """A read-only token for public images, from a ``WWW-Authenticate: Bearer`` reply."""
    if not challenge.lower().startswith("bearer "):
        return None
    params = dict(re.findall(r'(\w+)="([^"]*)"', challenge))
    realm = params.pop("realm", "")
    if not realm.startswith("https://"):
        return None
    url = realm + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 - https checked
        data = json.loads(r.read())
    return data.get("token") or data.get("access_token")


def layer_sizes(ref: str, platform: str, timeout: float = 15) -> dict[str, int] | None:
    """The compressed size of each layer of ``ref``, as the registry reports it.

    Parameters
    ----------
    ref : str
        The image reference.
    platform : str
        e.g. ``linux/amd64``: which build to measure when the image has several.
    timeout : float
        Seconds to wait for each request.

    Returns
    -------
    dict or None
        Layer id (the first 12 hex digits of its digest, as the engines print it)
        → bytes. ``None`` if the registry can't be asked (no network, a private
        image, a ``localhost`` image), so callers carry on without a size.
    """
    registry, repo, tag = split_ref(ref)
    if registry.startswith("localhost") or registry.startswith("127."):
        return None
    host = "registry-1.docker.io" if registry == "docker.io" else registry
    token = None

    def get(reference: str) -> dict:
        nonlocal token
        url = f"https://{host}/v2/{repo}/manifests/{reference}"
        try:
            return _registry_get(url, token, timeout)[0]
        except urllib.error.HTTPError as e:
            if e.code != 401 or token:
                raise
            token = _anonymous_token(e.headers.get("WWW-Authenticate", ""), timeout)
            if not token:
                raise
            return _registry_get(url, token, timeout)[0]

    want_os, want_arch, *rest = (platform or "linux/amd64").split("/") + [""]
    want_variant = rest[0] if rest else ""
    try:
        manifest = get(tag)
        if "manifests" in manifest:  # one image per processor type: pick ours
            choices = [
                m
                for m in manifest["manifests"]
                if m.get("platform", {}).get("os") == want_os
                and m.get("platform", {}).get("architecture") == want_arch
            ]
            exact = [m for m in choices if m["platform"].get("variant", "") == want_variant]
            if not choices:
                return None
            manifest = get((exact or choices)[0]["digest"])
        layers = manifest.get("layers") or []
        sizes = {lay["digest"].split(":")[-1][:12]: int(lay["size"]) for lay in layers}
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        return None
    return sizes or None


# ----------------------------------------------------------------------
# Following a download


@dataclass
class Progress:
    """Bytes downloaded so far, from the engine's per-layer progress messages.

    Layers already on this computer (from another tool that shares them) aren't
    downloaded, so they count towards neither ``done`` nor ``total``.
    """

    sizes: dict[str, int] = field(default_factory=dict)  # from the registry, if known
    current: dict[str, int] = field(default_factory=dict)
    totals: dict[str, int] = field(default_factory=dict)  # from the engine's messages
    present: set[str] = field(default_factory=set)

    def feed(self, event: dict) -> None:
        """Take one message from the engine's pull stream.

        Raises [`PullError`][biolaunch.download.PullError] if the message is an error.
        """
        if event.get("error") or event.get("errorDetail"):
            raise PullError(str(event.get("error") or event["errorDetail"]))
        lid, status = str(event.get("id", "")), str(event.get("status", ""))
        if not _LAYER_ID.fullmatch(lid):  # e.g. the tag, in "Pulling from …"
            return
        if status == "Already exists":
            self.present.add(lid)
        elif status == "Downloading":
            detail = event.get("progressDetail") or {}
            if detail.get("total"):
                self.totals[lid] = int(detail["total"])
            self.current[lid] = int(detail.get("current") or 0)
        elif status in ("Verifying Checksum", "Download complete", "Extracting", "Pull complete"):
            size = self.sizes.get(lid) or self.totals.get(lid)
            if size:
                self.current[lid] = size
        else:
            self.current.setdefault(lid, 0)

    @property
    def done(self) -> int:
        """Bytes downloaded so far."""
        counted = self.sizes or self.current  # with sizes, the config blob isn't a layer
        return sum(v for k, v in self.current.items() if k in counted)

    @property
    def total(self) -> int | None:
        """Bytes to download in all, or ``None`` until the registry's sizes are known."""
        if not self.sizes:
            return None
        return sum(v for k, v in self.sizes.items() if k not in self.present) or None


class Reporter:
    """Tell the person about a download: in the session's status and on the command line.

    Parameters
    ----------
    title : str
        The tool's name, as people know it.
    save : callable
        ``save(message=…, download=…)``, e.g. ``Session.save``; the desktop app
        shows both.
    say : callable, optional
        Prints a line for the command line (and the session's log).
    clock : callable
        Seconds, for tests.
    """

    def __init__(
        self,
        title: str,
        save: Callable[..., None],
        say: Callable[[str], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.title, self._save, self._clock = title, save, clock
        self._say = say or (lambda _m: None)
        self.started = clock()
        self._last_save = -1e9
        self._last_said_pct = 0  # the first line comes at 10%
        self._last_said = self.started

    def start(self, total: int | None) -> None:
        """Say that a download is starting, how big it is, and that it happens once."""
        size = f" ({human_bytes(total)})" if total else ""
        self._say(f"downloading {self.title}'s container image{size}. {FIRST_TIME_NOTE}")
        self.update(0, total, force=True)

    def message(self, done: int | None, total: int | None) -> str:
        """The short status line, e.g. ``Downloading Fiji (first time only): 1.2 GB of …``."""
        head = f"Downloading {self.title} (first time only)"
        if done is not None and total:
            pct = min(100, int(100 * done / total))
            return f"{head}: {human_bytes(done)} of {human_bytes(total)} ({pct}%)…"
        if done is not None:  # bytes, but no total to compare them with
            return f"{head}: {human_bytes(done)} so far…"
        mins, secs = divmod(int(self._clock() - self.started), 60)
        so_far = f"{mins} min {secs:02d} s so far"
        return f"{head}, {human_bytes(total)}: {so_far}…" if total else f"{head}: {so_far}…"

    def update(self, done: int | None, total: int | None, force: bool = False) -> None:
        """Report progress; ``done`` is ``None`` when only the time is known.

        The status file is rewritten at most once a second, and the command line
        gets a line every 10% (or every minute when there is no percentage).
        """
        now = self._clock()
        if not force and now - self._last_save < 1:
            return
        self._last_save = now
        self._save(
            message=self.message(done, total),
            download={"done": done, "total": total},
        )
        if done is not None and total:
            pct = min(100, int(100 * done / total))
            if pct // 10 > self._last_said_pct // 10:
                self._last_said_pct = pct
                self._say(f"downloaded {human_bytes(done)} of {human_bytes(total)} ({pct}%)")
        elif now - self._last_said >= 60:
            self._last_said = now
            self._say(self.message(done, total))

    def finish(self) -> None:
        """Clear the progress once the image is on this computer."""
        secs = int(self._clock() - self.started)
        self._say(f"download finished in {secs // 60} min {secs % 60:02d} s; kept for next time")
        self._save(download={})


# ----------------------------------------------------------------------
# The engine's API


class _UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float):
        super().__init__("localhost", timeout=timeout)
        self._path = path

    def connect(self) -> None:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self.timeout)
        s.connect(self._path)
        self.sock = s


def _output(argv: list[str]) -> str:
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        out = subprocess.run(argv, capture_output=True, text=True, timeout=15, **hidden_window())
        if out.returncode == 0:
            return out.stdout.strip()
    return ""


def api_socket(runtime: str, exe: str, desktop_vm: bool) -> str | None:
    """The engine's API socket on this computer, if there is one we can use.

    Parameters
    ----------
    runtime : str
        ``docker`` or ``podman``.
    exe : str
        The engine's command.
    desktop_vm : bool
        The engine runs in a virtual machine (Podman machine): its socket is
        forwarded to this computer.

    Returns
    -------
    str or None
        A unix socket path. ``None`` for Apptainer, for Windows named pipes, and
        for a Linux Podman without its socket service; those use the command line.
    """
    if not hasattr(socket, "AF_UNIX") or runtime not in ("docker", "podman"):
        return None
    if runtime == "docker":
        host = os.environ.get("DOCKER_HOST") or _output(
            [exe, "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]
        )
    elif desktop_vm:
        host = _output(
            [exe, "machine", "inspect", "--format", "{{.ConnectionInfo.PodmanSocket.Path}}"]
        )
    else:
        host = _output([exe, "info", "--format", "{{.Host.RemoteSocket.Path}}"])
    path = host.removeprefix("unix://")
    if not path.startswith("/"):
        return None
    with contextlib.suppress(OSError):
        if Path(path).is_socket():
            return path
    return None


def api_pull(
    sock: str,
    ref: str,
    platform: str | None,
    on_event: Callable[[dict], None],
    timeout: float = 300,
) -> None:
    """Pull ``ref`` through the Docker-compatible API at ``sock``.

    Parameters
    ----------
    sock : str
        From [`api_socket`][biolaunch.download.api_socket].
    ref : str
        The image reference, with its tag or digest.
    platform : str or None
        e.g. ``linux/amd64``, to pull a build other than this computer's own.
    on_event : callable
        Gets each progress message (a dict) as it arrives.
    timeout : float
        Give up after this many seconds without a message.

    Raises
    ------
    PullError
        The API refused or failed. The caller then pulls with the command line,
        which also has the person's registry logins.
    """
    if "@" not in ref and ref.rfind(":") <= ref.rfind("/"):
        ref += ":latest"  # with no tag at all, the API would pull every tag
    query = {"fromImage": ref}
    if platform:
        query["platform"] = platform
    conn = _UnixHTTPConnection(sock, timeout)
    try:
        conn.request("POST", "/images/create?" + urllib.parse.urlencode(query))
        resp = conn.getresponse()
        if resp.status != 200:
            raise PullError(f"HTTP {resp.status}: {resp.read(500).decode(errors='replace')}")
        for raw in resp:
            line = raw.strip()
            if line:
                with contextlib.suppress(ValueError):
                    on_event(json.loads(line))
    except (OSError, http.client.HTTPException) as e:
        raise PullError(str(e)) from e
    finally:
        conn.close()


# ----------------------------------------------------------------------
# Putting it together


def run_with_ticks(
    argv: list[str],
    tick: Callable[[], None],
    env: dict[str, str] | None = None,
    interval: float = 1.0,
) -> None:
    """Run ``argv`` to completion, calling ``tick`` every ``interval`` seconds meanwhile.

    Its output goes to this process's own (the session's log).

    Raises
    ------
    subprocess.CalledProcessError
        It failed, as ``subprocess.run(check=True)`` would.
    """
    proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, env=env, **hidden_window())
    while True:
        try:
            rc = proc.wait(timeout=interval)
            break
        except subprocess.TimeoutExpired:
            tick()
    if rc != 0:
        raise subprocess.CalledProcessError(rc, argv)


def ensure_image(
    renderer,
    runtime: str,
    desktop_vm: bool,
    ref: str,
    platform: str,
    pull_platform: str | None,
    reporter: Reporter,
    say: Callable[[str], None] | None = None,
) -> bool:
    """Make sure ``ref`` is on this computer, downloading it with progress if not.

    Parameters
    ----------
    renderer : OCIRenderer
        The Docker or Podman command renderer.
    runtime : str
        ``docker`` or ``podman``.
    desktop_vm : bool
        The engine runs in a virtual machine.
    ref : str
        The image reference.
    platform : str
        The build that will run, e.g. ``linux/arm64``: whose size to look up.
    pull_platform : str or None
        Passed to the engine only when a build other than its own is wanted.
    reporter : Reporter
        Shows the progress.
    say : callable, optional
        Prints a line for the command line (and the session's log).

    Returns
    -------
    bool
        ``True`` if it was downloaded now, ``False`` if it was already here.
    """
    say = say or (lambda _m: None)
    have = subprocess.run(renderer.image_exists(ref), capture_output=True, **hidden_window())
    if have.returncode == 0:
        return False
    progress = Progress(sizes=layer_sizes(ref, platform) or {})
    reporter.start(progress.total)
    sock = api_socket(runtime, renderer.exe, desktop_vm)
    pulled = False
    if sock:

        def on_event(event: dict) -> None:
            progress.feed(event)
            reporter.update(progress.done, progress.total)

        try:
            api_pull(sock, ref, pull_platform, on_event)
            have = subprocess.run(
                renderer.image_exists(ref), capture_output=True, **hidden_window()
            )
            pulled = have.returncode == 0
        except PullError as e:
            say(f"the engine's API couldn't download it ({e}); using the command line instead")
    if not pulled:
        run_with_ticks(
            renderer.pull(ref, pull_platform),
            lambda: reporter.update(None, progress.total),
        )
    reporter.finish()
    return True

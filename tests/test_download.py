"""First-time image downloads: sizes, progress, messages, and the API/command-line choice.

Expected values are worked out by hand from small made-up layer sizes.
"""

import os
import shutil
import socket
import socketserver
import subprocess
import tempfile
import threading
import urllib.parse

import pytest
from helpers import LAPTOP_LINUX, MAC, host

from biolaunch import download as d

A, B, C = "a" * 12, "b" * 12, "c" * 12


@pytest.mark.parametrize(
    "ref,expected",
    [
        ("python:3.12-alpine", ("docker.io", "library/python", "3.12-alpine")),
        ("user/repo", ("docker.io", "user/repo", "latest")),
        ("quay.io/org/fiji:2.16", ("quay.io", "org/fiji", "2.16")),
        ("localhost:5000/x", ("localhost:5000", "x", "latest")),
        ("ghcr.io/a/b@sha256:abc", ("ghcr.io", "a/b", "sha256:abc")),
    ],
)
def test_image_references_split_into_registry_repository_and_tag(ref, expected):
    assert d.split_ref(ref) == expected


def test_progress_counts_only_what_is_downloaded():
    # Three layers of 100, 300 and 600 bytes; the 600-byte one is already here
    # (shared with another tool), so there are 400 bytes to download.
    p = d.Progress(sizes={A: 100, B: 300, C: 600})
    for event in [
        {"status": "Pulling from library/python", "id": "3.12"},  # not a layer
        {"status": "Already exists", "id": C},
        {"status": "Downloading", "id": A, "progressDetail": {"current": 40, "total": 100}},
        {"status": "Downloading", "id": B, "progressDetail": {"current": 150, "total": 300}},
        {"status": "Download complete", "id": "d" * 12},  # the config file, not a layer
    ]:
        p.feed(event)
    assert (p.done, p.total) == (190, 400)  # 40 + 150 of 100 + 300
    p.feed({"status": "Download complete", "id": A})
    assert p.done == 250  # 100 + 150


def test_without_registry_sizes_there_is_no_total():
    p = d.Progress()
    p.feed({"status": "Downloading", "id": A, "progressDetail": {"current": 40, "total": 100}})
    assert (p.done, p.total) == (40, None)


def test_an_error_in_the_stream_stops_the_download():
    with pytest.raises(d.PullError, match="denied"):
        d.Progress().feed({"error": "denied: requested access to the resource is denied"})


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def reporter():
    saves, said, clock = [], [], Clock()
    r = d.Reporter("Fiji", lambda **kw: saves.append(kw), said.append, clock)
    return r, saves, said, clock


def test_status_message_says_how_much_and_that_it_is_once():
    r, *_ = reporter()
    # 1.2 GB of 2.3 GB = 52.2%, shown as 52%
    assert r.message(1_200_000_000, 2_300_000_000) == (
        "Downloading Fiji (first time only): 1.2 GB of 2.3 GB (52%)…"
    )
    assert r.message(1_200_000_000, None) == "Downloading Fiji (first time only): 1.2 GB so far…"


def test_without_byte_counts_the_message_shows_the_size_and_the_time():
    r, _, _, clock = reporter()
    clock.t += 125  # 2 min 5 s
    assert r.message(None, 2_300_000_000) == (
        "Downloading Fiji (first time only), 2.3 GB: 2 min 05 s so far…"
    )
    assert r.message(None, None) == "Downloading Fiji (first time only): 2 min 05 s so far…"


def test_start_explains_that_the_image_is_kept():
    r, saves, said, _ = reporter()
    r.start(2_300_000_000)
    assert "(2.3 GB)" in said[0] and d.FIRST_TIME_NOTE in said[0]
    assert saves[0]["download"] == {"done": 0, "total": 2_300_000_000}


def test_status_is_saved_at_most_once_a_second_and_printed_every_ten_percent():
    r, saves, said, clock = reporter()
    total = 1000
    for done in (50, 120, 150, 310):  # 5%, 12%, 15%, 31%
        clock.t += 2
        r.update(done, total)
    r.update(320, total)  # same second as the last: not saved
    assert [s["download"]["done"] for s in saves] == [50, 120, 150, 310]
    assert said == ["downloaded 120 B of 1 kB (12%)", "downloaded 310 B of 1 kB (31%)"]
    r.finish()
    assert saves[-1] == {"download": {}}  # the app hides the bar


class FakeRenderer:
    exe = "podman"

    def image_exists(self, ref):
        return ["podman", "image", "exists", ref]

    def pull(self, ref, platform=None):
        return ["podman", "pull", *(["--platform", platform] if platform else []), ref]


@pytest.fixture
def engine(monkeypatch):
    """A pretend engine: says whether the image is here, records any pull."""
    state = {"present": False, "pulled": [], "api": None}

    def run(argv, **kw):
        return subprocess.CompletedProcess(argv, 0 if state["present"] else 1)

    def cli_pull(argv, tick, env=None, interval=1.0):
        tick()
        state["pulled"].append(argv)
        state["present"] = True

    monkeypatch.setattr(d.subprocess, "run", run)
    monkeypatch.setattr(d, "run_with_ticks", cli_pull)
    monkeypatch.setattr(d, "layer_sizes", lambda ref, platform: {A: 100, B: 300})
    monkeypatch.setattr(d, "api_socket", lambda *a: state["api"])
    return state


def ensure(state):
    r, saves, said, _ = reporter()
    got = d.ensure_image(
        FakeRenderer(), "podman", True, "quay.io/x/fiji:1", "linux/amd64", None, r, said.append
    )
    return got, saves, said


def test_an_image_already_here_is_not_downloaded(engine):
    engine["present"] = True
    assert ensure(engine) == (False, [], [])
    assert engine["pulled"] == []


def test_without_an_api_the_command_line_downloads_it(engine):
    got, saves, _ = ensure(engine)
    assert got is True
    assert engine["pulled"] == [["podman", "pull", "quay.io/x/fiji:1"]]
    assert saves[0]["download"] == {"done": 0, "total": 400}
    assert saves[-1] == {"download": {}}


def test_the_api_reports_bytes(engine, monkeypatch):
    engine["api"] = "/run/engine.sock"

    def api_pull(sock, ref, platform, on_event, timeout=300):
        on_event({"status": "Downloading", "id": A, "progressDetail": {"current": 100}})
        engine["present"] = True

    monkeypatch.setattr(d, "api_pull", api_pull)
    got, saves, _ = ensure(engine)
    assert got is True and engine["pulled"] == []
    # first save at the start; the progress one is less than a second later (throttled)
    assert saves[0]["download"] == {"done": 0, "total": 400}


def test_if_the_api_fails_the_command_line_takes_over(engine, monkeypatch):
    engine["api"] = "/run/engine.sock"

    def api_pull(*a, **kw):
        raise d.PullError("HTTP 403: denied")

    monkeypatch.setattr(d, "api_pull", api_pull)
    got, _, said = ensure(engine)
    assert got is True and engine["pulled"]
    assert any("using the command line instead" in s for s in said)


@pytest.mark.skipif(not hasattr(socket, "AF_UNIX"), reason="no unix sockets")
def test_api_pull_reads_the_engines_stream():
    """A pretend engine API on a unix socket, answering like Podman does."""
    # Unix socket paths are limited to ~100 characters, and a test's own temporary
    # folder on macOS is longer than that, so this is directly in /tmp.
    short = tempfile.mkdtemp(prefix="bl", dir="/tmp")
    sock = os.path.join(short, "e.sock")
    seen = {}
    body = (
        b'{"status":"Pulling fs layer","progressDetail":{},"id":"aaaaaaaaaaaa"}\n'
        b'{"status":"Downloading","progressDetail":{"current":40,"total":100},'
        b'"id":"aaaaaaaaaaaa"}\n'
        b'{"status":"Download complete","progressDetail":{},"id":"aaaaaaaaaaaa"}\n'
    )

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            seen["request"] = self.rfile.readline().decode()
            while self.rfile.readline().strip():
                pass
            self.wfile.write(b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n" + body)

    server = socketserver.UnixStreamServer(sock, Handler)
    threading.Thread(target=server.handle_request, daemon=True).start()
    events = []
    try:
        d.api_pull(sock, "python", "linux/arm64", events.append, timeout=10)
    finally:
        server.server_close()
        shutil.rmtree(short, ignore_errors=True)
    assert [e["status"] for e in events] == ["Pulling fs layer", "Downloading", "Download complete"]
    method, target, _ = seen["request"].split()
    query = urllib.parse.parse_qs(urllib.parse.urlparse(target).query)
    assert method == "POST"
    # no tag means "latest": without it, the API would pull every tag
    assert query == {"fromImage": ["python:latest"], "platform": ["linux/arm64"]}


def test_registry_sizes_come_from_this_computers_build(monkeypatch):
    index = {
        "manifests": [
            {"digest": "sha256:amd", "platform": {"os": "linux", "architecture": "amd64"}},
            {
                "digest": "sha256:arm",
                "platform": {"os": "linux", "architecture": "arm64", "variant": "v8"},
            },
        ]
    }
    manifests = {
        "1.0": index,
        "sha256:arm": {"layers": [{"digest": f"sha256:{A}ffff", "size": 7}]},
    }
    asked = []

    def get(url, token, timeout):
        asked.append(url)
        return manifests[url.rsplit("/", 1)[-1]], {}

    monkeypatch.setattr(d, "_registry_get", get)
    assert d.layer_sizes("quay.io/org/tool:1.0", "linux/arm64") == {A: 7}
    assert asked[0] == "https://quay.io/v2/org/tool/manifests/1.0"


def test_no_size_for_local_images_or_missing_builds(monkeypatch):
    assert d.layer_sizes("localhost/biolaunch-display:1", "linux/amd64") is None
    monkeypatch.setattr(d, "_registry_get", lambda *a: ({"manifests": []}, {}))
    assert d.layer_sizes("quay.io/org/tool:1", "linux/arm64") is None


def test_apptainer_has_no_api():
    assert d.api_socket("apptainer", "apptainer", False) is None


# ----------------------------------------------------------------------
# The launch plan


@pytest.mark.parametrize("facts", [LAPTOP_LINUX, MAC])
def test_docker_and_podman_plans_check_the_image_first(facts, tmp_path):
    from test_planner import make

    plan, *_ = make(facts, "xpra-html5", tmp_path)
    prepares = [s.describe for s in plan.steps if s.kind == "prepare"]
    assert "check the container image is on this computer" in prepares
    first_start = next(i for i, s in enumerate(plan.steps) if s.kind in ("start", "app"))
    check = next(
        i for i, s in enumerate(plan.steps) if s.describe.startswith("check the container")
    )
    assert check < first_start


def test_session_status_keeps_the_download_progress(tmp_path):
    from biolaunch.session import Session

    s = Session.create("fiji", "xpra-html5", "podman", "ana", "ws1")
    s.save(download={"done": 5, "total": 10})
    assert Session.load(s.id).download == {"done": 5, "total": 10}


def test_the_app_shows_a_bar_and_the_note_while_downloading(monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    from biolaunch.gui import app as gui
    from biolaunch.session import Session

    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setattr(gui, "_detect_host", lambda: host())
    w = gui.MainWindow()
    try:
        s = Session.create("fiji", "xpra-html5", "podman", "ana", "ws1")
        s.save(message="Downloading Fiji (first time only): …", download={"done": 1, "total": 4})
        w.refresh_sessions()
        w.sessions_table.clearSelection()
        w._update_session_buttons()
        assert not w.download_bar.isHidden()
        assert w.download_bar.value() == 25  # 1 of 4
        assert d.FIRST_TIME_NOTE in w.session_msg.text()
        s.save(download={})
        w.refresh_sessions()
        w._update_session_buttons()
        assert w.download_bar.isHidden()
    finally:
        w.quitting = True
        w.timer.stop()
        w.close()

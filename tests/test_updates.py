"""Saying that a new version is out.

Nothing here uses the network: a stand-in answers for GitHub.
"""

import os
import sys
import threading
import time
import urllib.error

import pytest

from biolaunch import updates
from biolaunch.catalog import Settings

RELEASES = "https://github.com/ccp-volume-em/biolaunch/releases"


class GitHub:
    """Answers for github.com: which release is latest, and which files are missing."""

    def __init__(self, latest):
        self.latest, self.missing, self.offline, self.asked = latest, False, False, []

    def __call__(self, url, timeout):
        self.asked.append(url)
        if self.offline:
            raise urllib.error.URLError("no route to host")
        if url.endswith("/latest"):
            return f"{RELEASES}/tag/{self.latest}" if self.latest else RELEASES
        if self.missing:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        return url


@pytest.fixture
def github(monkeypatch):
    """This computer has 0.7.1 from the Mac installer, and 0.8.0 is out."""
    gh = GitHub("v0.8.0")
    monkeypatch.setattr(updates, "_head", gh)
    monkeypatch.setattr(updates, "__version__", "0.7.1")
    monkeypatch.setattr(updates, "install_kind", lambda: "macos")
    monkeypatch.setattr(updates.detect, "_arch", lambda: "arm64")
    return gh


@pytest.fixture
def clock(monkeypatch):
    now = [1_800_000_000.0]
    monkeypatch.setattr(updates.time, "time", lambda: now[0])
    return now


@pytest.mark.parametrize(
    ("version", "than", "newer"),
    [
        ("0.8.0", "0.7.1", True),
        ("0.10.0", "0.9.9", True),  # numbers, not text: "10" sorts before "9"
        ("1.0.0", "0.99.99", True),
        ("0.7.1", "0.7.1", False),
        ("0.7.0", "0.7.1", False),
        ("0.8.0rc1", "0.7.1", False),
        ("0.8.0", "0.8.0.dev3", False),
    ],
)
def test_which_version_is_newer(version, than, newer):
    assert updates.is_newer(version, than) is newer


def test_a_new_version_links_to_this_computers_installer(github):
    found = updates.daily_look()
    assert found.version == "0.8.0"
    assert found.download == f"{RELEASES}/download/v0.8.0/biolaunch-0.8.0-macos-arm64.dmg"
    assert found.notes == f"{RELEASES}/tag/v0.8.0"


def test_the_one_line_installer_is_sent_to_the_guide(github, monkeypatch):
    monkeypatch.setattr(updates, "install_kind", lambda: "uv")
    assert updates.daily_look() == updates.Update("0.8.0", None)


@pytest.mark.parametrize("latest", ["v0.7.1", "v0.7.0", "nightly", None])
def test_nothing_to_say_without_a_newer_release(github, latest):
    github.latest = latest
    assert updates.daily_look() is None


def test_github_is_asked_once_a_day(github, clock):
    assert updates.daily_look().version == "0.8.0"
    asked = len(github.asked)
    clock[0] += 23 * 3600
    assert updates.daily_look().version == "0.8.0"  # remembered
    assert len(github.asked) == asked
    clock[0] += 2 * 3600
    github.latest = "v0.9.0"
    assert updates.daily_look().version == "0.9.0"


def test_a_release_without_its_installers_yet_waits(github, clock):
    github.missing = True
    assert updates.daily_look() is None
    github.missing = False
    clock[0] += 3600  # the next look, without waiting a day
    assert updates.daily_look().version == "0.8.0"


def test_a_hidden_version_stays_hidden_until_the_next_one(github, clock):
    updates.daily_look()
    updates.hide("0.8.0")
    assert updates.daily_look() is None
    assert updates.look_now().version == "0.8.0"  # asked for from the Help menu
    clock[0] += 25 * 3600
    github.latest = "v0.8.1"
    assert updates.daily_look().version == "0.8.1"


@pytest.mark.parametrize("kind", ["shared", "other"])
def test_copies_the_person_cant_update_never_ask(github, monkeypatch, kind):
    monkeypatch.setattr(updates, "install_kind", lambda: kind)
    assert updates.daily_look() is None
    assert github.asked == []


def test_the_setting_turns_it_off(github):
    assert Settings().check_for_updates is True
    assert updates.daily_look(enabled=False) is None
    assert github.asked == []


@pytest.mark.parametrize("text", ["not json", "[]", '{"checked": "yesterday", "latest": 8}'])
def test_a_damaged_notes_file_is_ignored(github, text):
    f = updates._notes_file()
    f.parent.mkdir(parents=True)
    f.write_text(text)
    assert updates.daily_look().version == "0.8.0"


@pytest.mark.parametrize(
    ("platform", "frozen", "env", "kind"),
    [
        ("win32", True, {}, "windows"),
        ("darwin", True, {}, "macos"),
        ("linux", True, {"APPIMAGE": "/home/ana/biolaunch.AppImage"}, "appimage"),
        ("linux", True, {}, "other"),
        ("linux", False, {}, "other"),
        ("linux", False, {"BIOLAUNCH_SITE_DIR": "/srv/biolaunch/site"}, "shared"),
    ],
)
def test_how_this_copy_was_installed(monkeypatch, tmp_path, platform, frozen, env, kind):
    monkeypatch.delenv("BIOLAUNCH_SITE_DIR")
    monkeypatch.delenv("APPIMAGE", raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(sys, "frozen", frozen, raising=False)
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    assert updates.install_kind() == kind


def test_the_one_line_installers_copy_is_recognised(monkeypatch, tmp_path):
    monkeypatch.delenv("BIOLAUNCH_SITE_DIR")
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    (tmp_path / "uv-receipt.toml").write_text("")
    assert updates.install_kind() == "uv"


def test_hiding_a_version_during_a_check_is_not_forgotten(monkeypatch):
    read = updates._remembered

    def slow_read():
        notes = read()
        time.sleep(0.1)  # long enough for the other one to get in between
        return notes

    monkeypatch.setattr(updates, "_remembered", slow_read)
    check = threading.Thread(target=updates._remember, kwargs={"latest": "0.8.0"})
    check.start()
    updates.hide("0.8.0")
    check.join()
    assert read() == {"latest": "0.8.0", "hidden": "0.8.0"}


# ---- the desktop app --------------------------------------------------------------


@pytest.fixture
def window(github, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from helpers import host

    from biolaunch.gui import app as gui

    qapp = widgets.QApplication.instance() or widgets.QApplication([])
    monkeypatch.setattr(gui, "_detect_host", lambda: host())

    def now(fn, on_done, on_error=None):  # no threads: the answer is there at once
        try:
            result = fn()
        except Exception as e:  # noqa: BLE001 - handed on, as run_async does
            if on_error:
                on_error(e)
            return
        on_done(result)

    windows = []

    def make():
        # Nothing in the background while it opens: that could outlast the test.
        monkeypatch.setattr(gui, "run_async", lambda *a, **k: None)
        w = gui.MainWindow()
        monkeypatch.setattr(gui, "run_async", now)
        windows.append(w)
        w.look_for_update()
        return w

    yield make
    for w in windows:
        w.quitting = True
        w.timer.stop()
        w.update_timer.stop()
        w.close()
    qapp.processEvents()


def test_the_window_announces_it_and_hide_is_remembered(window, monkeypatch):
    from biolaunch.gui import update_notice

    opened = []
    monkeypatch.setattr(update_notice.webbrowser, "open", opened.append)
    w = window()
    assert not w.update_notice.isHidden()
    assert "0.8.0 is available" in w.update_notice.label.text()
    w.update_notice.get.click()
    w.update_notice.whats_new.click()
    assert opened == [
        f"{RELEASES}/download/v0.8.0/biolaunch-0.8.0-macos-arm64.dmg",
        f"{RELEASES}/tag/v0.8.0",
    ]
    w.update_notice.hide_btn.click()
    assert w.update_notice.isHidden()
    w.look_for_update()
    assert w.update_notice.isHidden()


def test_offline_is_silent_unless_the_person_asked(window, github, monkeypatch):
    from biolaunch.gui import app as gui

    said = []
    monkeypatch.setattr(gui, "error_box", lambda _p, _t, text, *_: said.append(text))
    github.offline = True
    w = window()
    assert w.update_notice.isHidden() and said == []
    w.check_for_updates()
    assert len(said) == 1 and "internet connection" in said[0]

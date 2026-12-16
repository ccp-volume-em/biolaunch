"""Helping people install a container engine: finding one, and offering Podman Desktop."""

from pathlib import Path

import pytest

from biolaunch import doctor


def _which(*found):
    return lambda name: f"/x/{name}" if name in found else None


def _no_app(_path):
    return False


@pytest.mark.parametrize(
    ("osn", "found", "command"),
    [
        ("windows", ["winget"], ["winget", "install", "--id", "RedHat.Podman-Desktop", "--exact"]),
        ("windows", [], []),
        ("darwin", ["brew"], ["brew", "install", "--cask", "podman-desktop"]),
        ("darwin", [], []),
    ],
)
def test_podman_desktop_is_offered_with_the_package_manager_when_there_is_one(osn, found, command):
    inst = doctor.engine_install(osn, which=_which(*found), exists=_no_app)
    assert inst.engine == "Podman Desktop"
    assert inst.command == command
    assert inst.url == "https://podman-desktop.io/downloads"
    assert not inst.installed


def test_windows_install_explains_wsl_needs_admin_once():
    inst = doctor.engine_install("windows", which=_which("winget"), exists=_no_app)
    assert "WSL 2" in inst.after and "administrator" in inst.after


def test_linux_gets_no_one_click_install():
    # Installing Podman on Linux needs administrator rights: the Setup check text says
    # what to ask IT for instead.
    assert doctor.engine_install("linux", which=_which("apt", "dnf")) is None


def test_installed_but_unset_podman_desktop_is_not_installed_again():
    inst = doctor.engine_install("darwin", which=_which("brew"), exists=lambda p: True)
    assert inst.installed and inst.command == []
    assert "set-up" in inst.after


def test_podman_desktop_app_default_places(monkeypatch):
    assert doctor.podman_desktop_app("darwin") == Path("/Applications/Podman Desktop.app")
    monkeypatch.setenv("LOCALAPPDATA", r"C:\Users\ana\AppData\Local")
    assert doctor.podman_desktop_app("windows") == Path(
        r"C:\Users\ana\AppData\Local", "Programs", "Podman Desktop", "Podman Desktop.exe"
    )
    assert doctor.podman_desktop_app("linux") is None


def test_install_runs_in_a_terminal_window_the_person_can_see():
    cmd = ["brew", "install", "--cask", "podman-desktop"]
    mac = doctor.terminal_argv("darwin", cmd, which=_which("brew"))
    assert mac[0] == "osascript"
    assert 'do script "/x/brew install --cask podman-desktop"' in mac[2]

    cmd = ["winget", "install", "--id", "RedHat.Podman-Desktop", "--exact"]
    win = doctor.terminal_argv("windows", cmd, which=_which("winget"))
    # `start` opens a new console; `cmd /k` keeps it open to read the result.
    assert win[:3] == ["cmd", "/c", "start"]
    assert win[win.index("/k") + 1 :] == ["/x/winget", *cmd[1:]]

    with pytest.raises(ValueError):
        doctor.terminal_argv("linux", cmd)

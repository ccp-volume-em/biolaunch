"""Helping people install a container engine: finding one, and offering Podman Desktop."""

from pathlib import Path

import pytest
from helpers import host, rt

from biolaunch import detect, doctor
from biolaunch.catalog import Settings
from biolaunch.decide import choose_runtime
from biolaunch.detect import RuntimeInfo, intel_app_on_apple_silicon
from biolaunch.engine import EngineAction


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


def test_intel_macs_are_offered_docker_desktop_and_told_about_the_licence():
    inst = doctor.engine_install("darwin", which=_which("brew"), exists=_no_app, intel_mac=True)
    assert inst.engine == "Docker Desktop"
    assert inst.command == ["brew", "install", "--cask", "docker-desktop"]
    assert inst.url == "https://docs.docker.com/desktop/setup/install/mac-install/"
    assert "licence" in inst.why


def test_an_installed_docker_desktop_is_not_installed_again():
    inst = doctor.engine_install(
        "darwin",
        which=_which("brew"),
        exists=lambda p: p == Path("/Applications/Docker.app"),
        intel_mac=True,
    )
    assert inst.installed and inst.command == []


@pytest.mark.parametrize("installed", [True, False])
def test_mac_podman_steps_leave_the_machine_to_biolaunch(installed):
    # A machine made by Podman Desktop may lack Rosetta, and then napari crashes.
    inst = doctor.engine_install("darwin", which=_which(), exists=lambda p: installed)
    assert "skip that" in inst.after and "biolaunch creates one" in inst.after
    assert "skip creating a Podman machine" in doctor.install_hint("darwin")


def _checks(monkeypatch, **kw):
    monkeypatch.setattr(doctor.engine, "plan_start", lambda rt: EngineAction(True, "start it"))
    return doctor.run_checks(host(os="darwin", **kw), Settings(), network=False)


@pytest.mark.parametrize(("cpu", "engine"), [("x86_64", "Docker"), ("arm64", "Podman")])
def test_setup_check_and_it_request_name_the_right_engine(monkeypatch, cpu, engine):
    first = _checks(monkeypatch, arch=cpu)[0]
    assert first.status == "fail"
    assert first.fix.startswith(f"Install {engine} Desktop")
    assert f"install {engine} Desktop" in first.it_request


@pytest.mark.parametrize(
    ("cpu", "version", "status"),
    [
        ("x86_64", "6.0.0", "fail"),  # the first version without Intel Mac support
        ("x86_64", "5.8.1", "info"),  # still works: biolaunch starts it
        ("arm64", "6.2.0", "info"),
    ],
)
def test_podman_6_on_an_intel_mac_is_reported(monkeypatch, cpu, version, status):
    podman = RuntimeInfo("podman", "podman", version, usable=False, desktop_vm=True)
    checks = _checks(monkeypatch, arch=cpu, runtimes={"podman": podman})
    assert next(c for c in checks if c.name == "Podman engine").status == status


@pytest.mark.parametrize(
    ("cpu", "podman_running", "chosen"),
    [
        ("x86_64", False, "docker"),
        ("x86_64", True, "podman"),  # a running engine always comes first
        ("arm64", False, "podman"),
    ],
)
def test_intel_macs_start_docker_rather_than_podman(cpu, podman_running, chosen):
    facts = host(
        os="darwin",
        arch=cpu,
        runtimes={
            "podman": rt("podman", desktop_vm=True, usable=podman_running),
            "docker": rt("docker", desktop_vm=True, usable=False),
        },
    )
    assert choose_runtime(facts, Settings()) == chosen


@pytest.mark.parametrize(
    ("sysctl", "cpu"),
    [("1", "arm64"), (None, "x86_64")],  # an Intel Mac has no such setting
)
def test_the_intel_app_on_apple_silicon_knows_the_real_processor(monkeypatch, sysctl, cpu):
    monkeypatch.setattr(detect.sys, "platform", "darwin")
    monkeypatch.setattr(detect.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(detect, "intel_app_on_apple_silicon", lambda: sysctl == "1")
    assert detect._arch() == cpu
    assert intel_app_on_apple_silicon(probe=lambda _: sysctl) is (sysctl == "1")

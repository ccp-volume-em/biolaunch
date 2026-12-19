"""Creating the Podman machine with Rosetta on Apple Silicon, without a real engine.

The fake Podman behaves like Podman 6.2: a new machine gets Rosetta only if the
configuration says ``rosetta = true`` (checked on a real Mac with throwaway machines).
"""

import os

from test_engine_memory import FakePodman, machine

from biolaunch import engine


def test_new_machine_on_apple_silicon_gets_rosetta(monkeypatch, tmp_path):
    # libkrun, Podman's other macOS provider, can only emulate with QEMU.
    fake = FakePodman(monkeypatch, machines=[], laptop_gb=16, cpu="arm64", state=tmp_path)
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [
        ["podman", "machine", "init", "--now", "--memory", "12288", "--provider", "applehv"]
    ]
    assert fake.rosetta is True


def test_persons_own_podman_settings_are_left_alone(monkeypatch, tmp_path):
    FakePodman(monkeypatch, machines=[], laptop_gb=16, cpu="arm64", state=tmp_path)
    engine.ensure_running("podman", progress=lambda m: None)
    assert "CONTAINERS_CONF_OVERRIDE" not in os.environ  # only for the init command


def test_new_machine_on_an_intel_mac_needs_no_emulation(monkeypatch, tmp_path):
    fake = FakePodman(monkeypatch, machines=[], laptop_gb=16, cpu="x86_64", state=tmp_path)
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [["podman", "machine", "init", "--now", "--memory", "12288"]]


def test_existing_machine_is_never_recreated(monkeypatch, tmp_path):
    # Recreating a machine deletes every image in it, so only new machines change.
    fake = FakePodman(monkeypatch, machines=[machine(12)], cpu="arm64", state=tmp_path)
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [["podman", "machine", "start"]]


def test_user_is_told_when_the_new_machine_has_no_rosetta(monkeypatch, tmp_path):
    # Someone's own override file is used instead of biolaunch's, and doesn't
    # turn Rosetta on.
    FakePodman(monkeypatch, machines=[], laptop_gb=16, cpu="arm64", state=tmp_path)
    own = tmp_path / "mine.conf"
    own.write_text("[engine]\n")
    monkeypatch.setenv("CONTAINERS_CONF_OVERRIDE", str(own))
    said: list[str] = []
    engine.ensure_running("podman", progress=said.append)
    assert any("without Rosetta" in m for m in said)


def test_no_warning_when_rosetta_is_on(monkeypatch, tmp_path):
    FakePodman(monkeypatch, machines=[], laptop_gb=16, cpu="arm64", state=tmp_path)
    said: list[str] = []
    engine.ensure_running("podman", progress=said.append)
    assert not any("without Rosetta" in m for m in said)

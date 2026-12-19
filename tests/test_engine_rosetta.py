"""Creating the Podman machine with Rosetta on Apple Silicon, without a real engine."""

from test_engine_memory import FakePodman, machine

from biolaunch import engine


def test_new_machine_on_apple_silicon_uses_the_provider_with_rosetta(monkeypatch):
    # libkrun, Podman's other macOS provider, can only emulate with QEMU.
    fake = FakePodman(monkeypatch, machines=[], laptop_gb=16, cpu="arm64")
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [
        ["podman", "machine", "init", "--now", "--memory", "12288", "--provider", "applehv"]
    ]


def test_new_machine_on_an_intel_mac_needs_no_emulation(monkeypatch):
    fake = FakePodman(monkeypatch, machines=[], laptop_gb=16, cpu="x86_64")
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [["podman", "machine", "init", "--now", "--memory", "12288"]]


def test_existing_machine_is_never_recreated(monkeypatch):
    # Recreating a machine deletes every image in it, so only new machines change.
    fake = FakePodman(monkeypatch, machines=[machine(12)], laptop_gb=16, cpu="arm64")
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [["podman", "machine", "start"]]


def test_user_is_told_when_the_new_machine_has_no_rosetta(monkeypatch):
    # e.g. Rosetta turned off in Podman Desktop's preferences.
    FakePodman(monkeypatch, machines=[], laptop_gb=16, cpu="arm64", rosetta=False)
    said: list[str] = []
    engine.ensure_running("podman", progress=said.append)
    assert any("without Rosetta" in m for m in said)


def test_no_warning_when_rosetta_is_on(monkeypatch):
    FakePodman(monkeypatch, machines=[], laptop_gb=16, cpu="arm64", rosetta=True)
    said: list[str] = []
    engine.ensure_running("podman", progress=said.append)
    assert not any("without Rosetta" in m for m in said)

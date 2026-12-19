"""Sizing the Podman machine's memory on macOS, without a real engine."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from biolaunch import engine
from biolaunch.detect import RuntimeInfo

GIB = 1024**3


@pytest.mark.parametrize(
    "laptop_gb,machine_mib",
    [
        (8, 4 * 1024),  # 8 GB laptop: keep 4 GB for macOS, machine gets 4 GB
        (16, 12 * 1024),  # 16 GB: keep 4, machine gets 12
        (18, 12 * 1024),  # just over 16 GB keeps 6: 18 - 6 = 12
        (32, 26 * 1024),  # 32 - 6 = 26
        (64, 58 * 1024),  # 64 - 6 = 58
        (4, 2 * 1024),  # never below Podman's own default of 2 GB
    ],
)
def test_machine_leaves_4_gb_up_to_16_gb_and_6_gb_above(laptop_gb, machine_mib):
    assert engine.suggested_machine_memory_mib(laptop_gb * GIB) == machine_mib


class FakePodman:
    """Records the podman commands biolaunch runs; starts "working" once started.

    Like Podman 6.2, a machine it creates has Rosetta only if the configuration
    ``init`` ran with says ``rosetta = true``: here, an override file named by
    ``CONTAINERS_CONF_OVERRIDE`` (the person's own ``containers.conf`` is taken to
    say nothing about Rosetta).
    """

    def __init__(self, monkeypatch, machines, osn="darwin", laptop_gb=16, cpu="x86_64", state=None):
        self.machines = machines
        self.commands: list[list[str]] = []
        self.started = False
        self.rosetta = False
        monkeypatch.delenv("CONTAINERS_CONF_OVERRIDE", raising=False)
        if state is not None:
            monkeypatch.setattr(engine.paths, "state_dir", lambda: state)
        monkeypatch.setattr(engine, "_os", lambda: osn)
        monkeypatch.setattr(engine.platform, "machine", lambda: cpu)
        monkeypatch.setattr(engine, "run_probe", self.probe)
        monkeypatch.setattr(engine, "_podman_machines", lambda: self.machines)
        monkeypatch.setattr(engine, "_run", self.run)
        monkeypatch.setattr(engine, "detect_runtimes", self.detect)
        monkeypatch.setattr(engine.time, "sleep", lambda s: None)
        monkeypatch.setattr(
            engine.psutil, "virtual_memory", lambda: SimpleNamespace(total=laptop_gb * GIB)
        )

    def run(self, argv, progress, timeout=900, env=None):
        self.commands.append(argv)
        if argv[2] == "init" and env and env.get("CONTAINERS_CONF_OVERRIDE"):
            conf = Path(env["CONTAINERS_CONF_OVERRIDE"]).read_text()
            self.rosetta = "[machine]" in conf and "rosetta = true" in conf
        if argv[2] in ("init", "start"):
            self.started = True

    def probe(self, argv, *args, **kwargs):
        return json.dumps([{"Name": "podman-machine-default", "Rosetta": self.rosetta}])

    def detect(self, osn):
        return {"podman": RuntimeInfo("podman", "/opt/podman/bin/podman", usable=self.started)}


def machine(gib, running=False, default=True):
    return {
        "Name": "podman-machine-default",
        "Default": default,
        "Running": running,
        "Memory": str(gib * GIB),
    }


def test_new_machine_is_created_with_the_suggested_memory(monkeypatch):
    fake = FakePodman(monkeypatch, machines=[], laptop_gb=16)
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [["podman", "machine", "init", "--now", "--memory", "12288"]]


@pytest.mark.parametrize("current_gb", [2, 32])
def test_stopped_machine_is_resized_up_or_down_before_it_starts(monkeypatch, current_gb):
    # A 32 GB laptop: 26 GB whether the machine had Podman's 2 GB or all 32 GB.
    fake = FakePodman(monkeypatch, machines=[machine(current_gb)], laptop_gb=32)
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [
        ["podman", "machine", "set", "--memory", "26624", "podman-machine-default"],
        ["podman", "machine", "start"],
    ]


def test_machine_already_the_right_size_is_left_alone(monkeypatch):
    fake = FakePodman(monkeypatch, machines=[machine(12)], laptop_gb=16)
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [["podman", "machine", "start"]]


def test_setting_off_keeps_the_size_someone_chose(monkeypatch):
    fake = FakePodman(monkeypatch, machines=[machine(16)], laptop_gb=16)
    engine.ensure_running("podman", progress=lambda m: None, machine_memory="off")
    assert fake.commands == [["podman", "machine", "start"]]

    fake = FakePodman(monkeypatch, machines=[], laptop_gb=16)
    engine.ensure_running("podman", progress=lambda m: None, machine_memory="off")
    assert fake.commands == [["podman", "machine", "init", "--now"]]


def test_only_on_macos(monkeypatch):
    # Windows' usual WSL machine takes its memory from WSL, not from podman.
    fake = FakePodman(monkeypatch, machines=[machine(2)], osn="windows", laptop_gb=16)
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [["podman", "machine", "start"]]


def test_unclear_which_machine_changes_nothing(monkeypatch):
    two = [machine(2, default=False), {**machine(2, default=False), "Name": "other"}]
    fake = FakePodman(monkeypatch, machines=two, laptop_gb=16)
    engine.ensure_running("podman", progress=lambda m: None)
    assert fake.commands == [["podman", "machine", "start"]]


def test_a_failed_resize_still_starts_the_machine(monkeypatch):
    fake = FakePodman(monkeypatch, machines=[machine(2)], laptop_gb=16)
    said: list[str] = []

    def run(argv, progress, timeout=900):
        fake.commands.append(argv)
        if argv[2] == "set":
            raise RuntimeError("podman machine set failed")
        fake.started = True

    monkeypatch.setattr(engine, "_run", run)
    engine.ensure_running("podman", progress=said.append)
    assert fake.commands[-1] == ["podman", "machine", "start"]
    assert any("starting it as it is" in m for m in said)


def test_user_is_told_what_is_kept_for_the_computer(monkeypatch):
    FakePodman(monkeypatch, machines=[machine(2)], laptop_gb=16)
    said: list[str] = []
    engine.ensure_running("podman", progress=said.append)
    assert any("up to 12 GB" in m and "leaving 4 GB for your computer" in m for m in said)

"""Session life cycle: status updates, the Stop button, failures, records and clean-up.

Uses a fake engine whose "container" is a short Python process, so no real
container engine is needed.
"""

import sys
import threading
import time
from pathlib import Path

import pytest

from biolaunch import launcher, records
from biolaunch.records import LaunchConfig
from biolaunch.session import Session
from biolaunch.spec import ContainerSpec, Plan
from biolaunch.troubleshoot import out_of_memory_advice


class FakeRenderer:
    kind = "apptainer"  # stop by terminating the process

    def stop(self, name, grace=10):
        return [sys.executable, "-c", "pass"]


def make_session(tmp_path):
    s = Session.create("demo", "headless", "apptainer", "ana", "ws1")
    s.log = str(tmp_path / "s.log")
    return s


def plan_running(seconds: float, code: int = 0) -> Plan:
    p = Plan()
    p.add(
        "app",
        "start demo",
        argv=[sys.executable, "-c", f"import time,sys; time.sleep({seconds}); sys.exit({code})"],
        spec=ContainerSpec("bl-demo-app", "app", "quay.io/x/demo:1"),
    )
    p.add("cleanup", "tidy", argv=[sys.executable, "-c", "pass"])
    return p


def test_normal_run_records_and_cleans_up(tmp_path):
    s = make_session(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    rc = launcher.execute(plan_running(0.2), s, LaunchConfig("demo"), FakeRenderer(), work=work)
    assert rc == 0
    final = Session.load(s.id)
    assert final.status == "stopped"
    assert not Path(s.dir).exists()  # private folder with secrets removed
    assert records.last_config("demo") is not None
    assert list((work / "biolaunch-records").glob("*.yaml"))


@pytest.mark.parametrize("how", ["finished", "force-stopped"])
def test_temporary_files_are_deleted_when_a_tool_ends(tmp_path, how):
    s = make_session(tmp_path)
    leftover = Path(s.make_tmp()) / "tmp" / "volume.tif"
    leftover.parent.mkdir()
    leftover.write_text("large")
    if how == "finished":
        launcher.execute(plan_running(0.1), s, LaunchConfig("demo"), FakeRenderer())
    else:
        s.save(status="running")
        launcher.force_stop(Session.load(s.id))  # as another biolaunch window would
    assert not Path(s.tmp).exists()


def test_stop_button_stops_gracefully(tmp_path):
    s = make_session(tmp_path)
    t = threading.Thread(
        target=launcher.execute, args=(plan_running(60), s, LaunchConfig("demo"), FakeRenderer())
    )
    t.start()
    for _ in range(100):
        cur = Session.load(s.id)
        if cur and cur.status == "running":
            break
        time.sleep(0.1)
    launcher.request_stop(s)
    t.join(30)
    assert not t.is_alive()
    final = Session.load(s.id)
    assert final.status == "stopped" and "you" in final.message


def test_failure_is_reported_in_plain_language(tmp_path):
    s = make_session(tmp_path)
    Path(s.log).write_text("Error: no space left on device\n")
    rc = launcher.execute(plan_running(0, code=3), s, LaunchConfig("demo"), FakeRenderer())
    assert rc == 3
    final = Session.load(s.id)
    assert final.status == "failed" and "full" in final.message


def test_failed_preparation_still_cleans_up(tmp_path):
    s = make_session(tmp_path)
    p = Plan()

    def boom():
        raise RuntimeError("Cannot connect to the Docker daemon")

    p.add("prepare", "check", fn=boom)
    rc = launcher.execute(p, s, LaunchConfig("demo"), FakeRenderer())
    assert rc != 0
    final = Session.load(s.id)
    assert final.status == "failed" and "isn't running" in final.message
    assert not Path(s.dir).exists()


@pytest.mark.parametrize("code", [137, -9])  # 128 + 9 from an engine; -9 from Popen itself
def test_running_out_of_memory_is_a_failure_not_a_finish(tmp_path, monkeypatch, code):
    s = make_session(tmp_path)
    if code < 0:
        if sys.platform.startswith("win"):
            pytest.skip("Windows has no signals")
        plan = Plan()
        plan.add(
            "app",
            "start demo",
            argv=[sys.executable, "-c", "import os; os.kill(os.getpid(), 9)"],
            spec=ContainerSpec("bl-demo-app", "app", "quay.io/x/demo:1"),
        )
    else:
        plan = plan_running(0, code=code)
    launcher.execute(plan, s, LaunchConfig("demo", memory="8g"), FakeRenderer())
    final = Session.load(s.id)
    assert final.status == "failed"
    assert "ran out of memory" in final.message
    assert "8g" in final.message  # the limit the person chose, so they can raise it


def test_a_tool_killed_after_pressing_stop_is_not_called_out_of_memory(tmp_path, monkeypatch):
    # A tool that ignores the request to close is killed, which also gives 137.
    s = make_session(tmp_path)
    s.save()
    plan = plan_running(1, code=137)
    monkeypatch.setattr(launcher, "_graceful_stop", lambda *a: None)
    t = threading.Thread(
        target=launcher.execute, args=(plan, s, LaunchConfig("demo"), FakeRenderer())
    )
    t.start()
    for _ in range(100):
        if Session.load(s.id).status == "running":
            break
        time.sleep(0.02)
    launcher.request_stop(s)
    t.join(30)
    final = Session.load(s.id)
    assert final.status == "stopped" and "you" in final.message


@pytest.mark.parametrize(
    ("kind", "limit", "expected"),
    [
        ("oci", None, "Podman Desktop"),
        ("apptainer", None, "cluster"),
        ("oci", "8g", "More options"),
    ],
)
def test_memory_advice_fits_how_the_tool_was_run(kind, limit, expected):
    assert expected in out_of_memory_advice(kind, limit)

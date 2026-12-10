"""End-to-end tests with a real container engine (Docker or Podman).

Skipped unless BIOLAUNCH_TEST_ENGINE is set, e.g.::

    docker build -t localhost/biolaunch-display:test images/display
    BIOLAUNCH_TEST_ENGINE=docker BIOLAUNCH_TEST_DISPLAY_IMAGE=localhost/biolaunch-display:test \
        pytest -m engine

The "tool" is the display image itself running ``xset q``, which succeeds only
if it can reach the virtual display through the shared socket and cookie.
"""

import os
import subprocess
import time

import pytest

from biolaunch.binds import WORK_TARGET, Bind
from biolaunch.catalog import Settings, Tool
from biolaunch.launcher import execute
from biolaunch.planner import RunFlags
from biolaunch.prepare import prepare
from biolaunch.records import LaunchConfig, last_config
from biolaunch.runtimes import renderer_for

pytestmark = pytest.mark.engine

ENGINE = os.environ.get("BIOLAUNCH_TEST_ENGINE", "docker")
IMAGE = os.environ.get("BIOLAUNCH_TEST_DISPLAY_IMAGE", "localhost/biolaunch-display:test")


def containers_left(session_id: str, timeout: float = 10.0) -> list[str]:
    """The session's containers that still exist, after giving the engine time to remove them.

    The containers run with ``--rm``: ``stop`` returns once a container has stopped,
    and the engine removes it a moment later, so an immediate ``ps -a`` can still
    list it.
    """
    deadline = time.monotonic() + timeout
    while True:
        left = subprocess.run(
            [ENGINE, "ps", "-aq", "--filter", f"label=org.biolaunch.session={session_id}"],
            capture_output=True,
            text=True,
        ).stdout.split()
        if not left or time.monotonic() > deadline:
            return left
        time.sleep(0.5)


def tool():
    return Tool(
        name="xcheck",
        title="X check",
        image=IMAGE,
        gui="x11",
        gpu="none",
        entrypoint=[""],
        command=["xset", "q"],
        jupyter="no",
    )


@pytest.mark.parametrize("mode", ["xpra-html5", "headless"])
def test_tool_reaches_the_display_and_cleans_up(mode, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    cfg = LaunchConfig(
        "xcheck",
        mode=mode,
        runtime=ENGINE,
        binds=[Bind(str(work), WORK_TARGET, "rw", role="work")],
        command=["sh", "-c", "touch /work/ok"] if mode == "headless" else None,
    )
    settings = Settings(display_image=IMAGE)
    prep = prepare(cfg, RunFlags(open_browser=False), catalog={"xcheck": tool()}, settings=settings)
    rc = execute(
        prep.plan, prep.session, prep.cfg, renderer_for(prep.runtime, prep.facts), work=work
    )
    assert rc == 0
    assert containers_left(prep.session.id) == []
    assert last_config("xcheck").mode == mode
    if mode == "headless":
        assert (work / "ok").exists()  # /work is writable and files belong to us
        assert (work / "ok").stat().st_uid == os.getuid()

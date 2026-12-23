"""The one-line Linux installer gets the latest release. A fake curl and uv stand in."""

import subprocess
import sys
from pathlib import Path

import pytest

RELEASES = "https://github.com/ccp-volume-em/biolaunch/releases"
INSTALL = Path(__file__).resolve().parents[1] / "packaging" / "linux" / "install.sh"


@pytest.fixture
def run_install(tmp_path):
    """Run install.sh with a fake curl and uv; returns the result and uv's arguments."""
    if sys.platform.startswith("win"):
        pytest.skip("Linux installer")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()

    def run(*args, lands_on=f"{RELEASES}/tag/v0.8.0", fails=False, **env):
        for name, body in (
            ("curl", "exit 22" if fails else f"printf %s '{lands_on}'"),
            ("uv", f"printf '%s\\n' \"$@\" > '{tmp_path}/uv-args'"),
        ):
            exe = bin_dir / name
            exe.write_text(f"#!/bin/sh\n{body}\n")
            exe.chmod(0o755)
        path = f"{bin_dir}:/usr/bin:/bin"
        out = subprocess.run(
            ["sh", str(INSTALL), *args],
            env={"PATH": path, "HOME": str(tmp_path / "home"), **env},
            capture_output=True,
            text=True,
        )
        log = tmp_path / "uv-args"
        return out, log.read_text().splitlines()[-1] if log.exists() else None

    return run


WHEEL = f"{RELEASES}/download/v0.8.0/biolaunch-0.8.0-py3-none-any.whl"


def test_the_installer_gets_the_latest_release(run_install):
    out, wanted = run_install()
    assert out.returncode == 0, out.stderr
    assert wanted == f"biolaunch[gui] @ {WHEEL}"


def test_the_installer_without_the_desktop_app(run_install):
    assert run_install("--no-gui")[1] == f"biolaunch @ {WHEEL}"


def test_the_installer_can_be_given_another_source(run_install):
    assert (
        run_install(BIOLAUNCH_SOURCE="/tmp/x.whl", fails=True)[1] == "biolaunch[gui] @ /tmp/x.whl"
    )


@pytest.mark.parametrize("problem", [{"fails": True}, {"lands_on": RELEASES}])
def test_the_installer_stops_if_it_cant_find_a_release(run_install, problem):
    out, wanted = run_install(**problem)
    assert out.returncode == 1 and "Couldn't find the latest" in out.stderr
    assert wanted is None

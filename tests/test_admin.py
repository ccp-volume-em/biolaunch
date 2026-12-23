"""Whether to show the Admin tab, decided without making anyone wait."""

import sys
import time

import pytest

from biolaunch import admin

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Windows has no sudo rule")


@pytest.fixture
def sudo(tmp_path, monkeypatch):
    """Put a pretend ``sudo``, made of the given shell commands, first on the PATH."""

    def make(script):
        folder = tmp_path / "bin"
        folder.mkdir()
        (folder / "sudo").write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
        (folder / "sudo").chmod(0o755)
        monkeypatch.setenv("PATH", f"{folder}:/usr/bin:/bin")

    return make


@pytest.mark.parametrize(("code", "allowed"), [(0, True), (1, False)])
def test_sudos_answer_is_used(sudo, code, allowed):
    sudo(f"exit {code}")
    assert admin.can_sudo_admin() is allowed


def test_a_sudo_that_does_not_answer_counts_as_no(sudo, monkeypatch):
    # Like the real one, it ignores a polite request to stop.
    sudo("trap '' TERM\nexec sleep 20")
    monkeypatch.setattr(admin, "SUDO_SECONDS", 0.2)
    start = time.monotonic()
    assert admin.can_sudo_admin() is False
    assert time.monotonic() - start < 10

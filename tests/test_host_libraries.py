"""The packaged app must not pass its bundled libraries on to podman and friends."""

import sys

from biolaunch.detect import restore_host_libraries

BUNDLED = "/tmp/.mount_biolaunch/usr/bin/_internal"


def test_original_library_path_is_put_back(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    env = {"LD_LIBRARY_PATH": BUNDLED, "LD_LIBRARY_PATH_ORIG": "/opt/site/lib"}
    restore_host_libraries(env)
    assert env == {"LD_LIBRARY_PATH": "/opt/site/lib"}


def test_library_path_removed_when_there_was_none(monkeypatch):
    # The failing case seen on Ubuntu: no LD_LIBRARY_PATH before the app started.
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    env = {"LD_LIBRARY_PATH": BUNDLED, "HOME": "/home/u"}
    restore_host_libraries(env)
    assert env == {"HOME": "/home/u"}


def test_source_install_left_alone(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    env = {"LD_LIBRARY_PATH": "/opt/site/lib"}
    restore_host_libraries(env)
    assert env == {"LD_LIBRARY_PATH": "/opt/site/lib"}

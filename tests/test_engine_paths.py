"""Finding container engines that aren't on the app's PATH."""

import os

from biolaunch import detect


def test_engine_folders_outside_path_are_added_once(tmp_path, monkeypatch):
    present, missing, already = tmp_path / "podman", tmp_path / "gone", tmp_path / "bin"
    present.mkdir()
    already.mkdir()
    monkeypatch.setattr(
        detect, "engine_dirs", lambda osn: [str(present), str(missing), str(already)]
    )
    env = {"PATH": str(already)}
    # Only the folder that exists and isn't on PATH yet, appended after the person's own.
    assert detect.add_engine_dirs_to_path("darwin", env) == [str(present)]
    assert env["PATH"] == os.pathsep.join([str(already), str(present)])
    assert detect.add_engine_dirs_to_path("darwin", env) == []


def test_mac_app_looks_where_podman_and_homebrew_install():
    # The Podman installer for macOS uses /opt/podman/bin; Homebrew on Apple Silicon
    # /opt/homebrew/bin. Neither is on the PATH of an app opened from the Finder.
    dirs = detect.engine_dirs("darwin")
    assert "/opt/podman/bin" in dirs and "/opt/homebrew/bin" in dirs
    assert detect.engine_dirs("linux") == []

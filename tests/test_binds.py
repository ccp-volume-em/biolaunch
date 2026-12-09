"""Folder sharing safety checks. Expected levels are the agreed policy (docs/decisions.md)."""

from pathlib import Path

import pytest
from helpers import MAC, host

from biolaunch.binds import WORK_TARGET, Bind, check_binds, default_target, parse_bind


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home" / "ana"
    (h / ".ssh").mkdir(parents=True)
    (h / "data" / "vol 1").mkdir(parents=True)
    (h / "results").mkdir()
    monkeypatch.setenv("HOME", str(h))
    monkeypatch.setenv("USERPROFILE", str(h))
    return h


def work(home):
    return Bind(str(home / "results"), WORK_TARGET, "rw", role="work")


def levels(rep, host_path):
    return {f.level for f in rep.findings if f.bind and Path(f.bind.host) == Path(host_path)}


def test_plain_data_folder_read_only_is_fine(home):
    rep = check_binds([Bind(str(home / "data" / "vol 1")), work(home)])
    assert not rep.blocked and not rep.needs_confirmation


def test_target_name_is_made_safe():
    assert default_target("/x/my data (raw)") == "/data/my_data_raw"


def test_parse_bind_handles_windows_paths():
    b = parse_bind(r"C:\Users\ana\data=em", "ro")
    assert b.host == r"C:\Users\ana\data" and b.target == "/data/em" and b.read_only


def test_missing_folder_is_blocked(home):
    rep = check_binds([Bind(str(home / "nope")), work(home)])
    assert "block" in levels(rep, home / "nope")


def test_whole_drive_is_blocked(home):
    rep = check_binds([Bind("/"), work(home)])
    assert rep.blocked


def test_ssh_keys_read_write_is_blocked(home):
    rep = check_binds([Bind(str(home / ".ssh"), "/data/x", "rw"), work(home)])
    assert "block" in levels(rep, home / ".ssh")


def test_home_read_write_needs_confirmation(home):
    rep = check_binds([Bind(str(home), "/data/home", "rw"), work(home)])
    assert "confirm" in levels(rep, home)
    assert not rep.blocked


def test_home_read_only_still_needs_confirmation_because_of_keys(home):
    rep = check_binds([Bind(str(home), "/data/home", "ro"), work(home)])
    assert "confirm" in levels(rep, home)


def test_system_folder_read_write_is_blocked(home):
    rep = check_binds([Bind("/etc", "/data/etc", "rw"), work(home)])
    assert "block" in levels(rep, "/etc")


def test_runtime_socket_is_blocked(home, tmp_path):
    sock = tmp_path / "docker.sock"
    sock.touch()
    rep = check_binds([Bind(str(sock)), work(home)])
    assert rep.blocked


def test_same_target_twice_is_blocked(home):
    a, b = home / "data", home / "data" / "vol 1"
    rep = check_binds([Bind(str(a), "/data/x"), Bind(str(b), "/data/x"), work(home)])
    assert rep.blocked


def test_cloud_synced_folder_read_write_warns(home):
    od = home / "OneDrive - Institute" / "project"
    od.mkdir(parents=True)
    rep = check_binds([Bind(str(od), "/data/p", "rw"), work(home)])
    assert "warn" in levels(rep, od)


def test_admin_blocked_paths(home):
    rep = check_binds([Bind(str(home / "data")), work(home)], extra_blocked=[str(home / "data")])
    assert rep.blocked


def test_missing_work_folder_warns(home):
    rep = check_binds([Bind(str(home / "data"))])
    assert any(f.level == "warn" and "work" in f.message for f in rep.findings)


def test_docker_desktop_mac_outside_shared_folders_warns(home, tmp_path, monkeypatch):
    # Pretend Docker Desktop shares only the home folder, so the test doesn't depend on
    # where this machine's temporary folders live (on a Mac they are under /private).
    import biolaunch.binds as binds_mod

    monkeypatch.setattr(binds_mod, "DOCKER_DESKTOP_MAC_SHARED", [str(home)])
    other = tmp_path / "elsewhere"
    other.mkdir()
    f = host(**MAC)
    rep = check_binds([Bind(str(other)), work(home)], f, f.runtimes["docker"])
    assert any("File sharing" in x.fix for x in rep.findings)
    inside = check_binds([Bind(str(home / "data")), work(home)], f, f.runtimes["docker"])
    assert not any("File sharing" in x.fix for x in inside.findings)


def test_unwritable_rw_folder_is_blocked(home):
    ro = home / "readonly"
    ro.mkdir()
    ro.chmod(0o555)
    try:
        import os

        if os.access(ro, os.W_OK):  # running as root: permissions don't apply
            pytest.skip("root can write everywhere")
        rep = check_binds([Bind(str(ro), "/data/r", "rw"), work(home)])
        assert "block" in levels(rep, ro)
    finally:
        ro.chmod(0o755)

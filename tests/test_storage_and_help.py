"""Disk-space protection, safe clean-up, and plain-language error explanations."""

import os
import time
from pathlib import Path

import pytest

from biolaunch import records, storage
from biolaunch.catalog import Settings
from biolaunch.records import LaunchConfig
from biolaunch.troubleshoot import explain_failure


def test_require_space_refuses_when_disk_nearly_full(tmp_path):
    with pytest.raises(storage.NotEnoughSpace):
        storage.require_space(tmp_path, min_free_gb=1e9, doing="a test")
    storage.require_space(tmp_path, min_free_gb=0, doing="a test")


def test_report_warns_when_space_low(tmp_path):
    rep = storage.report(Settings(min_free_gb=1e9))
    assert any(w.level == "critical" for w in rep.warnings)


def test_clean_dry_run_changes_nothing_and_keeps_favourites(tmp_path):
    s = Settings()
    sif_dir = tmp_path / "sifs"
    sif_dir.mkdir()
    s.user_sif_store = str(sif_dir)
    old, fav = sif_dir / "oldtool_latest.sif", sif_dir / "favtool_latest.sif"
    for f in (old, fav):
        f.write_bytes(b"x")
        past = time.time() - 60 * 86400
        os.utime(f, (past, past))
    records.add_favourite(LaunchConfig("favtool", image="quay.io/x/favtool:latest"), "fav")
    plan = storage.clean(s, ["sif"], dry_run=True)
    assert any("oldtool" in p for p in plan) and not any("favtool" in p for p in plan)
    assert old.exists()
    storage.clean(s, ["sif"], dry_run=False)
    assert not old.exists() and fav.exists()


@pytest.mark.parametrize(
    "error,expected",
    [
        ("write /var/lib/docker/tmp: no space left on device", "full"),
        ("Error: mounts denied: path /opt/x is not shared from the host", "File sharing"),
        ("Cannot connect to the Docker daemon at unix:///var/run/docker.sock", "isn't running"),
        ('could not select device driver "" with capabilities: [[gpu]]', "GPU"),
        ("Get https://quay.io/v2/: proxyconnect tcp: dial", "proxy"),
    ],
)
def test_common_errors_are_explained(error, expected):
    assert expected in explain_failure(error)


# Real messages from a workstation (Ubuntu 24.04, Podman 4.9). Both contain
# "permission denied" or run on GPU set-up, and must not get the folder advice.
DEV_DRI = (
    "Error: runc: runc create failed: unable to start container process: error during "
    "container init: error creating device nodes: create device inode /dev/dri/card1: "
    "openat card1: permission denied: OCI permission denied"
)
CDI_HOOK = (
    'Error: OCI runtime error: crun: {"msg":"error executing hook `/usr/bin/nvidia-cdi-hook`'
    ' (exit code: 1)","level":"error","time":"2026-12-19T21:26:58.287453Z"}'
)


def test_a_device_error_is_not_explained_as_a_folder_problem():
    advice = explain_failure(DEV_DRI)
    assert "device" in advice and "0.6.2" in advice
    assert "folder" not in advice


def test_the_gpu_hook_error_points_to_runc():
    advice = explain_failure(CDI_HOOK)
    assert "runc" in advice and "GPU" in advice


def test_a_real_folder_permission_problem_still_gets_the_folder_advice():
    advice = explain_failure("touch: cannot touch '/data/em/out.tif': Permission denied")
    assert "/work" in advice


def test_unknown_errors_get_no_made_up_explanation():
    assert explain_failure("something entirely new") == ""


# Free space per disk. A workstation like the one this was found on: the home folder
# and biolaunch's data on the system disk, the tool home folders and Podman's images
# moved to a big data disk. Devices and free space are faked, so the expected labels
# and numbers can be worked out by hand.
@pytest.fixture
def two_disks(tmp_path, monkeypatch):
    home, data, homes, podman = (tmp_path / n for n in ("home", "data", "homes", "podman"))
    for d in (home, data, homes, podman):
        d.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))  # Windows reads this one
    monkeypatch.setenv("BIOLAUNCH_DATA_DIR", str(data))
    device = {home: 1, data: 1, homes: 2, podman: 2}
    monkeypatch.setattr(storage, "_device", lambda p: device[Path(p)])
    space = {1: (100 * 10**9, 1000 * 10**9), 2: (15 * 10**12, 19 * 10**12)}
    monkeypatch.setattr(storage, "free_space", lambda p: space[device[Path(p)]])
    settings = Settings(homes_dir=str(homes), min_free_gb=10)
    return settings, {"Podman images": str(podman)}, space


def test_free_space_is_measured_once_per_disk_including_podman_images(two_disks):
    settings, roots, space = two_disks
    rep = storage.report(settings, storage_roots=roots)
    assert rep.free == {
        "Your home folder and biolaunch data": space[1],
        "Tool home folders and Podman images": space[2],
    }
    assert rep.warnings == []  # 100 GB and 15 TB are both above the 10 GB margin


def test_a_full_image_disk_is_named_in_the_warning(two_disks):
    settings, roots, space = two_disks
    space[2] = (1 * 10**9, 19 * 10**12)  # 1 GB: under a quarter of the 10 GB margin
    rep = storage.report(settings, storage_roots=roots)
    assert [w.level for w in rep.warnings] == ["critical"]
    assert rep.warnings[0].message.startswith("Tool home folders and Podman images: only")


def test_only_engine_storage_on_this_computer_is_measured():
    from helpers import host, rt

    facts = host(
        runtimes={
            "podman": rt("podman", rootless=True, storage_root="/mnt/big/podman-storage"),
            "docker": rt("docker", desktop_vm=True, storage_root="/var/lib/docker"),
        }
    )
    # Docker Desktop's storage is inside its virtual machine, not on this disk.
    assert storage.local_storage_roots(facts) == {"Podman images": "/mnt/big/podman-storage"}
    assert storage.local_storage_roots(None) == {}


def test_a_tool_that_runs_out_of_temporary_space_gets_the_disk_advice():
    # The words tifffile uses, from a real CLEM-Reg run.
    assert "temporary folder" in explain_failure("Not enough free space to write 275282000 bytes")

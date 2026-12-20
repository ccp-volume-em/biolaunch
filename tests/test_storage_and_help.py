"""Disk-space protection, safe clean-up, and plain-language error explanations."""

import os
import time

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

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


def test_unknown_errors_get_no_made_up_explanation():
    assert explain_failure("something entirely new") == ""

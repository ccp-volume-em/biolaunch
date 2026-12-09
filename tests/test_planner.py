"""Security properties every generated command must have, for every mode and engine."""

from pathlib import Path

import pytest
from helpers import CLOUD_SSH, HPC_JOB, LAPTOP_LINUX, MAC, WINDOWS, host

from biolaunch.binds import Bind
from biolaunch.catalog import Settings, load_catalog
from biolaunch.launcher import render_dry_run
from biolaunch.planner import PlanError, Planner, RunFlags, ensure_work_bind
from biolaunch.records import LaunchConfig
from biolaunch.session import Session

NAPARI = load_catalog()["napari-clemreg-empanada"]


def make(facts_kw, mode, tmp_path, flags=None, **cfgkw):
    facts = host(**facts_kw)
    data = tmp_path / "em data"
    data.mkdir(exist_ok=True)
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    s = Settings(
        display_sif=str(tmp_path / "display.sif"),
        display_image="registry.example/biolaunch-display:1",
    )
    runtime = next(iter(facts.runtimes))
    sess = Session.create(NAPARI.name, mode, runtime, facts.user, facts.hostname)
    cfg = LaunchConfig(
        NAPARI.name,
        mode=mode,
        runtime=runtime,
        binds=[Bind(str(data), "/data/em", "ro"), Bind(str(work), "/work", "rw", role="work")],
        **cfgkw,
    )
    plan = Planner(NAPARI, facts, s, sess, cfg, flags).build()
    return plan, render_dry_run(plan, sess), sess, data


OCI_CASES = [(LAPTOP_LINUX, m) for m in ("x11", "xpra-seamless", "xpra-html5", "jupyter")] + [
    (MAC, "xpra-html5"),
    (MAC, "xpra-seamless"),
    (WINDOWS, "xpra-html5"),
    (CLOUD_SSH, "xpra-html5"),
]


@pytest.mark.parametrize("facts,mode", OCI_CASES)
def test_containers_are_hardened(facts, mode, tmp_path):
    plan, text, sess, data = make(facts, mode, tmp_path)
    runs = [ln for ln in text.splitlines() if " run " in ln and not ln.startswith("#")]
    assert runs
    for ln in runs:
        assert "--cap-drop=ALL" in ln and "no-new-privileges" in ln
        assert "--privileged" not in ln and "xhost" not in ln
        assert "--user" in ln or "--userns=keep-id" in ln  # never root inside
        assert "--network=host" not in ln and "--ipc=host" not in ln
        for tok in ln.split():
            if tok.count(":") >= 2 and tok[0].isdigit():  # published ports
                assert tok.startswith("127.0.0.1:"), tok
        for name in ("xpra", "jupyter"):  # secrets never on a command line
            sec = Path(sess.dir) / f"{name}.secret"
            if sec.exists():
                assert sec.read_text() not in ln
    assert f"type=bind,source={data},target=/data/em,readonly" in text
    assert "target=/work" in text and "target=/work,readonly" not in text


def test_apptainer_on_hpc(tmp_path):
    plan, text, _, _ = make(HPC_JOB, "xpra-html5", tmp_path)
    assert "apptainer instance run" in text and "--containall" in text and "--nv" in text
    assert "BL_DISPLAY=auto" in text  # no display clashes between users on one node
    assert "BL_TCP=127.0.0.1:" in text
    assert any("ssh -N -L" in m for m in plan.messages)


def test_jupyter_on_shared_node_uses_a_private_socket(tmp_path):
    plan, text, _, _ = make(HPC_JOB, "jupyter", tmp_path)
    assert "--ServerApp.sock=" in text and "sock_mode=0600" in text
    assert "JUPYTER_TOKEN" not in text  # only in the 0600 env-file


def test_public_listening_needs_tls_and_site_permission(tmp_path):
    with pytest.raises(PlanError):
        make(CLOUD_SSH, "xpra-html5", tmp_path, RunFlags(public=True))


def test_exact_relaunch_uses_the_recorded_digest(tmp_path):
    digest = "sha256:" + "b" * 64
    _, text, _, _ = make(LAPTOP_LINUX, "x11", tmp_path, image_digest=digest, exact=True)
    assert f"{NAPARI.repository}@{digest}" in text


def test_home_is_never_the_default_work_folder(tmp_path, monkeypatch):
    home = tmp_path / "h"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))  # Windows reads this one
    monkeypatch.chdir(home)
    binds, note = ensure_work_bind([])
    assert binds[0].host == str(home / "biolaunch-work") and binds[0].mode == "rw"
    assert note


def test_gpu_used_only_when_engine_supports_it(tmp_path):
    plan, text, _, _ = make(CLOUD_SSH, "xpra-html5", tmp_path)
    assert "--gpus all" in text
    no_toolkit = dict(CLOUD_SSH)
    from helpers import rt

    no_toolkit["runtimes"] = {"docker": rt("docker", rootless=True)}
    plan, text, _, _ = make(no_toolkit, "xpra-html5", tmp_path)
    assert "--gpus" not in text
    assert any("Container Toolkit" in w for w in plan.warnings)

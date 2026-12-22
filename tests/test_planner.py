"""Security properties every generated command must have, for every mode and engine."""

import shlex
import stat
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from helpers import CLOUD_SSH, HPC_JOB, LAPTOP_LINUX, MAC, MAC_NO_XPRA, WINDOWS, host

from biolaunch.binds import Bind
from biolaunch.catalog import Settings, Tool, load_catalog
from biolaunch.launcher import render_dry_run
from biolaunch.planner import PlanError, Planner, RunFlags, ensure_work_bind
from biolaunch.records import LaunchConfig
from biolaunch.session import Session

NAPARI = load_catalog()["napari-clemreg-empanada"]


def make(facts_kw, mode, tmp_path, flags=None, tool=NAPARI, **cfgkw):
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
    sess = Session.create(tool.name, mode, runtime, facts.user, facts.hostname)
    cfg = LaunchConfig(
        tool.name,
        mode=mode,
        runtime=runtime,
        binds=[Bind(str(data), "/data/em", "ro"), Bind(str(work), "/work", "rw", role="work")],
        **cfgkw,
    )
    plan = Planner(tool, facts, s, sess, cfg, flags).build()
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


def _app_run(text):
    return next(ln for ln in text.splitlines() if " run " in ln and "-app " in ln)


def test_tools_get_network_unless_the_catalogue_says_not(tmp_path):
    plain = Tool(name="plain", title="Plain", image="registry.example/plain:1")
    _, text, _, _ = make(LAPTOP_LINUX, "x11", tmp_path, tool=plain)
    assert "--network=none" not in _app_run(text)

    isolated = Tool(name="iso", title="Isolated", image="registry.example/iso:1", network=False)
    _, text, _, _ = make(LAPTOP_LINUX, "x11", tmp_path, tool=isolated)
    assert "--network=none" in _app_run(text)


def test_every_curated_tool_can_reach_remote_data():
    # e.g. ilastik opening OME-Zarr from an HTTPS URL
    assert {n for n, t in load_catalog().items() if not t.network} == set()


def test_apptainer_on_hpc(tmp_path):
    plan, text, _, _ = make(HPC_JOB, "xpra-html5", tmp_path)
    assert "apptainer instance run" in text and "--containall" in text and "--nv" in text
    assert "BL_DISPLAY=auto" in text  # no display clashes between users on one node
    assert "BL_TCP=127.0.0.1:" in text
    assert any("ssh -N -L" in m for m in plan.messages)


@pytest.mark.skipif(sys.platform == "win32", reason="Apptainer runs on Linux only")
@pytest.mark.parametrize("mode", ["headless", "xpra-html5", "jupyter"])
def test_apptainer_keeps_temporary_files_in_a_private_folder_on_disk(mode, tmp_path):
    """Apptainer's own /tmp holds only 64 MB, too small for one image volume."""
    cfg = {"command": ["true"]} if mode == "headless" else {}
    plan, text, sess, _ = make(HPC_JOB, mode, tmp_path, **cfg)
    app = next(s for s in plan.steps if s.kind == "app")
    argv = app.argv_fn()
    folder = Path(argv[argv.index("--workdir") + 1])
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700  # nobody else can look inside
    assert Path(sess.dir) not in folder.parents  # that folder is often kept in memory
    sess.remove_files()
    assert not folder.exists() and not Path(sess.dir).exists()


def test_other_engines_dont_get_a_temporary_folder(tmp_path):
    _, text, sess, _ = make(LAPTOP_LINUX, "x11", tmp_path)
    assert "--tmpfs /tmp:" in _app_run(text)  # they have their own, of 4 GB
    assert sess.tmp == "" and "--workdir" not in text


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


def test_pinned_catalogue_entry_runs_its_digest_not_its_moving_tag(tmp_path):
    digest = "sha256:" + "d" * 64
    tool = replace(NAPARI, image="quay.io/example/napari:testing", digest=digest)
    _, text, _, _ = make(LAPTOP_LINUX, "x11", tmp_path, tool=tool)
    assert f"quay.io/example/napari@{digest}" in text
    assert "quay.io/example/napari:testing" not in text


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


def test_podman_gpu_does_not_add_dev_dri_twice(tmp_path):
    # NVIDIA's CDI spec already gives the container the card's /dev/dri nodes. Adding
    # /dev/dri as well made runc fail with "create device inode /dev/dri/card1".
    gpu_host = dict(LAPTOP_LINUX, dri=True, nvidia_gpu=True)
    from helpers import rt

    gpu_host["runtimes"] = {"podman": rt("podman", rootless=True, gpu_runtime=True)}
    _, text, _, _ = make(gpu_host, "x11", tmp_path, gpu="on")
    assert "--device nvidia.com/gpu=all" in text
    assert "--device /dev/dri" not in text
    _, text, _, _ = make(gpu_host, "x11", tmp_path, gpu="off")
    assert "nvidia.com/gpu" not in text
    assert "--device /dev/dri" in text


def test_display_failure_stops_the_wait_and_shows_the_display_log(tmp_path):
    # The display sidecar writes ctl/display.failed when it gives up. The launcher must
    # stop waiting straight away (not after the 60 s timeout) and show what Xpra said,
    # so a user or CI log explains the failure.
    import time

    plan, _, _, _ = make(LAPTOP_LINUX, "xpra-html5", tmp_path)
    wait = next(st for st in plan.steps if st.describe == "wait for the virtual display")
    ctl = wait.fn.__self__.ctl
    (ctl / "display.failed").write_text("the virtual display :100 did not start\n")
    (ctl / "display-start.log").write_text("+ xpra start :100\nxpra: invalid option --foo\n")
    started = time.monotonic()
    with pytest.raises(PlanError) as err:
        wait.fn()
    assert time.monotonic() - started < 5
    msg = str(err.value)
    assert "the virtual display :100 did not start" in msg
    assert "xpra: invalid option --foo" in msg


def test_tail_text_keeps_only_the_last_lines(tmp_path):
    from biolaunch.paths import tail_text

    f = tmp_path / "log.txt"
    f.write_text("".join(f"line {i}\n" for i in range(1, 101)))
    assert tail_text(f, 3) == "line 98\nline 99\nline 100"
    assert tail_text(tmp_path / "missing.log") == ""


@pytest.mark.parametrize(
    "facts, expected",
    [
        # Podman on a Mac or Windows runs containers in a Fedora VM with SELinux on,
        # even though the computer itself has none: labelling must be turned off there,
        # or the display can't create its X socket (seen on a Mac with Xpra 7).
        (MAC_NO_XPRA, True),
        (WINDOWS, True),
        # Docker Desktop's VM has no SELinux, and nor has this Linux laptop.
        (MAC, False),
        (LAPTOP_LINUX, False),
        # A Linux computer with SELinux enforcing (e.g. Fedora, RHEL).
        ({**LAPTOP_LINUX, "selinux": True}, True),
    ],
)
def test_selinux_labelling_is_off_where_selinux_runs(tmp_path, facts, expected):
    plan, _, _, _ = make(facts, "xpra-html5", tmp_path)
    runs = [st.argv for st in plan.steps if st.argv and st.argv[1:2] == ["run"]]
    assert runs, "expected container runs"
    for argv in runs:
        assert ("--security-opt=label=disable" in argv) is expected


def test_imod_programs_stay_in_the_foreground():
    # 3dmod and etomo put themselves in the background unless told not to (3dmod -W,
    # etomo --fg); the container would then stop as soon as it starts.
    cat = load_catalog()
    assert cat["imod"].command == ["3dmod", "-W"]
    assert cat["imod-etomo"].command == ["etomo", "--fg"]


@pytest.mark.parametrize("facts,mode", [(LAPTOP_LINUX, "x11"), (MAC, "xpra-html5")])
def test_java_tools_keep_settings_in_the_shared_home(facts, mode, tmp_path):
    # Java ignores $HOME; on the read-only root, etomo stops when it can't save settings.
    java = Tool(name="javatool", title="Java tool", image="registry.example/java:1", gui="java")
    _, text, _, _ = make(facts, mode, tmp_path, tool=java)
    assert "JAVA_TOOL_OPTIONS=-Duser.home=/home/biolaunch" in _app_run(text)

    _, text, _, _ = make(facts, mode, tmp_path)  # napari: a Qt tool, no Java
    assert "JAVA_TOOL_OPTIONS" not in _app_run(text)


@pytest.mark.parametrize(
    "mode,user_value,expected",
    [
        ("x11", None, False),
        ("x11", "1", True),
        ("xpra-html5", None, False),
        ("xpra-html5", "1", False),
    ],
)
def test_java_expects_window_frames_unless_the_user_says_otherwise(
    mode, user_value, expected, tmp_path, monkeypatch
):
    # Set on a desktop that frames its windows, this Java option puts menus and the
    # mouse pointer out of step (seen with etomo on Xfce). Only the user's own desktop
    # can need it, never Xpra's display inside the container.
    name = "_JAVA_AWT_WM_NONREPARENTING"
    monkeypatch.delenv(name, raising=False)
    if user_value:
        monkeypatch.setenv(name, user_value)
    java = Tool(name="javatool", title="Java tool", image="registry.example/java:1", gui="java")
    _, text, _, _ = make(LAPTOP_LINUX, mode, tmp_path, tool=java)
    assert (f"{name}=1" in _app_run(text)) is expected


def test_java_tools_may_use_three_quarters_of_the_container_memory(tmp_path):
    # Java's own default is a quarter: Fiji in a 32 GB container would get 8 GB.
    java = Tool(name="javatool", title="Java tool", image="registry.example/java:1", gui="java")
    _, text, _, _ = make(LAPTOP_LINUX, "x11", tmp_path, tool=java)
    assert "-XX:MaxRAMPercentage=75.0" in _app_run(text)


def test_java_heap_setting_is_accepted_by_old_java(tmp_path):
    # Java 8 (bundled with Fiji) refuses to start on "MaxRAMPercentage=75": the value
    # must be written with a decimal point. Java 8 before 8u191 doesn't know the
    # setting at all, and must be told to skip it rather than stop.
    java = Tool(name="javatool", title="Java tool", image="registry.example/java:1", gui="java")
    _, text, _, _ = make(LAPTOP_LINUX, "x11", tmp_path, tool=java)
    words = shlex.split(_app_run(text))
    (env,) = [w for w in words if w.startswith("JAVA_TOOL_OPTIONS=")]
    options = env.removeprefix("JAVA_TOOL_OPTIONS=").split()
    assert "-XX:MaxRAMPercentage=75" not in options
    assert "-XX:+IgnoreUnrecognizedVMOptions" in options


SMALL = Tool(name="small", title="Small", image="registry.example/s:1", min_memory_gb=4)


def _memory_warnings(plan):
    return [w for w in plan.warnings if "of memory" in w]


@pytest.mark.parametrize("vm_gb,warned", [(2, True), (3.9, True), (4, False), (16, False)])
def test_warns_when_the_engine_vm_is_smaller_than_the_tool_needs(vm_gb, warned, tmp_path):
    # Podman's machine starts at 2 GB: too little for a tool that needs 4 GB.
    mac = {**MAC_NO_XPRA}
    mac["runtimes"] = {"podman": replace(MAC_NO_XPRA["runtimes"]["podman"], vm_memory=vm_gb * 1e9)}
    plan, _, _, _ = make(mac, "xpra-html5", tmp_path, tool=SMALL)
    found = _memory_warnings(plan)
    assert bool(found) == warned
    if warned:
        assert "Give the container engine more memory" in found[0]


@pytest.mark.parametrize(
    "limit,warned", [("2g", True), ("3500m", True), ("4g", False), (None, False)]
)
def test_warns_when_the_memory_limit_is_smaller_than_the_tool_needs(limit, warned, tmp_path):
    # 4g is 4 GiB (4.29 GB), enough for 4 GB; 3500m is 3.67 GB, not enough.
    # On Linux with no limit set, the tool can use the whole computer: no warning.
    plan, _, _, _ = make(LAPTOP_LINUX, "x11", tmp_path, tool=SMALL, memory=limit)
    found = _memory_warnings(plan)
    assert bool(found) == warned
    if warned:
        assert "Raise the memory limit" in found[0]


def test_fiji_needs_8_gb():
    assert load_catalog()["fiji-mobie"].min_memory_gb == 8


def test_muvis_align_runs_napari_on_biolaunchs_display_not_its_own_xpra(tmp_path):
    # The image's default command starts its own Xpra on 0.0.0.0:9876 with no
    # password. biolaunch must start the plugin instead, and never publish that port.
    tool = load_catalog()["muvis-align"]
    _, text, _, _ = make(LAPTOP_LINUX, "x11", tmp_path, tool=tool)
    app = _app_run(text)
    assert app.endswith("napari.run()'")
    assert "add_plugin_dock_widget" in app
    assert "xpra" not in app.split("muvis-align-xpra:", 1)[1]
    assert "9876" not in text

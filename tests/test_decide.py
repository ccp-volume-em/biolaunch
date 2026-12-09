"""Which way of showing a tool, and which engine, is chosen on each kind of computer."""

import pytest
from helpers import CLOUD_SSH, HPC_JOB, LAPTOP_LINUX, MAC, MAC_NO_XPRA, WINDOWS, host, rt

from biolaunch.catalog import Settings, load_catalog
from biolaunch.decide import choose_mode, choose_runtime, rank_modes

CAT = load_catalog()
NAPARI = CAT["napari-clemreg-empanada"]


def best(facts, tool=NAPARI, **kw):
    s = Settings()
    r = choose_runtime(facts, s)
    ranked = rank_modes(tool, facts, s, runtime=r, **kw)
    return r, ranked, choose_mode(ranked, "auto", False, lambda o: o[0].mode)[0]


@pytest.mark.parametrize(
    "facts,runtime,mode",
    [
        (LAPTOP_LINUX, "podman", "x11"),  # local desktop: native windows
        (MAC, "docker", "xpra-seamless"),  # Xpra client installed: native-looking windows
        (MAC_NO_XPRA, "podman", "xpra-html5"),  # nothing extra installed: the browser
        (WINDOWS, "podman", "xpra-html5"),
        (HPC_JOB, "apptainer", "xpra-html5"),  # remote: browser over an SSH tunnel
        (CLOUD_SSH, "docker", "xpra-html5"),
    ],
)
def test_mode_choice(facts, runtime, mode):
    r, _, m = best(host(**facts))
    assert (r, m) == (runtime, mode)


def test_x11_blocked_over_ssh_forwarding():
    f = host(
        display="localhost:10.0",
        display_ssh_forwarded=True,
        ssh_session=True,
        runtimes={"podman": rt("podman", rootless=True)},
    )
    _, ranked, m = best(f)
    x11 = next(o for o in ranked if o.mode == "x11")
    assert x11.blocked and "SSH" in x11.blocked
    assert m != "x11"


def test_headless_needs_a_command_for_gui_tools():
    _, ranked, _ = best(host(**HPC_JOB))
    assert next(o for o in ranked if o.mode == "headless").blocked
    _, _, m = best(host(**HPC_JOB), want_command=True)
    assert m == "headless"  # batch job with a command


def test_gui_tool_with_command_prefers_a_display_when_someone_is_there():
    _, _, m = best(host(**LAPTOP_LINUX, interactive=True), want_command=True)
    assert m == "x11"


def test_batch_tool_defaults_to_headless():
    _, _, m = best(host(**HPC_JOB), tool=CAT["volume-segmantics"])
    assert m == "headless"


def test_site_policy_blocks_modes():
    s = Settings(allowed_modes=["xpra-html5", "headless"])
    ranked = rank_modes(NAPARI, host(**LAPTOP_LINUX), s, runtime="podman")
    assert next(o for o in ranked if o.mode == "x11").blocked == "disabled by site policy"


def test_rootful_docker_avoided_on_shared_computers():
    f = host(
        shared_host=True,
        runtimes={"docker": rt("docker"), "apptainer": rt("apptainer", rootless=True)},
    )
    assert choose_runtime(f, Settings()) == "apptainer"


def test_a_running_engine_is_preferred_to_one_that_must_be_started():
    f = host(
        os="darwin",
        runtimes={
            "podman": rt("podman", desktop_vm=True, usable=False),
            "docker": rt("docker", desktop_vm=True),
        },
    )
    assert choose_runtime(f, Settings()) == "docker"


def test_no_engine_gives_a_helpful_message():
    with pytest.raises(SystemExit, match="doctor"):
        choose_runtime(host(), Settings())

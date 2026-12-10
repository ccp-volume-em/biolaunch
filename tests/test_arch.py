"""Processor types: native builds when they exist, clear warnings and emulation otherwise.

The expected answers come from the rules in docs/decisions.md ("Processor types and
emulation"), not from running the code: e.g. an Apple Silicon Mac (arm64) given a tool
that is only built for linux/amd64 must run that build, tell the engine so
(--platform linux/amd64), and warn that it is slower.
"""

from dataclasses import replace
from pathlib import Path

import pytest
from helpers import HPC_JOB, LAPTOP_LINUX, MAC, host, rt

from biolaunch import arch
from biolaunch.binds import Bind
from biolaunch.catalog import Settings, load_catalog
from biolaunch.cli import build_display_command
from biolaunch.doctor import arch_checks
from biolaunch.launcher import render_dry_run
from biolaunch.planner import Planner
from biolaunch.records import LaunchConfig
from biolaunch.runtimes.apptainer import ApptainerRenderer
from biolaunch.session import Session
from biolaunch.troubleshoot import explain_failure

NAPARI = load_catalog()["napari-clemreg-empanada"]  # catalogue: linux/amd64 only
MULTI = replace(NAPARI, title="Multi-arch napari", platforms=["linux/amd64", "linux/arm64"])
ARM_LINUX = dict(LAPTOP_LINUX, arch="aarch64")  # e.g. an ARM workstation, no emulator
ARM_LINUX_QEMU = dict(ARM_LINUX, binfmt=["qemu-x86_64"])


def plan_for(facts_kw, tmp_path, tool=NAPARI, mode="xpra-html5", **cfgkw):
    facts = host(**facts_kw)
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    s = Settings(
        display_sif=str(tmp_path / "display.sif"),
        display_image="registry.example/biolaunch-display:1",
        user_sif_store=str(tmp_path / "sif"),
    )
    runtime = next(iter(facts.runtimes))
    sess = Session.create(tool.name, mode, runtime, facts.user, facts.hostname)
    cfg = LaunchConfig(
        tool.name,
        mode=mode,
        runtime=runtime,
        binds=[Bind(str(work), "/work", "rw", role="work")],
        **cfgkw,
    )
    planner = Planner(tool, facts, s, sess, cfg)
    plan = planner.build()
    return planner, plan, render_dry_run(plan, sess)


def app_line(text):
    return next(ln for ln in text.splitlines() if "-app " in ln and " run " in ln)


def display_line(text):
    return next(ln for ln in text.splitlines() if "-display " in ln and " run " in ln)


@pytest.mark.parametrize(
    "given,expected",
    [("x86_64", "amd64"), ("AMD64", "amd64"), ("aarch64", "arm64"), ("linux/arm64/v8", "arm64")],
)
def test_processor_names_are_normalised(given, expected):
    assert arch.normalise(given) == expected


def test_mac_runs_intel_only_tool_under_emulation_with_a_clear_warning(tmp_path):
    _, plan, text = plan_for(MAC, tmp_path)
    assert "--platform linux/amd64" in app_line(text)
    assert "--platform" not in display_line(text)  # the display image is built natively
    assert plan.platform == "linux/amd64" and plan.emulated
    warning = " ".join(plan.warnings)
    assert "emulation" in warning and "1.5–2×" in warning and "Rosetta" in warning


def test_mac_runs_the_native_arm_build_when_there_is_one(tmp_path):
    _, plan, text = plan_for(MAC, tmp_path, tool=MULTI)
    assert "--platform" not in app_line(text)  # the engine picks linux/arm64 itself
    assert plan.platform == "linux/arm64" and not plan.emulated
    assert not any("emulation" in w for w in plan.warnings)


def test_intel_computer_is_unchanged(tmp_path):
    _, plan, text = plan_for(LAPTOP_LINUX, tmp_path, mode="x11")
    assert "--platform" not in text
    assert plan.platform == "linux/amd64" and not plan.emulated


def test_advanced_choice_can_force_the_emulated_build_and_says_native_is_faster(tmp_path):
    _, plan, text = plan_for(MAC, tmp_path, tool=MULTI, platform="linux/amd64")
    assert "--platform linux/amd64" in app_line(text)
    assert any("native linux/arm64 build exists" in w for w in plan.warnings)


def test_arm_linux_without_emulator_warns_that_launch_will_fail(tmp_path):
    _, plan, _ = plan_for(ARM_LINUX, tmp_path, mode="x11")
    joined = " ".join(plan.warnings)
    assert "exec format error" in joined and "qemu-user-static" in joined


def test_arm_linux_with_qemu_estimates_qemu_slowdown(tmp_path):
    _, plan, _ = plan_for(ARM_LINUX_QEMU, tmp_path, mode="x11")
    joined = " ".join(plan.warnings)
    assert "3–10×" in joined and "will probably fail" not in joined


def test_gpu_is_not_used_under_emulation(tmp_path):
    arm_gpu = dict(ARM_LINUX_QEMU, nvidia_gpu=True)
    arm_gpu["runtimes"] = {"podman": rt("podman", rootless=True, gpu_runtime=True)}
    _, plan, text = plan_for(arm_gpu, tmp_path, mode="x11", gpu="on")
    assert "nvidia.com/gpu" not in text
    assert any("GPU can't be used" in w for w in plan.warnings)


def test_apptainer_on_arm_cluster_pulls_the_intel_build_and_keeps_caches_apart(tmp_path):
    arm_hpc = dict(HPC_JOB, arch="aarch64", binfmt=["qemu-x86_64"])
    planner, plan, _ = plan_for(arm_hpc, tmp_path)
    _, sif = planner.image_for(NAPARI)
    assert plan.emulated and Path(sif).name == f"{NAPARI.cache_key}.sif"  # Intel key unchanged
    planner, _, _ = plan_for(arm_hpc, tmp_path, tool=MULTI)
    _, sif = planner.image_for(MULTI)
    assert Path(sif).name == f"{MULTI.cache_key}_arm64.sif"  # never mixed with Intel SIFs


def test_apptainer_pull_names_the_build():
    r = ApptainerRenderer(rt("apptainer"), host())
    assert r.pull("quay.io/x/y:1", "/tmp/y.sif", "amd64")[:4] == [
        "apptainer",
        "pull",
        "--arch",
        "amd64",
    ]
    assert "--arch" not in r.pull("quay.io/x/y:1", "/tmp/y.sif")


def test_exact_relaunch_repeats_the_recorded_build(tmp_path):
    digest = "sha256:" + "c" * 64
    _, plan, text = plan_for(
        MAC,
        tmp_path,
        tool=MULTI,
        image_digest=digest,
        exact=True,
        image_platform="linux/amd64",
    )
    assert "--platform linux/amd64" in app_line(text)
    assert any("Repeating the recorded launch exactly" in w for w in plan.warnings)


def test_build_defaults_to_this_computers_type_and_explains_the_advanced_option(tmp_path):
    argv, choice = build_display_command(host(**MAC), Settings(), tmp_path)
    assert argv[argv.index("--platform") + 1] == "linux/arm64"
    assert not choice.cross and not choice.warnings
    assert any("--platform linux/amd64,linux/arm64" in m for m in choice.messages)


def test_cross_build_warns_it_is_slow_and_not_for_this_computer(tmp_path):
    argv, choice = build_display_command(host(**MAC), Settings(), tmp_path, ["linux/amd64"])
    assert argv[argv.index("--platform") + 1] == "linux/amd64"
    joined = " ".join(choice.warnings)
    assert choice.cross and "much slower" in joined and "only under emulation" in joined


def test_multi_platform_build(tmp_path, monkeypatch):
    monkeypatch.setattr("biolaunch.cli.shutil.which", lambda n: "/usr/bin/podman")
    argv, choice = build_display_command(
        host(**MAC), Settings(), tmp_path, ["linux/amd64,linux/arm64"]
    )
    assert "--manifest" in argv and "linux/amd64,linux/arm64" in argv
    assert choice.platforms == ["linux/amd64", "linux/arm64"]


def test_apptainer_cannot_cross_build(tmp_path):
    with pytest.raises(SystemExit, match="own processor type"):
        build_display_command(host(**MAC), Settings(), tmp_path, ["linux/amd64"], sif="d.sif")


def test_setup_check_lists_emulated_tools():
    checks = arch_checks(host(**MAC), Settings(), [NAPARI, MULTI])
    emu = next(c for c in checks if c.name == "Emulation")
    assert emu.status == "warn" and NAPARI.title in emu.summary
    assert emu.summary.startswith("1 tool (") and MULTI.title not in emu.summary
    checks = arch_checks(host(**ARM_LINUX), Settings(), [NAPARI])
    emu = next(c for c in checks if c.name == "Emulation")
    assert emu.status == "fail" and emu.needs_admin


def test_setup_check_is_quiet_when_everything_is_native():
    checks = arch_checks(host(**LAPTOP_LINUX), Settings(), [NAPARI])
    assert [c.name for c in checks] == ["Processor type"]


@pytest.mark.parametrize(
    "error",
    [
        "no matching manifest for linux/arm64/v8 in the manifest list entries",
        "Error: choosing an image from manifest list: no image found in manifest list "
        "for architecture arm64",
    ],
)
def test_missing_build_errors_are_explained(error):
    assert "processor type" in explain_failure(error)


def test_illegal_instruction_is_explained():
    assert "native build" in explain_failure("Illegal instruction (core dumped)")

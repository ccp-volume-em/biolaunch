"""The display image built on this computer is rebuilt when its recipe changes."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers import MAC, host

from biolaunch import display
from biolaunch.catalog import Settings
from biolaunch.planner import PlanError, Planner


def recipe(tmp_path, dockerfile="FROM ubuntu:24.04\n", script="#!/bin/sh\n"):
    ctx = tmp_path / "display"
    ctx.mkdir()
    (ctx / "Dockerfile").write_text(dockerfile)
    (ctx / "biolaunch-display").write_text(script)
    return ctx


# --- fingerprint --------------------------------------------------------------


def test_fingerprint_of_one_file_worked_out_by_hand(tmp_path):
    (tmp_path / "a").write_bytes(b"x")
    # path "a", NUL, length "1", NUL, then the contents "x"
    assert display.recipe_fingerprint(tmp_path) == hashlib.sha256(b"a\x001\x00x").hexdigest()


def test_same_recipe_gives_same_fingerprint(tmp_path):
    one, two = tmp_path / "one", tmp_path / "two"
    one.mkdir(), two.mkdir()
    a, b = recipe(one), recipe(two)
    assert display.recipe_fingerprint(a) == display.recipe_fingerprint(b)


def test_changing_one_character_changes_the_fingerprint(tmp_path):
    ctx = recipe(tmp_path)
    before = display.recipe_fingerprint(ctx)
    (ctx / "biolaunch-display").write_text("#!/bin/bash\n")
    assert display.recipe_fingerprint(ctx) != before


def test_adding_a_file_changes_the_fingerprint(tmp_path):
    ctx = recipe(tmp_path)
    before = display.recipe_fingerprint(ctx)
    (ctx / "display.def").write_text("Bootstrap: docker\n")
    assert display.recipe_fingerprint(ctx) != before


def test_hidden_files_and_caches_dont_change_the_fingerprint(tmp_path):
    ctx = recipe(tmp_path)
    before = display.recipe_fingerprint(ctx)
    (ctx / ".DS_Store").write_bytes(b"\0")
    (ctx / "__pycache__").mkdir()
    (ctx / "__pycache__" / "x.pyc").write_bytes(b"\0")
    assert display.recipe_fingerprint(ctx) == before


# --- is the image current? -------------------------------------------------------


def labels(ctx=None, **extra):
    d = dict(extra)
    if ctx is not None:
        d[display.RECIPE_LABEL] = display.recipe_fingerprint(ctx)
    return json.dumps(d)


def test_image_built_from_this_recipe_is_current(tmp_path):
    ctx = recipe(tmp_path)
    assert display.is_current(labels(ctx, other="x"), ctx)


def test_image_without_the_label_is_out_of_date(tmp_path):
    # Built before biolaunch labelled the image, or with no labels at all.
    ctx = recipe(tmp_path)
    assert not display.is_current(labels(other="x"), ctx)
    assert not display.is_current("null", ctx)
    assert not display.is_current("", ctx)
    assert not display.is_current("not json", ctx)


def test_image_from_another_recipe_is_out_of_date(tmp_path):
    ctx = recipe(tmp_path)
    old = labels(ctx)
    (ctx / "biolaunch-display").write_text("#!/bin/sh\n# fixed\n")
    assert not display.is_current(old, ctx)


# --- build command ---------------------------------------------------------------


def test_build_labels_the_image_with_its_recipe(tmp_path):
    ctx = recipe(tmp_path)
    argv, _ = display.build_command(host(**MAC), Settings(), ctx, exe="podman")
    i = argv.index("--label")
    assert argv[i + 1] == f"{display.RECIPE_LABEL}={display.recipe_fingerprint(ctx)}"
    assert argv[0] == "podman" and argv[-1] == str(ctx)
    assert argv[argv.index("-t") + 1] == display.MANAGED_IMAGE


# --- planner: rebuild when needed -----------------------------------------------------


class Engine:
    """Stands in for podman: answers `image inspect` and records builds."""

    def __init__(self, inspect_rc=0, inspect_out="null", build_rc=0, build_err=""):
        self.inspect_rc, self.inspect_out = inspect_rc, inspect_out
        self.build_rc, self.build_err = build_rc, build_err
        self.calls = []

    def run(self, argv, **kw):
        self.calls.append(argv)
        if argv[1:3] == ["image", "inspect"]:
            return subprocess.CompletedProcess(argv, self.inspect_rc, self.inspect_out, "")
        if argv[1] == "build":
            return subprocess.CompletedProcess(argv, self.build_rc, "", self.build_err)
        if argv[1] == "pull":
            return subprocess.CompletedProcess(argv, 0, "", "")
        raise AssertionError(argv)

    @property
    def builds(self):
        return [a for a in self.calls if a[1] == "build"]


@pytest.fixture
def ensure(tmp_path, monkeypatch):
    ctx = recipe(tmp_path)
    monkeypatch.setattr(display, "recipe_dir", lambda: ctx)
    planner = SimpleNamespace(
        r=SimpleNamespace(exe="podman", pull=lambda ref: ["podman", "pull", ref]),
        f=host(**MAC),
        s=Settings(),
        rt_name="podman",
    )

    def run(engine, ref=display.MANAGED_IMAGE):
        monkeypatch.setattr("biolaunch.planner.subprocess.run", engine.run)
        Planner._ensure_display_image(planner, ref)
        return engine

    run.ctx = ctx
    return run


def test_current_image_is_used_as_it_is(ensure):
    engine = ensure(Engine(inspect_out=labels(ensure.ctx)))
    assert engine.builds == []


def test_image_from_an_earlier_recipe_is_rebuilt(ensure):
    engine = ensure(Engine(inspect_out=labels(other="x")))
    assert len(engine.builds) == 1
    assert f"{display.RECIPE_LABEL}={display.recipe_fingerprint(ensure.ctx)}" in engine.builds[0]


def test_missing_image_is_built(ensure):
    engine = ensure(Engine(inspect_rc=1))
    assert len(engine.builds) == 1


def test_a_failed_build_says_why(ensure):
    with pytest.raises(PlanError, match="(?s)Couldn't build the display image.*no network here"):
        ensure(Engine(inspect_rc=1, build_rc=1, build_err="step 5\nno network here"))


def test_administrators_own_local_image_is_never_rebuilt(ensure):
    engine = ensure(Engine(inspect_out="null"), ref="localhost/site-display:2")
    assert engine.builds == []
    with pytest.raises(PlanError, match="hasn't been built yet"):
        ensure(Engine(inspect_rc=1), ref="localhost/site-display:2")


def test_published_image_is_pulled_not_built(ensure):
    engine = ensure(Engine(inspect_rc=1), ref="quay.io/example/display:1")
    assert engine.builds == [] and ["podman", "pull", "quay.io/example/display:1"] in engine.calls


# --- the script that starts the display -----------------------------------------


@pytest.mark.skipif(sys.platform == "win32", reason="the script runs in a Linux container")
def test_display_starts_when_the_home_folder_cant_be_made(tmp_path):
    """Apptainer keeps the person's own HOME, which can't be made inside the image."""
    source = Path(__file__).parents[1] / "images" / "display" / "biolaunch-display"
    script = tmp_path / "biolaunch-display"
    # Keep the script's fixed /tmp folders inside this test's own folder.
    script.write_text(source.read_text().replace("/tmp/", f"{tmp_path}/"))
    (tmp_path / "file").touch()  # nothing can be made "inside" a file, even by root
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path / "file" / "ana"),
        "BL_STATE": str(tmp_path / "state"),
    }

    subprocess.run(["sh", str(script)], env=env, capture_output=True, timeout=30)

    assert (tmp_path / "xpra-home").is_dir()
    # It got as far as the next check: this test has no folder for the X display.
    assert "not writable" in (tmp_path / "state" / "display.failed").read_text()

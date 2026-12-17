"""Choosing between curated versions of a tool."""

import textwrap

import pytest

from biolaunch.catalog import load_catalog

A = "sha256:" + "a" * 64
B = "sha256:" + "b" * 64
C = "sha256:" + "c" * 64

VIEWER = f"""
tools:
  viewer:
    title: Viewer
    image: quay.io/lab/viewer:old
    python: /usr/bin/python3
    versions:
      - tag: "2.0"
        label: Current release
        digest: {A}
        python: /opt/venv/bin/python
      - tag: testing
        label: Newest build
        digest: {B}
        recommended: true
        python: /opt/venv/bin/python
        platforms: [linux/amd64, linux/arm64]
      - tag: "1.0"
        label: Last year's release
        digest: {C}
"""


def catalog(tmp_path, text=VIEWER):
    f = tmp_path / "extra.yaml"
    f.write_text(textwrap.dedent(text))
    return load_catalog(f)


def test_the_recommended_version_is_the_default(tmp_path):
    t = catalog(tmp_path)["viewer"]
    assert t.image == "quay.io/lab/viewer:testing"
    assert t.ref == f"quay.io/lab/viewer@{B}"
    assert t.python == "/opt/venv/bin/python"
    assert t.platforms == ["linux/amd64", "linux/arm64"]
    assert t.recommended.tag == "testing" and t.version.tag == "testing"
    assert [v.tag for v in t.versions] == ["2.0", "testing", "1.0"]


def test_choosing_a_version_uses_its_own_settings_only(tmp_path):
    t = catalog(tmp_path)["viewer"].with_version("1.0")
    assert t.ref == f"quay.io/lab/viewer@{C}"
    assert t.pinned
    # 1.0 changes nothing else, so it has the entry's own settings, not the
    # recommended version's Python or processor types.
    assert t.python == "/usr/bin/python3"
    assert t.platforms == ["linux/amd64"]


def test_empty_choice_means_the_recommended_version(tmp_path):
    t = catalog(tmp_path)["viewer"].with_version("1.0").with_version("")
    assert t.tag == "testing" and t.digest == B


def test_without_a_recommended_flag_the_first_version_is(tmp_path):
    text = VIEWER.replace("        recommended: true\n", "")
    t = catalog(tmp_path, text)["viewer"]
    assert t.tag == "2.0" and t.recommended.tag == "2.0"


def test_unknown_version_says_which_exist(tmp_path):
    with pytest.raises(ValueError, match="2.0, testing, 1.0"):
        catalog(tmp_path)["viewer"].with_version("0.9")


def test_a_tool_with_one_image_has_no_versions_to_choose(tmp_path):
    t = catalog(tmp_path, "tools:\n  one:\n    image: quay.io/lab/one:3\n")["one"]
    assert t.versions == [] and t.recommended is None
    assert t.with_version("") is t and t.with_version("3") is t
    with pytest.raises(ValueError, match="only one version"):
        t.with_version("4")


@pytest.mark.parametrize(
    ("broken", "message"),
    [
        (VIEWER.replace('"1.0"', '"2.0"'), "tag twice"),
        (VIEWER.replace("label: Current release", "label: x\n        recommended: true"), "one"),
        (VIEWER.replace("label: Current release", "label: x\n        colour: red"), "colour"),
        (VIEWER.replace('- tag: "1.0"', "- label: no tag"), "needs a tag"),
    ],
)
def test_mistakes_in_the_versions_list_are_reported(tmp_path, broken, message):
    with pytest.raises(ValueError, match=message):
        catalog(tmp_path, broken)


def test_port_in_the_registry_is_not_a_tag(tmp_path):
    text = VIEWER.replace("quay.io/lab/viewer:old", "registry.local:5000/viewer")
    t = catalog(tmp_path, text)["viewer"]
    assert t.image == "registry.local:5000/viewer:testing"
    assert t.ref == f"registry.local:5000/viewer@{B}"


# ---- which version a launch runs ----------------------------------------------


def launch(tmp_path, **cfgkw):
    from helpers import LAPTOP_LINUX, host

    from biolaunch.binds import WORK_TARGET, Bind
    from biolaunch.catalog import Settings
    from biolaunch.launcher import render_dry_run
    from biolaunch.prepare import prepare
    from biolaunch.records import LaunchConfig

    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    cfg = LaunchConfig(
        "viewer", mode="x11", binds=[Bind(str(work), WORK_TARGET, "rw", role="work")], **cfgkw
    )
    prep = prepare(
        cfg,
        catalog=catalog(tmp_path),
        facts=host(**LAPTOP_LINUX),
        settings=Settings(display_image="registry.example/display:1"),
    )
    text = render_dry_run(prep.plan, prep.session)
    prep.discard()
    return prep, text


def test_a_launch_runs_the_recommended_version_by_default(tmp_path):
    prep, text = launch(tmp_path)
    assert f"quay.io/lab/viewer@{B}" in text
    assert prep.cfg.image == "quay.io/lab/viewer:testing"
    assert prep.cfg.version == ""  # follows the recommendation next time too


def test_a_launch_runs_the_chosen_version(tmp_path):
    prep, text = launch(tmp_path, version="1.0")
    assert f"quay.io/lab/viewer@{C}" in text and B not in text
    assert prep.cfg.image == "quay.io/lab/viewer:1.0"
    assert prep.tool.python == "/usr/bin/python3"


def test_exact_relaunch_uses_the_recorded_versions_settings(tmp_path):
    # A record made when 1.0 was the default: repeating it exactly must use 1.0's
    # build and its settings, not today's recommended version's.
    older = "sha256:" + "d" * 64
    prep, text = launch(tmp_path, image="quay.io/lab/viewer:1.0", image_digest=older, exact=True)
    assert f"quay.io/lab/viewer@{older}" in text
    assert prep.tool.tag == "1.0" and prep.tool.python == "/usr/bin/python3"


def test_choosing_another_version_than_the_record_runs_the_choice(tmp_path):
    prep, text = launch(
        tmp_path,
        image="quay.io/lab/viewer:1.0",
        image_digest="sha256:" + "d" * 64,
        exact=True,
        version="2.0",
    )
    assert f"quay.io/lab/viewer@{A}" in text and "d" * 64 not in text
    assert any("Running version 2.0" in n for n in prep.notes)


def test_choosing_a_version_that_does_not_exist_stops_the_launch(tmp_path):
    from biolaunch.prepare import LaunchBlocked

    with pytest.raises(LaunchBlocked, match="no version '0.9'"):
        launch(tmp_path, version="0.9")


def test_the_record_keeps_the_chosen_version(tmp_path):
    from biolaunch.records import LaunchConfig

    cfg = LaunchConfig("viewer", version="1.0")
    assert LaunchConfig.from_dict(cfg.to_dict()).version == "1.0"
    assert "version" not in LaunchConfig("viewer").to_dict()  # older records unchanged


# ---- command line ------------------------------------------------------------------


def test_list_shows_versions_with_the_recommended_one_marked(tmp_path, monkeypatch, capsys):
    from biolaunch.cli import main

    f = tmp_path / "extra.yaml"
    f.write_text(textwrap.dedent(VIEWER))
    monkeypatch.setenv("BIOLAUNCH_CATALOG", str(f))
    main(["list"])
    out = capsys.readouterr().out
    assert "★ --tag testing" in out and "Newest build (recommended)" in out
    assert "  --tag 1.0" in out and "Last year's release" in out


def test_run_tag_chooses_the_version(tmp_path):
    from biolaunch.cli import _config_from_args, build_parser

    def parse(*argv):
        args = build_parser().parse_args(["run", "viewer", *argv])
        args.command = []  # main() sets this from anything after `--`
        return _config_from_args(args, catalog(tmp_path))

    assert parse("--tag", "1.0").version == "1.0"
    assert parse().version == ""

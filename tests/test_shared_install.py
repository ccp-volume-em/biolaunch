"""One installation for a group: shared settings, tool list and tool store.

Uses a fake ``apptainer`` that writes a small file, so nothing is downloaded.
"""

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import host, rt

from biolaunch import catalog, cli, display, doctor, fetch
from biolaunch.catalog import Settings, load_catalog, load_settings
from biolaunch.planner import Planner

DIGEST = "sha256:" + "ab" * 32
pytestmark = pytest.mark.skipif(sys.platform.startswith("win"), reason="Linux servers only")


@pytest.fixture
def site(tmp_path, monkeypatch):
    d = tmp_path / "group-site"
    d.mkdir()
    monkeypatch.setattr(catalog, "SITE_DIR", d)
    return d


@pytest.fixture
def apptainer(tmp_path):
    """A stand-in that logs its arguments and writes the requested file."""
    exe = tmp_path / "apptainer"
    exe.write_text(
        "#!/bin/sh\n"
        f'echo "$PWD|$APPTAINER_CACHEDIR|$*" >> {tmp_path}/calls\n'
        'case "$*" in *broken*) exit 1;; esac\n'
        'echo image > "$2"\n'
    )
    exe.chmod(0o755)
    facts = host(runtimes={"apptainer": rt("apptainer", rootless=True)})
    facts.runtimes["apptainer"].path = str(exe)
    return facts, lambda: (tmp_path / "calls").read_text().splitlines()


def tool(name="viewer", **kw):
    return catalog.Tool(name, name.title(), f"quay.io/lab/{name}:1.0", **kw)


# ---- settings -------------------------------------------------------------------


def test_one_site_file_gives_each_person_their_own_folders(site, monkeypatch):
    (site / "site.yaml").write_text(
        "homes_dir: /scratch/$USER/homes\n"
        "user_sif_store: /scratch/${USER}/sif\n"
        "apptainer_cachedir: ~/cache\n"
    )
    monkeypatch.setenv("HOME", "/home/ana")
    monkeypatch.setenv("USER", "ana")
    ana = load_settings()
    assert ana.homes_dir == "/scratch/ana/homes"
    assert ana.user_sif_store == "/scratch/ana/sif"
    assert ana.apptainer_cachedir == "/home/ana/cache"
    monkeypatch.setenv("USER", "ben")
    assert load_settings().homes_dir == "/scratch/ben/homes"


def test_a_missing_variable_is_explained_not_used_as_a_folder_name(site, monkeypatch):
    (site / "site.yaml").write_text("homes_dir: $GROUP_SCRATCH/homes\n")
    monkeypatch.delenv("GROUP_SCRATCH", raising=False)
    with pytest.raises(SystemExit, match="homes_dir.*site.yaml.*GROUP_SCRATCH"):
        load_settings()


# ---- which tools are offered ----------------------------------------------------


def test_a_site_chooses_which_builtin_tools_to_offer(site):
    (site / "catalog.yaml").write_text(
        "builtin_tools: [fiji-mobie, tool-removed-in-an-update]\n"
        "tools:\n  ours: {image: 'quay.io/lab/ours:1.0'}\n"
    )
    assert set(load_catalog()) == {"fiji-mobie", "ours"}


def test_all_builtin_tools_are_offered_unless_the_site_says(site):
    everything = set(load_catalog())
    (site / "catalog.yaml").write_text("tools:\n  ours: {image: 'quay.io/lab/ours:1.0'}\n")
    assert set(load_catalog()) == everything | {"ours"}


# ---- the shared store -----------------------------------------------------------


def test_fetched_files_are_the_ones_a_launch_uses(tmp_path):
    # The planner looks for these names itself: if they differ, everyone downloads a copy.
    store = tmp_path / "sif"
    t = tool(digest=DIGEST)
    item = fetch.wanted([t], store)[0]
    assert item.dest.name == "viewer_abababababababab.sif"  # tool, then 16 digits of the digest
    store.mkdir()
    item.dest.write_text("image")

    planner = Planner.__new__(Planner)
    planner.__dict__.update(
        apptainer=True,
        s=Settings(sif_store=str(store)),
        cfg=type("C", (), {"exact": False, "image_digest": None})(),
        choice=type("A", (), {"arch": "amd64"})(),
    )
    assert planner._image_for(t) == (f"quay.io/lab/viewer@{DIGEST}", str(item.dest))


def test_every_version_of_a_tool_is_fetched(tmp_path):
    t = load_catalog()["napari-clemreg-empanada"]
    assert len(fetch.wanted([t], tmp_path)) == len(t.versions) > 1


def test_fetch_downloads_only_what_is_missing(tmp_path, apptainer):
    facts, calls = apptainer
    settings = Settings(
        sif_store=str(tmp_path / "sif"), apptainer_cachedir="/scratch/admin/cache", min_free_gb=0
    )
    items = fetch.wanted([tool("one"), tool("two")], fetch.store_dir(settings))
    items[0].dest.parent.mkdir()
    items[0].dest.write_text("already here")
    assert fetch.fetch(items, facts, settings, say=lambda m: None) == []
    assert len(calls()) == 1
    assert "|/scratch/admin/cache|pull " in calls()[0]
    assert calls()[0].endswith("docker://quay.io/lab/two:1.0")
    assert items[0].dest.read_text() == "already here"
    fetch.fetch(items, facts, settings, refresh=True, say=lambda m: None)
    assert items[0].dest.read_text() == "image\n"


def test_the_group_can_read_shared_tools_but_not_change_them(tmp_path, apptainer):
    facts, _ = apptainer
    settings = Settings(sif_store=str(tmp_path / "sif"), min_free_gb=0)
    items = fetch.wanted([tool()], fetch.store_dir(settings))
    old = os.umask(0o077)  # a strict personal setting mustn't lock the group out
    try:
        fetch.fetch(items, facts, settings, say=lambda m: None)
    finally:
        os.umask(old)
    assert stat.S_IMODE(items[0].dest.stat().st_mode) == 0o640


def test_one_failed_download_doesnt_stop_the_rest_or_leave_pieces(tmp_path, apptainer):
    facts, _ = apptainer
    settings = Settings(sif_store=str(tmp_path / "sif"), min_free_gb=0)
    items = fetch.wanted([tool("broken"), tool("good")], fetch.store_dir(settings))
    failed = fetch.fetch(items, facts, settings, say=lambda m: None)
    assert [i.title for i in failed] == ["Broken"]
    assert [f.name for f in (tmp_path / "sif").glob("*.sif")] == ["good_1.0.sif"]
    assert not list((tmp_path / "sif").glob(".*.sif"))


def test_old_versions_are_listed_not_deleted(tmp_path):
    items = fetch.wanted([tool()], tmp_path)
    items[0].dest.write_text("current")
    old = tmp_path / "viewer_0.9.sif"
    old.write_text("previous")
    assert fetch.leftovers(items, tmp_path) == [old]
    assert old.exists()


def test_files_everyone_still_needs_are_never_called_unused(tmp_path):
    # People are told they can delete what's listed.
    items = fetch.wanted([tool()], tmp_path)
    shared_display = tmp_path / "biolaunch-display.sif"
    for f in (items[0].dest, tmp_path / "viewer_1.0_arm64.sif", shared_display):
        f.write_text("needed")
    assert fetch.leftovers(items, tmp_path, str(shared_display)) == []


def test_the_display_is_rebuilt_only_when_its_recipe_changes(tmp_path, apptainer, monkeypatch):
    facts, calls = apptainer
    settings = Settings(display_sif=str(tmp_path / "sif" / "display.sif"), min_free_gb=0)
    recipe = ["first"]
    monkeypatch.setattr(display, "recipe_fingerprint", lambda _ctx: recipe[0])
    for _ in range(2):
        assert fetch.fetch_display(facts, settings, say=lambda m: None)
    assert len(calls()) == 1
    # Built from the recipe's own folder, because it copies a file that sits beside it.
    assert calls()[0].split("|")[0] == os.path.realpath(display.recipe_dir())
    recipe[0] = "second"
    fetch.fetch_display(facts, settings, say=lambda m: None)
    assert len(calls()) == 2


# ---- the setup check -------------------------------------------------------------


@pytest.fixture
def check(tmp_path, monkeypatch):
    """What the setup check says about a display image at ``tmp_path/display.sif``."""
    monkeypatch.setattr(display, "recipe_fingerprint", lambda _ctx: "this version")
    return lambda sif=str(tmp_path / "display.sif"): doctor.display_sif_check(
        Settings(display_sif=sif)
    )


def test_no_display_setting_names_the_settings_file_in_use(check, site):
    c = check(sif=None)
    assert c.status == "warn"
    assert str(site / "site.yaml") in c.fix


def test_a_display_that_isnt_built_yet_says_to_run_fetch(check, tmp_path):
    c = check()
    assert c.status == "warn"
    assert "hasn't been built yet" in c.summary
    assert "biolaunch fetch" in c.fix
    assert "site.yaml" not in c.fix  # the setting is already right


@pytest.mark.parametrize(
    "recorded, status", [("this version", "ok"), ("another version", "warn"), (None, "info")]
)
def test_only_a_display_from_this_version_gets_a_tick(check, tmp_path, recorded, status):
    (tmp_path / "display.sif").write_text("image")
    if recorded:
        (tmp_path / "display.recipe").write_text(recorded + "\n")
    assert check().status == status


def test_a_display_with_no_record_says_what_to_do_in_the_line_people_see(check, tmp_path):
    (tmp_path / "display.sif").write_text("image")
    # `biolaunch doctor` prints the separate advice only for warnings and failures.
    assert "biolaunch fetch" in check().summary


def test_a_fetched_display_gets_a_tick(tmp_path, apptainer):
    settings = Settings(display_sif=str(tmp_path / "sif" / "display.sif"), min_free_gb=0)
    assert fetch.fetch_display(apptainer[0], settings, say=lambda m: None)
    assert doctor.display_sif_check(settings).status == "ok"


@pytest.mark.parametrize("code, status", [(0, "ok"), (1, "info")])
def test_build_display_records_the_version_only_if_it_worked(
    tmp_path, apptainer, monkeypatch, code, status
):
    sif = tmp_path / "display.sif"
    monkeypatch.setattr(cli, "detect", lambda: apptainer[0])

    def build(argv, cwd=None):
        sif.write_text("image")
        return code

    monkeypatch.setattr(cli.subprocess, "call", build)
    assert cli.main(["build-display", "--sif", str(sif)]) == code
    assert doctor.display_sif_check(Settings(display_sif=str(sif))).status == status


def test_without_apptainer_the_command_says_what_to_do(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "detect", lambda: host(runtimes={}))
    with pytest.raises(SystemExit, match="module load apptainer"):
        cli.main(["fetch", "fiji-mobie"])


# ---- the installer --------------------------------------------------------------

INSTALLER = Path(__file__).resolve().parents[1] / "packaging" / "linux" / "install-shared.sh"


@pytest.fixture
def install(tmp_path):
    """Run the installer with a stand-in ``uv`` that installs a one-line biolaunch."""
    tools = tmp_path / "tools"
    tools.mkdir()
    uv = tools / "uv"
    uv.write_text(
        '#!/bin/sh\nmkdir -p "$UV_TOOL_BIN_DIR"\n'
        'printf \'#!/bin/sh\\necho "$BIOLAUNCH_SITE_DIR"\\n\' > "$UV_TOOL_BIN_DIR/biolaunch"\n'
        'chmod 700 "$UV_TOOL_BIN_DIR/biolaunch"\n'
    )
    uv.chmod(0o755)
    group = str(os.getgid())

    def run(version="1.0.0", *extra, prefix=tmp_path / "shared"):
        return subprocess.run(
            ["sh", INSTALLER, "--prefix", prefix, "--group", group, "--version", version, *extra],
            capture_output=True,
            text=True,
            env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}"},
        )

    return run


def test_the_group_can_run_the_app_and_nobody_else_can(install, tmp_path):
    r = install()
    assert r.returncode == 0, r.stderr
    shared = tmp_path / "shared"
    assert stat.S_IMODE(shared.stat().st_mode) & 0o777 == 0o750
    app = shared / "app" / "current" / "bin" / "biolaunch"
    assert stat.S_IMODE(app.stat().st_mode) == 0o750  # the stand-in made it 0700
    # The command people type always uses the group's settings.
    out = subprocess.run([shared / "bin" / "biolaunch"], capture_output=True, text=True)
    assert out.stdout.strip() == str(shared / "site")


def test_updating_and_going_back_keep_the_groups_settings(install, tmp_path):
    install("1.0.0")
    settings = tmp_path / "shared" / "site" / "site.yaml"
    settings.write_text("memory: 32g\n")
    current = tmp_path / "shared" / "app" / "current"
    install("1.1.0")
    assert os.readlink(current) == "1.1.0"
    install("1.0.0")
    assert os.readlink(current) == "1.0.0"
    assert settings.read_text() == "memory: 32g\n"


def test_starter_settings_give_each_person_their_own_folders(install, tmp_path, monkeypatch):
    assert install("1.0.0", "--personal", "/scratch/$USER").returncode == 0
    monkeypatch.setattr(catalog, "SITE_DIR", tmp_path / "shared" / "site")
    monkeypatch.setenv("USER", "ana")
    s = load_settings()
    assert s.sif_store == str(tmp_path / "shared" / "sif")
    assert s.homes_dir == "/scratch/ana/biolaunch/homes"
    assert set(load_catalog())  # the starter tool list still offers the built-in tools


def test_one_shared_personal_folder_is_refused(install):
    r = install("1.0.0", "--personal", "/scratch/everyone")
    assert r.returncode == 1
    assert "$USER" in r.stderr


def test_a_folder_already_in_use_is_left_alone(install, tmp_path):
    lab = tmp_path / "lab"
    lab.mkdir(mode=0o755)
    (lab / "data.txt").write_text("someone's work")
    r = install(prefix=lab)
    assert r.returncode == 1
    assert "already has other files" in r.stderr
    assert stat.S_IMODE(lab.stat().st_mode) == 0o755

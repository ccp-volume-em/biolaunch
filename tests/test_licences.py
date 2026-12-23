"""A tool that needs a licence accepted asks the person, and never says yes for them."""

import os

import pytest
from helpers import LAPTOP_LINUX, host

from biolaunch import cli, licences
from biolaunch.binds import WORK_TARGET, Bind
from biolaunch.catalog import Settings, Tool, load_catalog
from biolaunch.launcher import render_dry_run
from biolaunch.prepare import LicenceNeeded, prepare
from biolaunch.records import LaunchConfig
from biolaunch.troubleshoot import explain_failure

AGREES = "AGREE_TO_MATLAB_RUNTIME_LICENSE=yes"
MATLAB = load_catalog()["mib2"].licence


def commands(tmp_path, tool="mib2", **kw):
    """The commands a launch would run."""
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    cfg = LaunchConfig(tool, mode="x11", binds=[Bind(str(work), WORK_TARGET, "rw", role="work")])
    prep = prepare(cfg, facts=host(**LAPTOP_LINUX), settings=Settings(), **kw)
    prep.discard()
    return render_dry_run(prep.plan, prep.session)


def test_mib_cannot_launch_until_its_licence_is_accepted(tmp_path):
    with pytest.raises(LicenceNeeded, match="https://mib.helsinki.fi/Matlab_MCR_license.txt"):
        commands(tmp_path)


def test_agreeing_to_folder_risks_does_not_accept_a_licence(tmp_path):
    with pytest.raises(LicenceNeeded):
        commands(tmp_path, confirmed=True)


def test_once_accepted_the_container_is_told(tmp_path):
    licences.accept(MATLAB)
    assert AGREES in commands(tmp_path)


def test_a_preview_needs_no_licence_and_does_not_claim_one(tmp_path):
    assert AGREES not in commands(tmp_path, preview=True)


def test_other_tools_are_not_told_about_the_licence(tmp_path):
    licences.accept(MATLAB)
    assert "AGREE_TO" not in commands(tmp_path, "fiji-mobie")


def test_changed_terms_are_asked_about_again():
    licences.accept(MATLAB)
    moved = licences.Licence(MATLAB.name, "https://example.org/new.txt", MATLAB.agree_env)
    assert licences.is_accepted(MATLAB)
    assert not licences.is_accepted(moved)


@pytest.mark.parametrize("text", ["{not yaml", "[]", "accepted: yes", "accepted: [1]"])
def test_a_damaged_file_means_not_accepted(tmp_path, text):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "licences.yaml").write_text(text, encoding="utf-8")
    assert not licences.is_accepted(MATLAB)
    licences.accept(MATLAB)
    assert licences.is_accepted(MATLAB)


@pytest.mark.parametrize(
    "licence", [{"name": "x"}, {"name": "x", "url": "javascript:x", "agree_env": "Y"}]
)
def test_a_mistake_in_the_catalogue_is_explained(licence):
    with pytest.raises(ValueError, match="licence"):
        Tool("t", "T", "x/t:1", licence=licence)


@pytest.fixture
def run_mib(tmp_path, monkeypatch):
    """Run ``biolaunch run mib2 --yes`` without a container; return its exit code."""

    def run(interactive, answer=None):
        def reply(_question):
            assert answer is not None, "asked a question nobody can answer"
            return answer

        monkeypatch.setattr("builtins.input", reply)
        facts = host(**{**LAPTOP_LINUX, "interactive": interactive})
        monkeypatch.setattr(cli, "detect", lambda: facts)
        monkeypatch.setattr(cli.launcher, "execute", lambda *a, **k: 0)
        return cli.main(["run", "mib2", "--yes", "--mode", "x11", "--work", str(tmp_path / "w")])

    return run


def test_the_command_line_remembers_a_yes(run_mib):
    assert run_mib(True, "yes") == 0
    assert licences.is_accepted(MATLAB)
    assert run_mib(True) == 0  # not asked again


def test_the_command_line_stops_on_a_no(run_mib):
    assert run_mib(True, "no") == 2
    assert not licences.is_accepted(MATLAB)


def test_a_batch_job_stops_and_says_what_to_do(run_mib, capsys):
    assert run_mib(False) == 2
    assert not licences.is_accepted(MATLAB)
    assert "biolaunch run mib2" in capsys.readouterr().err


def test_mibs_own_message_is_explained():
    log = (
        "Error: Set Environment variable 'AGREE_TO_MATLAB_RUNTIME_LICENSE' to 'yes' to use "
        "MATLAB Runtime."
    )
    assert "licence" in explain_failure(log)


@pytest.mark.parametrize("accepts", [True, False])
def test_the_app_starts_mib_only_after_a_yes(accepts, tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    app = widgets.QApplication.instance() or widgets.QApplication([])
    from biolaunch.gui import app as gui

    monkeypatch.setattr(gui, "_detect_host", lambda: host(**LAPTOP_LINUX))
    # No background checks: they would run this pretend computer's Podman for real, and
    # where it's missing, open a "Checks failed" box during a later test and wait forever.
    monkeypatch.setattr(gui, "run_async", lambda *a, **k: None)
    started = []
    monkeypatch.setattr(gui.launcher, "start_background", lambda *a: started.append(a) or 1)

    def click(box):
        wanted = "I accept the licence" if accepts else "Cancel"
        next(b for b in box.buttons() if b.text().replace("&", "") == wanted).click()

    monkeypatch.setattr(gui.QMessageBox, "exec", click)
    work = tmp_path / "work"
    work.mkdir()
    w = gui.MainWindow()
    try:
        w.facts = gui.detect()
        binds = [Bind(str(work), WORK_TARGET, "rw", role="work")]
        w.launch(LaunchConfig("mib2", mode="x11", binds=binds), confirmed=False)
        assert bool(started) is accepts
        assert licences.is_accepted(MATLAB) is accepts
    finally:
        w.quitting = True
        w.timer.stop()
        w.close()
        app.processEvents()

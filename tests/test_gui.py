"""Desktop app smoke tests, run without a screen (Qt 'offscreen')."""

import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from helpers import LAPTOP_LINUX, MAC, host  # noqa: E402

from biolaunch.binds import WORK_TARGET, Bind  # noqa: E402
from biolaunch.catalog import Settings, load_catalog  # noqa: E402
from biolaunch.records import LaunchConfig  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def dialog_for(qapp, tmp_path, monkeypatch):
    from biolaunch.gui.launch_dialog import LaunchDialog

    home = tmp_path / "home"
    (home / ".ssh").mkdir(parents=True)
    (home / "results").mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))  # Windows reads this one
    tool = load_catalog()["napari-clemreg-empanada"]

    def make(binds):
        cfg = LaunchConfig(
            tool.name, binds=[*binds, Bind(str(home / "results"), WORK_TARGET, "rw", role="work")]
        )
        return LaunchDialog(tool, host(**LAPTOP_LINUX), Settings(), cfg), home

    return make


def test_safe_folders_can_launch(dialog_for, tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    d, _ = dialog_for([Bind(str(data))])
    assert d.launch_btn.isEnabled()
    assert not d.agree.isVisible()


def test_risky_folder_needs_ticking_the_box(dialog_for):
    d, home = dialog_for([])
    d._add_row(Bind(str(home), "/data/home", "rw"))
    d.check()
    assert not d.launch_btn.isEnabled()
    d.agree.setChecked(True)
    assert d.launch_btn.isEnabled()


def test_blocked_folder_can_never_launch(dialog_for, tmp_path):
    d, _ = dialog_for([Bind(str(tmp_path / "missing"))])
    d.agree.setChecked(True)
    assert not d.launch_btn.isEnabled()


def test_data_folders_default_to_read_only(dialog_for, tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    d, _ = dialog_for([])
    d._add_row(Bind(str(data)))
    assert {b.target: b.mode for b in d.binds()}["/data/data"] == "ro"


def test_main_window_builds_without_a_container_engine(qapp, monkeypatch):
    from biolaunch.gui import app as gui

    monkeypatch.setattr(gui, "_detect_host", lambda: host())
    w = gui.MainWindow()
    try:
        labels = [w.tabs.tabText(i) for i in range(w.tabs.count())]
        assert labels[:4] == ["Tools", "Running", "Storage", "Setup check"]
    finally:
        w.quitting = True
        w.timer.stop()
        w.close()


def test_launch_window_warns_about_emulation_on_an_arm_mac(qapp, tmp_path):
    from helpers import MAC

    from biolaunch.gui.launch_dialog import LaunchDialog

    tool = load_catalog()["napari-clemreg-empanada"]  # built for linux/amd64 only
    d = LaunchDialog(tool, host(**MAC), Settings(), LaunchConfig(tool.name))
    assert d.emulated and "emulation" in d.arch_note.text()
    assert d.platform.currentData() == "auto"
    assert d.platform.findData("linux/arm64") >= 0  # offered, marked "not listed"
    assert d.current_config().platform == "auto"


def test_install_offer_runs_the_package_manager(qapp, monkeypatch):
    from biolaunch import doctor
    from biolaunch.gui import app as gui

    monkeypatch.setattr(gui, "_detect_host", lambda: host())
    w = gui.MainWindow()
    try:
        inst = doctor.EngineInstall("Podman Desktop", ["brew", "x"], "https://example", "Then…")
        started = []
        monkeypatch.setattr(gui.doctor, "engine_install", lambda osn, **_: inst)
        monkeypatch.setattr(gui.doctor, "start_engine_install", lambda *a: started.append(a))
        w.facts = host(os="darwin")
        w.offer_engine_install()
        install = next(b for b in w.engine_box.buttons() if b.text() == "Install Podman Desktop")
        assert install.isVisibleTo(w.engine_box)
        install.click()
        assert started == [("darwin", inst)]
    finally:
        w.quitting = True
        w.timer.stop()
        w.close()


def test_install_offer_without_a_package_manager_only_links_the_download(qapp, monkeypatch):
    from biolaunch import doctor
    from biolaunch.gui import app as gui

    monkeypatch.setattr(gui, "_detect_host", lambda: host())
    w = gui.MainWindow()
    try:
        inst = doctor.EngineInstall("Podman Desktop", [], "https://example", "Then…")
        monkeypatch.setattr(gui.doctor, "engine_install", lambda osn, **_: inst)
        w.facts = host(os="windows")
        w.offer_engine_install()
        texts = {b.text(): b.isVisibleTo(w.engine_box) for b in w.engine_box.buttons()}
        assert texts["Install Podman Desktop"] is False
        assert texts["Open download page"] is True
    finally:
        w.quitting = True
        w.timer.stop()
        w.close()


# ---- choosing a version ---------------------------------------------------------

VERSIONS = """
tools:
  viewer:
    title: Viewer
    image: quay.io/lab/viewer
    versions:
      - tag: "2.0"
        label: Current release
        digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      - tag: testing
        label: Newest build
        recommended: true
        digest: sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
        gpu: required
"""


@pytest.fixture
def versions_dialog(qapp, tmp_path):
    from biolaunch.gui.launch_dialog import LaunchDialog

    f = tmp_path / "cat.yaml"
    f.write_text(VERSIONS)
    tool = load_catalog(f)["viewer"]
    work = tmp_path / "results"
    work.mkdir()

    def make(**cfgkw):
        cfg = LaunchConfig(
            "viewer", binds=[Bind(str(work), WORK_TARGET, "rw", role="work")], **cfgkw
        )
        return LaunchDialog(tool, host(**LAPTOP_LINUX), Settings(), cfg)

    return make


def test_version_choice_starts_on_the_recommended_one(versions_dialog):
    d = versions_dialog()
    assert d.version.currentData() == "testing"
    assert d.version.currentText() == "★ testing: Newest build (recommended)"
    assert d.version.itemText(0) == "2.0: Current release"
    assert d.current_config().version == ""  # follows the recommendation
    assert "GPU (required)" in d.gpu_label.text()


def test_choosing_another_version_is_kept_in_the_launch_config(versions_dialog):
    d = versions_dialog()
    d.version.setCurrentIndex(d.version.findData("2.0"))
    assert d.current_config().version == "2.0"
    assert "quay.io/lab/viewer:2.0" in d.sub.text()
    assert "GPU (optional)" in d.gpu_label.text()  # 2.0 keeps the entry's own setting


def test_exactly_the_same_only_applies_to_the_recorded_version(versions_dialog):
    d = versions_dialog(
        image="quay.io/lab/viewer:2.0", image_digest="sha256:" + "d" * 64, exact=True
    )
    assert d.version.currentData() == "2.0"
    assert d.exact.isChecked() and d.exact.isEnabled()
    d.version.setCurrentIndex(d.version.findData("testing"))
    assert not d.exact.isChecked() and not d.exact.isEnabled()
    assert d.current_config().image_digest is None


def test_long_warnings_never_squeeze_the_folder_table(qapp, tmp_path):
    # On a Mac (larger font) the processor warning for an Intel-only tool runs to
    # several lines. The folder table must still show a few rows, and the warning
    # must not be cut off: what doesn't fit scrolls instead.
    from PySide6.QtGui import QFont

    from biolaunch.gui.launch_dialog import LaunchDialog

    old = qapp.font()
    qapp.setFont(QFont(old.family(), 13))
    try:
        work = tmp_path / "results"
        work.mkdir()
        tool = load_catalog()["fiji-mobie"]
        cfg = LaunchConfig(tool.name, binds=[Bind(str(work), WORK_TARGET, "rw", role="work")])
        d = LaunchDialog(tool, host(**MAC), Settings(), cfg)
        d.resize(900, 720)  # the old fixed size, smaller than everything needs
        d.show()
        qapp.processEvents()
        row = d.table.verticalHeader().defaultSectionSize()
        assert d.table.viewport().height() >= 4 * row  # room for four folders
        warning = next(w for w in d.findChildren(QtWidgets.QLabel) if "emulation" in w.text())
        assert warning.height() >= warning.heightForWidth(warning.width())
        d.close()
    finally:
        qapp.setFont(old)


@pytest.mark.parametrize(
    "frame, inner, available, size, corner",
    [
        # The bug: a 1218-pixel-high window under a 37-pixel title bar, on a screen
        # whose free area is 1218 high below a 37-pixel panel. The buttons hung off
        # the bottom; 1218 - 37 = 1181 leaves room for the title bar.
        ((388, 37, 1200, 1255), (1196, 1218), (0, 37, 2000, 1218), (1196, 1181), (388, 37)),
        # Already fits: nothing changes.
        ((100, 100, 906, 757), (900, 720), (0, 0, 1920, 1080), (900, 720), (100, 100)),
        # Small enough but hanging off the bottom right: slide it back, keep its size.
        # 1000 - 506 = 494 and 800 - 437 = 363.
        ((500, 400, 506, 437), (500, 400), (0, 0, 1000, 800), (500, 400), (494, 363)),
        # Above and left of the free area (e.g. under a top panel): move it in.
        ((-50, 10, 506, 437), (500, 400), (0, 30, 1000, 800), (500, 400), (0, 30)),
    ],
)
def test_launch_window_fits_on_screen_with_its_title_bar(
    qapp, frame, inner, available, size, corner
):
    from PySide6.QtCore import QPoint, QRect, QSize

    from biolaunch.gui.launch_dialog import keep_on_screen

    got = keep_on_screen(QRect(*frame), QSize(*inner), QRect(*available))
    assert got == (QSize(*size), QPoint(*corner))


def test_launch_window_opens_inside_the_screen(qapp, dialog_for):
    d, _ = dialog_for([])
    d.show()
    qapp.processEvents()
    assert d.screen().availableGeometry().contains(d.frameGeometry())
    d.close()


def test_the_default_results_folder_is_made_so_the_first_launch_works(qapp, tmp_path, monkeypatch):
    # Opened from the Finder or Start menu, the app starts in the home folder, so it
    # offers ~/biolaunch-work. A brand-new user doesn't have it yet.
    from biolaunch.gui.launch_dialog import LaunchDialog

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.chdir(home)
    tool = load_catalog()["fiji-mobie"]
    d = LaunchDialog(tool, host(**LAPTOP_LINUX), Settings(), LaunchConfig(tool.name))
    d.check()
    assert (home / "biolaunch-work").is_dir()
    assert [b.host for b in d.binds() if b.role == "work"] == [str(home / "biolaunch-work")]
    assert d.launch_btn.isEnabled()


@pytest.mark.parametrize("size", [16, 288, 1024])
def test_app_icon_is_the_cube_logo(qapp, size):
    # Points in the logo's 288 × 288 design, away from the blobs and edges: the
    # peach top, the lighter left face and the darker right face, and a corner
    # outside the cube that stays see-through.
    from biolaunch.gui.common import app_icon

    img = app_icon(size).pixmap(size, size).toImage()
    assert (img.width(), img.height()) == (size, size)

    def colour(x, y):
        return img.pixelColor(round(x * size / 288), round(y * size / 288))

    assert colour(4, 4).alpha() == 0
    if size >= 288:
        assert colour(144, 112).name() == "#fcc6a3"
        assert colour(40, 150).name() == "#f9b785"
        assert colour(250, 190).name() == "#b5835d"


def test_log_window_follows_new_output(qapp, tmp_path):
    from biolaunch.gui.log_window import LogWindow

    log = tmp_path / "s.log"
    log.write_text("» start napari\n", encoding="utf-8")
    w = LogWindow("Log", str(log))
    try:
        assert w.text.toPlainText() == "» start napari\n"
        with log.open("a", encoding="utf-8") as fh:
            fh.write("Downloading model\r\x1b[32mDownloaded model\x1b[0m\n")
        w.refresh()
        assert w.text.toPlainText() == "» start napari\nDownloaded model\n"
    finally:
        w.timer.stop()
        w.close()


def test_a_new_launch_can_show_its_log_straight_away(qapp, monkeypatch, tmp_path):
    from biolaunch.gui import app as gui
    from biolaunch.session import Session

    monkeypatch.setenv("BIOLAUNCH_STATE_DIR", str(tmp_path))
    monkeypatch.setattr(gui, "_detect_host", lambda: host())
    log = tmp_path / "logs" / "ana-napari-1.log"
    log.parent.mkdir()
    log.write_text("Error: could not start\n", encoding="utf-8")
    Session(
        "ana-napari-1",
        "napari-clemreg-empanada",
        "x11",
        "podman",
        "ana",
        "ws1",
        "",
        status="failed",
        message="Couldn't start",
        log=str(log),
    ).save()
    w = gui.MainWindow()
    try:
        w.refresh_sessions()
        assert not w.btn_log.isEnabled()  # nothing selected yet
        w.select_session("ana-napari-1")
        assert w.btn_log.isEnabled()
        w.show_log()
        w.show_log()  # a second click brings the same window forward
        assert list(w._log_windows) == ["ana-napari-1"]
        assert "could not start" in w._log_windows["ana-napari-1"].text.toPlainText()
    finally:
        for win in list(w._log_windows.values()):
            win.timer.stop()
            win.close()
        w.quitting = True
        w.timer.stop()
        w.close()


@pytest.fixture
def running_tab(qapp, monkeypatch):
    """A main window, and a function that saves a session with a living supervisor."""
    from biolaunch.gui import app as gui
    from biolaunch.session import Session

    monkeypatch.setattr(gui, "_detect_host", lambda: host())

    def add(sid, created, status="running", supervisor=None):
        s = Session(sid, "imod", "x11", "podman", "ana", "ws1", "", status=status)
        s.created = created
        s.supervisor_pid = supervisor or os.getpid()
        s.save()
        return s

    w = gui.MainWindow()
    w.timer.stop()
    yield w, add
    w.quitting = True
    w.close()


def answer_stop(monkeypatch, answer, meanwhile=lambda: None):
    """Answer the next questions with ``answer``; return the texts shown."""
    from biolaunch.gui import app as gui

    asked = []

    def warning(_parent, _title, text, *_):
        asked.append(text)
        meanwhile()
        return answer

    monkeypatch.setattr(gui.QMessageBox, "warning", warning)
    return asked


def test_selection_follows_the_tool_when_the_list_changes(running_tab):
    # The newest is listed first: "old" is row 1, then row 2, then row 0.
    w, add = running_tab
    now = time.time()
    add("old", now - 300)
    middle = add("middle", now - 200)
    w.refresh_sessions()
    w.select_session("old")
    newest = add("newest", now - 100)
    w.refresh_sessions()
    assert w._selected_session().id == "old"
    middle.save(status="stopped")
    newest.save(status="stopped")
    w.refresh_sessions()
    assert w._selected_session().id == "old"


def test_nothing_is_selected_once_the_selected_tool_leaves_the_list(running_tab):
    w, add = running_tab
    now = time.time()
    add("other", now - 300)
    gone = add("gone", now - 200)
    w.refresh_sessions()
    w.select_session("gone")
    gone.forget()
    w.refresh_sessions()
    assert w._selected_session() is None
    assert not w.btn_stop.isEnabled()


def test_the_buttons_match_the_highlighted_row_before_the_table_is_redrawn(running_tab):
    w, add = running_tab
    now = time.time()
    add("old", now - 300)
    w.refresh_sessions()
    w.select_session("old")
    add("newest", now - 100)
    w.current_sessions = w._sessions()  # read from disk, table not yet redrawn
    assert w._selected_session().id == "old"


def test_stop_asks_about_the_selected_tool_then_stops_it(running_tab, monkeypatch):
    from biolaunch.session import Session

    w, add = running_tab
    now = time.time()
    chosen, other = add("chosen", now - 300), add("other", now - 200)
    w.refresh_sessions()
    w.select_session("chosen")
    asked = answer_stop(monkeypatch, QtWidgets.QMessageBox.Cancel)
    w.stop_session()
    assert w.catalog["imod"].title in asked[0]
    assert not chosen.stop_request.exists()
    answer_stop(monkeypatch, QtWidgets.QMessageBox.Yes)
    w.stop_session()
    assert chosen.stop_request.exists()
    assert Session.load("chosen").status == "stopping"
    assert not other.stop_request.exists()


def test_a_tool_that_ends_while_being_asked_about_stays_finished(running_tab, monkeypatch):
    from biolaunch.session import Session

    w, add = running_tab
    s = add("s1", time.time() - 60)
    w.refresh_sessions()
    w.select_session("s1")
    answer_stop(monkeypatch, QtWidgets.QMessageBox.Yes, lambda: s.save(status="stopped"))
    w.stop_session()
    assert Session.load("s1").status == "stopped"
    assert not s.stop_request.exists()


def test_clear_finished_keeps_lost_tools(running_tab):
    from biolaunch.session import Session

    w, add = running_tab
    now = time.time()
    no_such_process = 2**31 - 1
    add("lost", now - 60, supervisor=no_such_process)
    add("done", now - 60, status="stopped")
    add("broken", now - 60, status="failed")
    w.refresh_sessions()
    w.clear_finished()
    assert [(s.id, s.status) for s in w.current_sessions] == [("lost", "lost")]
    assert Session.load("done") is None

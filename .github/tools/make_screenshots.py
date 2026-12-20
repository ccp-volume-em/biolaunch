"""Make the documentation's screenshots of the desktop app.

Run it after changing anything people see in the app, and commit the pictures it
changes in docs/images/:

    python .github/tools/make_screenshots.py

It needs no screen and no container engine. Every picture shows the same made-up
computer, so pictures change only when the app does: a user "ana" on Linux with
Docker running, a project folder, a few launches in her history, and one tool
open. Nothing from your own computer (folders, history, sessions) appears in them.

On GitHub, the "Screenshots" workflow runs this after every change to main and
opens a pull request when a picture comes out different. Fonts differ between
computers, so pictures made on yours will differ slightly from GitHub's; either
can be committed.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "images"
FAKE_HOME = "/home/ana"
# 9 December 2026, 09:20 UTC: fixed, so times in the pictures never change.
NOW = 1796808000.0
GB = 1_000_000_000

SHOTS = {
    "tools.png": "The Tools tab",
    "running.png": "The Running tab, with one tool open",
    "storage.png": "The Storage tab",
    "setup-check.png": "The Setup check tab",
    "admin.png": "The Admin tab, listing three people's sessions",
    "launch-dialog.png": "The launch window for napari",
    "launch-dialog-warning.png": "The launch window asking for agreement to share the home folder",
}


def _prepare_environment(tmp: Path) -> Path:
    """Point biolaunch at empty settings, history and data folders, and a fake home."""
    home = tmp / "home" / "ana"
    for d in ("proj/em-volume", "proj/biolaunch-records"):
        (home / d).mkdir(parents=True)
    # Makes sharing the whole home folder need agreement, as on a real Linux desktop.
    (home / ".Xauthority").write_text("")
    for var, name in (
        ("BIOLAUNCH_CONFIG_DIR", "config"),
        ("BIOLAUNCH_DATA_DIR", "data"),
        ("BIOLAUNCH_STATE_DIR", "state"),
        ("BIOLAUNCH_SITE_DIR", "site"),
    ):
        os.environ[var] = str(tmp / name)
    os.environ.pop("BIOLAUNCH_CATALOG", None)
    os.environ["HOME"] = os.environ["USERPROFILE"] = str(home)
    os.environ["TZ"] = "UTC"
    if hasattr(time, "tzset"):
        time.tzset()
    # The launch window shrinks to fit its screen, and the offscreen platform's
    # default screen is smaller than the pictures.
    screens = tmp / "screens.json"
    screens.write_text(
        json.dumps({"screens": [{"name": "docs", "width": 1920, "height": 1200, "logicalDpi": 96}]})
    )
    os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={screens}"
    return home


def _facts():
    from biolaunch.detect import HostFacts, RuntimeInfo

    return HostFacts(
        os="linux",
        arch="x86_64",
        hostname="ws1",
        user="ana",
        uid=1000,
        gid=1000,
        interactive=True,
        host_xauth=False,
        display=":0",
        display_local=True,
        x11_socket_dir="/tmp/.X11-unix",
        runtimes={"docker": RuntimeInfo("docker", "docker", "29.1.0", usable=True)},
        host_xpra="6.2",
    )


def _history(home: Path) -> None:
    """A few launches in ana's history, and one Quick Access favourite."""
    from biolaunch import records
    from biolaunch.binds import WORK_TARGET, Bind
    from biolaunch.records import LaunchConfig

    proj = str(home / "proj")
    binds = [Bind(str(home / "proj/em-volume")), Bind(proj, WORK_TARGET, "rw", role="work")]
    launches = [
        ("ilastik", "xpra-seamless", "2026-12-08T16:40:00+0000"),
        ("fiji-mobie", "x11", "2026-12-09T08:31:00+0000"),
        ("napari-clemreg-empanada", "x11", "2026-12-09T09:14:00+0000"),
    ]
    for i, (tool, mode, created) in enumerate(launches):
        cfg = LaunchConfig(tool, mode=mode, binds=binds, created=created, session=f"ana-{i}")
        with mock.patch.object(records.time, "strftime", return_value=f"2026120{i}-0900{i}0"):
            records.save_record(cfg)
    records.add_favourite(
        LaunchConfig("napari-clemreg-empanada", mode="x11", binds=binds),
        "CLEM registration – HeLa set",
    )


def _session(home: Path):
    from biolaunch.session import Session

    return Session(
        id="ana-napari-clem-3fa2c1",
        tool="napari-clemreg-empanada",
        mode="x11",
        runtime="docker",
        user="ana",
        hostname="ws1",
        dir=str(home),
        status="running",
        message="Running",
        created=NOW - 6 * 60,
        updated=NOW,
    )


def _patches(home: Path) -> list:
    """Replace everything that would ask the real computer with fixed answers."""
    from biolaunch import doctor, resources, storage
    from biolaunch.gui import app, launch_dialog
    from biolaunch.resources import HostUsage, Usage
    from biolaunch.storage import StorageItem

    def now_async(fn, on_done, on_error=None):
        # Errors stop the script: the app would show them in a box that waits for a click.
        on_done(fn())

    sizes = {"logs": 3_400_000, "history": 180_000, "homes": 412_000_000}

    def dir_size(path: Path) -> int:
        return next((v for k, v in sizes.items() if k in Path(path).as_posix()), 0)

    engine_items = [
        StorageItem(f"docker:{kind}", f"Docker {kind.lower()}", "inside the container engine",
                    size, recl, can_clean=True,
                    clean_hint="unused items only; what running or ★ tools need is kept")
        for kind, size, recl in (
            ("Images", int(14.2 * GB), int(4.1 * GB)),
            ("Containers", 210_000_000, 0),
            ("Build cache", int(1.3 * GB), int(1.3 * GB)),
        )
    ]  # fmt: skip
    admin_rows = [
        {"id": f"{u}-{t}-{h}", "user": u, "tool": t, "runtime": "docker",
         "mem_used": m, "sources": ["registry", "docker", "process"]}
        for u, t, h, m in (
            ("alice", "napari-clemreg-empanada", "9a7fc5", int(3.1 * GB)),
            ("ben", "fiji-mobie", "ab9af9", int(1.2 * GB)),
            ("ana", "napari-clemreg-empanada", "3fa2c1", int(2.4 * GB)),
        )
    ]  # fmt: skip

    real_run = subprocess.run

    def fake_run(argv, *a, **kw):
        # Only biolaunch's own questions to the engine and to admin mode get made-up
        # answers; anything else (Python asking for the web browser) runs as normal.
        if "admin" in argv:
            return subprocess.CompletedProcess(argv, 0, json.dumps(admin_rows), "")
        if argv and Path(str(argv[0])).name in ("docker", "podman", "apptainer", "sudo"):
            return subprocess.CompletedProcess(argv, 0, "", "")
        return real_run(argv, *a, **kw)

    session = _session(home)
    return [
        mock.patch.object(app, "run_async", now_async),
        mock.patch.object(launch_dialog, "run_async", now_async, create=True),
        mock.patch.object(app, "detect", _facts),
        mock.patch.object(app.Session, "load_all", staticmethod(lambda: [session])),
        mock.patch.object(
            resources,
            "session_usage",
            lambda ss: {
                session.id: Usage(cpu_percent=38, mem_used=int(2.4 * GB), mem_limit=int(16 * GB))
            },
        ),  # fmt: skip
        mock.patch.object(
            resources, "host_usage", lambda: HostUsage(17, 8, int(9.6 * GB), int(32 * GB))
        ),
        mock.patch.object(doctor, "_registry_reachable", lambda *a: True),
        mock.patch.object(doctor.webbrowser, "get", lambda *a: object()),
        mock.patch.object(subprocess, "run", fake_run),
        mock.patch.object(doctor.display, "is_current", lambda *a: True),
        mock.patch.object(app.shutil, "which", lambda name: f"/usr/bin/{name}"),
        mock.patch.object(storage.shutil, "which", lambda name: f"/usr/bin/{name}"),
        mock.patch.object(
            storage, "_engine_df", lambda exe: engine_items if "docker" in exe else []
        ),
        mock.patch.object(
            storage,
            "free_space",
            lambda p: (
                (int(212 * GB), int(512 * GB))
                if "data" not in str(p)
                else (int(212 * GB), int(512 * GB))
            ),
        ),  # fmt: skip
        mock.patch.object(storage.paths, "dir_size", dir_size),
        mock.patch.object(app.admin, "is_admin", lambda: True),
        mock.patch.object(app, "__version__", _version()),
    ]


def _version() -> str:
    """The version in pyproject.toml, which an old development install may not report."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    return re.search(r'^version\s*=\s*"([^"]+)"', text, re.M).group(1)


def _aliases(tmp: Path) -> dict[str, str]:
    """Temporary folders, and the usual Linux folders to show in their place."""
    fake = {
        "home/ana": FAKE_HOME,
        "config": f"{FAKE_HOME}/.config/biolaunch",
        "data": f"{FAKE_HOME}/.local/share/biolaunch",
        "state": f"{FAKE_HOME}/.local/state/biolaunch",
        "site": "/etc/biolaunch",
    }
    out = {}
    for name, shown in fake.items():
        out[str(tmp / name)] = shown
        # macOS's temporary folder has two names (/var/… and /private/var/…).
        out[str(tmp / name).removeprefix("/private")] = shown
    return out


def _relabel(widget, aliases: dict[str, str]) -> None:
    """Show the temporary folders as ana's usual folders, everywhere in the window."""
    from PySide6.QtWidgets import QLabel, QLineEdit, QListWidget, QTableWidget, QTreeWidget

    # Longest first, so /tmp/x/home/ana isn't half-replaced by a shorter alias.
    pairs = sorted(aliases.items(), key=lambda kv: -len(kv[0]))

    def fix(text: str) -> str:
        for real, shown in pairs:
            text = text.replace(real, shown)
        return text

    def has(text: str) -> bool:
        return any(real in text for real, _ in pairs)

    for w in [widget, *widget.findChildren(object)]:
        if isinstance(w, QLabel) and has(w.text()):
            w.setText(fix(w.text()))
        elif isinstance(w, QLineEdit) and has(w.text()):
            w.setText(fix(w.text()))
        elif isinstance(w, QTableWidget):
            for r in range(w.rowCount()):
                for c in range(w.columnCount()):
                    if (it := w.item(r, c)) and has(it.text()):
                        it.setText(fix(it.text()))
        elif isinstance(w, QListWidget):
            for i in range(w.count()):
                if has(w.item(i).text()):
                    w.item(i).setText(fix(w.item(i).text()))
        elif isinstance(w, QTreeWidget):
            for i in range(w.topLevelItemCount()):
                it = w.topLevelItem(i)
                for c in range(it.columnCount()):
                    if has(it.text(c)):
                        it.setText(c, fix(it.text(c)))


def _save(widget, path: Path, aliases: dict[str, str], size: tuple[int, int]) -> None:
    from PySide6.QtWidgets import QApplication

    widget.resize(*size)
    widget.show()
    _relabel(widget, aliases)
    for _ in range(3):
        QApplication.processEvents()
    if not widget.grab().save(str(path)):
        raise SystemExit(f"Couldn't save {path}")


def make(out: Path = OUT, only: list[str] | None = None) -> list[Path]:
    """Make the screenshots in ``out``; return the files written.

    Parameters
    ----------
    out : Path
        Folder to write the PNG files to.
    only : list of str, optional
        File names (from ``SHOTS``) to make; all of them if not given.
    """
    out.mkdir(parents=True, exist_ok=True)
    wanted = only or list(SHOTS)
    with tempfile.TemporaryDirectory(prefix="biolaunch-shots-", ignore_cleanup_errors=True) as t:
        tmp = Path(t).resolve()
        saved_env = dict(os.environ)
        home = _prepare_environment(tmp)
        try:
            return _make(out, wanted, home)
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
            if hasattr(time, "tzset"):
                time.tzset()


def _make(out: Path, wanted: list[str], home: Path) -> list[Path]:
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication, QStyleFactory

    app = QApplication.instance() or QApplication([])
    # The same look on every computer: Qt's own style and, where installed, the same font.
    app.setStyle(QStyleFactory.create("Fusion"))
    app.setFont(QFont("DejaVu Sans", 9))
    _history(home)
    aliases = _aliases(home.parents[1])
    written: list[Path] = []
    with contextlib.ExitStack() as stack:
        for p in _patches(home):
            stack.enter_context(p)
        from biolaunch.binds import WORK_TARGET, Bind
        from biolaunch.catalog import load_catalog, load_settings
        from biolaunch.gui.app import MainWindow
        from biolaunch.gui.launch_dialog import LaunchDialog
        from biolaunch.records import LaunchConfig

        w = MainWindow()
        w.timer.stop()
        w._maybe_add_admin_tab()
        w.refresh_storage()
        w.admin_refresh()
        tabs = {"tools.png": 0, "running.png": 1, "storage.png": 2, "setup-check.png": 3,
                "admin.png": w.admin_tab_index}  # fmt: skip
        for name, index in tabs.items():
            if name in wanted:
                w.tabs.setCurrentIndex(index)
                if name == "running.png":
                    w.sessions_table.selectRow(0)
                _save(w, out / name, aliases, (1200, 720))
                written.append(out / name)
        w.quitting = True
        w.close()

        tool = load_catalog()["napari-clemreg-empanada"]
        binds = [
            Bind(str(home / "proj/em-volume")),
            Bind(str(home / "proj"), WORK_TARGET, "rw", role="work"),
        ]
        for name, extra in (
            ("launch-dialog.png", []),
            ("launch-dialog-warning.png", [Bind(str(home), "/data/home", "rw")]),
        ):
            if name not in wanted:
                continue
            cfg = LaunchConfig(tool.name, binds=binds)
            d = LaunchDialog(tool, _facts(), load_settings(), cfg)
            for b in extra:
                d._add_row(b)
            d.check()
            _save(d, out / name, aliases, (940, 780))
            written.append(out / name)
            d.close()
    return written


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--out", type=Path, default=OUT, help="folder for the pictures")
    p.add_argument("names", nargs="*", help=f"only these pictures: {', '.join(SHOTS)}")
    args = p.parse_args(argv)
    if unknown := set(args.names) - set(SHOTS):
        p.error(f"no picture called {', '.join(sorted(unknown))}")
    for f in make(args.out, args.names or None):
        print(f"wrote {f.relative_to(ROOT) if f.is_relative_to(ROOT) else f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

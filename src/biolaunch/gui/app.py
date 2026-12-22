"""The biolaunch main window, tabs and system-tray icon."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
import webbrowser
from html import escape
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import (
    __version__,
    admin,
    arch,
    doctor,
    download,
    engine,
    launcher,
    licences,
    paths,
    records,
    resources,
    storage,
)
from ..catalog import load_catalog, load_settings
from ..decide import choose_runtime
from ..detect import detect as _detect_host
from ..detect import restore_host_libraries
from ..prepare import LaunchBlocked, LicenceNeeded, prepare
from ..records import LaunchConfig
from ..session import Session, new_session_id
from .common import (
    STATUS_COLOURS,
    STATUS_ICONS,
    app_icon,
    coloured,
    error_box,
    heading,
    run_async,
    set_usage,
    usage_bar,
)
from .launch_dialog import MODE_NAMES, LaunchDialog
from .log_window import LogWindow

REFRESH_MS = 3000


def detect():
    """Host facts, as seen from the desktop app: a person is always there to answer."""
    facts = _detect_host()
    facts.interactive = True
    return facts


class ProgressDialog(QDialog):
    """Shows what a slow step (e.g. starting the engine) is doing, line by line."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(640, 320)
        v = QVBoxLayout(self)
        self.label = QLabel(title + "…")
        v.addWidget(self.label)
        bar = QProgressBar()
        bar.setRange(0, 0)
        v.addWidget(bar)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        v.addWidget(self.log)

    def add(self, line: str) -> None:
        self.log.appendPlainText(line)
        if not line.startswith("$"):
            self.label.setText(line)


class MainWindow(QMainWindow):
    """Tools, Quick Access, running sessions, storage, setup checks and admin."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("biolaunch")
        self.setWindowIcon(app_icon())
        self.resize(1180, 760)
        self.settings = load_settings()
        self.catalog = load_catalog()
        self.facts = None
        self.usage: dict = {}
        self.quitting = False
        self._told_about_tray = False

        central = QSplitter()
        self.setCentralWidget(central)
        central.addWidget(self._build_sidebar())
        self.tabs = QTabWidget()
        central.addWidget(self.tabs)
        central.setStretchFactor(1, 1)
        central.setSizes([260, 920])
        self.tabs.addTab(self._build_tools_tab(), "Tools")
        self.tabs.addTab(self._build_running_tab(), "Running")
        self.tabs.addTab(self._build_storage_tab(), "Storage")
        self.tabs.addTab(self._build_setup_tab(), "Setup check")
        self.admin_tab_index = -1
        self.tabs.currentChanged.connect(self._tab_changed)
        self._build_menu()
        self._build_tray()

        self.engine_label = QLabel("Checking this computer…")
        self.statusBar().addWidget(self.engine_label, 1)
        self.statusBar().addPermanentWidget(QLabel(f"biolaunch {__version__}"))

        self._log_windows: dict[str, LogWindow] = {}  # one live log window per session
        self.timer = QTimer(self, interval=REFRESH_MS)
        self.timer.timeout.connect(self.refresh_sessions)
        self.timer.start()
        self.refresh_facts()
        self.refresh_quick_access()
        self.refresh_sessions()
        QTimer.singleShot(500, self._maybe_add_admin_tab)

    # ==================================================================
    # sidebar: Quick Access + recent
    # ==================================================================
    def _build_sidebar(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(heading("★ Quick Access", 12))
        self.quick = QListWidget()
        self.quick.itemActivated.connect(self._quick_activated)
        self.quick.setContextMenuPolicy(Qt.CustomContextMenu)
        self.quick.customContextMenuRequested.connect(self._quick_menu)
        self.quick.setToolTip("Double-click to launch. Right-click for more.")
        v.addWidget(self.quick, 2)
        v.addWidget(heading("Recent", 12))
        self.recent = QListWidget()
        self.recent.itemActivated.connect(self._quick_activated)
        self.recent.setContextMenuPolicy(Qt.CustomContextMenu)
        self.recent.customContextMenuRequested.connect(self._recent_menu)
        v.addWidget(self.recent, 3)
        hint = QLabel(
            "Tip: in the launch window, use <b>★ Add to Quick Access</b> to keep a "
            "set-up (tool, folders, options) one click away."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#5d6d7e")
        v.addWidget(hint)
        return w

    def _tab_changed(self, index: int) -> None:
        if index == 2 and not self.tabs_storage_loaded:
            self.refresh_storage()

    def refresh_quick_access(self) -> None:
        self.quick.clear()
        favs = records.favourites()
        for cfg in favs:
            it = QListWidgetItem(f"★ {cfg.name}")
            it.setToolTip(
                cfg.summary()
                + "\n"
                + "\n".join(
                    f"{b.host} → {b.target} ({'read-write' if b.mode == 'rw' else 'read-only'})"
                    for b in cfg.binds
                )
            )
            it.setData(Qt.UserRole, ("fav", cfg))
            self.quick.addItem(it)
        if not favs:
            it = QListWidgetItem("No favourites yet")
            it.setFlags(Qt.NoItemFlags)
            self.quick.addItem(it)
        self.recent.clear()
        for f, cfg in records.recent(10):
            when = cfg.created[:16].replace("T", " ")
            it = QListWidgetItem(
                f"{cfg.tool_title or cfg.tool}\n  {when} · {MODE_NAMES.get(cfg.mode, cfg.mode)}"
            )
            it.setToolTip(
                f"{f}\n" + "\n".join(f"{b.host} → {b.target} ({b.mode})" for b in cfg.binds)
            )
            it.setData(Qt.UserRole, ("recent", cfg, f))
            self.recent.addItem(it)
        self._rebuild_tray_menu()

    def _quick_activated(self, item: QListWidgetItem) -> None:
        data = item.data(Qt.UserRole)
        if data:
            self.open_launch_dialog(data[1].tool, data[1])

    def _quick_menu(self, pos) -> None:
        item = self.quick.itemAt(pos)
        if not item or not item.data(Qt.UserRole):
            return
        cfg = item.data(Qt.UserRole)[1]
        m = QMenu(self)
        m.addAction("Launch now", lambda: self.launch(cfg, confirmed=False))
        m.addAction("Review and launch…", lambda: self.open_launch_dialog(cfg.tool, cfg))
        m.addAction("Rename…", lambda: self._rename_fav(cfg))
        m.addAction(
            "Remove from Quick Access",
            lambda: (records.remove_favourite(cfg.name), self.refresh_quick_access()),
        )
        m.exec(self.quick.mapToGlobal(pos))

    def _recent_menu(self, pos) -> None:
        item = self.recent.itemAt(pos)
        if not item or not item.data(Qt.UserRole):
            return
        _, cfg, f = item.data(Qt.UserRole)
        m = QMenu(self)
        m.addAction("Launch again (same container version)", lambda: self._relaunch(cfg))
        m.addAction("Review and launch…", lambda: self.open_launch_dialog(cfg.tool, cfg))
        m.addAction("★ Add to Quick Access…", lambda: self._add_fav(cfg))
        m.addAction("Show launch record", lambda: self._show_text(f.name, Path(f).read_text()))
        m.exec(self.recent.mapToGlobal(pos))

    def _relaunch(self, cfg: LaunchConfig) -> None:
        cfg = LaunchConfig.from_dict(cfg.to_dict())
        cfg.exact = True
        self.launch(cfg, confirmed=False)

    def _add_fav(self, cfg: LaunchConfig) -> None:
        name, ok = QInputDialog.getText(self, "Add to Quick Access", "Name:", text=cfg.summary())
        if ok and name.strip():
            records.add_favourite(cfg, name.strip())
            self.refresh_quick_access()

    def _rename_fav(self, cfg: LaunchConfig) -> None:
        name, ok = QInputDialog.getText(self, "Rename", "New name:", text=cfg.name)
        if ok and name.strip():
            records.remove_favourite(cfg.name)
            records.add_favourite(cfg, name.strip())
            self.refresh_quick_access()

    # ==================================================================
    # Tools tab
    # ==================================================================
    def _build_tools_tab(self) -> QWidget:
        page = QWidget()
        pv = QVBoxLayout(page)
        top = QHBoxLayout()
        top.addWidget(QLabel("Curated tools, plus any you add."))
        top.addStretch()
        add_bc = QPushButton("Add from BioContainers…")
        add_bc.setToolTip(
            "Add one of thousands of bioinformatics command-line tools "
            "(biocontainers.pro), e.g. samtools or cellpose"
        )
        add_bc.clicked.connect(self.add_biocontainer)
        top.addWidget(add_bc)
        pv.addLayout(top)
        outer = QScrollArea()
        outer.setWidgetResizable(True)
        pv.addWidget(outer, 1)
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setSpacing(12)
        for i, tool in enumerate(self.catalog.values()):
            card = QFrame()
            card.setFrameShape(QFrame.StyledPanel)
            card.setStyleSheet("QFrame { border-radius: 8px; }")
            cv = QVBoxLayout(card)
            cv.addWidget(heading(tool.title, 12))
            desc = QLabel(tool.description or " ")
            desc.setWordWrap(True)
            cv.addWidget(desc)
            badges = [
                {"none": "no window", "web": "web app"}.get(tool.gui, "has a window"),
                {
                    "none": "no GPU",
                    "optional": "GPU optional",
                    "recommended": "GPU recommended",
                    "required": "needs a GPU",
                }[tool.gpu],
            ]
            if len(tool.versions) > 1:
                badges.append(f"{len(tool.versions)} versions")
            if tool.source == "biocontainers":
                badges.append("BioContainers")
            if not tool.pinned:
                badges.append("version not pinned")
            b = QLabel(" · ".join(badges))
            b.setStyleSheet("color:#5d6d7e")
            cv.addWidget(b)
            row = QHBoxLayout()
            open_btn = QPushButton("Open…")
            open_btn.clicked.connect(lambda _=False, n=tool.name: self.open_launch_dialog(n))
            row.addWidget(open_btn)
            if records.last_config(tool.name):
                again = QPushButton("Same as last time")
                again.setToolTip("Launch with the same folders and options as your last launch")
                again.clicked.connect(lambda _=False, n=tool.name: self._same_as_last(n))
                row.addWidget(again)
            row.addStretch()
            cv.addLayout(row)
            grid.addWidget(card, i // 2, i % 2)
        grid.setRowStretch(len(self.catalog) // 2 + 1, 1)
        outer.setWidget(inner)
        return page

    def add_biocontainer(self) -> None:
        from .. import biocontainers as bc

        ref, ok = QInputDialog.getText(
            self,
            "Add from BioContainers",
            "Tool name, optionally with an exact version\n"
            "(e.g. samtools, or fastqc:0.12.1--hdfd78af_0):",
        )
        if not ok or not ref.strip():
            return

        def added(c):
            if (
                QMessageBox.question(
                    self,
                    "Add this tool?",
                    f"{c.tool} {c.tag}\n\n{c.description[:300]}\n\nContainer: {c.docker}\n"
                    "It is a command-line tool: it runs with 'No window (batch command)' or from "
                    "JupyterLab.",
                )
                != QMessageBox.Yes
            ):
                return
            bc.add_to_catalog(c)
            self.catalog = load_catalog()
            self.tabs.removeTab(0)
            self.tabs.insertTab(0, self._build_tools_tab(), "Tools")
            self.tabs.setCurrentIndex(0)

        run_async(
            lambda: bc.resolve(ref), added, lambda e: error_box(self, "BioContainers", str(e))
        )

    def _same_as_last(self, tool: str) -> None:
        cfg = records.last_config(tool)
        if cfg:
            self.launch(LaunchConfig.from_dict(cfg.to_dict()), confirmed=False)

    def open_launch_dialog(self, tool_name: str, cfg: LaunchConfig | None = None) -> None:
        if self.facts is None:
            self.facts = detect()
        tool = self.catalog.get(tool_name)
        if tool is None:
            error_box(self, "Unknown tool", f"'{tool_name}' isn't in the catalogue any more.")
            return
        dlg = LaunchDialog(
            tool,
            self.facts,
            self.settings,
            LaunchConfig.from_dict(cfg.to_dict()) if cfg else None,
            self,
        )
        if dlg.exec() == QDialog.Accepted and dlg.result_config:
            self.launch(dlg.result_config, dlg.confirmed, arch_seen=True)

    # ------------------------------------------------------------------
    def launch(self, cfg: LaunchConfig, confirmed: bool, arch_seen: bool = False) -> None:
        """Start the engine if needed, check everything, then start a background session.

        ``arch_seen``: the person already saw any emulation warning (in the launch
        window), so don't ask again.
        """
        facts = self.facts or detect()
        try:
            rt_name = choose_runtime(facts, self.settings, cfg.runtime)
        except SystemExit as e:
            error_box(self, "No container engine", str(e))
            self.tabs.setCurrentIndex(3)
            return
        if not facts.runtimes[rt_name].usable:
            dlg = ProgressDialog("Starting the container engine", self)
            dlg.show()

            def start():
                return engine.ensure_running(
                    rt_name,
                    lambda m: run_async(lambda m=m: m, dlg.add),
                    machine_memory=self.settings.podman_machine_memory,
                )

            def started(_):
                dlg.accept()
                self.facts = detect()
                self.launch(cfg, confirmed, arch_seen)

            def failed(e):
                dlg.reject()
                error_box(self, "The container engine didn't start", str(e))

            run_async(start, started, failed)
            return
        sid = new_session_id(facts.user, cfg.tool)
        try:
            prep = prepare(
                cfg, facts=facts, settings=self.settings, session_id=sid, confirmed=confirmed
            )
        except LicenceNeeded as e:
            if self._ask_licence(cfg.tool_title or self.catalog[cfg.tool].title, e.licence):
                licences.accept(e.licence)
                self.launch(cfg, confirmed, arch_seen)
            return
        except LaunchBlocked as e:
            if e.report and e.report.needs_confirmation and not e.report.blocked:
                if (
                    QMessageBox.question(self, "Please confirm", str(e) + "\n\nShare anyway?")
                    == QMessageBox.Yes
                ):
                    self.launch(cfg, True, arch_seen)
                return
            error_box(self, "Can't launch", str(e))
            return
        except Exception as e:  # noqa: BLE001 - shown to the person
            error_box(self, "Can't launch", str(e))
            return
        if prep.plan.emulated and not arch_seen:
            text = "\n\n".join(w for w in prep.plan.warnings if "emulation" in w or "Rosetta" in w)
            if (
                QMessageBox.question(
                    self, "This tool will run more slowly here", text + "\n\nLaunch anyway?"
                )
                != QMessageBox.Yes
            ):
                prep.discard()
                return
        short = [w for w in prep.plan.warnings if " of memory; it needs " in w]
        if short and (
            QMessageBox.question(self, "Not enough memory", short[0] + "\n\nLaunch anyway?")
            != QMessageBox.Yes
        ):
            prep.discard()
            return
        prep.discard()  # the background supervisor builds its own plan from the same config
        cfg = prep.cfg
        cfgdir = paths.state_dir() / "pending"
        cfgdir.mkdir(parents=True, exist_ok=True)
        cfgfile = cfgdir / f"{sid}.yaml"
        cfgfile.write_text(cfg.dump(), encoding="utf-8")
        extra = (["--yes"] if confirmed else []) + ([] if cfg.exact else ["--latest"])
        pid = launcher.start_background(cfgfile, sid, extra)
        placeholder = Session(
            sid,
            cfg.tool,
            cfg.mode,
            cfg.runtime,
            facts.user,
            facts.hostname,
            dir="",
            status="starting",
            message="Starting…",
            supervisor_pid=pid,
            log=str(paths.state_dir() / "logs" / f"{sid}.log"),
        )
        if not placeholder.status_file.exists():
            placeholder.save()
        self.tabs.setCurrentIndex(1)
        self.refresh_sessions()
        self.select_session(sid)  # so Show log works straight away, even if it fails
        QTimer.singleShot(1500, self.refresh_quick_access)

    def _ask_licence(self, title: str, licence: licences.Licence) -> bool:
        """Ask the person to accept a tool's licence. Closing the window means no."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("Licence to accept")
        box.setTextFormat(Qt.RichText)
        box.setText(
            f"<p><b>{escape(title)}</b> can only run if you accept the "
            f'<a href="{escape(licence.url)}">{escape(licence.name)}</a>.</p>'
            "<p>Click the link to read it. biolaunch remembers your answer and won't ask "
            "again.</p>"
        )
        yes = box.addButton("I accept the licence", QMessageBox.AcceptRole)
        no = box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(no)
        box.exec()
        return box.clickedButton() is yes

    # ==================================================================
    # Running tab
    # ==================================================================
    def _build_running_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        host = QGridLayout()
        self.cpu_bar = usage_bar(None, None, False)
        self.mem_bar = usage_bar(None, None)
        self.gpu_bar = usage_bar(None, None)
        self.engine_mem = QLabel("")
        host.addWidget(QLabel("This computer – processors:"), 0, 0)
        host.addWidget(self.cpu_bar, 0, 1)
        host.addWidget(QLabel("Memory:"), 0, 2)
        host.addWidget(self.mem_bar, 0, 3)
        host.addWidget(QLabel("GPU memory:"), 1, 0)
        host.addWidget(self.gpu_bar, 1, 1)
        host.addWidget(self.engine_mem, 1, 2, 1, 2)
        v.addLayout(host)
        self.sessions_table = QTableWidget(0, 8)
        self.sessions_table.setHorizontalHeaderLabels(
            ["Tool", "Status", "Shown as", "Started", "CPU", "Memory", "GPU memory", "Details"]
        )
        hh = self.sessions_table.horizontalHeader()
        for c in range(7):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(7, QHeaderView.Stretch)
        self.sessions_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.sessions_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.sessions_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.sessions_table.verticalHeader().setVisible(False)
        self.sessions_table.itemSelectionChanged.connect(self._update_session_buttons)
        self.sessions_table.doubleClicked.connect(lambda *_: self.open_session())
        v.addWidget(self.sessions_table, 1)
        row = QHBoxLayout()
        self.btn_open = QPushButton("Open")
        self.btn_open.setToolTip("Open the tool again in your browser / bring its windows back")
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setToolTip(
            f"Ask the tool to close (it gets {launcher.GRACE_SECONDS} s to "
            "save), then remove the container"
        )
        self.btn_kill = QPushButton("Force stop")
        self.btn_kill.setToolTip("Stop immediately. Unsaved work in the tool is lost.")
        self.btn_kill.setStyleSheet("color:#c0392b")
        self.btn_log = QPushButton("Show log")
        self.btn_record = QPushButton("Launch record")
        self.btn_fav = QPushButton("★ Add to Quick Access")
        self.btn_clear = QPushButton("Clear finished")
        self.btn_clear.setToolTip(
            "Remove finished tools from this list. Lost ones stay, as they may still be running."
        )
        for b, fn in (
            (self.btn_open, self.open_session),
            (self.btn_stop, self.stop_session),
            (self.btn_kill, self.kill_session),
            (self.btn_log, self.show_log),
            (self.btn_record, self.show_record),
            (self.btn_fav, self.fav_session),
            (self.btn_clear, self.clear_finished),
        ):
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch()
        v.addLayout(row)
        self.download_bar = QProgressBar()
        self.download_bar.setVisible(False)
        v.addWidget(self.download_bar)
        self.session_msg = QLabel("")
        self.session_msg.setWordWrap(True)
        v.addWidget(self.session_msg)
        return w

    def _sessions(self) -> list[Session]:
        cutoff = time.time() - 2 * 3600  # finished sessions stay visible for two hours
        out = []
        for s in Session.load_all():
            if s.alive or s.updated > cutoff:
                if (
                    s.alive
                    and not s.detached
                    and s.supervisor_pid
                    and not launcher.supervisor_alive(s)
                    and time.time() - s.created > 10
                ):
                    s.status = "lost"
                    s.message = (
                        "biolaunch lost contact with this session (the computer may "
                        "have restarted). The tool may still be running: use Force stop "
                        "to close it and clean up."
                    )
                out.append(s)
        return sorted(out, key=lambda s: (not s.alive, -s.created))

    def refresh_sessions(self) -> None:
        self.current_sessions = self._sessions()
        self._fill_sessions_table()
        alive = [s for s in self.current_sessions if s.alive]
        self.tabs.setTabText(1, f"Running ({len(alive)})" if alive else "Running")
        if self.tray:
            self.tray.setToolTip(f"biolaunch – {len(alive)} running" if alive else "biolaunch")

        def measure():
            return resources.session_usage(alive), resources.host_usage()

        def show(result):
            self.usage, hostu = result
            self._fill_sessions_table()
            set_usage(self.cpu_bar, hostu.cpu_percent, 100, False)
            set_usage(self.mem_bar, hostu.mem_used, hostu.mem_total)
            if hostu.gpus:
                g = hostu.gpus[0]
                set_usage(self.gpu_bar, g["mem_used"], g["mem_total"])
            else:
                self.gpu_bar.setFormat("no NVIDIA GPU")
            if self.facts:
                vm = [r for r in self.facts.runtimes.values() if r.desktop_vm and r.vm_memory]
                if vm:
                    self.engine_mem.setText(
                        f"Container engine may use up to "
                        f"{paths.human_bytes(vm[0].vm_memory)} of memory and "
                        f"{vm[0].vm_cpus} processors."
                    )

        if not getattr(self, "_measuring", False):
            self._measuring = True

            def done(r):
                self._measuring = False
                show(r)

            def fail(_e):
                self._measuring = False

            run_async(measure, done, fail)
        self._rebuild_tray_menu()

    def _fill_sessions_table(self) -> None:
        t = self.sessions_table
        # Taken before the rows are rewritten, as they may now hold other sessions.
        selected = self._selected_id()
        t.setRowCount(len(self.current_sessions))
        for r, s in enumerate(self.current_sessions):
            u = self.usage.get(s.id)
            cells = [
                self._session_title(s),
                s.status,
                MODE_NAMES.get(s.mode, s.mode),
                time.strftime("%d %b %H:%M", time.localtime(s.created)),
                f"{u.cpu_percent:.0f}%" if u and u.cpu_percent is not None else "–",
                (
                    paths.human_bytes(u.mem_used)
                    + (f" / {paths.human_bytes(u.mem_limit)}" if u.mem_limit else "")
                )
                if u and u.mem_used
                else "–",
                paths.human_bytes(u.gpu_mem) if u and u.gpu_mem else "–",
                s.message or "",
            ]
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setData(Qt.UserRole, s.id)
                if c == 1:
                    item.setForeground(QColor(STATUS_COLOURS.get(s.status, "#000")))
                if c == 7:
                    item.setToolTip(
                        s.message
                        + (
                            "\nFolders:\n"
                            + "\n".join(
                                f"  {b['host']} → {b['target']} ({b['mode']})" for b in s.binds
                            )
                            if s.binds
                            else ""
                        )
                    )
                t.setItem(r, c, item)
        if selected:
            t.clearSelection()  # if it's no longer listed, nothing is selected
            self.select_session(selected)
        self._update_session_buttons()

    def select_session(self, sid: str) -> None:
        """Select a session's row in the Running tab, if it's listed."""
        for r, s in enumerate(getattr(self, "current_sessions", [])):
            if s.id == sid:
                self.sessions_table.selectRow(r)
                return

    def _session_title(self, s: Session) -> str:
        return self.catalog[s.tool].title if s.tool in self.catalog else s.tool

    def _selected_id(self) -> str | None:
        """The id stored in the selected row: what the person sees highlighted."""
        ids = {i.data(Qt.UserRole) for i in self.sessions_table.selectedIndexes()}
        return ids.pop() if len(ids) == 1 else None

    def _selected_session(self) -> Session | None:
        sid = self._selected_id()
        sessions = getattr(self, "current_sessions", [])
        return next((s for s in sessions if s.id == sid), None)

    def _update_session_buttons(self) -> None:
        s = self._selected_session()
        alive = bool(s and s.alive)
        self.btn_open.setEnabled(bool(s and s.status == "running" and s.open_url()))
        self.btn_stop.setEnabled(bool(alive and s.status != "lost"))
        self.btn_kill.setEnabled(bool(s and (alive or s.status == "lost")))
        self.btn_log.setEnabled(bool(s and Path(s.log).exists()))
        self.btn_record.setEnabled(bool(s and s.record and Path(s.record).exists()))
        self.btn_fav.setEnabled(bool(s and s.record and Path(s.record).exists()))
        self.session_msg.setText(s.message if s else "Select a session to manage it.")
        self._show_download(s)

    def _show_download(self, selected: Session | None) -> None:
        """A progress bar while a tool's image downloads, and why it happens only once.

        Shown for the selected session, or, with none selected (as straight after a
        launch), for any session that is downloading.
        """
        s = selected if selected and selected.download else None
        if s is None and selected is None:
            sessions = getattr(self, "current_sessions", [])
            s = next((x for x in sessions if x.alive and x.download), None)
        bar = self.download_bar
        if s is None or not s.alive or not s.download:
            bar.setVisible(False)
            return
        done, total = s.download.get("done"), s.download.get("total")
        if done is not None and total:
            bar.setRange(0, 100)
            bar.setValue(max(0, min(100, int(100 * done / total))))
            bar.setFormat(f"{paths.human_bytes(done)} of {paths.human_bytes(total)} (%p%)")
        else:
            bar.setRange(0, 0)  # moving "busy" bar: the engine doesn't say how far it is
        bar.setVisible(True)
        self.session_msg.setText(f"{s.message}\n{download.FIRST_TIME_NOTE}")

    def open_session(self) -> None:
        s = self._selected_session()
        if s and (url := s.open_url()):
            webbrowser.open(url)

    def _confirm_stop(self, s: Session, title: str, consequence: str) -> bool:
        """Ask before stopping, naming the tool and when it was started."""
        started = time.strftime("%d %b %H:%M", time.localtime(s.created))
        answer = QMessageBox.warning(
            self,
            title,
            f"Stop {self._session_title(s)}, started {started}?\n\n{consequence}",
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        return answer == QMessageBox.Yes

    def _still_running(self, s: Session) -> Session | None:
        """The session's latest state, or None if it ended while the question was open."""
        cur = Session.load(s.id)
        return cur if cur and cur.alive else None

    def stop_session(self) -> None:
        s = self._selected_session()
        if not s:
            return
        if not self._confirm_stop(
            s,
            "Stop this tool?",
            f"Save your work in the tool first: it gets {launcher.GRACE_SECONDS} seconds "
            "to close, and anything not saved may be lost.",
        ):
            return
        cur = self._still_running(s)
        if cur:
            # Saved before asking: afterwards it could overwrite the final status.
            cur.save(status="stopping", message="Stopping: the tool has a few seconds to save…")
            launcher.request_stop(cur)
        self.refresh_sessions()

    def kill_session(self) -> None:
        s = self._selected_session()
        if not s:
            return
        if not self._confirm_stop(
            s,
            "Force stop?",
            "It ends immediately: anything not saved in the tool will be lost. "
            "Files already saved in your folders are kept.",
        ):
            return
        cur = self._still_running(s)
        if not cur:
            self.refresh_sessions()
            return
        run_async(
            lambda: launcher.force_stop(cur),
            lambda _: self.refresh_sessions(),
            lambda e: error_box(self, "Force stop failed", str(e)),
        )

    def show_log(self) -> None:
        s = self._selected_session()
        if not s:
            return
        windows = self._log_windows
        win = windows.get(s.id)
        if win is None:
            win = LogWindow(f"Log of {s.id}", s.log, self)
            win.destroyed.connect(lambda _=None, sid=s.id: windows.pop(sid, None))
            windows[s.id] = win
        win.show()
        win.raise_()
        win.activateWindow()

    def show_record(self) -> None:
        s = self._selected_session()
        if s and s.record:
            self._show_text("Launch record", Path(s.record).read_text())

    def fav_session(self) -> None:
        s = self._selected_session()
        if s and s.record:
            self._add_fav(LaunchConfig.load(Path(s.record)))

    def clear_finished(self) -> None:
        for s in self.current_sessions:
            # A lost session's tool may still be running; forgetting it would hide that.
            if not s.alive and s.status != "lost":
                s.forget()
        self.refresh_sessions()

    def _show_text(self, title: str, text: str) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        dlg.resize(860, 520)
        v = QVBoxLayout(dlg)
        t = QPlainTextEdit(text)
        t.setReadOnly(True)
        v.addWidget(t)
        b = QDialogButtonBox(QDialogButtonBox.Close)
        copy = b.addButton("Copy", QDialogButtonBox.ActionRole)
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(text))
        b.rejected.connect(dlg.reject)
        v.addWidget(b)
        dlg.exec()

    # ==================================================================
    # Storage tab
    # ==================================================================
    def _build_storage_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        expl = QLabel(
            "Container images are large and are never deleted automatically. Here "
            "you can see what uses space and safely remove what isn't needed. Your "
            "data, results, launch records, and anything a running or ★ favourite "
            "tool needs are never removed."
        )
        expl.setWordWrap(True)
        v.addWidget(expl)
        self.space_warn = QLabel("")
        self.space_warn.setWordWrap(True)
        v.addWidget(self.space_warn)
        self.free_box = QGridLayout()
        v.addLayout(self.free_box)
        self.storage_table = QTableWidget(0, 4)
        self.storage_table.setHorizontalHeaderLabels(["What", "Size", "Can free", "Notes"])
        self.storage_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.storage_table.verticalHeader().setVisible(False)
        self.storage_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v.addWidget(self.storage_table, 1)
        row = QHBoxLayout()
        meas = QPushButton("Measure")
        meas.clicked.connect(self.refresh_storage)
        clean = QPushButton("Clean up ticked items…")
        clean.clicked.connect(self.clean_storage)
        row.addWidget(meas)
        row.addWidget(clean)
        row.addStretch()
        v.addLayout(row)
        self.tabs_storage_loaded = False
        return w

    def refresh_storage(self) -> None:
        self.space_warn.setText("Measuring… (this can take a moment)")
        engines = [e for e in ("docker", "podman") if shutil.which(e)]

        def show(rep: storage.StorageReport):
            while self.free_box.count():
                self.free_box.takeAt(0).widget().deleteLater()
            for i, (label, (free, total)) in enumerate(rep.free.items()):
                self.free_box.addWidget(QLabel(f"{label}:"), i, 0)
                bar = usage_bar(total - free, total)
                bar.setFormat(f"{paths.human_bytes(free)} free of {paths.human_bytes(total)}")
                self.free_box.addWidget(bar, i, 1)
            self.space_warn.setText(
                "<br>".join(
                    coloured(
                        ("✗ " if w.level == "critical" else "⚠ ") + w.message,
                        "fail" if w.level == "critical" else "warn",
                        True,
                    )
                    for w in rep.warnings
                )
                or coloured("✓ Enough free space.", "ok")
            )
            t = self.storage_table
            t.setRowCount(len(rep.items))
            for r, it in enumerate(rep.items):
                name = QTableWidgetItem(it.label)
                name.setToolTip(it.location)
                name.setData(Qt.UserRole, it.key)
                if it.can_clean:
                    name.setFlags(name.flags() | Qt.ItemIsUserCheckable)
                    name.setCheckState(Qt.Unchecked)
                t.setItem(r, 0, name)
                t.setItem(r, 1, QTableWidgetItem(paths.human_bytes(it.size)))
                t.setItem(
                    r,
                    2,
                    QTableWidgetItem(paths.human_bytes(it.reclaimable) if it.can_clean else "–"),
                )
                t.setItem(r, 3, QTableWidgetItem(it.clean_hint))
            t.resizeColumnsToContents()
            self.tabs_storage_loaded = True

        run_async(
            lambda: storage.report(self.settings, engines, storage.local_storage_roots(self.facts)),
            show,
            lambda e: self.space_warn.setText(f"Couldn't measure: {e}"),
        )

    def clean_storage(self) -> None:
        t = self.storage_table
        keys = [
            t.item(r, 0).data(Qt.UserRole)
            for r in range(t.rowCount())
            if t.item(r, 0).flags() & Qt.ItemIsUserCheckable
            and t.item(r, 0).checkState() == Qt.Checked
        ]
        if not keys:
            QMessageBox.information(self, "Clean up", "Tick the items to clean first.")
            return
        engines = [e for e in ("docker", "podman") if shutil.which(e)]
        plan = storage.clean(self.settings, keys, dry_run=True, engines=engines)
        if (
            QMessageBox.question(
                self,
                "Clean up?",
                "biolaunch will:\n\n• " + "\n• ".join(plan or ["(nothing to do)"]),
            )
            != QMessageBox.Yes
        ):
            return
        run_async(
            lambda: storage.clean(self.settings, keys, dry_run=False, engines=engines),
            lambda _: self.refresh_storage(),
            lambda e: error_box(self, "Clean-up failed", str(e)),
        )

    # ==================================================================
    # Setup check tab
    # ==================================================================
    def _build_setup_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self.checks_tree = QTreeWidget()
        self.checks_tree.setHeaderLabels(["Check", "Result"])
        self.checks_tree.setColumnWidth(0, 220)
        self.checks_tree.currentItemChanged.connect(self._show_check)
        split = QSplitter(Qt.Vertical)
        split.addWidget(self.checks_tree)
        self.check_detail = QTextBrowser()
        self.check_detail.setOpenExternalLinks(True)
        split.addWidget(self.check_detail)
        split.setSizes([380, 200])
        v.addWidget(split, 1)
        row = QHBoxLayout()
        for text, fn in (
            ("Run checks again", self.run_checks),
            ("Start container engine", self.start_engine),
            ("Install container engine…", self.offer_engine_install),
            ("Copy request for IT", self.copy_it_request),
            (
                "Open help",
                lambda: QDesktopServices.openUrl(
                    QUrl("https://ccp-volume-em.github.io/biolaunch/troubleshooting/")
                ),
            ),
        ):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch()
        v.addLayout(row)
        self.checks: list[doctor.Check] = []
        self._engine_offered = False
        return w

    def run_checks(self) -> None:
        self.checks_tree.clear()
        QTreeWidgetItem(self.checks_tree, ["Checking…", ""])

        def work():
            facts = detect()
            return facts, doctor.run_checks(facts, self.settings, list(self.catalog.values()))

        def show(result):
            self.facts, self.checks = result
            self.checks_tree.clear()
            for c in self.checks:
                it = QTreeWidgetItem(
                    self.checks_tree, [f"{STATUS_ICONS[c.status]}  {c.name}", c.summary]
                )
                it.setForeground(0, QColor(STATUS_COLOURS[c.status]))
                it.setData(0, Qt.UserRole, c)
            self.checks_tree.resizeColumnToContents(0)
            worst = next(
                (
                    self.checks_tree.topLevelItem(i)
                    for i in range(len(self.checks))
                    if self.checks[i].status in ("fail", "warn")
                ),
                None,
            )
            self.checks_tree.setCurrentItem(worst or self.checks_tree.topLevelItem(0))
            self._update_engine_label()
            if not self.facts.runtimes and not self._engine_offered:
                self._engine_offered = True
                self.tabs.setCurrentIndex(3)
                self.offer_engine_install()

        run_async(work, show, lambda e: error_box(self, "Checks failed", str(e)))

    def _show_check(self, item, _prev=None) -> None:
        c = item.data(0, Qt.UserRole) if item else None
        if not c:
            return
        html = f"<h3>{c.name}</h3><p>{c.summary}</p>"
        if c.fix:
            html += f"<p><b>What to do:</b> {c.fix}</p>"
        if c.needs_admin:
            html += (
                "<p><i>This needs administrator rights. Use <b>Copy request for IT</b> "
                "and send it to your IT team.</i></p>"
            )
        self.check_detail.setHtml(html)

    def copy_it_request(self) -> None:
        if self.facts is None:
            return
        text = doctor.it_request(self.checks, self.facts)
        if not text:
            QMessageBox.information(
                self,
                "Nothing to ask",
                "Everything that needs administrator rights is already in place.",
            )
            return
        QGuiApplication.clipboard().setText(text)
        self._show_text("Request for IT (copied to the clipboard)", text)

    def offer_engine_install(self) -> None:
        """Offer to install the recommended engine, or say what to ask IT for."""
        osn = self.facts.os if self.facts else sys.platform
        intel = bool(self.facts and arch.intel_mac(self.facts))
        inst = doctor.engine_install(osn, intel_mac=intel)
        box = QMessageBox(self)
        box.setWindowTitle("Install a container engine")
        box.setIcon(QMessageBox.Information)
        box.setText(
            "biolaunch needs a container engine to run tools. "
            + (
                "None was found on this computer."
                if self.facts and not self.facts.runtimes
                else "This installs one."
            )
        )
        if inst is None:
            box.setInformativeText(doctor.install_hint(osn))
            box.addButton(QMessageBox.Close)
            box.open()
            self.engine_box = box
            return
        if inst.installed:
            box.setInformativeText(inst.after)
            box.addButton(QMessageBox.Close)
            box.open()
            self.engine_box = box
            return
        info = f"We recommend {inst.engine}: {inst.why}. "
        if inst.command:
            info += (
                f"biolaunch can install it for you with <code>{' '.join(inst.command)}</code>. "
                "A terminal window opens to show the progress, and may ask for your "
                "password or to accept a licence. "
            )
        info += inst.after
        if not intel:
            info += (
                "<br><br>Already have Docker Desktop and a licence for it? "
                "Open it, then click Run checks again."
            )
        box.setInformativeText(info)
        install = box.addButton(f"Install {inst.engine}", QMessageBox.AcceptRole)
        install.setVisible(bool(inst.command))
        page = box.addButton("Open download page", QMessageBox.ActionRole)
        box.addButton("Not now", QMessageBox.RejectRole)
        box.setDefaultButton(install if inst.command else page)

        def chosen(button) -> None:
            if button is install:
                try:
                    doctor.start_engine_install(osn, inst)
                except OSError as e:
                    error_box(self, "Couldn't start the installer", str(e))
                    QDesktopServices.openUrl(QUrl(inst.url))
            elif button is page:
                QDesktopServices.openUrl(QUrl(inst.url))

        box.buttonClicked.connect(chosen)
        # open() rather than exec(): checks run in the background, and a modal loop
        # started from their callback would block the rest of the start-up.
        box.open()
        self.engine_box = box

    def start_engine(self) -> None:
        facts = self.facts or detect()
        try:
            name = choose_runtime(facts, self.settings)
        except SystemExit as e:
            error_box(self, "No container engine", str(e))
            return
        dlg = ProgressDialog(f"Starting {name}", self)
        dlg.show()
        run_async(
            lambda: engine.ensure_running(
                name,
                lambda m: run_async(lambda m=m: m, dlg.add),
                machine_memory=self.settings.podman_machine_memory,
            ),
            lambda _: (dlg.accept(), self.run_checks()),
            lambda e: (dlg.reject(), error_box(self, "Didn't start", str(e))),
        )

    # ==================================================================
    # Admin tab
    # ==================================================================
    def _maybe_add_admin_tab(self) -> None:
        def check():
            return admin.is_admin() or (sys.platform.startswith("linux") and admin.can_sudo_admin())

        def add(ok):
            if ok and self.admin_tab_index < 0:
                self.admin_tab_index = self.tabs.addTab(self._build_admin_tab(), "Admin")

        run_async(check, add, lambda e: None)

    def _build_admin_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(
            QLabel(
                "<b>Administrator mode</b>: every user's biolaunch sessions on this "
                "computer. Stopping a session closes the tool for that user."
            )
        )
        self.admin_table = QTableWidget(0, 6)
        self.admin_table.setHorizontalHeaderLabels(
            ["Session", "User", "Tool", "Engine", "Memory", "Found via"]
        )
        self.admin_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.admin_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.admin_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v.addWidget(self.admin_table, 1)
        row = QHBoxLayout()
        for text, fn in (
            ("Refresh", self.admin_refresh),
            ("Stop selected", lambda: self.admin_action("stop")),
            ("Kill selected", lambda: self.admin_action("kill")),
        ):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch()
        v.addLayout(row)
        QTimer.singleShot(100, self.admin_refresh)
        return w

    def _admin_cmd(self, *args: str) -> list[str]:
        base = launcher.cli_command()
        return (
            base + ["admin", *args] if admin.is_admin() else ["sudo", "-n", *base, "admin", *args]
        )

    def admin_refresh(self) -> None:
        def work():
            out = subprocess.run(
                self._admin_cmd("list", "--json"), capture_output=True, text=True, timeout=120
            )
            return json.loads(out.stdout or "[]")

        def show(rows):
            t = self.admin_table
            t.setRowCount(len(rows))
            for r, s in enumerate(rows):
                vals = [
                    s["id"],
                    s["user"],
                    s["tool"],
                    s["runtime"],
                    paths.human_bytes(s.get("mem_used")),
                    ", ".join(s.get("sources", [])),
                ]
                for c, val in enumerate(vals):
                    t.setItem(r, c, QTableWidgetItem(str(val)))
            t.resizeColumnsToContents()

        run_async(work, show, lambda e: error_box(self, "Admin", str(e)))

    def admin_action(self, action: str) -> None:
        rows = {i.row() for i in self.admin_table.selectedIndexes()}
        ids = [self.admin_table.item(r, 0).text() for r in rows]
        if (
            not ids
            or QMessageBox.question(
                self, "Confirm", f"{action.capitalize()} {len(ids)} session(s) of other users?"
            )
            != QMessageBox.Yes
        ):
            return

        def work():
            for sid in ids:
                subprocess.run(self._admin_cmd(action, sid), capture_output=True, timeout=120)

        run_async(work, lambda _: self.admin_refresh(), lambda e: error_box(self, "Admin", str(e)))

    # ==================================================================
    # menu, tray, status, closing
    # ==================================================================
    def _build_menu(self) -> None:
        m = self.menuBar()
        f = m.addMenu("&File")
        f.addAction("Open launch record…", self._open_record_file)
        f.addAction(
            "Settings file",
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.config_dir()))),
        )
        f.addSeparator()
        f.addAction("Quit", self.quit_app)
        self.quick_menu = m.addMenu("&Quick Access")
        h = m.addMenu("&Help")
        h.addAction(
            "User guide",
            lambda: QDesktopServices.openUrl(QUrl("https://ccp-volume-em.github.io/biolaunch/")),
        )
        h.addAction(
            "Troubleshooting",
            lambda: QDesktopServices.openUrl(
                QUrl("https://ccp-volume-em.github.io/biolaunch/troubleshooting/")
            ),
        )

    def _open_record_file(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        f, _ = QFileDialog.getOpenFileName(
            self, "Open a launch record", str(Path.home()), "Launch records (*.yaml *.yml)"
        )
        if f:
            try:
                cfg = LaunchConfig.load(Path(f))
            except (OSError, ValueError, TypeError) as e:
                error_box(self, "Not a launch record", str(e))
                return
            cfg.exact = True
            self.open_launch_dialog(cfg.tool, cfg)

    def _build_tray(self) -> None:
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(app_icon(64), self)
        self.tray_menu = QMenu()
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(
            lambda reason: self.show_normal() if reason == QSystemTrayIcon.Trigger else None
        )
        self.tray.show()

    def _rebuild_tray_menu(self) -> None:
        favs = records.favourites()
        if hasattr(self, "quick_menu"):
            self.quick_menu.clear()
            for cfg in favs:
                self.quick_menu.addAction(f"★ {cfg.name}", lambda c=cfg: self.launch(c, False))
            if not favs:
                a = self.quick_menu.addAction("No favourites yet")
                a.setEnabled(False)
        if not self.tray:
            return
        m = self.tray_menu
        m.clear()
        m.addAction("Show biolaunch", self.show_normal)
        q = m.addMenu("★ Quick Access")
        for cfg in favs:
            q.addAction(cfg.name, lambda c=cfg: self.launch(c, False))
        running = [s for s in getattr(self, "current_sessions", []) if s.alive]
        if running:
            m.addSeparator()
            for s in running:
                sm = m.addMenu(f"{s.tool} ({s.status})")
                if s.open_url():
                    sm.addAction("Open", lambda s=s: webbrowser.open(s.open_url()))
                sm.addAction(
                    "Stop", lambda s=s: (launcher.request_stop(s), self.refresh_sessions())
                )
        m.addSeparator()
        m.addAction("Quit biolaunch", self.quit_app)

    def show_normal(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def refresh_facts(self) -> None:
        def show(facts):
            self.facts = facts
            self._update_engine_label()
            self.run_checks()

        run_async(detect, show)

    def _update_engine_label(self) -> None:
        if not self.facts:
            return
        if not self.facts.runtimes:
            self.engine_label.setText(
                coloured("✗ No container engine installed: see Setup check", "fail", True)
            )
            return
        parts = []
        for r in self.facts.runtimes.values():
            state = (
                coloured("● running", "ok")
                if r.usable
                else coloured("○ stopped (starts when needed)", "info")
            )
            parts.append(f"{r.name.capitalize()} {r.version} {state}")
        self.engine_label.setText("Container engine: " + " · ".join(parts))

    def closeEvent(self, ev) -> None:  # noqa: N802 - Qt naming
        if self.quitting:
            ev.accept()
            return
        running = [s for s in getattr(self, "current_sessions", []) if s.alive]
        if running and self.tray:
            ev.ignore()
            self.hide()
            if not self._told_about_tray:
                self.tray.showMessage(
                    "biolaunch is still running",
                    f"{len(running)} tool(s) are open. Use the biolaunch icon "
                    "to manage them, or Quit to stop.",
                    app_icon(64),
                    8000,
                )
                self._told_about_tray = True
            return
        ev.ignore()
        self.quit_app()

    def quit_app(self) -> None:
        running = [s for s in getattr(self, "current_sessions", []) if s.alive]
        if running:
            box = QMessageBox(self)
            box.setWindowTitle("Tools are still running")
            box.setText(
                f"{len(running)} tool(s) are still running:\n\n"
                + "\n".join(f"  • {s.tool}" for s in running)
                + "\n\nWhat would you like to do?"
            )
            stop = box.addButton("Stop them and quit", QMessageBox.DestructiveRole)
            keep = box.addButton("Keep them running", QMessageBox.AcceptRole)
            box.addButton(QMessageBox.Cancel)
            box.exec()
            if box.clickedButton() == stop:
                for s in running:
                    launcher.request_stop(s)
                deadline = time.time() + launcher.GRACE_SECONDS + 10
                while time.time() < deadline and any(
                    (Session.load(s.id) or s).alive for s in running
                ):
                    QApplication.processEvents()
                    time.sleep(0.2)
                for s in running:
                    cur = Session.load(s.id)
                    if cur and cur.alive:
                        launcher.force_stop(cur)
            elif box.clickedButton() != keep:
                return
        if not any((Session.load(s.id) or s).alive for s in running):
            engine.maybe_stop_on_exit(self.settings.engine_stop_on_exit, False, lambda m: None)
        self.quitting = True
        if self.tray:
            self.tray.hide()
        QApplication.quit()


def main() -> int:
    """Start the desktop app."""
    restore_host_libraries()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("biolaunch")
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)
    w = MainWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

"""The launch window: how to open the tool, which folders it may use, and options."""

from __future__ import annotations

import contextlib
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import arch, records
from ..binds import WORK_TARGET, Bind, check_binds, default_target
from ..catalog import Settings, Tool, split_image
from ..decide import DESCRIPTIONS, MODES, rank_modes
from ..detect import HostFacts
from ..launcher import render_dry_run
from ..planner import default_work_folder
from ..prepare import LaunchBlocked, prepare
from ..records import LaunchConfig
from .common import STATUS_ICONS, coloured, error_box, heading

FOLDER_ROWS_SHOWN = 4  # the folder table always has room for at least this many
# Room left for the title bar and borders the window manager adds. Their real size
# is only known once the window is on screen, when keep_on_screen corrects it.
FRAME_ALLOWANCE = QSize(16, 48)

MODE_NAMES = {
    "x11": "Windows on this screen",
    "xpra-seamless": "Windows via the Xpra app",
    "xpra-html5": "In a web browser tab",
    "jupyter": "JupyterLab (notebooks)",
    "headless": "No window (batch command)",
}
ACCESS = {"ro": "Read-only", "rw": "Read-write"}
ACCESS_HELP = {
    "ro": "The tool can read these files but can't change or delete them (recommended for data).",
    "rw": "The tool can create, change and delete files here.",
}


def keep_on_screen(frame: QRect, inner: QSize, available: QRect) -> tuple[QSize, QPoint]:
    """Where a window fits inside ``available``, title bar and borders included.

    ``frame`` is the window with its decorations, ``inner`` its contents. Returns
    the contents' new size and the frame's new top-left corner.
    """
    extra = frame.size() - inner
    size = inner.boundedTo(available.size() - extra)
    w, h = size.width() + extra.width(), size.height() + extra.height()
    x = max(available.left(), min(frame.left(), available.left() + available.width() - w))
    y = max(available.top(), min(frame.top(), available.top() + available.height() - h))
    return size, QPoint(x, y)


class LaunchDialog(QDialog):
    """Choose how to open a tool and what it can see, then launch it.

    ``result_config`` holds the confirmed ``LaunchConfig`` after ``accept()``,
    and ``confirmed`` whether the person accepted folder risks.
    """

    def __init__(
        self,
        tool: Tool,
        facts: HostFacts,
        settings: Settings,
        cfg: LaunchConfig | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.base_tool, self.facts, self.settings = tool, facts, settings
        self.setWindowTitle(f"Open {tool.title}")
        self.resize(900, 720)
        last = records.last_config(tool.name)
        self.cfg = cfg or (
            LaunchConfig.from_dict(last.to_dict()) if last else LaunchConfig(tool.name)
        )
        self.from_record = cfg is not None and bool(cfg.image_digest)
        self.result_config: LaunchConfig | None = None
        self.confirmed = False
        self.tool = self._initial_tool()

        # Everything but the buttons scrolls, so a short screen (or a long warning)
        # never squeezes the window's contents on top of each other.
        self.body = QWidget()
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(heading(tool.title))
        self.sub = QLabel()
        self.sub.setTextFormat(Qt.RichText)
        self.sub.setWordWrap(True)
        self.sub.setOpenExternalLinks(True)
        lay.addWidget(self.sub)
        if last and cfg is None:
            note = QLabel("ℹ Settings from your last launch of this tool are filled in.")
            note.setStyleSheet("color:#2e86c1")
            lay.addWidget(note)

        # ---- how to open --------------------------------------------------
        how = QGroupBox("How to open it")
        form = QFormLayout(how)
        self.version = QComboBox()
        self.version.setToolTip(
            "Which version of the tool to run. ★ marks the one the catalogue recommends; "
            "choosing it means you always get the recommended version, even when it "
            "changes. Every version is pinned to an exact build, and your launch record "
            "notes which one ran."
        )
        for v in tool.versions:
            text = f"★ {v.tag}" if v.recommended else v.tag
            text += f": {v.label}" if v.label else ""
            text += " (recommended)" if v.recommended else ""
            self.version.addItem(text, v.tag)
        self.version.setCurrentIndex(max(0, self.version.findData(self.tool.tag)))
        if len(tool.versions) > 1:
            form.addRow("Version:", self.version)
        else:
            self.version.hide()
        self.mode = QComboBox()
        self.runtime = QComboBox()
        self.runtime.addItem("Automatic", "auto")
        for name, rt in facts.runtimes.items():
            state = "running" if rt.usable else "will be started"
            self.runtime.addItem(f"{name.capitalize()} {rt.version} ({state})", name)
        form.addRow("Show it:", self.mode)
        form.addRow("Container engine:", self.runtime)
        self.gpu = QComboBox()
        for label, val in (
            ("Automatic", "auto"),
            ("Use the GPU", "on"),
            ("Don't use the GPU", "off"),
        ):
            self.gpu.addItem(label, val)
        self.gpu_label = QLabel()
        form.addRow(self.gpu_label, self.gpu)
        self.arch_note = QLabel()
        self.arch_note.setWordWrap(True)
        self.arch_note.setTextFormat(Qt.RichText)
        form.addRow("Processor:", self.arch_note)
        lay.addWidget(how)

        # ---- folders ------------------------------------------------------
        fold = QGroupBox("Folders the tool can use")
        fl = QVBoxLayout(fold)
        expl = QLabel(
            "The tool sees <b>only</b> these folders. Data folders are "
            "<b>read-only</b> by default, so your originals can't be changed. Save "
            "results in the results folder, which appears in the tool as <b>/work</b>."
        )
        expl.setWordWrap(True)
        fl.addWidget(expl)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Folder on this computer", "Appears in the tool as", "Access", "Check"]
        )
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.itemChanged.connect(lambda *_: self._schedule_check())
        # Room for a few folders at any font size. Without a minimum, a long message
        # above (e.g. the processor warning) squeezes the table to less than a row.
        self.table.setMinimumHeight(
            hh.sizeHint().height()
            + FOLDER_ROWS_SHOWN * self.table.verticalHeader().defaultSectionSize()
            + 2 * self.table.frameWidth()
        )
        fl.addWidget(self.table)
        row = QHBoxLayout()
        add = QPushButton("Add data folder…")
        add.clicked.connect(self.add_folder)
        work = QPushButton("Change results folder…")
        work.clicked.connect(self.change_work)
        rm = QPushButton("Remove selected")
        rm.clicked.connect(self.remove_selected)
        for b in (add, work, rm):
            row.addWidget(b)
        row.addStretch()
        fl.addLayout(row)
        self.findings = QLabel()
        self.findings.setWordWrap(True)
        self.findings.setTextFormat(Qt.RichText)
        fl.addWidget(self.findings)
        self.agree = QCheckBox(
            "I understand the risks above and want to share these folders anyway"
        )
        self.agree.setVisible(False)
        self.agree.toggled.connect(lambda *_: self._update_buttons())
        fl.addWidget(self.agree)
        lay.addWidget(fold, 1)

        # ---- advanced -----------------------------------------------------
        adv = QGroupBox("More options")
        adv.setCheckable(True)
        adv.setChecked(
            bool(
                self.cfg.memory
                or self.cfg.cpus
                or self.cfg.command
                or (self.cfg.platform or "auto") != "auto"
            )
        )
        af = QFormLayout(adv)
        self.memory = QLineEdit(self.cfg.memory or "")
        self.memory.setPlaceholderText("no limit, e.g. 32g")
        self.cpus = QLineEdit(self.cfg.cpus or "")
        self.cpus.setPlaceholderText("no limit, e.g. 8")
        self.command = QLineEdit(" ".join(self.cfg.command or []))
        self.command.setPlaceholderText("only for 'No window' mode, e.g. python /work/run.py")
        af.addRow("Memory limit:", self.memory)
        af.addRow("Processor limit:", self.cpus)
        af.addRow("Command:", self.command)
        self.platform = QComboBox()
        self.platform.setToolTip(
            "Which build of the container to run. Automatic picks this computer's own "
            "processor type when the tool has one. Other types run under emulation: they "
            "work, but more slowly. Change this only to compare builds or work around a "
            "broken one."
        )
        self._fill_platforms()
        af.addRow("Processor type:", self.platform)
        self.exact = QCheckBox()
        if self.cfg.image_digest:
            self.exact.setText(
                f"Use exactly the same container version as before "
                f"({self.cfg.image_digest[:19]}…), for reproducibility"
            )
            self.exact.setChecked(self.from_record or self.cfg.exact)
            af.addRow(self.exact)
        self.command.textChanged.connect(lambda *_: self._refresh_modes())
        lay.addWidget(adv)

        # ---- buttons ------------------------------------------------------
        bb = QDialogButtonBox()
        self.preview_btn = bb.addButton("Preview commands…", QDialogButtonBox.HelpRole)
        self.fav_btn = bb.addButton("★ Add to Quick Access…", QDialogButtonBox.ActionRole)
        self.launch_btn = bb.addButton("Launch", QDialogButtonBox.AcceptRole)
        self.launch_btn.setDefault(True)
        bb.addButton(QDialogButtonBox.Cancel)
        self.preview_btn.clicked.connect(self.preview)
        self.fav_btn.clicked.connect(self.save_favourite)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.scroll.setWidget(self.body)
        outer = QVBoxLayout(self)
        outer.addWidget(self.scroll, 1)
        outer.addWidget(bb)

        self._timer = QTimer(self, singleShot=True, interval=300)
        self._timer.timeout.connect(self.check)
        self._load(self.cfg)
        self.runtime.currentIndexChanged.connect(lambda *_: self._refresh_modes())
        self.runtime.currentIndexChanged.connect(lambda *_: self._refresh_arch())
        self.platform.currentIndexChanged.connect(lambda *_: self._refresh_arch())
        self.version.currentIndexChanged.connect(lambda *_: self._version_changed())
        self._show_tool()
        self._sync_exact()
        self._refresh_arch()
        self._fit_to_screen()

    def _fit_to_screen(self) -> None:
        """Open big enough for everything in the window, but no bigger than the screen."""
        body = self.body.sizeHint()
        bar = self.scroll.verticalScrollBar().sizeHint().width()
        m = self.layout().contentsMargins()
        size = QSize(
            body.width() + bar + m.left() + m.right(),
            body.height()
            + self.layout().spacing()
            + self.layout().itemAt(1).sizeHint().height()
            + m.top()
            + m.bottom(),
        ).expandedTo(QSize(900, 720))
        if screen := self.screen():
            size = size.boundedTo(screen.availableGeometry().size() - FRAME_ALLOWANCE)
        self.resize(size)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # On X11 the window manager adds its frame after the window is shown.
        QTimer.singleShot(0, self._keep_on_screen)

    def _keep_on_screen(self) -> None:
        if not (screen := self.screen()):
            return
        size, corner = keep_on_screen(self.frameGeometry(), self.size(), screen.availableGeometry())
        if size != self.size():
            self.resize(size)
        if corner != self.frameGeometry().topLeft():
            self.move(corner)

    # ------------------------------------------------------------------
    def _initial_tool(self) -> Tool:
        """The version chosen before, the one a record ran, or the recommended one."""
        tags = {v.tag for v in self.base_tool.versions}
        tag = self.cfg.version if self.cfg.version in tags else ""
        if not tag and self.cfg.exact and self.cfg.image_digest and self.cfg.image:
            recorded = split_image(self.cfg.image)[1]
            tag = recorded if recorded in tags else ""
        return self.base_tool.with_version(tag)

    def _show_tool(self) -> None:
        """Describe the version in use: container, GPU needs."""
        t = self.tool
        self.sub.setText(
            f"{t.description}<br><span style='color:#5d6d7e'>Container: "
            f"{t.image}{' (pinned)' if t.pinned else ''}"
            + (f" · <a href='{t.docs}'>documentation</a>" if t.docs else "")
            + "</span>"
        )
        gpu_note = {
            "none": "this tool doesn't use a GPU",
            "optional": "optional",
            "recommended": "recommended for this tool",
            "required": "required",
        }[t.gpu]
        self.gpu_label.setText(f"GPU ({gpu_note}):")

    def _version_changed(self) -> None:
        self.tool = self.base_tool.with_version(self.version.currentData() or "")
        self._show_tool()
        self.platform.blockSignals(True)
        self.platform.clear()
        self._fill_platforms()
        self.platform.blockSignals(False)
        self._sync_exact()
        self._refresh_modes()
        self._refresh_arch()

    # ------------------------------------------------------------------
    def _load(self, cfg: LaunchConfig) -> None:
        idx = self.runtime.findData(cfg.runtime if cfg.runtime else "auto")
        self.runtime.setCurrentIndex(max(0, idx))
        self.gpu.setCurrentIndex(max(0, self.gpu.findData(cfg.gpu)))
        binds = [b for b in cfg.binds if Path(b.host).exists() or b.role != "work"]
        if not any(b.role == "work" for b in binds):
            work = default_work_folder()
            # Made when offered, as on the command line: otherwise opening the app from
            # the Finder or Start menu (home folder → ~/biolaunch-work) blocks the
            # first launch with "this folder doesn't exist".
            with contextlib.suppress(OSError):
                work.mkdir(parents=True, exist_ok=True)
            binds.insert(0, Bind(str(work), WORK_TARGET, "rw", role="work"))
        self.table.setRowCount(0)
        for b in sorted(binds, key=lambda b: b.role != "work"):
            self._add_row(b)
        self._refresh_modes(cfg.mode)
        self.check()

    def _fill_platforms(self) -> None:
        native = arch.host_platform(self.facts)
        listed = arch.tool_platforms(self.tool.platforms)
        auto = arch.choose_platform(self.tool.title, self.tool.platforms, self.facts, None)
        how = "this computer's own type" if auto.native else "runs under emulation, slower"
        self.platform.addItem(f"Automatic (recommended): {auto.platform}, {how}", "auto")
        for p in dict.fromkeys([native, *listed]):
            notes = ["this computer's own type, full speed" if p == native else "emulated, slower"]
            if p not in listed:
                notes.append("not listed for this tool")
            self.platform.addItem(f"{p}: {arch.describe(p)} ({'; '.join(notes)})", p)
        want = self.cfg.platform or "auto"
        idx = self.platform.findData(arch.platform_of(want) if want != "auto" else "auto")
        self.platform.setCurrentIndex(max(0, idx))

    def _runtime_info(self):
        rtname = self.runtime.currentData()
        if rtname and rtname != "auto":
            return self.facts.runtimes.get(rtname)
        from ..decide import choose_runtime

        try:
            return self.facts.runtimes.get(choose_runtime(self.facts, self.settings))
        except SystemExit:
            return None

    def _refresh_arch(self) -> None:
        """Say which build will run, and warn clearly when it will be emulated."""
        choice = arch.choose_platform(
            self.tool.title,
            self.tool.platforms,
            self.facts,
            self._runtime_info(),
            self.platform.currentData() or "auto",
        )
        if choice.native and not choice.warnings:
            text = coloured(
                f"✓ {choice.platform} build: made for this computer's "
                f"{arch.describe_host(self.facts)} processor, so it runs at full speed.",
                "ok",
            )
        else:
            text = "<br>".join(coloured(f"⚠ {w}", "warn", True) for w in choice.warnings)
        self.arch_note.setText(text)
        self.emulated = not choice.native

    def _add_row(self, b: Bind) -> None:
        self.table.blockSignals(True)
        r = self.table.rowCount()
        self.table.insertRow(r)
        host = QTableWidgetItem(b.host)
        host.setFlags(host.flags() & ~Qt.ItemIsEditable)
        host.setData(Qt.UserRole, b.role)
        host.setToolTip(b.host)
        self.table.setItem(r, 0, host)
        tgt = QTableWidgetItem(b.target)
        if b.role == "work":
            tgt.setFlags(tgt.flags() & ~Qt.ItemIsEditable)
            f = QFont(host.font())
            f.setBold(True)
            host.setFont(f)
        self.table.setItem(r, 1, tgt)
        acc = QComboBox()
        for k, v in ACCESS.items():
            acc.addItem(v, k)
            acc.setItemData(acc.count() - 1, ACCESS_HELP[k], Qt.ToolTipRole)
        acc.setCurrentIndex(acc.findData(b.mode))
        acc.setToolTip(ACCESS_HELP[b.mode])
        if b.role == "work":
            acc.setEnabled(False)
            acc.setToolTip("The results folder is always read-write.")
        acc.currentIndexChanged.connect(lambda *_: self._schedule_check())
        self.table.setCellWidget(r, 2, acc)
        self.table.setItem(r, 3, QTableWidgetItem(""))
        self.table.blockSignals(False)

    def binds(self) -> list[Bind]:
        out = []
        for r in range(self.table.rowCount()):
            host = self.table.item(r, 0)
            role = host.data(Qt.UserRole) or "data"
            target = self.table.item(r, 1).text().strip()
            if target and not target.startswith("/"):
                target = f"/data/{target}"
            mode = self.table.cellWidget(r, 2).currentData()
            out.append(Bind(host.text(), target, mode, role=role))
        return out

    def add_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Choose a data folder to share (read-only)")
        if d:
            self._add_row(Bind(d, default_target(d), "ro"))
            self.check()

    def change_work(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Choose the folder for results (/work)")
        if not d:
            return
        for r in range(self.table.rowCount()):
            if self.table.item(r, 0).data(Qt.UserRole) == "work":
                self.table.item(r, 0).setText(d)
                self.table.item(r, 0).setToolTip(d)
        self.check()

    def remove_selected(self) -> None:
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            if self.table.item(r, 0).data(Qt.UserRole) == "work":
                continue  # always keep a results folder
            self.table.removeRow(r)
        self.check()

    def _schedule_check(self) -> None:
        self._timer.start()

    def _refresh_modes(self, select: str | None = None) -> None:
        current = select or self.mode.currentData() or "auto"
        rt = self.runtime.currentData() or "auto"
        if rt == "auto":
            from ..decide import choose_runtime

            try:
                rt = choose_runtime(self.facts, self.settings)
            except SystemExit:
                rt = None
        self.mode.blockSignals(True)
        self.mode.clear()
        if rt is None:
            self.mode.addItem("No container engine available: see the Setup check tab", "auto")
        else:
            ranked = rank_modes(
                self.tool,
                self.facts,
                self.settings,
                runtime=rt,
                want_command=bool(self.command.text().strip()),
            )
            usable = [o for o in ranked if not o.blocked]
            best = usable[0].mode if usable else None
            self.mode.addItem(f"Automatic (best here: {MODE_NAMES.get(best, 'none')})", "auto")
            for o in ranked:
                self.mode.addItem(f"{MODE_NAMES[o.mode]}: {DESCRIPTIONS[o.mode]}", o.mode)
                i = self.mode.count() - 1
                if o.blocked:
                    item = self.mode.model().item(i)
                    item.setEnabled(False)
                    item.setToolTip(f"Not available here: {o.blocked}")
        idx = self.mode.findData(current)
        self.mode.setCurrentIndex(
            idx if idx >= 0 and self.mode.model().item(idx).isEnabled() else 0
        )
        self.mode.blockSignals(False)

    def check(self) -> None:
        """Re-check the folders and show what the person needs to know."""
        binds = self.binds()
        rtname = self.runtime.currentData()
        rt = (
            self.facts.runtimes.get(rtname)
            if rtname != "auto"
            else next(iter(self.facts.runtimes.values()), None)
        )
        rep = check_binds(
            binds, self.facts, rt, self.settings.blocked_paths, self.settings.sensitive_paths
        )
        self.table.blockSignals(True)
        for r, b in enumerate(binds):
            mine = [
                f
                for f in rep.findings
                if f.bind is not None and f.bind.host == b.host and f.bind.target == b.target
            ]
            worst = next(
                (
                    lvl
                    for lvl in ("block", "confirm", "warn", "info")
                    if any(f.level == lvl for f in mine)
                ),
                "ok",
            )
            item = self.table.item(r, 3)
            item.setText(f"{STATUS_ICONS.get(worst, '✓')} " + (mine[0].message if mine else "OK"))
            item.setToolTip("\n".join(f"{f.message}. {f.fix}" for f in mine))
        self.table.blockSignals(False)
        lines = []
        for f in rep.findings:
            if f.level in ("block", "confirm", "warn"):
                who = f"<b>{Path(f.bind.host).name or f.bind.host}</b>: " if f.bind else ""
                fix = f" <i>{f.fix}</i>" if f.fix else ""
                lines.append(
                    coloured(f"{STATUS_ICONS[f.level]} ", f.level, True) + who + f.message + fix
                )
        self.findings.setText(
            "<br>".join(lines) if lines else coloured("✓ These folders look fine.", "ok")
        )
        self.report = rep
        self.agree.setVisible(rep.needs_confirmation and not rep.blocked)
        if not rep.needs_confirmation:
            self.agree.setChecked(False)
        self._update_buttons()

    def _update_buttons(self) -> None:
        rep = getattr(self, "report", None)
        ok = (
            rep is not None
            and not rep.blocked
            and (not rep.needs_confirmation or self.agree.isChecked())
        )
        self.launch_btn.setEnabled(ok)
        self.launch_btn.setToolTip(
            ""
            if ok
            else "Fix the folder problems shown in red first, or tick the box to accept the risks."
        )

    def current_config(self) -> LaunchConfig:
        cmd = self.command.text().strip()
        import shlex

        return LaunchConfig(
            tool=self.tool.name,
            mode=self.mode.currentData() or "auto",
            runtime=self.runtime.currentData() or "auto",
            binds=self.binds(),
            gpu=self.gpu.currentData(),
            command=shlex.split(cmd) if cmd else None,
            memory=self.memory.text().strip() or None,
            cpus=self.cpus.text().strip() or None,
            image=self.cfg.image if self.exact.isChecked() else "",
            image_digest=self.cfg.image_digest if self.exact.isChecked() else None,
            exact=self.exact.isChecked(),
            version=self._chosen_version(),
            platform=self.platform.currentData() or "auto",
        )

    def _sync_exact(self) -> None:
        """Offer "exactly the same container version" only for the version it ran."""
        if not (self.cfg.image_digest and self.cfg.image and self.base_tool.versions):
            return
        same = split_image(self.cfg.image)[1] == self.tool.tag
        self.exact.setEnabled(same)
        if not same:
            self.exact.setChecked(False)

    def _chosen_version(self) -> str:
        """The tag chosen, or ``""`` for the recommended one (it follows the catalogue)."""
        rec = self.base_tool.recommended
        tag = self.version.currentData() or ""
        return "" if rec is None or tag == rec.tag else tag

    def preview(self) -> None:
        cfg = self.current_config()
        try:
            prep = prepare(
                cfg,
                facts=self.facts,
                settings=self.settings,
                confirmed=self.agree.isChecked(),
                preview=True,
            )
        except (LaunchBlocked, Exception) as e:  # noqa: BLE001 - shown to the person
            error_box(self, "Can't preview", str(e))
            return
        text = render_dry_run(prep.plan, prep.session)
        notes = "\n".join(f"# note: {w}" for w in prep.plan.warnings)
        prep.discard()
        dlg = QDialog(self)
        dlg.setWindowTitle("Commands biolaunch will run")
        dlg.resize(900, 500)
        v = QVBoxLayout(dlg)
        v.addWidget(
            QLabel(
                "For the curious, or for your IT team. Passwords are never on "
                "command lines, so they don't appear here."
            )
        )
        t = QPlainTextEdit((notes + "\n" if notes else "") + text)
        t.setReadOnly(True)
        t.setFont(QFont("monospace"))
        v.addWidget(t)
        b = QDialogButtonBox(QDialogButtonBox.Close)
        b.rejected.connect(dlg.reject)
        v.addWidget(b)
        dlg.exec()

    def save_favourite(self) -> None:
        cfg = self.current_config()
        if self.report.blocked:
            error_box(self, "Can't save", "Fix the folder problems first.")
            return
        cfg.tool_title = self.tool.title
        name, ok = QInputDialog.getText(
            self, "Add to Quick Access", "Name for this set-up:", text=cfg.summary()
        )
        if ok and name.strip():
            records.add_favourite(cfg, name.strip())
            self.fav_btn.setText("★ Saved to Quick Access")

    def accept(self) -> None:
        self.check()
        if self.report.blocked or (self.report.needs_confirmation and not self.agree.isChecked()):
            return
        self.result_config = self.current_config()
        self.confirmed = self.agree.isChecked()
        super().accept()


__all__ = ["LaunchDialog", "MODES"]

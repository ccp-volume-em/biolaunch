"""The Tools tab: a searchable list of tools, with details of the selected one."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from html import escape
from urllib.parse import quote, unquote

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ..catalog import Tool
from ..toollist import SORTS, arrange, badges

_TAG_LINK = "tag:"


def _tooltip(tool: Tool) -> str:
    # Rich text, so Qt wraps long descriptions instead of showing one very wide line.
    about = f"<p>{escape(tool.description)}</p>" if tool.description else ""
    return f"<p><b>{escape(tool.title)}</b></p>{about}<p>{escape(' · '.join(badges(tool)))}</p>"


def details_html(tool: Tool, last_used: datetime | None = None) -> str:
    """Everything the details panel says about ``tool``, as HTML."""
    out = [f"<h2>{escape(tool.title)}</h2>"]
    if tool.description:
        out.append(f"<p>{escape(tool.description)}</p>")
    out.append(f"<p>{escape(' · '.join(badges(tool)))}</p>")
    if tool.tags:
        links = " · ".join(
            f'<a href="{_TAG_LINK}{quote(str(t))}">{escape(str(t))}</a>' for t in tool.tags
        )
        out.append(f"<p><b>Tags:</b> {links}</p>")
    out.append(f"<p><b>Memory needed:</b> at least {tool.min_memory_gb:g} GB</p>")
    if len(tool.versions) > 1:
        items = "".join(
            f"<li>{'★ ' if v.recommended else ''}{escape(v.label or v.tag)}</li>"
            for v in tool.versions
        )
        out.append(f"<p><b>Versions</b> (★ recommended):</p><ul>{items}</ul>")
    when = f"{last_used:%Y-%m-%d %H:%M}" if last_used else "not yet"
    out.append(f"<p><b>Last used:</b> {when}</p>")
    if tool.docs.startswith(("https://", "http://")):
        out.append(f'<p><a href="{escape(tool.docs)}">Documentation for this tool</a></p>')
    return "".join(out)


class ToolsPage(QWidget):
    """The searchable tool list and its details panel.

    Signals
    -------
    open_requested(str)
        Show the launch window for the tool with this name.
    repeat_requested(str)
        Launch the tool with this name with the same set-up as last time.
    add_requested()
        Add a tool from BioContainers.
    """

    open_requested = Signal(str)
    repeat_requested = Signal(str)
    add_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._tools: dict[str, Tool] = {}
        self._last_used: dict[str, datetime] = {}

        v = QVBoxLayout(self)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search tools, e.g. segmentation")
        self.search.setAccessibleName("Search tools")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _: self._refill())
        top.addWidget(self.search, 1)
        label = QLabel("Sort by:")
        self.sort = QComboBox()
        for key, name in SORTS.items():
            self.sort.addItem(name, key)
        self.sort.currentIndexChanged.connect(lambda _: self._refill())
        label.setBuddy(self.sort)
        top.addWidget(label)
        top.addWidget(self.sort)
        add = QPushButton("Add from BioContainers…")
        add.setToolTip(
            "Add one of thousands of bioinformatics command-line tools "
            "(biocontainers.pro), e.g. samtools or cellpose"
        )
        add.clicked.connect(lambda: self.add_requested.emit())
        top.addWidget(add)
        v.addLayout(top)

        split = QSplitter()
        v.addWidget(split, 1)
        self.list = QListWidget()
        self.list.setAccessibleName("Tools")
        self.list.setSpacing(2)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(lambda *_: self._show_details())
        self.list.itemActivated.connect(lambda it: self.open_requested.emit(it.data(Qt.UserRole)))
        split.addWidget(self.list)

        panel = QWidget()
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(0, 0, 0, 0)
        self.details = QTextBrowser()
        self.details.setAccessibleName("About this tool")
        self.details.setOpenLinks(False)  # tag links search the list instead of opening
        self.details.anchorClicked.connect(self._link_clicked)
        pv.addWidget(self.details, 1)
        row = QHBoxLayout()
        self.open_btn = QPushButton("Open…")
        self.open_btn.clicked.connect(lambda: self.open_requested.emit(self.selected()))
        row.addWidget(self.open_btn)
        self.again_btn = QPushButton("Same as last time")
        self.again_btn.setToolTip("Launch with the same folders and options as your last launch")
        self.again_btn.clicked.connect(lambda: self.repeat_requested.emit(self.selected()))
        row.addWidget(self.again_btn)
        row.addStretch()
        pv.addLayout(row)
        split.addWidget(panel)
        split.setChildrenCollapsible(False)
        split.setSizes([400, 500])

    def set_tools(self, tools: Mapping[str, Tool], last_used: Mapping[str, datetime]) -> None:
        """Show these tools, keeping the search, order and selection."""
        self._tools = dict(tools)
        self._last_used = dict(last_used)
        self._refill()

    def selected(self) -> str:
        """The selected tool's name, or ``""`` if the search finds nothing."""
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else ""

    def select(self, name: str) -> None:
        """Select a tool, clearing the search if that hides it."""
        if self._row(name) < 0:
            self.search.clear()
        if (row := self._row(name)) >= 0:
            self.list.setCurrentRow(row)

    def _row(self, name: str) -> int:
        names = (self.list.item(i).data(Qt.UserRole) for i in range(self.list.count()))
        return next((i for i, n in enumerate(names) if n == name), -1)

    def _refill(self) -> None:
        keep = self.selected()
        found = arrange(
            self._tools.values(), self.search.text(), self.sort.currentData(), self._last_used
        )
        self.list.blockSignals(True)  # show the details once, when the list is complete
        self.list.clear()
        for tool in found:
            tags = " · ".join(str(t) for t in tool.tags[:2])
            item = QListWidgetItem(f"{tool.title}\n  {tags or badges(tool)[0]}")
            item.setData(Qt.UserRole, tool.name)
            item.setToolTip(_tooltip(tool))
            self.list.addItem(item)
        if found:
            self.list.setCurrentRow(max(0, self._row(keep)))
        self.list.blockSignals(False)
        self._show_details()

    def _show_details(self) -> None:
        name = self.selected()
        self.open_btn.setEnabled(bool(name))
        self.again_btn.setVisible(name in self._last_used)
        if name:
            self.details.setHtml(details_html(self._tools[name], self._last_used.get(name)))
        elif self._tools:
            self.details.setHtml(
                "<p>No tools match your search. Try fewer or different words, or clear the "
                "search box to see every tool.</p>"
            )
        else:
            self.details.setHtml("<p>There are no tools in the list.</p>")

    def _link_clicked(self, url: QUrl) -> None:
        link = url.toString(QUrl.FullyEncoded)
        if link.startswith(_TAG_LINK):
            self.search.setText(unquote(link.removeprefix(_TAG_LINK)))
        else:
            QDesktopServices.openUrl(url)

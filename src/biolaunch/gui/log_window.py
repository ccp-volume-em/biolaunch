"""A window that shows a session's log and keeps it up to date while it's open."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontDatabase, QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..logtail import read_tail

REFRESH_MS = 1000


class LogWindow(QDialog):
    """Live view of one session's log, like ``tail -f``.

    It re-reads the end of the log once a second when the file has grown. If you
    were reading the newest lines it follows them; if you scrolled up, it stays
    where you are.
    """

    def __init__(self, title: str, log: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.log = log
        self._size = -2  # never matches read_tail's sizes, so the first refresh fills
        self.setWindowTitle(title)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(900, 560)
        v = QVBoxLayout(self)
        note = QLabel(
            "Everything the tool prints, such as downloads and pipeline progress. "
            "Updates while this window is open."
        )
        note.setWordWrap(True)
        v.addWidget(note)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)  # keeps progress tables aligned
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        v.addWidget(self.text)
        b = QDialogButtonBox(QDialogButtonBox.Close)
        copy = b.addButton("Copy", QDialogButtonBox.ActionRole)
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.text.toPlainText()))
        b.rejected.connect(self.close)
        v.addWidget(b)
        self.refresh()
        self.timer = QTimer(self, interval=REFRESH_MS)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()

    def refresh(self) -> None:
        """Show the log's newest lines, if it has changed since the last look."""
        text, size = read_tail(self.log)
        if size == self._size:
            return
        self._size = size
        if size < 0:
            text = "The log can't be read yet. It appears once the tool starts."
        bar = self.text.verticalScrollBar()
        at_end = bar.value() >= bar.maximum() - 2
        keep = bar.value()
        self.text.setPlainText(text)
        bar.setValue(bar.maximum() if at_end else keep)

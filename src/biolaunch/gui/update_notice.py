"""The bar across the top of the main window saying that a new version is out."""

from __future__ import annotations

import webbrowser

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

from .. import __version__, updates


class UpdateNotice(QFrame):
    """Names the new version and links to it. Hidden until there is one."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.update_found: updates.Update | None = None
        self.setObjectName("updateNotice")
        # Both colours are set, so it stays readable in dark mode.
        self.setStyleSheet(
            "#updateNotice { background:#d6eaf8; border-radius:4px; }"
            "#updateNotice QLabel { color:#1b2631; }"
        )
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 6, 10, 6)
        self.label = QLabel()
        self.label.setWordWrap(True)
        h.addWidget(self.label, 1)
        self.whats_new = QPushButton("What's new")
        self.whats_new.clicked.connect(lambda: webbrowser.open(self.update_found.notes))
        self.get = QPushButton()
        self.get.clicked.connect(
            lambda: webbrowser.open(self.update_found.download or updates.GUIDE)
        )
        self.hide_btn = QPushButton("Hide")
        self.hide_btn.setToolTip("Don't mention this version again")
        self.hide_btn.clicked.connect(self._hide_version)
        for b in (self.whats_new, self.get, self.hide_btn):
            h.addWidget(b)
        self.hide()

    def announce(self, update: updates.Update) -> None:
        """Show the bar for ``update``."""
        self.update_found = update
        self.label.setText(
            f"<b>biolaunch {update.version} is available</b> (you have {__version__}). "
            "Close your tools and quit biolaunch before installing it."
        )
        self.get.setText("Download" if update.download else "How to update")
        self.show()

    def _hide_version(self) -> None:
        updates.hide(self.update_found.version)
        self.hide()

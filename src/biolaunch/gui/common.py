"""Shared GUI helpers: background work, icons and small widgets."""

from __future__ import annotations

import traceback
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QLabel, QMessageBox, QProgressBar, QWidget

from ..paths import human_bytes

_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="biolaunch-gui")


class _Bridge(QObject):
    done = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.done.connect(lambda cb, value: cb(value))


_bridge: _Bridge | None = None


def run_async(
    fn: Callable[[], object],
    on_done: Callable[[object], None],
    on_error: Callable[[BaseException], None] | None = None,
) -> Future:
    """Run ``fn`` in a worker thread; call ``on_done`` (or ``on_error``) on the GUI thread.

    Slow things (asking the container engine, measuring disks) never freeze the window.
    """
    global _bridge
    if _bridge is None:
        _bridge = _Bridge()

    def finished(f: Future):
        exc = f.exception()
        if exc is not None:
            if on_error:
                _bridge.done.emit(on_error, exc)
            else:
                traceback.print_exception(exc)
        else:
            _bridge.done.emit(on_done, f.result())

    fut = _pool.submit(fn)
    fut.add_done_callback(finished)
    return fut


def app_icon(size: int = 256) -> QIcon:
    """The biolaunch icon, drawn in code (no image files in the repository)."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(size * 0.04, size * 0.04, size * 0.92, size * 0.92)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor("#2a7ab0"))
    g.setColorAt(1, QColor("#1b4f72"))
    path = QPainterPath()
    path.addRoundedRect(r, size * 0.2, size * 0.2)
    p.fillPath(path, g)
    # a cell: membrane, nucleus, and a launch arrow
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 230))
    p.drawEllipse(QRectF(size * 0.2, size * 0.24, size * 0.6, size * 0.52))
    p.setBrush(QColor("#2a7ab0"))
    p.drawEllipse(QRectF(size * 0.38, size * 0.38, size * 0.24, size * 0.24))
    p.setBrush(QColor("#f5b041"))
    arrow = QPainterPath()
    arrow.moveTo(size * 0.62, size * 0.18)
    arrow.lineTo(size * 0.86, size * 0.18)
    arrow.lineTo(size * 0.86, size * 0.42)
    arrow.closeSubpath()
    p.drawPath(arrow)
    p.end()
    return QIcon(pm)


STATUS_COLOURS = {
    "ok": "#1e8449",
    "info": "#5d6d7e",
    "warn": "#b9770e",
    "fail": "#c0392b",
    "block": "#c0392b",
    "confirm": "#b9770e",
    "running": "#1e8449",
    "starting": "#2e86c1",
    "stopping": "#b9770e",
    "stopped": "#5d6d7e",
    "failed": "#c0392b",
    "killed": "#5d6d7e",
    "lost": "#c0392b",
}
STATUS_ICONS = {"ok": "✓", "info": "ℹ", "warn": "⚠", "fail": "✗", "block": "✗", "confirm": "⚠"}


def coloured(text: str, level: str, bold: bool = False) -> str:
    """Rich text in the colour for ``level``."""
    w = "600" if bold else "400"
    return f'<span style="color:{STATUS_COLOURS.get(level, "#000")};font-weight:{w}">{text}</span>'


def heading(text: str, size: int = 15) -> QLabel:
    lab = QLabel(text)
    f = QFont(lab.font())
    f.setPointSize(size)
    f.setBold(True)
    lab.setFont(f)
    return lab


def usage_bar(used: float | None, total: float | None, fmt_bytes: bool = True) -> QProgressBar:
    """A small bar like '12.3 GB of 32 GB'."""
    bar = QProgressBar()
    bar.setMaximumHeight(18)
    set_usage(bar, used, total, fmt_bytes)
    return bar


def set_usage(bar: QProgressBar, used: float | None, total: float | None, fmt_bytes=True) -> None:
    if not used or not total:
        bar.setRange(0, 1)
        bar.setValue(0)
        bar.setFormat("–")
        return
    pct = max(0, min(100, int(100 * used / total)))
    bar.setRange(0, 100)
    bar.setValue(pct)
    text = f"{human_bytes(used)} of {human_bytes(total)}" if fmt_bytes else f"{used:.0f}%"
    bar.setFormat(text)
    colour = "#c0392b" if pct > 90 else "#b9770e" if pct > 75 else "#2a7ab0"
    bar.setStyleSheet(f"QProgressBar::chunk {{ background: {colour}; }}")


def error_box(parent: QWidget, title: str, text: str, details: str = "") -> None:
    box = QMessageBox(QMessageBox.Warning, title, text, QMessageBox.Ok, parent)
    if details:
        box.setDetailedText(details)
    box.exec()

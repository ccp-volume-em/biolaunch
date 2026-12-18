"""Shared GUI helpers: background work, icons and small widgets."""

from __future__ import annotations

import traceback
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

from PySide6.QtCore import QObject, QPointF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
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


# The logo (a cube of volume EM data with organelles, and the corners of the next
# block), in units of a 288 × 288 square. Drawn in code so the repository holds no
# image files and the icon stays sharp at every size the installers need.
_CUBE = {
    "top": [(144, 6), (264, 76), (144, 142), (24, 76)],
    "left": [(24, 76), (144, 142), (144, 280), (24, 212)],
    "right": [(144, 142), (264, 76), (264, 212), (144, 280)],
}
_OUTSIDE = [(144, 6), (264, 76), (264, 212), (144, 280), (24, 212), (24, 76)]
_FACE_COLOURS = {"top": "#fcc6a3", "left": "#f9b785", "right": "#b5835d"}
_BLOBS = [
    (
        "#f28121",
        [
            (76, 72),
            (86, 63),
            (110, 61),
            (118, 50),
            (132, 42),
            (150, 42),
            (162, 50),
            (165, 62),
            (182, 67),
            (205, 71),
            (215, 80),
            (205, 90),
            (184, 90),
            (160, 82),
            (138, 80),
            (110, 80),
            (84, 80),
        ],
    ),
    (
        "#125b61",
        [
            (54, 140),
            (64, 130),
            (75, 140),
            (81, 162),
            (102, 180),
            (112, 197),
            (106, 209),
            (90, 211),
            (72, 210),
            (62, 198),
            (58, 172),
        ],
    ),
    (
        "#125b61",
        [
            (221, 132),
            (230, 135),
            (233, 143),
            (230, 153),
            (223, 165),
            (214, 178),
            (207, 192),
            (198, 205),
            (188, 216),
            (177, 222),
            (168, 222),
            (165, 214),
            (170, 203),
            (181, 190),
            (189, 178),
            (193, 166),
            (198, 152),
            (207, 139),
        ],
    ),
]
_CORNERS = [
    ((6, 57), [(45, 36), (6, 106), (-10, 48)]),
    ((282, 225), [(282, 178), (242, 247), (298, 230)]),
]


def _smooth_closed(points: list[tuple[float, float]]) -> QPainterPath:
    """A smooth closed curve through ``points`` (Catmull-Rom, as cubic Béziers)."""
    path = QPainterPath()
    n = len(points)
    path.moveTo(*points[0])
    for i in range(n):
        p0, p1, p2, p3 = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        path.cubicTo(*c1, *c2, *p2)
    return path


def _rounded_polygon(points: list[tuple[float, float]], radius: float) -> QPainterPath:
    """A closed polygon through ``points`` with each corner rounded off."""
    path = QPainterPath()
    n = len(points)
    for i in range(n):
        (px, py), (x, y), (nx, ny) = points[i - 1], points[i], points[(i + 1) % n]
        d1 = ((px - x) ** 2 + (py - y) ** 2) ** 0.5
        d2 = ((nx - x) ** 2 + (ny - y) ** 2) ** 0.5
        a = QPointF(x + (px - x) * radius / d1, y + (py - y) * radius / d1)
        b = QPointF(x + (nx - x) * radius / d2, y + (ny - y) * radius / d2)
        if i == 0:
            path.moveTo(a)
        else:
            path.lineTo(a)
        path.quadTo(QPointF(x, y), b)
    path.closeSubpath()
    return path


def app_icon(size: int = 256) -> QIcon:
    """The biolaunch logo as an icon, drawn in code (no image files in the repository).

    Parameters
    ----------
    size : int
        Width and height in pixels.
    """
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 288, size / 288)
    ink = QColor("#08090c")

    teal = QPen(QColor("#125b61"), 4.5, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin)
    p.setPen(teal)
    for (x, y), ends in _CORNERS:
        for ex, ey in ends:
            p.drawLine(QPointF(x, y), QPointF(ex, ey))

    outline = QPen(ink, 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    outside = _rounded_polygon(_OUTSIDE, 12)
    p.save()
    p.setClipPath(outside)
    p.setPen(Qt.NoPen)
    for face, corners in _CUBE.items():
        p.setBrush(QColor(_FACE_COLOURS[face]))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in corners]))
    p.restore()
    p.setPen(outline)
    p.setBrush(Qt.NoBrush)
    p.drawPath(outside)
    # The inner edges stop where the rounded outline cuts across their corner.
    p.drawLine(QPointF(144, 142), QPointF(144, 277))
    for x in (24, 264):
        p.drawLine(QPointF(144, 142), QPointF(x + (144 - x) * 0.04, 76 + 66 * 0.04))

    p.setPen(QPen(ink, 4.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    for colour, points in _BLOBS:
        p.setBrush(QColor(colour))
        p.drawPath(_smooth_closed(points))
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

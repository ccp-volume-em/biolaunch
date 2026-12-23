"""Keep a tool's title bar and menus on the screen (Linux, X11 windows).

Some tools open a window taller than the screen, with its title bar and menus above the
top edge, where nobody can reach them. While a tool runs in *Windows on this screen*
mode, this watches for its new windows and fits such a window to the usable part of the
screen, once. Windows that already fit, and other programs' windows, are never touched.

It talks to the X server through libX11, which every computer that shows X11 windows
has. Anything missing or unexpected means doing nothing: this must never stop a tool.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from ctypes import POINTER, byref, c_char_p, c_int, c_long, c_ubyte, c_uint, c_ulong, c_void_p
from dataclasses import dataclass
from pathlib import Path

INTERVAL = 2.0
# How long to watch a new window: tools may move or resize it while they start.
WATCH_SECONDS = 20.0


@dataclass(frozen=True)
class Rect:
    """A rectangle in screen pixels; ``y`` grows downwards."""

    x: int
    y: int
    w: int
    h: int


@dataclass(frozen=True)
class Window:
    """A top-level window, as the window manager shows it.

    Attributes
    ----------
    frame : Rect
        Position and size including the title bar and borders.
    pid : int
        The process that says it owns the window, as numbered inside its container
        (0: unknown).
    ordinary : bool
        An application window at its normal size: not a dialog, splash screen or
        panel, and not minimised, maximised or full-screen.
    """

    id: int
    frame: Rect
    pid: int
    ordinary: bool


@dataclass(frozen=True)
class Desktop:
    """The screen: its full size, the part free of panels, and how many monitors."""

    screen: Rect
    usable: Rect
    monitors: int


def fix_for(frame: Rect, desk: Desktop) -> str:
    """What brings a window's title bar into view: ``move``, ``maximise`` or ``""``.

    With several monitors, the usable area describes all of them together, so a window
    just below the top edge may be on a monitor without a panel. Then only a window
    above the top edge, where there is no monitor at all, counts as hidden.
    """
    top = desk.usable.y if desk.monitors == 1 else desk.screen.y
    if frame.y >= top:
        return ""
    if frame.y == desk.screen.y and frame.h == desk.screen.h:
        return ""  # full-screen without saying so, on purpose
    return "move" if frame.h <= desk.usable.h else "maximise"


def session_pids(sid: str, proc: Path = Path("/proc")) -> set[int]:
    """Process numbers a window of session ``sid`` may report.

    A tool in a container knows itself by its number inside the container, so that is
    what its windows say. Numbers that also belong to one of the person's other
    programs are left out, so that program's window can't be mistaken for the tool's.
    """
    mark = f"BIOLAUNCH_SESSION={sid}".encode()
    ours: set[int] = set()
    others: set[int] = set()
    for d in proc.iterdir():
        if not d.name.isdigit():
            continue
        try:
            env = (d / "environ").read_bytes().split(b"\0")
            status = (d / "status").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue  # someone else's process, or it has just ended
        if mark in env:
            line = next((x for x in status.splitlines() if x.startswith("NSpid:")), "")
            ours.add(int((line.split() or [d.name])[-1]))
        else:
            others.add(int(d.name))
    return ours - others


class Keeper:
    """Decides, for each new window of one session, whether and when to fix it."""

    def __init__(self, sid: str, pids: Callable[[str], set[int]] = session_pids):
        self._sid = sid
        self._pids = pids
        self._watched: dict[int, tuple[float, Rect]] = {}  # window: first seen, last frame
        self._done: set[int] = set()

    def look(self, windows: list[Window], desk: Desktop, now: float) -> list[tuple[Window, str]]:
        """The windows to fix now, and how. Each window is fixed at most once.

        A window is fixed only after staying still between two looks, so that a tool
        still arranging its own window isn't interrupted.
        """
        present = {w.id for w in windows}
        self._done &= present
        self._watched = {i: v for i, v in self._watched.items() if i in present}
        new = [w for w in windows if w.id not in self._done and w.id not in self._watched]
        ours = self._pids(self._sid) if new else set()
        for w in new:
            if w.pid and w.pid in ours:
                self._watched[w.id] = (now, Rect(0, 0, 0, 0))
            else:
                self._done.add(w.id)
        fixes = []
        for w in windows:
            if w.id not in self._watched:
                continue
            since, last = self._watched[w.id]
            still = w.frame == last
            self._watched[w.id] = (since, w.frame)
            how = fix_for(w.frame, desk) if w.ordinary and still else ""
            if how:
                fixes.append((w, how))
            if how or now - since > WATCH_SECONDS:
                del self._watched[w.id]
                self._done.add(w.id)
        return fixes


# ---- talking to the X server ------------------------------------------------------


class _ClientMessage(ctypes.Structure):
    _fields_ = [
        ("type", c_int),
        ("serial", c_ulong),
        ("send_event", c_int),
        ("display", c_void_p),
        ("window", c_ulong),
        ("message_type", c_ulong),
        ("format", c_int),
        ("data", c_long * 5),
        ("pad", c_long * 24),  # Xlib copies a whole XEvent, which is larger
    ]


_ERROR_HANDLER = ctypes.CFUNCTYPE(c_int, c_void_p, c_void_p)
# By default Xlib ends the whole program when, say, a window closes while being looked at.
_ignore_error = _ERROR_HANDLER(lambda _display, _event: 0)

_CLIENT_MESSAGE = 33
_TO_WINDOW_MANAGER = (1 << 19) | (1 << 20)  # SubstructureNotify | SubstructureRedirect
_FROM_PAGER = 2  # "the person asked", so window managers don't refuse it
_NORTH_WEST = 1  # positions mean the frame's top-left corner


def _load(name: str, signatures: dict[str, tuple]) -> ctypes.CDLL:
    lib = ctypes.CDLL(ctypes.util.find_library(name) or f"lib{name}.so")
    for fn, (result, *args) in signatures.items():
        getattr(lib, fn).restype = result
        getattr(lib, fn).argtypes = args
    return lib


def _load_x11() -> ctypes.CDLL:
    d, w = c_void_p, c_ulong
    pi, pu, pw = POINTER(c_int), POINTER(c_uint), POINTER(c_ulong)
    lib = _load(
        "X11",
        {
            "XOpenDisplay": (d, c_char_p),
            "XCloseDisplay": (c_int, d),
            "XDefaultRootWindow": (w, d),
            "XInternAtom": (w, d, c_char_p, c_int),
            "XGetGeometry": (c_int, d, w, pw, pi, pi, pu, pu, pu, pu),
            "XTranslateCoordinates": (c_int, d, w, w, c_int, c_int, pi, pi, pw),
            "XGetWindowProperty": (
                *(c_int, d, w, w, c_long, c_long, c_int, w),
                *(pw, pi, pw, pw, POINTER(POINTER(c_ubyte))),
            ),
            "XFree": (c_int, c_void_p),
            "XSendEvent": (c_int, d, w, c_int, c_long, c_void_p),
            "XSync": (c_int, d, c_int),
            "XSetErrorHandler": (c_void_p, _ERROR_HANDLER),
        },
    )
    lib.XSetErrorHandler(_ignore_error)
    return lib


def _load_randr() -> ctypes.CDLL | None:
    try:
        return _load(
            "Xrandr",
            {
                "XRRGetMonitors": (c_void_p, c_void_p, c_ulong, c_int, POINTER(c_int)),
                "XRRFreeMonitors": (None, c_void_p),
            },
        )
    except (OSError, AttributeError):
        return None


class _Screen:
    """One short connection to the X server.

    A new one is made for every look: Xlib ends the program if the server goes away
    while a connection is open, and that would skip the session's clean-up.
    """

    def __init__(self, x11: ctypes.CDLL, randr: ctypes.CDLL | None):
        self.x, self.randr = x11, randr

    def __enter__(self) -> _Screen:
        self.d = self.x.XOpenDisplay(None)
        if not self.d:
            raise OSError("no X display")
        self.root = self.x.XDefaultRootWindow(self.d)
        return self

    def __exit__(self, *_exc) -> None:
        self.x.XCloseDisplay(self.d)

    def atom(self, name: str) -> int:
        return self.x.XInternAtom(self.d, name.encode(), 0)

    def numbers(self, window: int, name: str) -> list[int]:
        """A window property holding 32-bit numbers; empty if it isn't set."""
        kind, fmt, count, left = c_ulong(), c_int(), c_ulong(), c_ulong()
        data = POINTER(c_ubyte)()
        failed = self.x.XGetWindowProperty(
            *(self.d, window, self.atom(name), 0, 4096, 0, 0),
            *(byref(kind), byref(fmt), byref(count), byref(left), byref(data)),
        )
        if failed or not data:
            return []
        try:
            if fmt.value != 32:
                return []
            # Xlib hands 32-bit values over as C longs, whatever their size here.
            return list(ctypes.cast(data, POINTER(c_ulong))[: count.value])
        finally:
            self.x.XFree(data)

    def _size(self, window: int) -> tuple[int, int] | None:
        root, x, y = c_ulong(), c_int(), c_int()
        w, h, border, depth = c_uint(), c_uint(), c_uint(), c_uint()
        ok = self.x.XGetGeometry(
            *(self.d, window, byref(root), byref(x), byref(y)),
            *(byref(w), byref(h), byref(border), byref(depth)),
        )
        return (w.value, h.value) if ok else None

    def desktop(self) -> Desktop | None:
        size, area = self._size(self.root), self.numbers(self.root, "_NET_WORKAREA")[:4]
        if size is None or len(area) < 4:
            return None
        return Desktop(Rect(0, 0, *size), Rect(*area), self._monitors())

    def _monitors(self) -> int:
        n = c_int()
        if self.randr is None:
            return 0  # unknown: treated like several, the cautious choice
        found = self.randr.XRRGetMonitors(self.d, self.root, 1, byref(n))
        if found:
            self.randr.XRRFreeMonitors(found)
        return n.value

    def windows(self) -> list[Window]:
        found = (self._window(i) for i in self.numbers(self.root, "_NET_CLIENT_LIST"))
        return [w for w in found if w]

    def _window(self, i: int) -> Window | None:
        size, x, y, child = self._size(i), c_int(), c_int(), c_ulong()
        if size is None or not self.x.XTranslateCoordinates(
            self.d, i, self.root, 0, 0, byref(x), byref(y), byref(child)
        ):
            return None
        left, right, top, bottom = (self.numbers(i, "_NET_FRAME_EXTENTS") + [0] * 4)[:4]
        w, h = size
        # Windows that draw their own title bar include an invisible shadow in their size.
        sl, sr, st, sb = (self.numbers(i, "_GTK_FRAME_EXTENTS") + [0] * 4)[:4]
        frame = Rect(
            x.value - left + sl,
            y.value - top + st,
            w + left + right - sl - sr,
            h + top + bottom - st - sb,
        )
        kinds = self.numbers(i, "_NET_WM_WINDOW_TYPE")
        special = {
            self.atom(f"_NET_WM_STATE_{s}")
            for s in ("HIDDEN", "FULLSCREEN", "MAXIMIZED_VERT", "SHADED")
        }
        ordinary = (
            (not kinds or kinds[0] == self.atom("_NET_WM_WINDOW_TYPE_NORMAL"))
            and not self.numbers(i, "WM_TRANSIENT_FOR")
            and not special & set(self.numbers(i, "_NET_WM_STATE"))
        )
        pid = (self.numbers(i, "_NET_WM_PID") or [0])[0]
        return Window(i, frame, pid, ordinary)

    def _ask(self, window: int, message: str, *data: int) -> None:
        e = _ClientMessage(type=_CLIENT_MESSAGE, send_event=1, display=self.d, window=window)
        e.message_type, e.format = self.atom(message), 32
        e.data[:] = [*data, *[0] * (5 - len(data))]
        self.x.XSendEvent(self.d, self.root, 0, _TO_WINDOW_MANAGER, byref(e))
        self.x.XSync(self.d, 0)

    def fix(self, w: Window, how: str, desk: Desktop) -> None:
        """Ask the window manager to move or maximise ``w``."""
        if how == "move":
            has_y = 1 << 9
            flags = _NORTH_WEST | has_y | (_FROM_PAGER << 12)
            self._ask(w.id, "_NET_MOVERESIZE_WINDOW", flags, w.frame.x, desk.usable.y)
            return
        across = w.frame.w > desk.usable.w
        self._ask(
            w.id,
            "_NET_WM_STATE",
            1,  # add
            self.atom("_NET_WM_STATE_MAXIMIZED_VERT"),
            self.atom("_NET_WM_STATE_MAXIMIZED_HORZ") if across else 0,
            _FROM_PAGER,
        )


def _watch(sid: str, stop: threading.Event, say: Callable[[str], None]) -> None:
    try:
        x11, randr = _load_x11(), _load_randr()
    except (OSError, AttributeError):
        return
    keeper = Keeper(sid)
    while not stop.wait(INTERVAL):
        with suppress(OSError, ValueError), _Screen(x11, randr) as screen:
            desk = screen.desktop()
            if desk is None:
                continue
            for w, how in keeper.look(screen.windows(), desk, time.monotonic()):
                screen.fix(w, how, desk)
                say("a window opened with its title bar off the screen; fitted it to the screen")


def start(sid: str, say: Callable[[str], None]) -> threading.Event:
    """Watch session ``sid``'s windows in the background until the event is set."""
    stop = threading.Event()
    if os.environ.get("DISPLAY"):
        threading.Thread(target=_watch, args=(sid, stop, say), daemon=True).start()
    return stop

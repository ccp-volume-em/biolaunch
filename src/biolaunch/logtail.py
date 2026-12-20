"""Read the end of a session's log and make terminal output readable as plain text.

Tools print for a terminal: colour codes, and progress bars that redraw one line
with carriage returns (tqdm) or move the cursor up (Nextflow). A text window shows
those as garbage, so they're cleaned up here, outside the desktop app, where they
can be tested.
"""

from __future__ import annotations

import locale
import re
from pathlib import Path

# Colour and cursor-movement sequences (CSI), and window-title sequences (OSC).
_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]")


def clean_log_text(text: str) -> str:
    """Turn terminal output into plain text.

    Colour and cursor codes are removed. A line redrawn with carriage returns (a
    progress bar) keeps only what was drawn last.

    Parameters
    ----------
    text : str
        Raw output, as written to the log.

    Returns
    -------
    str
        The same output, as it would read on a terminal once finished.
    """
    text = _ANSI.sub("", text)
    lines = []
    for line in text.split("\n"):
        if "\r" in line:
            parts = [p for p in line.split("\r") if p]
            line = parts[-1] if parts else ""
        lines.append(line)
    return "\n".join(lines)


def _fallback_encoding() -> str:
    return locale.getpreferredencoding(False)


def _decode(raw: bytes) -> str:
    """Decode log bytes: UTF-8, else the computer's own encoding.

    Tools in containers write UTF-8. On Windows, before Python 3.15, biolaunch's own
    messages reach the log in the Windows code page (e.g. cp1252) instead.
    """
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode(_fallback_encoding(), "replace")


def read_tail(path: str | Path, max_bytes: int = 200_000) -> tuple[str, int]:
    """Read the last part of a log file, cleaned for display.

    Parameters
    ----------
    path : str or Path
        The log file.
    max_bytes : int
        At most this many bytes from the end are read. If the file is longer, the
        first, partial line is dropped, so the text starts at a line boundary.

    Returns
    -------
    text : str
        The cleaned text; empty if the file can't be read.
    size : int
        The file's size when read, so a caller can tell whether it has grown. -1 if
        the file can't be read.
    """
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            start = max(0, size - max_bytes)
            fh.seek(start)
            raw = fh.read(size - start)
    except OSError:
        return "", -1
    if start > 0:  # cut on a line boundary, never inside a multi-byte character
        raw = raw.partition(b"\n")[2]
    return clean_log_text(_decode(raw)), size

"""Searching and sorting the tool list, and describing a tool in plain words."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import datetime

from .catalog import Tool

SORTS = {"name": "A–Z", "used": "Last used"}

_GPU_WORDS = {
    "none": "no GPU",
    "optional": "GPU optional",
    "recommended": "GPU recommended",
    "required": "needs a GPU",
}


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())


def matches(tool: Tool, text: str) -> bool:
    """Whether every word of ``text`` starts a word that describes ``tool``.

    Matching the start of words, not any part of them, lets people type as little as
    ``seg`` without ``em`` finding every tool whose description says "system".
    """
    about = _words(
        " ".join(map(str, [tool.name, tool.title, tool.description, *tool.tags, *tool.keywords]))
    )
    return all(any(w.startswith(q) for w in about) for q in _words(text))


def arrange(
    tools: Iterable[Tool],
    text: str = "",
    sort: str = "name",
    last_used: Mapping[str, datetime] | None = None,
) -> list[Tool]:
    """The tools matching ``text``, in the order to list them.

    Parameters
    ----------
    tools : iterable of Tool
        The catalogue's tools.
    text : str
        What the person typed in the search box; empty finds everything.
    sort : str
        A key of ``SORTS``: ``name``, or ``used`` for the latest launch first, with
        tools never launched after them, A–Z.
    last_used : mapping of str to datetime, optional
        When each tool was last launched, by tool name.
    """
    used = last_used or {}
    found = sorted((t for t in tools if matches(t, text)), key=lambda t: t.title.casefold())
    if sort == "used":  # sorting is stable, so tools never launched stay A–Z
        found.sort(key=lambda t: -used[t.name].timestamp() if t.name in used else 0.0)
    return found


def badges(tool: Tool) -> list[str]:
    """Short facts about a tool: its window, GPU use, versions and source."""
    out = [
        {"none": "no window", "web": "web app"}.get(tool.gui, "has a window"),
        _GPU_WORDS[tool.gpu],
    ]
    if len(tool.versions) > 1:
        out.append(f"{len(tool.versions)} versions")
    if tool.source == "biocontainers":
        out.append("BioContainers")
    if not tool.pinned:
        out.append("version not pinned")
    return out

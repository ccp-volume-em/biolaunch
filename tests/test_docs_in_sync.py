"""The documentation keeps up with the code: commands, options, tools and screenshots.

These fail when something people can use isn't described anywhere in docs/, so the
pull request that adds it also documents it.
"""

import argparse
import importlib.util
import os
import re
from pathlib import Path

import pytest

from biolaunch.catalog import load_catalog
from biolaunch.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
TEXT = "\n".join(p.read_text(encoding="utf-8") for p in DOCS.rglob("*.md"))


def _commands(parser=None, prefix=()):
    """Every command (with sub-commands, e.g. admin list) and its parser."""
    parser = parser or build_parser()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, sub in action.choices.items():
                yield (*prefix, name), sub
                yield from _commands(sub, (*prefix, name))


def _documented(word: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", TEXT) is not None


def test_every_command_is_documented():
    lines = [line for line in TEXT.splitlines() if "biolaunch " in line]
    missing = [
        " ".join(cmd)
        for cmd, _ in _commands()
        if len(cmd) == 1
        and cmd[0] != "gui"  # plain `biolaunch` opens the app
        and not any(re.search(rf"\bbiolaunch\b.*(?<![\w-]){cmd[0]}\b", line) for line in lines)
    ]
    assert not missing, f"commands not shown in any docs page: {missing}"


def test_every_option_is_documented():
    missing = []
    for cmd, parser in _commands():
        for action in parser._actions:
            longs = [o for o in action.option_strings if o.startswith("--") and o != "--help"]
            if not longs or action.help == argparse.SUPPRESS:
                continue
            if not any(_documented(o) for o in action.option_strings):
                missing.append(f"biolaunch {' '.join(cmd)} {longs[0]}")
    assert not missing, f"options not described in any docs page: {missing}"


def test_every_catalogue_tool_has_a_page():
    pages = {p: p.read_text(encoding="utf-8") for p in (DOCS / "tools").glob("*.md")}
    missing = [
        name
        for name in load_catalog()
        if not any(f"`{name}`" in text or f" {name} " in text for p, text in pages.items()
                   if p.name != "index.md")
    ]  # fmt: skip
    assert not missing, f"tools with no page in docs/tools/: {missing}"


# ---- screenshots ------------------------------------------------------------------


def _screenshot_script():
    path = ROOT / ".github" / "tools" / "make_screenshots.py"
    spec = importlib.util.spec_from_file_location("make_screenshots", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_screenshot_is_made_by_the_script():
    # A picture added by hand would never be refreshed when the app changes.
    shots = set(_screenshot_script().SHOTS)
    on_disk = {p.name for p in (DOCS / "images").glob("*.png")}
    assert on_disk == shots


def test_every_picture_the_docs_show_exists():
    used = set(re.findall(r"!\[[^\]]*\]\((?:\.\./)*images/([^)\s]+)\)", TEXT))
    assert used, "found no pictures: has the docs' image syntax changed?"
    assert not [u for u in used if not (DOCS / "images" / u).exists()]


def test_screenshot_script_makes_every_picture(tmp_path):
    pytest.importorskip("PySide6.QtWidgets")
    shots = _screenshot_script()
    before = dict(os.environ)
    written = shots.make(tmp_path)
    assert sorted(p.name for p in written) == sorted(shots.SHOTS)
    for p in written:
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    # It borrows HOME and biolaunch's folders while it runs; it must give them back.
    assert dict(os.environ) == before

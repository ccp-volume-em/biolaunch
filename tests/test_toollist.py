"""Finding a tool in the list: searching, sorting, and when each was last used."""

from datetime import UTC, datetime

import pytest

from biolaunch import records
from biolaunch.catalog import Tool, load_catalog
from biolaunch.records import LaunchConfig
from biolaunch.toollist import arrange, badges, matches

TOOLS = [
    Tool("zeta", "Zeta viewer", "x/zeta:1", description="Shows a system of images"),
    Tool("alpha", "alpha segmenter", "x/alpha:1", tags=["Image segmentation"]),
    Tool("mid", "Mid", "x/mid:1", keywords=["cryo-et", "EM"]),
]


def names(tools):
    return [t.name for t in tools]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", ["alpha", "mid", "zeta"]),  # everything, A–Z whatever the capitals
        ("  ", ["alpha", "mid", "zeta"]),
        ("SEGMENTATION", ["alpha"]),  # a tag, whatever the capitals
        ("viewer zeta", ["zeta"]),  # words in any order
        ("zeta segmentation", []),  # every word must match
        ("cryo-ET", ["mid"]),
        ("em", ["mid"]),  # not "system" or "segmenter"
    ],
)
def test_search(text, expected):
    assert names(arrange(TOOLS, text)) == expected


def test_last_used_puts_the_latest_first_and_unused_tools_after():
    used = {
        "mid": datetime(2026, 12, 1, tzinfo=UTC),
        "zeta": datetime(2026, 12, 2, tzinfo=UTC),
    }
    assert names(arrange(TOOLS, sort="used", last_used=used)) == ["zeta", "mid", "alpha"]


def test_badges_say_what_the_tool_needs():
    tool = Tool("t", "T", "x/t:1", gui="none", gpu="required", digest="sha256:0")
    assert badges(tool) == ["no window", "needs a GPU"]


def test_people_can_find_the_standard_tools_by_task():
    catalog = load_catalog()

    def find(text):
        return {n for n, t in catalog.items() if matches(t, text)}

    assert find("stitching") == {"muvis-align"}
    assert find("pixel classification") == {"ilastik"}
    assert {"napari-clemreg-empanada", "fiji-mobie"} <= find("clem")
    assert {"imod", "imod-etomo"} <= find("tomography")


def test_every_standard_tool_has_a_description_and_tags():
    assert [n for n, t in load_catalog().items() if not (t.description and t.tags)] == []


def _launched(tool, stamp, created, monkeypatch):
    monkeypatch.setattr(records.time, "strftime", lambda *_: stamp)
    return records.save_record(LaunchConfig(tool, created=created, session="abc123"))[0]


def test_last_used_is_the_newest_launch_of_each_tool(monkeypatch):
    _launched("imod", "20261201-090000", "2026-12-01T09:00:00+0000", monkeypatch)
    _launched("imod", "20261203-090000", "2026-12-03T09:00:00+0000", monkeypatch)
    _launched("imod-etomo", "20261204-090000", "2026-12-04T09:00:00+0000", monkeypatch)
    assert records.last_used(["imod", "imod-etomo", "ilastik"]) == {
        "imod": datetime(2026, 12, 3, 9, tzinfo=UTC),
        "imod-etomo": datetime(2026, 12, 4, 9, tzinfo=UTC),
    }


def test_a_damaged_record_is_passed_over(monkeypatch):
    _launched("imod", "20261201-090000", "2026-12-01T09:00:00+0000", monkeypatch)
    newest = _launched("imod", "20261203-090000", "2026-12-03T09:00:00+0000", monkeypatch)
    newest.write_text("{not yaml", encoding="utf-8")
    assert records.last_used(["imod"])["imod"].day == 1

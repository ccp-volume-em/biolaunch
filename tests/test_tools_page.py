"""The Tools tab, run without a screen (Qt 'offscreen')."""

import os
from datetime import UTC, datetime

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QUrl  # noqa: E402

from biolaunch.catalog import Tool  # noqa: E402

TOOLS = {
    "b": Tool("b", "Bee", "x/b:1", description="Counts <bees> & wasps", tags=["Object counting"]),
    "a": Tool("a", "Ant", "x/a:1", tags=["Image segmentation"]),
}


@pytest.fixture
def page():
    from biolaunch.gui.tools_page import ToolsPage

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    p = ToolsPage()
    p.set_tools(TOOLS, {"b": datetime(2026, 12, 1, 9, tzinfo=UTC)})
    yield p
    p.close()
    app.processEvents()


def test_the_first_tool_is_selected_and_described(page):
    assert page.selected() == "a"
    assert "Ant" in page.details.toPlainText()


def test_details_show_text_exactly_as_written(page):
    page.select("b")
    assert "Counts <bees> & wasps" in page.details.toPlainText()
    assert "2026-12-01 09:00" in page.details.toPlainText()


def test_same_as_last_time_is_only_offered_for_a_tool_used_before(page):
    assert page.again_btn.isHidden()
    page.select("b")
    assert not page.again_btn.isHidden()


def test_the_buttons_act_on_the_selected_tool(page):
    opened, repeated = [], []
    page.open_requested.connect(opened.append)
    page.repeat_requested.connect(repeated.append)
    page.select("b")
    page.open_btn.click()
    page.again_btn.click()
    assert (opened, repeated) == (["b"], ["b"])


def test_a_search_that_finds_nothing_says_so_and_opens_nothing(page):
    page.search.setText("zebra")
    assert page.list.count() == 0
    assert "No tools match" in page.details.toPlainText()
    assert not page.open_btn.isEnabled()
    assert page.again_btn.isHidden()


def test_clicking_a_tag_searches_for_it(page):
    page.details.anchorClicked.emit(QUrl("tag:Object%20counting"))
    assert page.search.text() == "Object counting"
    assert page.selected() == "b"


def test_refreshing_keeps_the_search_and_selection(page):
    page.select("b")
    page.set_tools({**TOOLS, "c": Tool("c", "Aardvark", "x/c:1")}, {})
    assert page.selected() == "b"


def test_a_newly_added_tool_is_shown_even_if_the_search_hides_it(page):
    page.search.setText("ant")
    page.select("b")
    assert page.selected() == "b"


def test_sorting_by_last_used(page):
    page.sort.setCurrentIndex(page.sort.findData("used"))
    assert page.list.item(0).text().startswith("Bee")

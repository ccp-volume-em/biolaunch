"""Turning a tool's terminal output into readable text for the log window."""

from biolaunch import logtail
from biolaunch.logtail import clean_log_text, read_tail


def test_colour_codes_are_removed():
    assert clean_log_text("\x1b[32mOK\x1b[0m done") == "OK done"


def test_cursor_movement_is_removed():
    # Nextflow moves the cursor up to redraw its progress table.
    assert clean_log_text("\x1b[2A\x1b[Kexecutor >  local (5)") == "executor >  local (5)"


def test_a_progress_bar_keeps_only_its_last_state():
    raw = "Segmenting:   0%\rSegmenting:  50%\rSegmenting: 100%\nFinished"
    assert clean_log_text(raw) == "Segmenting: 100%\nFinished"


def test_a_line_ending_in_a_carriage_return_keeps_its_text():
    assert clean_log_text("a\rb\r\nc") == "b\nc"


def test_plain_text_is_unchanged():
    assert clean_log_text("line 1\nline 2\n") == "line 1\nline 2\n"


def test_tail_starts_at_a_whole_line(tmp_path):
    log = tmp_path / "s.log"
    log.write_bytes(b"line1\nline2\nline3\n")  # 18 bytes
    # The last 8 bytes are "2\nline3\n": the partial "2" line is dropped.
    assert read_tail(log, max_bytes=8) == ("line3\n", 18)
    assert read_tail(log) == ("line1\nline2\nline3\n", 18)


def test_a_missing_log_reads_as_empty(tmp_path):
    assert read_tail(tmp_path / "none.log") == ("", -1)


def test_utf8_logs_are_read_as_utf8(tmp_path):
    log = tmp_path / "s.log"
    log.write_bytes("» Segmenting █\n".encode())
    assert read_tail(log) == ("» Segmenting █\n", 18)


def test_a_windows_code_page_log_is_still_readable(tmp_path, monkeypatch):
    # On Windows biolaunch's own "»" can reach the log as cp1252 byte 0xBB, which
    # isn't valid UTF-8. It must still show as "»", not as a replacement mark.
    monkeypatch.setattr(logtail, "_fallback_encoding", lambda: "cp1252")
    log = tmp_path / "s.log"
    log.write_bytes(b"\xbb start napari\n")
    assert read_tail(log) == ("» start napari\n", 15)


def test_a_cut_inside_a_utf8_character_is_dropped_with_its_line(tmp_path):
    # "█" is 3 bytes. Reading the last 7 bytes of "a█\nb█\n" (10 bytes) starts inside
    # the first "█"; that partial line goes, and the rest is still read as UTF-8.
    log = tmp_path / "s.log"
    log.write_bytes("a█\nb█\n".encode())
    assert read_tail(log, max_bytes=7) == ("b█\n", 10)

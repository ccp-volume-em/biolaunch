"""Turning a tool's terminal output into readable text for the log window."""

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

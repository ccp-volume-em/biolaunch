"""A tool's title bar stays on the screen, and nothing else is ever moved."""

import pytest

from biolaunch.onscreen import WATCH_SECONDS, Desktop, Keeper, Rect, Window, fix_for, session_pids

# A 1512 × 949 remote desktop with a 27-pixel bar along the top.
DESK = Desktop(Rect(0, 0, 1512, 949), Rect(0, 27, 1512, 922), monitors=1)
TWO_MONITORS = Desktop(Rect(0, 0, 3840, 1080), Rect(0, 27, 3840, 1053), monitors=2)
# MIB, as measured: 1400 × 980 with its top 14 pixels above the screen, plus a frame of
# 5 pixels each side and below, and a 29-pixel title bar.
MIB = Rect(50, -43, 1410, 1014)
FINE = Rect(300, 200, 600, 400)


@pytest.mark.parametrize(
    ("frame", "desk", "expected"),
    [
        (MIB, DESK, "maximise"),
        (Rect(100, -20, 500, 300), DESK, "move"),  # small enough: only needs moving
        (Rect(100, 10, 500, 300), DESK, "move"),  # title bar behind the desktop's bar
        (Rect(100, 27, 500, 300), DESK, ""),  # just below the bar
        (Rect(100, 700, 500, 600), DESK, ""),  # runs off the bottom: menus still reachable
        (Rect(-200, 100, 500, 300), DESK, ""),
        (Rect(0, 0, 1512, 949), DESK, ""),  # full-screen on purpose
        (Rect(2000, 0, 500, 300), TWO_MONITORS, ""),  # that monitor may have no bar
        (Rect(2000, -20, 500, 300), TWO_MONITORS, "move"),
    ],
)
def test_only_windows_with_a_hidden_top_are_fixed(frame, desk, expected):
    assert fix_for(frame, desk) == expected


def window(frame, id=1, pid=256, ordinary=True):
    return Window(id, frame, pid, ordinary)


@pytest.fixture
def keeper():
    return Keeper("mine", pids=lambda sid: {256} if sid == "mine" else set())


def looks(keeper, *frames, **kw):
    """How a window is fixed at each look, two seconds apart, as it changes."""
    out = []
    for i, frame in enumerate(frames):
        fixes = keeper.look([window(frame, **kw)], DESK, now=2.0 * i)
        out.append(fixes[0][1] if fixes else "")
    return out


def test_a_window_is_fixed_once_and_then_left_alone(keeper):
    assert looks(keeper, MIB, MIB, MIB, MIB) == ["", "maximise", "", ""]


def test_a_window_still_moving_is_not_interrupted(keeper):
    other = Rect(50, -30, 1410, 1014)
    assert looks(keeper, FINE, other, MIB, MIB) == ["", "", "", "maximise"]


def test_a_window_moved_long_after_it_opened_is_left_alone(keeper):
    settled = [FINE] * (int(WATCH_SECONDS / 2) + 2)
    assert set(looks(keeper, *settled, MIB, MIB, MIB)) == {""}


def test_other_programs_windows_are_never_touched(keeper):
    assert looks(keeper, MIB, MIB, MIB, pid=999) == ["", "", ""]
    assert looks(keeper, MIB, MIB, MIB, id=2, pid=0) == ["", "", ""]


def test_dialogs_and_minimised_windows_are_left_alone(keeper):
    assert looks(keeper, MIB, MIB, MIB, ordinary=False) == ["", "", ""]


def _process(proc, pid, env, nspid):
    d = proc / str(pid)
    d.mkdir(parents=True)
    (d / "environ").write_bytes(b"\0".join(e.encode() for e in env) + b"\0")
    (d / "status").write_text(f"Name:\tx\nNSpid:\t{nspid}\n", encoding="utf-8")


def test_a_tool_is_recognised_by_its_number_inside_the_container(tmp_path):
    _process(tmp_path, 1313180, ["A=1", "BIOLAUNCH_SESSION=mine"], "1313180\t14")
    _process(tmp_path, 1313500, ["BIOLAUNCH_SESSION=mine"], "1313500\t256")
    _process(tmp_path, 4000, ["BIOLAUNCH_SESSION=mine-too"], "4000\t9")  # another session
    (tmp_path / "self").mkdir()
    assert session_pids("mine", tmp_path) == {14, 256}


def test_a_number_shared_with_another_program_is_not_trusted(tmp_path):
    _process(tmp_path, 1313500, ["BIOLAUNCH_SESSION=mine"], "1313500\t2600")
    _process(tmp_path, 2600, ["HOME=/home/ana"], "2600")  # e.g. the web browser
    assert session_pids("mine", tmp_path) == set()

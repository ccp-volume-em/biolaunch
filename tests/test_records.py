"""Launch records, history, 'same as last time' and Quick Access favourites."""

from biolaunch import records
from biolaunch.binds import Bind
from biolaunch.records import LaunchConfig


def cfg(tool="napari-clemreg-empanada", **kw):
    return LaunchConfig(
        tool=tool,
        mode="xpra-html5",
        runtime="podman",
        binds=[Bind("/data/a", "/data/a", "ro"), Bind("/res", "/work", "rw", role="work")],
        **kw,
    )


def test_record_round_trips_through_yaml(tmp_path):
    c = cfg(image="quay.io/x/y:1", image_digest="sha256:" + "a" * 64, gpu="on")
    f = tmp_path / "r.yaml"
    f.write_text(c.dump())
    back = LaunchConfig.load(f)
    assert back.to_dict() == c.to_dict()
    assert "biolaunch run --config" in f.read_text()  # tells readers how to repeat it


def test_record_is_saved_to_history_and_work_folder(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    files = records.save_record(cfg(session="ana-napari-abc123"), work)
    assert len(files) == 2
    assert files[1].parent == work / "biolaunch-records"
    assert records.last_config().tool == "napari-clemreg-empanada"


def test_last_config_per_tool():
    records.save_record(cfg("fiji-mobie"))
    records.save_record(cfg("napari-clemreg-empanada"))
    assert records.last_config("fiji-mobie").tool == "fiji-mobie"


def test_recent_shows_repeated_setups_once():
    for _ in range(3):
        records.save_record(cfg())
    records.save_record(cfg("fiji-mobie"))
    assert len(records.recent()) == 2


def test_history_is_pruned():
    for i in range(5):
        records.save_record(cfg(session=f"s{i}"), keep=3)
    assert len(records.history(100)) <= 3


def test_favourites_add_rename_remove():
    records.add_favourite(cfg(session="x", created="t"), "My EM set-up")
    favs = records.favourites()
    assert [f.name for f in favs] == ["My EM set-up"]
    assert favs[0].session == ""  # a favourite is a template, not a past run
    assert records.is_favourite(cfg())
    records.add_favourite(cfg(), "My EM set-up")  # same name replaces
    assert len(records.favourites()) == 1
    records.remove_favourite("My EM set-up")
    assert records.favourites() == []


def test_unknown_schema_is_rejected():
    import pytest

    with pytest.raises(ValueError):
        LaunchConfig.from_dict({"schema": "something-else/1", "tool": "x"})

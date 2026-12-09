"""Installation tests: the package and its main dependencies install and import."""

from importlib.metadata import version

import pytest


def test_package_imports():
    try:
        import platformdirs  # noqa: F401
        import psutil  # noqa: F401
        import yaml  # noqa: F401

        import biolaunch.cli  # noqa: F401
    except ImportError as e:
        pytest.fail(f"Failed to import a required module: {e}")


def test_version_comes_from_package_metadata():
    import biolaunch

    assert biolaunch.__version__ == version("biolaunch")


def test_catalogue_loads():
    from biolaunch.catalog import load_catalog

    tools = load_catalog()
    assert "napari-clemreg-empanada" in tools
    assert tools["napari-clemreg-empanada"].gui == "qt"


def test_cli_help_runs(capsys):
    from biolaunch.cli import main

    with pytest.raises(SystemExit) as e:
        main(["--help"])
    assert e.value.code == 0
    assert "biolaunch" in capsys.readouterr().out

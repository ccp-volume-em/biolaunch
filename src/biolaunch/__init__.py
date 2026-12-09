"""biolaunch: open curated bioimage-analysis containers, GUIs included, safely and simply."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("biolaunch")
except PackageNotFoundError:  # running from a source checkout that isn't installed
    __version__ = "0.0.0"

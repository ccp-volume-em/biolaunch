# PyInstaller recipe for the desktop installers (Windows, macOS, Linux).
#
#   python packaging/make_icons.py            # draws the icons into build/icons/
#   pyinstaller --noconfirm packaging/biolaunch.spec
#
# Produces one folder with two programs that share the same libraries:
#   biolaunch      the command line (also used by the app for background sessions)
#   biolaunch-gui  the desktop app (no console window)
# On macOS the folder is wrapped in biolaunch.app.
# ruff: noqa
import sys
import tomllib
from pathlib import Path

ROOT = Path(SPECPATH).parent
# macOS shows the bundle's version in Finder and the About box; without it, 0.0.0.
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
ICONS = ROOT / "build" / "icons"
icon = {"win32": ICONS / "biolaunch.ico", "darwin": ICONS / "biolaunch.icns"}.get(
    sys.platform, ICONS / "biolaunch.png")

datas = [
    (str(ROOT / "src" / "biolaunch" / "catalog.yaml"), "biolaunch"),
    (str(ROOT / "images" / "display"), "biolaunch/_display"),
]
# Only the Qt parts the app uses: keeps the download around 100 MB instead of 500 MB.
excludes = ["PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
            "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtMultimedia", "PySide6.QtCharts",
            "PySide6.QtDataVisualization", "PySide6.QtPdf", "tkinter", "matplotlib", "numpy"]


def analysis(script):
    return Analysis([str(ROOT / "packaging" / script)], pathex=[str(ROOT / "src")],
                    datas=datas, excludes=excludes, noarchive=False)


cli_a = analysis("entry_cli.py")
gui_a = analysis("entry_gui.py")
cli_exe = EXE(PYZ(cli_a.pure), cli_a.scripts, [], exclude_binaries=True, name="biolaunch",
              console=True, icon=str(icon) if icon.exists() else None)
gui_exe = EXE(PYZ(gui_a.pure), gui_a.scripts, [], exclude_binaries=True, name="biolaunch-gui",
              console=False, icon=str(icon) if icon.exists() else None)
coll = COLLECT(cli_exe, cli_a.binaries, cli_a.datas, gui_exe, gui_a.binaries, gui_a.datas,
               name="biolaunch")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="biolaunch.app", icon=str(icon) if icon.exists() else None,
                 bundle_identifier="org.ccp-volume-em.biolaunch", version=VERSION,
                 info_plist={"CFBundleExecutable": "biolaunch-gui",
                             "CFBundleVersion": VERSION,
                             "NSHighResolutionCapable": True,
                             "LSMinimumSystemVersion": "14.4"})

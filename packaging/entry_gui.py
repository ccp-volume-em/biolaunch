"""Entry point of the packaged desktop app (PyInstaller)."""

import sys

from biolaunch.gui.app import main

sys.exit(main())

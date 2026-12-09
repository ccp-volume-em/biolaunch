"""Draw the app icon (from biolaunch.gui.common.app_icon) as PNG, ICO and ICNS.

Icons are generated at build time so no image files live in the repository.

    python packaging/make_icons.py   # writes build/icons/biolaunch.{png,ico,icns}
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from biolaunch.gui.common import app_icon  # noqa: E402

out = Path(__file__).resolve().parents[1] / "build" / "icons"
out.mkdir(parents=True, exist_ok=True)
app = QApplication([])
png = out / "biolaunch.png"
app_icon(1024).pixmap(1024, 1024).save(str(png))
img = Image.open(png)
img.save(out / "biolaunch.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
img.save(out / "biolaunch.icns")
print(f"icons written to {out}")

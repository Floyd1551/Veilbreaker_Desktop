"""Capture every workspace and section of the desktop GUI for visual review.

Usage: python tools/gui_screenshots.py OUT_DIR WIDTH HEIGHT [demo] [--scale 1.25]

WIDTH and HEIGHT are the physical screen size. The window gets the client area a
maximised Windows window has at that display scale: the screen divided by the
scale, less the taskbar and the title bar. Images are saved at physical pixels.

Renders offscreen with the application style. Writes <workspace>.png and
<workspace>__<section>.png. These are offscreen renders, not validation of a
physical display, DPI setting or platform font.
"""
import os
import re
import sys
import tempfile
from pathlib import Path

# Windows 11 defaults, in logical pixels.
TASKBAR_LOGICAL = 48
TITLE_BAR_LOGICAL = 32


def logical_client_size(width, height, scale=1.0):
    """Client area of a maximised window on a WIDTHxHEIGHT screen at the given display scale."""
    return round(width / scale), round(height / scale) - TASKBAR_LOGICAL - TITLE_BAR_LOGICAL


if __name__ == "__main__" and "--scale" in sys.argv:
    # Must be set before QApplication exists.
    os.environ["QT_SCALE_FACTOR"] = sys.argv[sys.argv.index("--scale") + 1]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtWidgets import QApplication, QTabWidget  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from veilbreaker import core  # noqa: E402
from veilbreaker.gui import MainWindow, STYLE, WORKSPACES  # noqa: E402


def _sectioned(page):
    """Visible tab widgets and section lists on a page (both expose the QTabWidget API)."""
    try:
        from veilbreaker.section_nav import SectionNavigator
        kinds = (QTabWidget, SectionNavigator)
    except ImportError:
        kinds = (QTabWidget,)
    return [w for kind in kinds for w in page.findChildren(kind) if w.isVisible()]


def _slug(text):
    return re.sub(r"[^A-Za-z0-9]+", "_", text.replace("&&", "and")).strip("_")


def capture(out, width, height, demo=False, scale=1.0):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    written = []
    with tempfile.TemporaryDirectory(prefix="veilbreaker-shots-") as folder:
        window = MainWindow(core.AppConfig(data_dir=folder))
        window.error = lambda *args: None
        window.resize(*logical_client_size(width, height, scale))
        window.show()
        if demo:
            window.show_demo()
        QTest.qWait(200)
        for workspace in WORKSPACES:
            window.show_workspace(workspace)
            QTest.qWait(150)
            target = out / f"{_slug(workspace).lower()}.png"
            window.grab().save(str(target))
            written.append(target.name)
            for sections in _sectioned(window.pages.currentWidget()):
                original = sections.currentIndex()
                for index in range(sections.count()):
                    sections.setCurrentIndex(index)
                    QTest.qWait(100)
                    target = out / f"{_slug(workspace).lower()}__{_slug(sections.tabText(index))}.png"
                    window.grab().save(str(target))
                    written.append(target.name)
                sections.setCurrentIndex(original)
        window.close()
    return written


if __name__ == "__main__":
    args = list(sys.argv[1:])
    scale = 1.0
    if "--scale" in args:
        at = args.index("--scale")
        scale = float(args[at + 1])
        del args[at:at + 2]
    if len(args) < 3:
        sys.exit(__doc__)
    names = capture(args[0], int(args[1]), int(args[2]), len(args) > 3 and args[3] == "demo", scale)
    print(f"{len(names)} screenshots written to {sys.argv[1]}")

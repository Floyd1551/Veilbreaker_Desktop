"""Capture every workspace and section of the desktop GUI for visual review.

Usage: python tools/gui_screenshots.py OUT_DIR WIDTH HEIGHT [demo]

Renders offscreen with the application style. Writes <workspace>.png and
<workspace>__<section>.png. These are offscreen renders, not validation of a
physical display, DPI setting or platform font.
"""
import os
import re
import sys
import tempfile
from pathlib import Path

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


def capture(out, width, height, demo=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    written = []
    with tempfile.TemporaryDirectory(prefix="veilbreaker-shots-") as folder:
        window = MainWindow(core.AppConfig(data_dir=folder))
        window.error = lambda *args: None
        window.resize(width, height)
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
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    names = capture(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), len(sys.argv) > 4 and sys.argv[4] == "demo")
    print(f"{len(names)} screenshots written to {sys.argv[1]}")

"""Native desktop workspace around the same collectors and reasoning as the CLI."""
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile

from PySide6.QtCore import Qt, QByteArray, QSize, QProcess, QSignalBlocker, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QFontDatabase, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
    QSpinBox, QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget, QSizePolicy,
    QTextBrowser, QVBoxLayout, QWidget,
)
from . import __version__, core
from .display_labels import source_label, status_label, readable_text
from .jobs import demo_payload
from .spectrum import SpectrumView
from .widgets import FlowLayout
from .scenarios import SCENARIOS, scenario_help
from .ui_icons import ui_icon, brand_icon, set_button_icon

STYLE = """
QWidget { background: #0d151c; color: #dce8ed; font-family: 'Segoe UI', 'DejaVu Sans'; font-size: 13px; }
QWidget#surfaceContainer { background: transparent; }
QWidget#diagnosticCollectionActions, QWidget#diagnosticInputActions { background: transparent; }
QLabel { background: transparent; }
QMainWindow { background: #0d151c; }
QFrame#sidebar { background: #080f15; border-right: 1px solid #263944; }
QLabel#brand { color: #f4f8ff; font-size: 17px; font-weight: 700; letter-spacing: 1px; }
QLabel#eyebrow { color: #65dbe7; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QLabel#title { font-size: 27px; font-weight: 600; color: #f4f8ff; }
QLabel#muted { color: #adbec8; }
QLabel#evidenceResult { color: #d7e3ea; padding: 8px 10px; border-radius: 6px; background: #13202b; border: 1px solid #2a3a46; }
QLabel#evidenceResult[tone="ok"] { border-color: #2f8f86; }
QLabel#evidenceResult[tone="bad"] { border-color: #d46a6a; color: #ffd0d0; }
QLabel#metric { font-size: 29px; color: #72e2ed; font-weight: 600; }
QFrame#card { background: #121e27; border: 1px solid #304653; border-radius: 8px; }
QFrame#card QLabel { background: transparent; border: none; }
QFrame#card QCheckBox { background: transparent; }
QFrame#collectorCard { background: #121e27; border: 1px solid #304653; border-radius: 8px; }
QFrame#collectorCard QLabel, QFrame#collectorCard QCheckBox { background: transparent; border: none; }
QLabel#collectorState { color: #98aac0; font-size: 11px; }
QLabel#collectorState[severity="missing"] { color: #ff929c; }
QLabel#collectorState[severity="untested"] { color: #f5c46b; }
QFrame#taskBanner { background: #1c3540; border-bottom: 1px solid #3b6b6c; }
QLabel#section { font-size: 18px; font-weight: 600; color: #f4f8ff; }
QLabel#workflowStep { color: #c8dce5; background: transparent; padding: 2px 0; }
QLabel#workflowArrow { color: #65dbe7; background: transparent; padding: 2px 4px; }
QListWidget { background: transparent; border: none; outline: none; }
QListWidget::item { padding: 12px 12px; margin: 2px 0; border-radius: 6px; color: #b4c6d0; }
QListWidget::item:selected { background: #12404c; color: #8debf2; }
QListWidget::item:hover { background: #172c36; }
QListWidget#sectionList { border: none; border-right: 1px solid #263944; padding-right: 8px; }
QListWidget#sectionList::item { padding: 6px 10px; margin: 1px 0; border-radius: 5px; }
QListWidget#sectionList::item:disabled { color: #65dbe7; padding: 12px 10px 4px 10px; background: transparent; }
QPushButton { background: #1a2d38; border: 1px solid #3a5663; border-radius: 5px; padding: 8px 13px; }
QPushButton:hover { background: #24404c; border-color: #72bac9; }
QPushButton:focus { border: 2px solid #73e1ec; }
QPushButton:checked { background: #19424a; border-color: #65dbe7; color: #9debf2; }
QPushButton:disabled { color: #63738a; background: #192232; border-color: #263247; }
QPushButton#primary { background: #65dbe7; color: #07232a; font-weight: 700; border: 1px solid #65dbe7; }
QPushButton#primary:hover { background: #9cecf2; }
QPushButton#primary:disabled { background: #31564f; color: #a6bab6; border-color: #31564f; }
QLineEdit, QComboBox, QAbstractSpinBox, QPlainTextEdit, QTextBrowser { background: #111b29; border: 1px solid #35465e; border-radius: 5px; padding: 8px; selection-background-color: #28574e; }
QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus, QPlainTextEdit:focus, QTableWidget:focus { border-color: #65dbe7; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: url(ASSET_ROOT/chevron-down.svg); width: 12px; height: 12px; }
QAbstractSpinBox { padding: 2px 24px 2px 8px; min-height: 30px; }
QAbstractSpinBox QLineEdit { border: none; padding: 0; background: transparent; }
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button { width: 22px; background: #223249; border: none; }
QAbstractSpinBox::up-arrow { image: url(ASSET_ROOT/chevron-up.svg); width: 12px; height: 12px; }
QAbstractSpinBox::down-arrow { image: url(ASSET_ROOT/chevron-down.svg); width: 12px; height: 12px; }
QCheckBox { padding: 6px 0; }
QCheckBox::indicator { width: 17px; height: 17px; background: #111b29; border: 1px solid #71839b; border-radius: 3px; }
QCheckBox::indicator:checked { background: #65dbe7; border-color: #65dbe7; image: url(ASSET_ROOT/check.svg); }
QCheckBox::indicator:disabled { border-color: #35465e; }
QCheckBox:focus { color: #87ecd5; }
QToolTip { background: #223249; color: #f4f8ff; border: 1px solid #7390ae; padding: 6px; }
QTableWidget { background: #131e2d; alternate-background-color: #182536; border: 1px solid #2b3c52; gridline-color: #253449; selection-background-color: #254d4b; }
QHeaderView::section { background: #1c2a3c; color: #adbed3; padding: 10px; border: none; font-weight: 600; }
QTabWidget::pane { border: 1px solid #2b3c52; }
QTabBar::tab { background: #162132; padding: 11px 16px; color: #9cacc2; }
QTabBar::tab:selected { background: #19424a; color: #a1eaf1; }
QTabBar::tear { width: 0; border: none; }
QTabBar QToolButton { background: #223249; border: none; border-left: 1px solid #2b3c52; width: 24px; }
QTabBar QToolButton:hover { background: #24404c; }
QTabBar QToolButton:disabled { background: #162132; }
QTabBar QToolButton::left-arrow { image: url(ASSET_ROOT/chevron-left.svg); width: 12px; height: 12px; }
QTabBar QToolButton::right-arrow { image: url(ASSET_ROOT/chevron-right.svg); width: 12px; height: 12px; }
QProgressBar { background: #18283b; border: none; border-radius: 3px; height: 5px; }
QProgressBar::chunk { background: #65dbe7; }
QScrollArea { border: none; }
QStatusBar { background: #0b111b; color: #a1b4c7; }
QMenuBar { background: #080f15; color: #b4c6d0; border-bottom: 1px solid #263944; padding: 2px 6px; }
QMenuBar::item { background: transparent; padding: 4px 10px; border-radius: 4px; }
QMenuBar::item:selected { background: #12404c; color: #8debf2; }
QMenu { background: #121e27; border: 1px solid #304653; padding: 4px; }
QMenu::item { padding: 6px 24px 6px 12px; border-radius: 4px; }
QMenu::item:selected { background: #12404c; color: #8debf2; }
QMenu::separator { height: 1px; background: #263944; margin: 4px 8px; }
QScrollBar:vertical { background: #080f15; width: 10px; margin: 0; border: none; }
QScrollBar:horizontal { background: #080f15; height: 10px; margin: 0; border: none; }
QScrollBar::handle:vertical { background: #304653; min-height: 28px; border-radius: 5px; margin: 2px; }
QScrollBar::handle:horizontal { background: #304653; min-width: 28px; border-radius: 5px; margin: 2px; }
QScrollBar::handle:hover { background: #65dbe7; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; border: none; background: none; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; border: none; background: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QLineEdit#pathField { background: #0f1820; color: #c8dce5; border-color: #263944; }
""".replace("ASSET_ROOT", (Path(__file__).parent / "assets").as_posix())


def label(text, name=None):
    widget = QLabel(text)
    widget.setWordWrap(True)
    if name:
        widget.setObjectName(name)
    return widget


# Sidebar workspaces in display order. Navigate by name with MainWindow.show_workspace.
WORKSPACES = ("Overview", "Investigate", "Evidence", "Surveys", "Configuration", "Tools", "Settings")
# Configuration sections, grouped. Navigate by name with MainWindow.show_configuration.
RECEIVER_TOOLS = ("hackrf_info", "hackrf_sweep", "soapy_power", "rtl_test", "rtl_power")
CONFIGURATION_GROUPS = (
    ("Connections", ("Network", "Cellular", "Starlink", "Spectrum receivers", "GPS", "Instruments")),
    ("Receiver", ("RF receiver", "Wireless survey")),
    ("Field readiness", ("Readiness", "Offline data", "Hardware catalog")),
)
# Investigate result sections, grouped. Navigate by name with MainWindow.show_result.
RESULT_GROUPS = (
    ("Assessment", ("Summary", "Hypotheses", "Findings", "Next tests")),
    ("Measurements", ("Metrics", "Collection", "Collection notes", "Nearby Wi-Fi", "Path trace")),
    ("Radio and location", ("Spectrum", "SDR report", "Cellular", "Location")),
    ("Wireless survey", ("Band activity", "Nearby Bluetooth")),
    ("Instruments", ("Radar and instruments",)),
)


def path_field(value, accessible_name):
    """Read-only, selectable file-system location; the full path stays in the tooltip."""
    field = QLineEdit()
    field.setObjectName("pathField")
    field.setReadOnly(True)
    field.setAccessibleName(accessible_name)
    set_path(field, value)
    return field


def set_path(field, value):
    field.setText(str(value))
    field.setToolTip(str(value))
    field.setCursorPosition(0)


def button(text, callback, primary=False):
    widget = QPushButton(text)
    widget.clicked.connect(callback)
    if primary:
        widget.setObjectName("primary")
    return widget


def table(headers):
    widget = QTableWidget(0, len(headers))
    widget.setHorizontalHeaderLabels(headers)
    widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    # Narrow columns elide their header text on the right instead of clipping both ends.
    widget.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    widget.horizontalHeader().setTextElideMode(Qt.TextElideMode.ElideRight)
    widget.verticalHeader().hide()
    widget.setAlternatingRowColors(True)
    widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    widget.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    widget.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    widget.setWordWrap(True)
    return widget


def fill(widget, rows):
    widget.setSortingEnabled(False)
    widget.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            item.setToolTip(str(value))
            widget.setItem(r, c, item)
    widget.resizeRowsToContents()


# Window size and last workspace, kept in the data folder (1.0 review G-25).
WINDOW_STATE_FILE = "desktop-window.json"
# Below this window height the sidebar footer hides (1366x768 at 125% leaves about 534).
SIDEBAR_FOOTER_MIN_HEIGHT = 700


def application_folder():
    """The installed application folder (README, notices, docs), or the source checkout."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def page(title, subtitle):
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(28, 24, 28, 22)
    layout.setSpacing(16)
    layout.addWidget(label(title, "title"))
    layout.addWidget(label(subtitle, "muted"))
    return widget, layout


class MainWindow(QMainWindow):
    def __init__(self, config=None):
        super().__init__()
        self.config = config if config is not None else core.load_config(None)
        self.process = None
        self.job_dir = None
        self.cancelled = False
        self.payload = None
        self.history_rows = []
        self.setWindowTitle(f"Veilbreaker Desktop {__version__}")
        self.setWindowIcon(brand_icon())
        available = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1320, available.width()), min(890, available.height()))
        self.setMinimumSize(min(760, available.width()), min(480, available.height()))
        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        side = QFrame()
        self.sidebar = side
        side.setObjectName("sidebar")
        side.setFixedWidth(210)
        rail = QVBoxLayout(side)
        rail.setContentsMargins(16, 24, 16, 20)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(8)
        self.brand_mark = QLabel()
        self.brand_mark.setAccessibleName("Veilbreaker emblem")
        self.brand_mark.setPixmap(brand_icon().pixmap(38, 38))
        brand_row.addWidget(self.brand_mark)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        self.brand_label = label("VEILBREAKER", "brand")
        brand_text.addWidget(self.brand_label)
        brand_text.addWidget(label("DESKTOP", "eyebrow"))
        brand_row.addLayout(brand_text, 1)
        rail.addLayout(brand_row)
        # Keep the established 210 px rail, widening only when the active font
        # (for example DejaVu Sans on Linux) needs more room for the wordmark.
        self.brand_label.ensurePolished()
        margins = rail.contentsMargins()
        needed = (margins.left() + margins.right() + 38 + brand_row.spacing()
                  + self.brand_label.sizeHint().width())
        side.setFixedWidth(max(210, needed))
        rail.addSpacing(30)
        self.nav = QListWidget()
        self.nav.setAccessibleName("Workspace navigation")
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setIconSize(QSize(20, 20))
        sections = list(WORKSPACES)
        self.nav.addItems(sections)
        for index, name in enumerate(('overview', 'investigate', 'evidence', 'surveys',
                                      'configuration', 'tools', 'settings')):
            self.nav.item(index).setIcon(ui_icon(name))
        navigation = self.menuBar().addMenu("&Navigate")
        for index, title in enumerate(sections):
            action = navigation.addAction(title, lambda checked=False, i=index: self.nav.setCurrentRow(i))
            action.setIcon(self.nav.item(index).icon())
            action.setShortcut(QKeySequence(f"Alt+{index + 1}"))
        navigation.addSeparator()
        search_action = navigation.addAction("Search Veilbreaker…", self.open_command_palette)
        search_action.setShortcut(QKeySequence("Ctrl+K"))
        help_menu = self.menuBar().addMenu("&Help")
        help_menu.addAction("&Keyboard shortcuts", self.show_shortcuts)
        help_menu.addAction("&User guide", lambda: self.open_application_file("README.md", "The user guide"))
        help_menu.addAction("Third-party &notices",
                            lambda: self.open_application_file("THIRD-PARTY-NOTICES.txt", "Third-party notices"))
        help_menu.addAction("Open &data folder", self.open_data_folder)
        help_menu.addSeparator()
        help_menu.addAction("&About Veilbreaker", self.show_about)
        rail.addWidget(self.nav)
        # The footer gives way on short windows so the seven workspaces never need their own scroll bar.
        self.sidebar_footer = QWidget()
        self.sidebar_footer.setObjectName("surfaceContainer")
        footer = QVBoxLayout(self.sidebar_footer)
        footer.setContentsMargins(0, 0, 0, 0)
        footer.addWidget(label("FIELD WORKSPACE", "eyebrow"))
        footer.addWidget(label("Evidence first.\nExplain every conclusion.", "muted"))
        footer.addSpacing(12)
        footer.addWidget(label(f"Desktop + CLI\nv{__version__}", "muted"))
        rail.addWidget(self.sidebar_footer)
        self.pages = QStackedWidget()
        row.addWidget(side)
        workspace = QVBoxLayout()
        workspace.setContentsMargins(0, 0, 0, 0)
        workspace.setSpacing(0)
        self.compact_navigation = QComboBox()
        for name, title in zip(('overview', 'investigate', 'evidence', 'surveys',
                                'configuration', 'tools', 'settings'), sections):
            self.compact_navigation.addItem(ui_icon(name), title)
        self.compact_navigation.setAccessibleName("Choose workspace page")
        self.compact_navigation.currentIndexChanged.connect(self.nav.setCurrentRow)
        self.nav.currentRowChanged.connect(self.compact_navigation.setCurrentIndex)
        workspace.addWidget(self.compact_navigation)
        self.task_banner = QFrame()
        self.task_banner.setObjectName("taskBanner")
        task_layout = QHBoxLayout(self.task_banner)
        task_layout.setContentsMargins(20, 10, 20, 10)
        self.task_status = label("", "muted")
        self.task_status.setAccessibleName("Current task progress")
        task_layout.addWidget(self.task_status, 1)
        self.task_cancel = button("Cancel task", self.cancel_task)
        task_layout.addWidget(self.task_cancel)
        self.task_banner.hide()
        workspace.addWidget(self.task_banner)
        workspace.addWidget(self.pages, 1)
        row.addLayout(workspace, 1)
        self.setCentralWidget(root)
        self.build_overview()
        self.build_diagnostics()
        self.build_history()
        from .survey_ui import SurveyPage
        self.survey_page = SurveyPage(self)
        self.nav.currentRowChanged.connect(lambda index: self.survey_page.show_landing() if index == 3 else None)
        self.nav.itemClicked.connect(lambda item: self.survey_page.show_landing() if item.text() == "Surveys" else None)
        self.add_scroll_page(self.survey_page)
        self.build_tools()
        self.build_toolbox()
        self.build_settings()
        for spin in self.findChildren(QSpinBox) + self.findChildren(QDoubleSpinBox):
            spin.lineEdit().setStyleSheet("padding: 0; border: none; background: transparent;")
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.show_workspace("Overview")
        self.update_navigation()
        self.find_shortcut = QShortcut(QKeySequence.StandardKey.Find, self)
        self.find_shortcut.activated.connect(self.focus_search)
        self.statusBar().showMessage("Ready • Choose a workflow or explore the synthetic demo")
        self.statusBar().messageChanged.connect(self.update_task_status)
        self.refresh_history()
        self.restore_window_state()

    def window_state_path(self):
        return self.config.root / WINDOW_STATE_FILE

    def restore_window_state(self):
        """Size and last workspace from the previous session; anything unreadable is ignored."""
        try:
            path = self.window_state_path()
            if not path.is_file() or path.stat().st_size > 65536:
                return
            state = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(state, dict):
            return
        geometry = state.get("geometry")
        if isinstance(geometry, str):
            self.restoreGeometry(QByteArray.fromBase64(geometry.encode("ascii", "ignore")))
        if state.get("workspace") in WORKSPACES:
            self.show_workspace(state["workspace"])

    def save_window_state(self):
        from .recovery import atomic_json
        try:
            self.config.root.mkdir(parents=True, exist_ok=True)
            atomic_json(self.window_state_path(), {
                "geometry": bytes(self.saveGeometry().toBase64()).decode("ascii"),
                "workspace": self.current_workspace()})
        except (OSError, ValueError):
            pass  # Remembering the window is a convenience; never block closing.

    def build_overview(self):
        from .overview_ui import OverviewWorkspace
        self.overview_panel = OverviewWorkspace(self)
        self.add_scroll_page(self.overview_panel)

    def show_about(self):
        from . import legal
        head, _, rest = legal.about_text().partition('\n\n')
        self.about_box = QMessageBox(QMessageBox.Icon.Information, 'About Veilbreaker', head, parent=self)
        self.about_box.setInformativeText(rest)
        self.about_box.open()

    def show_shortcuts(self):
        lines = [f"Alt+{index + 1}  {name}" for index, name in enumerate(WORKSPACES)]
        lines += ["Ctrl+K  Search Veilbreaker", "Ctrl+F  Search the current page",
                  "Alt+N  Navigate menu", "Alt+H  Help menu", "Alt+R  Run diagnostic (Investigate)"]
        self.shortcuts_box = QMessageBox(QMessageBox.Icon.Information, "Keyboard shortcuts", "Keyboard shortcuts", parent=self)
        self.shortcuts_box.setInformativeText("\n".join(lines))
        self.shortcuts_box.open()

    def open_application_file(self, name, title):
        path = application_folder() / name
        if not path.is_file():
            self.error(f"{title} ({name}) is in the installed application folder; it was not found at {path.parent}.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def open_command_palette(self):
        from .command_palette import CommandPalette
        if not hasattr(self, 'command_palette'):
            self.command_palette = CommandPalette(self)
        self.command_palette.search.clear()
        self.command_palette.open()
        self.command_palette.search.setFocus()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_navigation()

    def show_workspace(self, name):
        """Select a sidebar workspace by its displayed name."""
        if name not in WORKSPACES:
            raise ValueError(f"Unknown workspace {name!r}; choose from {', '.join(WORKSPACES)}")
        self.nav.setCurrentRow(WORKSPACES.index(name))

    def show_configuration(self, name):
        """Open Configuration at a section by its displayed name."""
        self.configuration_tabs.show_section(name)
        self.show_workspace("Configuration")

    def show_result(self, name):
        """Select an Investigate result section by its displayed name."""
        self.tabs.show_section(name)

    def navigate_to(self, kind, name):
        """Follow a field library link to a workspace, result section or configuration section."""
        try:
            if kind == "workspace":
                self.show_workspace(name)
            elif kind == "result":
                self.show_result(name)
                self.show_workspace("Investigate")
            elif kind == "configuration":
                self.show_configuration(name)
            else:
                return False
        except (KeyError, ValueError):
            return False
        return True

    def current_workspace(self):
        item = self.nav.currentItem()
        return item.text() if item is not None else None

    def update_navigation(self):
        if hasattr(self, "compact_navigation"):
            compact = self.width() < 1050
            self.sidebar.setVisible(not compact)
            self.sidebar_footer.setVisible(self.height() >= SIDEBAR_FOOTER_MIN_HEIGHT)
            self.compact_navigation.setVisible(compact)
            for name in ("tabs", "configuration_tabs"):
                navigator = getattr(self, name, None)
                if hasattr(navigator, "set_compact"):
                    navigator.set_compact(compact)

    def focus_search(self):
        """Ctrl+F: the current page's own search; pages without one open Search Veilbreaker."""
        workspace = self.current_workspace()
        if workspace == "Investigate":
            self.show_result("Metrics")
            field = self.metric_search
        elif workspace == "Evidence":
            field = self.history_search
        elif workspace == "Surveys":
            self.survey_page.show_landing()
            field = self.survey_page.session_search
        elif workspace == "Tools":
            field = self.toolbox_page.global_search
        else:
            self.open_command_palette()
            return
        self.pages.currentWidget().ensureWidgetVisible(field)
        field.setFocus()
        field.selectAll()

    def add_scroll_page(self, widget):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        self.pages.addWidget(scroll)

    def compact_diagnostics(self, index):
        compact = self.tabs.widget(index) in (self.spectrum_panel, self.sdr_report_panel)
        self.show_setup.blockSignals(True)
        self.show_setup.setChecked(not compact and not bool(self.payload))
        self.show_setup.blockSignals(False)
        self.toggle_setup(self.show_setup.isChecked())
        for panel in self.diagnostic_heading + [self.stats_panel]:
            panel.setVisible(not compact)

    def toggle_setup(self, checked):
        for panel in self.setup_panels:
            panel.setVisible(checked)

    def expand_spectrum(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Veilbreaker • Spectrum inspector")
        dialog.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        layout = QVBoxLayout(dialog)
        view = SpectrumView()
        view.set_band_plan(self.spectrum.band_plan, self.spectrum.show_bands)
        readout = label("", "muted")
        view.inspected.connect(readout.setText)
        actions = QHBoxLayout()
        actions.addWidget(button("Zoom in", lambda: view.zoom(0.75)))
        actions.addWidget(button("Zoom out", lambda: view.zoom(1.333333)))
        actions.addWidget(button("Reset view", view.reset_view))
        actions.addStretch()
        actions.addWidget(button("Close", dialog.close))
        layout.addLayout(actions)
        layout.addWidget(view, 1)
        layout.addWidget(readout)
        view.load_sweep(self.sweep_selector.currentData())
        view.set_trace_modes(self.spectrum.trace_modes)
        if view.traces and self.spectrum.threshold is not None:
            view.set_threshold(self.spectrum.threshold)
        self.spectrum_dialog = dialog
        dialog.showMaximized()

    def retry_diagnostic(self):
        if getattr(self, "last_run_request", None):
            self.start_job("run", **self.last_run_request)

    def build_diagnostics(self):
        widget, layout = page("Investigate", "Configure, collect and analyze a snapshot; preserve the evidence when finished.")
        self.diagnostic_heading = [layout.itemAt(0).widget(), layout.itemAt(1).widget()]
        self.workflow_strip = QWidget()
        self.workflow_strip.setObjectName("surfaceContainer")
        self.workflow_strip.setAccessibleName("Investigation workflow: configure, collect, analyze, preserve")
        self.workflow_strip.setToolTip("Workflow guide only; these steps do not indicate completion status.")
        workflow = FlowLayout()
        for number, title in enumerate(("Configure", "Collect", "Analyze", "Preserve"), 1):
            if number > 1:
                arrow = QLabel("›")
                arrow.setObjectName("workflowArrow")
                workflow.addWidget(arrow)
            workflow.addWidget(label(f"{number}  {title}", "workflowStep"))
        self.workflow_strip.setLayout(workflow)
        layout.addWidget(self.workflow_strip)
        self.diagnostic_heading.append(self.workflow_strip)
        page_layout = layout
        # Run and its companions sit above the setup card, so they stay near the top whether
        # setup is expanded or collapsed (1.0 review G-7).
        self.collection_row = QVBoxLayout()
        self.collection_row.setSpacing(8)
        page_layout.addLayout(self.collection_row)
        self.show_setup = QCheckBox("Configure next run")
        self.show_setup.setChecked(True)
        self.show_setup.toggled.connect(self.toggle_setup)
        page_layout.addWidget(self.show_setup)
        self.run_setup_card = QFrame()
        self.run_setup_card.setObjectName("card")
        page_layout.addWidget(self.run_setup_card)
        layout = QVBoxLayout(self.run_setup_card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        self.setup_panels = [self.run_setup_card]
        controls = QHBoxLayout()
        self.site = QLineEdit(self.config.site_id)
        self.site.setAccessibleName("Site identifier")
        self.site.setPlaceholderText("Site identifier")
        self.scenario = QComboBox()
        for key in sorted(core.SCENARIO_OVERRIDES):
            self.scenario.addItem(SCENARIOS[key][0], key)
        self.scenario.setCurrentIndex(self.scenario.findData(self.config.scenario))
        self.scenario.setAccessibleName("Diagnostic scenario")
        controls.addWidget(label("Site"))
        controls.addWidget(self.site, 1)
        controls.addWidget(label("Scenario"))
        controls.addWidget(self.scenario, 1)
        setup = QWidget()
        setup.setObjectName("surfaceContainer")
        setup.setLayout(controls)
        layout.addWidget(setup)
        self.scenario_description = label(scenario_help(self.scenario.currentData()), "muted")
        self.scenario_description.setWordWrap(True)
        self.scenario.currentIndexChanged.connect(lambda: self.scenario_description.setText(scenario_help(self.scenario.currentData())))
        scenario_actions = QHBoxLayout()
        self.scenario_hint = label(SCENARIOS.get(self.scenario.currentData(), ("", ""))[1].split(" Suggested tests:")[0], "muted")
        self.scenario.currentIndexChanged.connect(lambda: self.scenario_hint.setText(SCENARIOS.get(self.scenario.currentData(), ("", ""))[1].split(" Suggested tests:")[0]))
        scenario_actions.addWidget(self.scenario_hint, 1)
        self.scenario_help_toggle = QPushButton("Scenario details")
        self.scenario_help_toggle.setCheckable(True)
        self.scenario_help_toggle.toggled.connect(self.scenario_description.setVisible)
        scenario_actions.addWidget(self.scenario_help_toggle)
        layout.addLayout(scenario_actions)
        layout.addWidget(self.scenario_description)
        self.scenario_description.hide()
        layout.addWidget(label("SELECT COLLECTORS", "eyebrow"))
        options = FlowLayout()
        self.flags = {}
        self.collector_badges = {}
        for key, title, tip in [
            ("active", "Ping + DNS", "Send bounded ping and DNS measurements to configured targets."),
            ("guided", "Guided follow-up", "Also permits active tests and one supported follow-up cycle."),
            ("cellular", "Cellular", "Query the selected modem using read-only AT commands."),
            ("starlink", "Starlink", "Read telemetry from the configured dish management endpoint."),
            ("sdr", "SDR sweep", "Receive-only sweep of configured ranges with the selected spectrum receiver."),
            ("throughput", "Throughput", "Generate traffic to the configured iperf3 server."),
            ("wifi_scan", "Nearby Wi-Fi", "Read the operating system's list of nearby Wi-Fi networks. Receive-only."),
            ("path_trace", "Path trace", "Trace the route to the ping target and measure loss and latency at each hop. Sends bounded probes."),
            ("band_survey", "Band survey", "Receive-only sweeps of the selected band profiles with the selected spectrum receiver."),
            ("ble_scan", "Nearby Bluetooth", "Passive listening; nothing is sent."),
        ]:
            check = QCheckBox(title)
            check.setToolTip(tip)
            card = QFrame()
            card.setObjectName("collectorCard")
            card.setMinimumWidth(190)
            card.setMaximumWidth(235)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 9, 12, 9)
            card_layout.setSpacing(3)
            card_header = QHBoxLayout()
            card_icon = QLabel()
            card_icon.setObjectName('collectorIcon')
            card_icon.setAccessibleName(title + ' collector icon')
            icon_name = {'active': 'network', 'guided': 'guided', 'wifi_scan': 'wifi', 'path_trace': 'network',
                         'band_survey': 'sdr', 'ble_scan': 'bluetooth'}.get(key, key)
            card_icon.setPixmap(ui_icon(icon_name).pixmap(22, 22))
            check.setProperty('iconKey', icon_name)
            card_header.addWidget(card_icon)
            card_header.addWidget(check, 1)
            card_layout.addLayout(card_header)
            description = label(tip, "muted")
            description.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            card_layout.addWidget(description)
            state = label('Not checked', 'collectorState')
            state.setAccessibleName(title + ' readiness status')
            state.setToolTip('Run the selected-test readiness check for a prerequisite snapshot. Device connectivity is not checked here.')
            card_layout.addWidget(state)
            options.addWidget(card)
            self.flags[key] = check
            self.collector_badges[key] = state
        options_panel = QWidget()
        options_panel.setObjectName("surfaceContainer")
        options_panel.setLayout(options)
        layout.addWidget(options_panel)
        self.run_plan = label("", "muted")
        layout.addWidget(self.run_plan)
        for check in self.flags.values():
            check.toggled.connect(self.update_run_plan)
            check.toggled.connect(self.reset_readiness_badges)
        self.update_run_plan()
        actions = FlowLayout()
        self.run_button = button("&Run diagnostic", self.run_diagnostic, True)
        set_button_icon(self.run_button, 'investigate')
        self.update_run_plan()
        self.import_button = button("Import metrics…", self.import_metrics)
        self.cancel_button = button("Cancel task", self.cancel_task)
        self.cancel_button.setEnabled(False)
        self.cancel_button.hide()
        self.export_button = button("Save evidence ZIP…", self.export_evidence)
        self.export_button.setEnabled(False)
        actions.addWidget(self.run_button)
        actions.addWidget(button("Check selected test readiness", self.check_selected_readiness))
        actions.addWidget(self.cancel_button)
        self.retry_button = button("Retry after reconnect", self.retry_diagnostic)
        self.retry_button.setToolTip("Start a new diagnostic using the previous request and rediscover hardware. Requested active tests will run again.")
        self.retry_button.setEnabled(False)
        self.retry_button.hide()
        actions.addWidget(self.retry_button)
        self.clear_workspace_button = button("Clear workspace", self.clear_workspace)
        action_panel = QWidget()
        action_panel.setObjectName("diagnosticCollectionActions")
        action_panel.setLayout(actions)
        self.collection_row.addWidget(action_panel)
        layout.addWidget(label("INPUTS & WORKSPACE", "eyebrow"))
        input_actions = FlowLayout()
        input_actions.addWidget(self.import_button)
        input_actions.addWidget(button("Attach Android input…", self.import_android_capture))
        input_actions.addWidget(button("Live Android USB…", self.configure_android_usb))
        input_actions.addWidget(button("Clear Android input", self.clear_android_input))
        input_actions.addWidget(self.clear_workspace_button)
        input_panel = QWidget()
        input_panel.setObjectName("diagnosticInputActions")
        input_panel.setLayout(input_actions)
        layout.addWidget(input_panel)
        layout = page_layout
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.result_caption = label("No assessment yet • Run a diagnostic or import a JSON metric snapshot.", "muted")
        layout.addWidget(self.result_caption)
        result_actions = FlowLayout()
        self.view_report_button = button("View report", self.view_current_report)
        set_button_icon(self.view_report_button, 'evidence')
        self.view_report_button.setEnabled(False)
        result_actions.addWidget(self.view_report_button)
        self.map_button = button('Map GPS evidence', self.view_current_map)
        set_button_icon(self.map_button, 'surveys')
        self.map_button.setEnabled(False)
        result_actions.addWidget(self.map_button)
        result_actions.addWidget(self.export_button)

        layout.addLayout(result_actions)
        stats = QHBoxLayout()
        self.stat_labels = []
        for name in ("HEALTH / 100", "DATA QUALITY / 100", "FINDINGS", "ASSESSMENT"):
            card = QFrame()
            card.setObjectName("card")
            col = QVBoxLayout(card)
            col.addWidget(label(name, "eyebrow"))
            value = label("—", "metric")
            col.addWidget(value)
            stats.addWidget(card)
            self.stat_labels.append(value)
        stats_panel = QWidget()
        stats_panel.setLayout(stats)
        self.stats_panel = stats_panel
        layout.addWidget(stats_panel)
        from .section_nav import SectionNavigator
        self.tabs = SectionNavigator("Investigation results")
        self.tabs.setMinimumHeight(320)
        self.tabs.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.summary = QTextBrowser()
        self.summary.setOpenExternalLinks(False)
        self.summary.setPlainText("Your evidence summary will appear here. Missing measurements remain unknown.")
        self.hypotheses = table(["Likely cause", "Heuristic score", "Status", "Supporting / contradicting evidence"])
        self.hypotheses.horizontalHeaderItem(1).setToolTip(core.SCORE_NOTICE)
        self.findings = table(["Severity", "Finding", "Observation", "Recommended action"])
        self.next_tests = table(["Priority", "Next test", "Why", "Action"])
        followup_panel = QWidget()
        followup_layout = QVBoxLayout(followup_panel)
        followup_layout.addWidget(self.next_tests, 1)
        self.followup_details = QPlainTextEdit()
        self.followup_details.setReadOnly(True)
        self.followup_details.setAccessibleName("Selected follow-up guidance")
        self.followup_details.setPlaceholderText("Select a recommendation to review its procedure, requirements and supported setup.")
        followup_layout.addWidget(self.followup_details, 1)
        followup_actions = FlowLayout()
        self.prepare_followup_button = button("Prepare supported test options", self.prepare_followup)
        self.prepare_followup_button.setEnabled(False)
        followup_actions.addWidget(self.prepare_followup_button)
        followup_actions.addWidget(button("Edit connections", lambda: self.show_configuration("Network")))
        followup_actions.addWidget(button("Configuration", lambda: self.show_workspace("Configuration")))
        followup_layout.addLayout(followup_actions)
        self.next_tests.itemSelectionChanged.connect(self.select_followup)

        self.metrics = table(["Measurement", "Value", "Unit", "Sources (last source supplies value)"])
        metrics_panel = QWidget()
        metrics_layout = QVBoxLayout(metrics_panel)
        self.metric_search = QLineEdit()
        self.metric_search.setPlaceholderText("Filter metrics by name, value or collector · Ctrl+F")
        self.metric_search.setAccessibleName("Filter captured metrics")
        self.metric_search.setClearButtonEnabled(True)
        self.metric_search.textChanged.connect(self.filter_metrics)
        self.metric_count = label("No measurements yet.", "muted")
        metrics_layout.addWidget(self.metric_search)
        metrics_layout.addWidget(self.metric_count)
        metrics_layout.addWidget(self.metrics, 1)
        self.collection_table = table(["Collector", "Requested", "Outcome", "Seconds", "Missing measurements", "Notes"])
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.spectrum = SpectrumView()
        from .bandplan import load_plan
        try:
            self.spectrum.set_band_plan(load_plan(self.config.root / 'band-plan.json'))
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as exc:
            QTimer.singleShot(0, lambda message=str(exc): QMessageBox.warning(self, 'Using built-in U.S. reference', 'Saved band plan could not be loaded: ' + message))
        spectrum_panel = QWidget()
        self.spectrum_panel = spectrum_panel
        spectrum_layout = QVBoxLayout(spectrum_panel)
        self.spectrum_context = label("Saved sweep · Relative power (uncalibrated) · Not a live display", "muted")
        self.spectrum_context.setWordWrap(True)
        spectrum_layout.addWidget(self.spectrum_context)
        self.sweep_selector = QComboBox()
        self.sweep_selector.setAccessibleName("Captured spectrum range")
        self.sweep_selector.currentIndexChanged.connect(self.select_sweep)
        spectrum_actions = FlowLayout()
        range_actions = QHBoxLayout()
        range_actions.addWidget(self.sweep_selector, 1)
        range_actions.addWidget(button("Compare saved capture…", self.compare_spectrum))
        spectrum_layout.addLayout(range_actions)
        band_actions = FlowLayout()
        self.band_overlay = QCheckBox("Show band reference")
        self.band_overlay.setChecked(True)
        self.band_overlay.toggled.connect(lambda checked: self.spectrum.set_band_plan(self.spectrum.band_plan, checked))
        band_actions.addWidget(self.band_overlay)
        band_actions.addWidget(button("Band legend / import…", self.open_band_plan))
        self.spectrum_report_button = button("View SDR report", lambda: self.show_result("SDR report"))
        band_actions.addWidget(self.spectrum_report_button)

        for text, factor, name in (("+", 0.75, "Zoom in on the spectrum"), ("−", 1.333333, "Zoom out on the spectrum")):
            zoom = button(text, lambda checked=False, f=factor: self.spectrum.zoom(f))
            zoom.setAccessibleName(name)
            zoom.setToolTip(name)
            spectrum_actions.addWidget(zoom)
        spectrum_actions.addWidget(button("Reset", self.spectrum.reset_view))
        spectrum_actions.addWidget(button("Expand chart", self.expand_spectrum))
        while spectrum_actions.count():
            band_actions.addWidget(spectrum_actions.takeAt(0).widget())
        spectrum_layout.addLayout(band_actions)
        trace_actions = FlowLayout()
        self.trace_checks = {}
        for key, title, tip in (("median", "Median", "Middle level per bin across the sweeps."),
                                ("max", "Max hold", "Highest level seen in each bin."),
                                ("min", "Min hold", "Lowest level seen in each bin; approximates the quiet floor."),
                                ("mean", "Average (power)", "Average of linear power, converted back to dB.")):
            check = QCheckBox(title)
            check.setToolTip(tip + " Relative dB; uncalibrated.")
            check.setChecked(key in self.spectrum.trace_modes)
            check.toggled.connect(self.apply_trace_modes)
            trace_actions.addWidget(check)
            self.trace_checks[key] = check
        threshold_label = QLabel("Occupancy threshold (dB rel.)")
        trace_actions.addWidget(threshold_label)
        self.spectrum_threshold = QDoubleSpinBox()
        self.spectrum_threshold.setRange(-200.0, 50.0)
        self.spectrum_threshold.setSingleStep(1.0)
        self.spectrum_threshold.setDecimals(1)
        self.spectrum_threshold.setAccessibleName("Occupancy threshold, relative dB")
        self.spectrum_threshold.setToolTip("Bins at or above this level count as occupied. Default: median level + 6 dB.")
        threshold_label.setBuddy(self.spectrum_threshold)
        self.spectrum_threshold.valueChanged.connect(self.apply_spectrum_threshold)
        trace_actions.addWidget(self.spectrum_threshold)
        next_peak = button("Next peak", self.spectrum_next_peak)
        next_peak.setToolTip("Mark the strongest unmarked peak (key P). Key M marks the cursor; Delete clears.")
        trace_actions.addWidget(next_peak)
        trace_actions.addWidget(button("Clear markers", self.spectrum_clear_markers))
        spectrum_layout.addLayout(trace_actions)
        self.spectrum_summary = label("", "muted")
        self.spectrum_summary.setWordWrap(True)
        spectrum_layout.addWidget(self.spectrum_summary)
        spectrum_layout.addWidget(self.spectrum, 1)
        self.spectrum_readout = label("", "muted")
        self.spectrum.inspected.connect(self.spectrum_readout.setText)
        spectrum_layout.addWidget(self.spectrum_readout)
        sdr_panel = QWidget()
        self.sdr_report_panel = sdr_panel
        sdr_layout = QVBoxLayout(sdr_panel)
        from .report_viewer import OfflineReportBrowser
        self.sdr_report_view = OfflineReportBrowser()
        self.sdr_report_view.setOpenLinks(False)
        self.sdr_report_view.anchorClicked.connect(self.inspect_sdr_bin)
        self.sdr_report_view.setHtml("<p>No SDR capture evidence in this run.</p>")
        self.report_details = QCheckBox("Show technical details and sources")
        self.report_details.toggled.connect(self.render_sdr_report)
        sdr_layout.addWidget(self.report_details)
        sdr_layout.addWidget(self.sdr_report_view, 1)
        export_actions = FlowLayout()
        export_actions.addWidget(button("Export SDR HTML…", lambda: self.export_sdr_report("html")))
        export_actions.addWidget(button("Export SDR JSON…", lambda: self.export_sdr_report("json")))
        export_actions.addWidget(button("Export band CSV…", lambda: self.export_sdr_report("csv")))
        sdr_layout.addLayout(export_actions)
        self.cellular_report_view = OfflineReportBrowser()
        self.cellular_report_view.setHtml('<p>No Android cellular evidence in this run.</p>')
        self.location_report_view = OfflineReportBrowser()
        self.location_report_view.setHtml('<p>No location evidence loaded.</p>')
        from .wifi_scan_ui import WiFiScanPanel
        self.wifi_scan_panel = WiFiScanPanel()
        from .path_trace_ui import PathTracePanel
        self.path_trace_panel = PathTracePanel()
        from .instruments_ui import InstrumentsPanel
        self.instruments_panel = InstrumentsPanel(self.config)
        self.instruments_panel.configure_requested.connect(lambda: self.show_configuration("Instruments"))
        from .wireless_survey_ui import BandActivityPanel, BluetoothPanel
        self.band_activity_panel = BandActivityPanel()
        self.bluetooth_panel = BluetoothPanel()
        panels = {"Band activity": self.band_activity_panel, "Nearby Bluetooth": self.bluetooth_panel,
                  "Radar and instruments": self.instruments_panel, "Nearby Wi-Fi": self.wifi_scan_panel, "Path trace": self.path_trace_panel, "Summary": self.summary, "Hypotheses": self.hypotheses, "Findings": self.findings,
                  "Next tests": followup_panel, "Metrics": metrics_panel, "Collection": self.collection_table,
                  "Collection notes": self.notes, "Spectrum": spectrum_panel, "SDR report": sdr_panel,
                  "Cellular": self.cellular_report_view, "Location": self.location_report_view}
        for group, names in RESULT_GROUPS:
            self.tabs.add_group(group)
            for name in names:
                self.tabs.addTab(panels[name], name)
        self.tabs.currentChanged.connect(self.compact_diagnostics)
        layout.addWidget(self.tabs, 1)
        self.add_scroll_page(widget)

    def build_history(self):
        from .evidence_ui import build_evidence_page
        build_evidence_page(self, page, label, button, table)

    def build_tools(self):
        widget, layout = page("Configuration", "Prepare equipment, configure receive presets and check field readiness.")
        from .section_nav import SectionNavigator
        self.configuration_tabs = SectionNavigator("Configuration sections")
        layout.addWidget(self.configuration_tabs)
        self.configuration_tabs.add_group(CONFIGURATION_GROUPS[0][0])
        self.build_connection_sections()
        self.connection_actions = QWidget()
        self.connection_actions.setObjectName("surfaceContainer")
        connection_bar = QVBoxLayout(self.connection_actions)
        connection_bar.setContentsMargins(0, 0, 0, 0)
        connection_bar.addWidget(label("Connection changes apply to the next investigation. Saving never starts a test.", "muted"))
        self.settings_feedback = label("All connection settings are saved together.", "muted")
        connection_bar.addWidget(self.settings_feedback)
        connection_buttons = FlowLayout()
        self.save_connections = button("Save connection settings", self.save_network_settings, True)
        connection_buttons.addWidget(self.save_connections)
        self.reload_connections = button("Reload saved settings", self.reload_settings)
        connection_buttons.addWidget(self.reload_connections)
        connection_bar.addLayout(connection_buttons)
        layout.addWidget(self.connection_actions)
        connection_count = len(CONFIGURATION_GROUPS[0][1])
        self.configuration_tabs.currentChanged.connect(
            lambda index: self.connection_actions.setVisible(0 <= index < connection_count))
        self.configuration_tabs.add_group(CONFIGURATION_GROUPS[1][0])
        receiver = QWidget()
        receiver_layout = QVBoxLayout(receiver)
        sdr_actions = FlowLayout()
        self.discover_receivers_button = button("Discover receivers", lambda: self.start_job("receiver_info"))
        sdr_actions.addWidget(self.discover_receivers_button)
        capture = button("Capture selected preset", self.capture_preset, True)
        set_button_icon(capture, 'sdr')
        self.capture_button = capture
        capture.setToolTip("Receive-only capture using the settings below. RF amplifier and antenna power stay off.")
        sdr_actions.addWidget(capture)
        self.rf_receive_note = label("Receive-only • RF amplifier and antenna power off", "muted")
        sdr_actions.addWidget(self.rf_receive_note)
        receiver_layout.addLayout(sdr_actions)
        from .rf_workflow import PRESETS, BIN_WIDTHS
        preset_form = QFormLayout()
        self.rf_preset = QComboBox()
        self.rf_preset.addItems(PRESETS)
        self.rf_sweeps = QSpinBox()
        self.rf_sweeps.setRange(1, 20)
        self.rf_sweeps.setValue(3)
        self.rf_bins = QComboBox()
        for width in BIN_WIDTHS:
            self.rf_bins.addItem(f"{width // 1000} kHz", width)
        self.rf_bins.setCurrentIndex(3)
        self.rf_lna, self.rf_vga = QComboBox(), QComboBox()
        for value in range(0, 41, 8):
            self.rf_lna.addItem(f"{value} dB", value)
        for value in range(0, 63, 2):
            self.rf_vga.addItem(f"{value} dB", value)
        self.rf_lna.setCurrentIndex(2)
        self.rf_vga.setCurrentIndex(10)
        self.rf_gain = QSpinBox()
        self.rf_gain.setRange(0, 76)
        self.rf_gain.setSuffix(" dB")
        self.rf_gain.setValue(30)
        for title, control in [("Receive band", self.rf_preset), ("Sweep count", self.rf_sweeps),
                               ("Requested bin width", self.rf_bins), ("LNA gain", self.rf_lna), ("VGA gain", self.rf_vga),
                               ("Gain", self.rf_gain)]:
            control.setAccessibleName(title)
            preset_form.addRow(title, control)
        self.rf_preset_form = preset_form
        receiver_layout.addLayout(preset_form)
        receiver_layout.addWidget(label("Smaller bins resolve finer frequency detail and produce more data. Record antenna and placement changes when comparing captures. These controls apply to Capture selected preset; diagnostic SDR sweeps use Configuration › Spectrum receivers.", "muted"))
        self.configuration_tabs.addTab(receiver, "RF receiver")
        self.hardware_settings.fields["sdr.receiver"].currentIndexChanged.connect(self.show_receiver_controls)
        self.show_receiver_controls()
        from .wireless_survey_ui import WirelessSurveySettings
        self.wireless_settings = WirelessSurveySettings()
        self.wireless_settings.load(self.config)
        self.wireless_settings.save_button.clicked.connect(self.save_wireless_settings)
        self.configuration_tabs.addTab(self.wireless_settings, "Wireless survey")
        self.configuration_tabs.add_group(CONFIGURATION_GROUPS[2][0])
        readiness = QWidget()
        readiness_layout = QVBoxLayout(readiness)
        readiness_layout.addWidget(label("Readiness checks the tests selected on Investigate using the connection details in this workspace. Serial-port listing does not open ports. Results are snapshots, not live connection status.", "muted"))
        actions = FlowLayout()
        self.readiness_buttons = []
        for title, action in [("Check readiness", "doctor"), ("List serial ports", "ports"),
                              ("Modem driver matrix", "drivers"), ("Engine self-test", "selftest")]:
            self.readiness_buttons.append(button(title, lambda checked=False, a=action: self.start_job(a)))
        self.readiness_buttons.append(button("Check selected diagnostic prerequisites", self.check_selected_readiness))
        for control in self.readiness_buttons:
            actions.addWidget(control)
        readiness_layout.addLayout(actions)
        self.readiness_caption = label("No selected-test check yet. Results are snapshots; recheck after changing settings or devices.", "muted")
        readiness_layout.addWidget(self.readiness_caption)
        self.readiness_table = table(["Prerequisite", "State", "Details / next action"])
        self.readiness_table.setMinimumHeight(200)
        readiness_layout.addWidget(self.readiness_table)
        readiness_followup = FlowLayout()
        readiness_followup.addWidget(button("Edit connections", lambda: self.show_configuration("Network")))
        readiness_layout.addLayout(readiness_followup)
        self.configuration_tabs.addTab(readiness, "Readiness")
        offline = QWidget()
        offline_layout = QVBoxLayout(offline)
        offline_layout.addWidget(label("Prepare and manage regional terrain and structure packs for offline field work.", "muted"))
        offline_layout.addWidget(button("Regional terrain and structure packs…", self.open_regional_packs))
        offline_layout.addWidget(button("NOAA Weather Radio transmitters…", self.open_noaa_reference))
        offline_layout.addStretch(1)
        self.configuration_tabs.addTab(offline, "Offline data")
        from .hardware_catalog_ui import HardwareCatalogPanel
        self.hardware_catalog = HardwareCatalogPanel()
        self.configuration_tabs.addTab(self.hardware_catalog, "Hardware catalog")
        layout.addWidget(label("CHECK OUTPUT", "eyebrow"))
        self.tool_output = QPlainTextEdit()
        self.tool_output.setReadOnly(True)
        self.tool_output.setPlaceholderText("Choose a check above. Missing optional hardware does not prevent offline analysis.")
        layout.addWidget(self.tool_output, 1)
        output_actions = FlowLayout()
        output_actions.addWidget(button("Cancel running task", self.cancel_task))
        layout.addLayout(output_actions)
        self.add_scroll_page(widget)

    def build_toolbox(self):
        from .toolbox_ui import ToolboxPage
        self.toolbox_page = ToolboxPage(self)
        self.toolbox_page.navigate_requested.connect(self.navigate_to)
        self.add_scroll_page(self.toolbox_page)

    def open_rf_calculators(self):
        from .rf_tools_ui import RFToolsDialog
        dialog = RFToolsDialog(self)
        dialog.exec()

    def open_noaa_reference(self):
        from .noaa_reference_ui import NOAAReferenceDialog
        dialog = NOAAReferenceDialog(self.config.root, self)
        dialog.exec()

    def open_regional_packs(self):
        from .regional_packs_ui import RegionalPacksDialog
        dialog = RegionalPacksDialog(self, self.config)
        dialog.exec()

    def verify_evidence(self):
        source, _ = QFileDialog.getOpenFileName(self, "Verify evidence bundle", "", "ZIP archive (*.zip)")
        if source:
            self.start_job("verify", input=source)

    def build_settings(self):
        widget, layout = page("Settings", "Manage local storage and advanced application settings.")
        storage = QFormLayout()
        storage.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.settings_location = path_field(core.default_config_path(), "Configuration file location")
        self.settings_data_path = path_field(self.config.root, "Data folder location")
        storage.addRow("Configuration file", self.settings_location)
        storage.addRow("Data folder", self.settings_data_path)
        layout.addLayout(storage)
        storage_actions = FlowLayout()
        storage_actions.addWidget(button("Open data folder", self.open_data_folder))
        layout.addLayout(storage_actions)
        advanced = QWidget()
        advanced_layout = QVBoxLayout(advanced)
        advanced_layout.setContentsMargins(0, 8, 0, 0)
        from .evidence_ui import _disclosure
        self.advanced_json_toggle = _disclosure("Advanced configuration (JSON)", "Hide advanced configuration", advanced)
        toggle_row = QHBoxLayout()
        toggle_row.addWidget(self.advanced_json_toggle)
        toggle_row.addStretch(1)
        layout.addLayout(toggle_row)
        layout.addWidget(advanced, 1)
        advanced_layout.addWidget(label("Adapter commands run as your user when their collector is used. Save connection edits before editing JSON. Each save protects unsaved edits in the other editor.", "muted"))
        json_actions = FlowLayout()
        json_actions.addWidget(button("Save advanced JSON", self.save_settings))
        advanced_layout.addLayout(json_actions)
        self.config_editor = QPlainTextEdit(json.dumps(self.config.to_dict(), indent=2))
        self.config_editor.setAccessibleName("Configuration JSON")
        self.config_editor.setMinimumHeight(180)
        advanced_layout.addWidget(self.config_editor)
        layout.addStretch(1)
        self.sync_network_settings()
        for field in self.network_fields.values():
            field.textChanged.connect(self.update_settings_feedback)
        self.throughput_port.valueChanged.connect(self.update_settings_feedback)
        for field in self.hardware_settings.fields.values():
            signal = field.currentIndexChanged if isinstance(field, QComboBox) else field.valueChanged if isinstance(field, QSpinBox) else field.textChanged
            signal.connect(self.update_settings_feedback)
        for signal in self.instrument_settings.signals() + self.wireless_settings.signals():
            signal.connect(self.update_settings_feedback)
        self.config_editor.textChanged.connect(self.update_settings_feedback)
        self.add_scroll_page(widget)

    def build_connection_sections(self):
        """Network targets plus the hardware connection sections, in Configuration."""
        network = QWidget()
        network_layout = QVBoxLayout(network)
        network_layout.setContentsMargins(18, 18, 18, 18)
        network_layout.setSpacing(16)
        network_layout.addWidget(label("Network test targets", "section"))
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.network_fields = {}
        for key, title in (("public_ping_target", "Ping target"), ("dns_test_host", "DNS test host"), ("iperf3_server", "Throughput server (optional)")):
            field = QLineEdit(getattr(self.config, key) or "")
            field.setAccessibleName(title)
            field.setPlaceholderText("Hostname or IP address")
            self.network_fields[key] = field
            form.addRow(title, field)
        self.throughput_port = QSpinBox()
        self.throughput_port.setRange(1, 65535)
        self.throughput_port.setValue(self.config.iperf3_port)
        self.throughput_port.setAccessibleName("Throughput server port")
        form.addRow("Throughput port", self.throughput_port)
        network_layout.addLayout(form)
        network_layout.addWidget(label("Use hostnames or IP addresses without URL prefixes. Leave the throughput server blank to disable its configuration.", "muted"))
        network_layout.addStretch()
        self.configuration_tabs.addTab(network, "Network")
        from .hardware_settings import HardwareSettings
        self.hardware_settings = HardwareSettings(self.configuration_tabs, self.config)
        from .instrument_settings import InstrumentSettings
        self.instrument_settings = InstrumentSettings(self.configuration_tabs, self.config)

    def effective_config(self):
        cfg = core.AppConfig.from_dict(self.config.to_dict())
        cfg.site_id = self.site.text().strip() or "default"
        cfg.scenario = self.scenario.currentData()
        return cfg

    def selected_followup(self):
        index = self.next_tests.currentRow()
        tests = (self.payload or {}).get('report', {}).get('next_tests', [])
        return tests[index] if self.next_tests.selectedItems() and 0 <= index < len(tests) else None

    def select_followup(self):
        from .followup import guidance, details
        test = self.selected_followup()
        self.followup_details.setPlainText(details(test) if test else '')
        self.prepare_followup_button.setEnabled(bool(test and guidance(test.get('test_id', ''))[0]) and self.process is None)

    def prepare_followup(self):
        from .followup import guidance
        test = self.selected_followup()
        if not test or self.process is not None:
            return
        flags = guidance(test.get('test_id', ''))[0]
        if not flags:
            return
        for key, control in self.flags.items():
            control.setChecked(key in flags)
        self.show_setup.setChecked(True)
        self.pages.widget(1).ensureWidgetVisible(self.show_setup)
        self.statusBar().showMessage('Follow-up options prepared. Review site, scenario, settings and targets, then press Run. No acquisition started.')

    def check_selected_readiness(self):
        if self.process is not None:
            self.statusBar().showMessage("Wait for the current task or cancel it before checking readiness.")
            return
        self.show_configuration("Readiness")
        self.readiness_caption.setText("Checking selected prerequisites… No acquisition or connectivity tests will run.")
        self.readiness_table.setRowCount(0)
        self.reset_readiness_badges()
        self.start_job('readiness', options={key: control.isChecked() for key, control in self.flags.items()})

    def reset_readiness_badges(self):
        for state in self.collector_badges.values():
            state.setText('Not checked')
            state.setProperty('severity', '')
            state.style().unpolish(state)
            state.style().polish(state)

    def show_readiness_badges(self, snapshot):
        self.reset_readiness_badges()
        items = {
            'active': {'ping', 'Ping / DNS targets'},
            'guided': {'ping', 'Ping / DNS targets'},
            'cellular': {'Modem serial support', 'Modem configuration', 'Modem connection'},
            'starlink': {'Starlink backend', 'Starlink endpoint'},
            'sdr': {*RECEIVER_TOOLS, 'SDR ranges', 'Receiver connection'},
            'throughput': {'iperf3', 'Throughput server'},
            'wifi_scan': {'netsh', 'nmcli', 'Wi-Fi scan'},
            'path_trace': {'tracert', 'traceroute', 'ping', 'Trace target'},
            'band_survey': {*RECEIVER_TOOLS, 'Band profiles', 'Receiver connection'},
            'ble_scan': {'Bluetooth library', 'Bluetooth adapter'},
        }
        for key in snapshot.get('selected', []):
            if key not in self.collector_badges:
                continue
            states = {row.get('state') for row in snapshot.get('rows', [])
                      if row.get('item') in items[key]}
            if not states:
                continue
            if 'Missing' in states:
                text, severity = 'Prerequisite missing', 'missing'
            elif 'Untested' in states:
                text, severity = 'Connection untested', 'untested'
            else:
                text, severity = 'Prerequisites checked', ''
            badge = self.collector_badges[key]
            badge.setText(text)
            badge.setProperty('severity', severity)
            badge.style().unpolish(badge)
            badge.style().polish(badge)

    def run_diagnostic(self):
        options = {key: check.isChecked() for key, check in self.flags.items()}
        options["active"] = options["active"] or options["guided"]
        if options["throughput"] and not self.config.iperf3_server:
            self.error("Set the throughput server in Configuration › Network before enabling throughput.")
            return
        if getattr(self, 'android_input', None):
            options['android_input'] = dict(self.android_input)
        if getattr(self, 'android_live', None):
            options['android_live'] = dict(self.android_live)
            self.android_live = None
            self.update_run_plan()
        self.start_job("run", options=options)

    def configure_android_usb(self):
        if self.process is not None: return
        from .android_usb_ui import AndroidUsbDialog
        dialog = AndroidUsbDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.android_live = dialog.selection()
            self.android_input = None
            self.update_run_plan()
            self.statusBar().showMessage('Live USB input prepared. Press Run diagnostic; keep Companion armed and visible.')
        dialog.token.clear()

    def clear_android_input(self):
        self.android_input = None
        self.android_live = None
        self.update_run_plan()

    def update_run_plan(self):
        parts = ["Host and link snapshot"]
        active = self.flags["active"].isChecked() or self.flags["guided"].isChecked()
        if active:
            parts.append(f"ping {self.config.public_ping_target} and DNS {self.config.dns_test_host}")
        for key, title in (("cellular", "read-only modem telemetry"), ("starlink", "Starlink telemetry"), ("sdr", "receive-only SDR sweep"),
                           ("wifi_scan", "nearby Wi-Fi scan (receive-only)"),
                           ("band_survey", "band survey (receive-only, " + self.config.wireless.duration + ")"),
                           ("ble_scan", f"passive Bluetooth scan ({self.config.wireless.ble_seconds} s)")):
            if self.flags[key].isChecked():
                parts.append(title)
        if self.flags["throughput"].isChecked():
            parts.append(f"throughput to {self.config.iperf3_server or 'an unconfigured server (set it in Configuration › Network)'}")
        if self.flags["path_trace"].isChecked():
            parts.append(f"path trace to {self.config.public_ping_target or 'an unconfigured target (set it in Configuration › Network)'}")
        if self.flags["guided"].isChecked():
            parts.append("one guided follow-up cycle")
        if getattr(self, 'android_input', None):
            parts.append('saved Android input (' + self.android_input_caption + '; not live)')
        if getattr(self, 'android_live', None):
            parts.append(f"live Android USB session ({self.android_live['duration_s']} seconds)")
        self.run_plan.setText("This run: " + "; ".join(parts) + ".")
        if hasattr(self, "run_button"):
            self.run_button.setToolTip("Runs: " + "; ".join(parts) + ".")

    def selected_capture_settings(self):
        settings = {"preset": self.rf_preset.currentText(), "sweeps": self.rf_sweeps.value(),
                    "bin_width_hz": self.rf_bins.currentData(), "lna_gain_db": self.rf_lna.currentData(),
                    "vga_gain_db": self.rf_vga.currentData()}
        if self.selected_receiver() != "hackrf":
            settings["gain_db"] = self.rf_gain.value()
        return settings

    def selected_receiver(self):
        field = self.hardware_settings.fields.get("sdr.receiver")
        return (field.currentData() if field is not None else None) or self.config.sdr.receiver

    def show_receiver_controls(self, _index=None):
        """LNA/VGA gain apply to HackRF only; other receivers take a single gain."""
        hackrf = self.selected_receiver() == "hackrf"
        for control in (self.rf_lna, self.rf_vga):
            self.rf_preset_form.setRowVisible(control, hackrf)
        self.rf_preset_form.setRowVisible(self.rf_gain, not hackrf)
        self.rf_receive_note.setText("Receive-only • RF amplifier and antenna power off" if hackrf else "Receive-only")

    def capture_preset(self):
        self.start_job("run", options={"sdr": True}, capture_settings=self.selected_capture_settings())

    def capture_wifi(self):
        self.start_job("run", options={"sdr": True}, wifi_capture=True)

    def import_android_capture(self):
        if self.process is not None:
            self.statusBar().showMessage('Wait for the current task before importing.')
            return
        path, _ = QFileDialog.getOpenFileName(self, 'Import Android cellular capture', '', 'Android capture (*.json)')
        if not path:
            return
        self.attach_android_capture(path)

    def attach_android_capture(self, path):
        """Review an existing capture as input; never start collection automatically."""
        if self.process is not None:
            self.statusBar().showMessage('Wait for the current task before importing.')
            return False
        from .android_capture import load_capture
        from .android_ui import AndroidImportDialog
        path = str(path)
        try:
            capture = load_capture(Path(path))
            dialog = AndroidImportDialog(self, capture)
            dialog.repeat.hide()
            dialog.import_button.setText('Use as diagnostic input')
            destination = QLabel(f'Destination site: {self.site.text()} · Scenario: {self.scenario.currentText()}')
            destination.setTextFormat(Qt.TextFormat.PlainText)
            destination.setWordWrap(True)
            dialog.layout().insertWidget(0, destination)
            if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selection():
                observation, cell = dialog.selection()
                self.android_live = None
                self.android_input = dict(path=path, expected_sha256=capture['sha256'], observation_id=observation, cell_index=cell)
                obs = next(o for o in capture['envelope']['observations'] if o['observation_id'] == observation)
                self.android_input_caption = capture['envelope']['device']['model'] + ' · ' + obs['received_utc']
                self.update_run_plan()
                self.statusBar().showMessage('Android input attached. Select diagnostic options and press Run diagnostic. No test has started.')
                return True
        except (OSError, ValueError) as exc:
            self.error(str(exc))
        return False

    def import_metrics(self):
        if self.process is not None:
            self.statusBar().showMessage("A task is already running. Finish or cancel it first.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import metric snapshot", "", "JSON metrics (*.json)")
        if path:
            self.show_workspace("Investigate")
            self.start_job("analyze", input=path)

    def show_demo(self):
        self.display_payload(demo_payload())
        self.show_workspace("Investigate")

    def start_job(self, action, **extra):
        if self.process is not None:
            self.statusBar().showMessage("A task is already running. Finish or cancel it first.")
            return
        cfg = self.effective_config()
        self.active_survey_path = extra.get('survey_path') if action in ('survey_resume', 'survey_phone') else None
        if action == "run":
            self.last_run_request = None if extra.get('options', {}).get('android_live') else json.loads(json.dumps(extra))
        elif action == 'survey_phone':
            self.last_run_request = None  # Reconnect explicitly; never retry transient credentials.
        preset = extra.pop("capture_settings", None)
        if preset:
            from .rf_workflow import apply_preset
            apply_preset(cfg, **preset)
        if extra.pop("wifi_capture", False):
            cfg.sdr.ranges = [core.SDRRange("wifi24", 2400, 2500)]
            cfg.sdr.sweeps = 3
            cfg.sdr.bin_width_hz = 1_000_000
            cfg.sdr.lna_gain_db, cfg.sdr.vga_gain_db = 16, 20
            cfg.sdr.amp_enable = cfg.sdr.antenna_power = False
            cfg.satellite.command = None
        if action == "run":
            opts = extra.get("options", {})
            cfg.cellular.enabled = bool(opts.get("cellular"))
            cfg.starlink.enabled = bool(opts.get("starlink"))
            cfg.sdr.enabled = bool(opts.get("sdr"))
        self.job_dir = tempfile.TemporaryDirectory(prefix="veilbreaker-job-")
        job_path = Path(self.job_dir.name)
        self.live_usb_job = bool(extra.get('options', {}).get('android_live'))
        self.usb_cancel_requested = False
        self.job_action = action
        request = {"action": action, "config": cfg.to_dict(), **extra}
        if self.live_usb_job: request['cancel_path'] = str(job_path / 'cancel')
        (job_path / "request.json").write_text(json.dumps(request), encoding="utf-8")
        self.cancelled = False
        process = QProcess(self)
        self.process = process
        self.progress_buffer = b""
        process.readyReadStandardOutput.connect(self.read_progress)
        process.finished.connect(self.job_finished)
        process.errorOccurred.connect(self.job_error)
        if getattr(sys, "frozen", False):
            program = str(Path(sys.executable).with_name("veilbreaker.exe" if os.name == "nt" else "veilbreaker"))
            args = []
        else:
            program, args = sys.executable, ["-m", "veilbreaker"]
        args += ["--desktop-job", str(job_path / "request.json"), str(job_path / "result.json")]
        self.set_busy(True)
        self.statusBar().showMessage(f"Running {action}… Collectors may take a moment; cancellation is available.")
        process.start(program, args)

    def read_progress(self):
        if self.process is None:
            return
        self.progress_buffer += bytes(self.process.readAllStandardOutput())
        while b"\n" in self.progress_buffer:
            line, self.progress_buffer = self.progress_buffer.split(b"\n", 1)
            try:
                event = json.loads(line)
                if isinstance(event, dict) and event.get("event") == "collection" and not self.cancelled:
                    self.statusBar().showMessage(f"{source_label(event['source'])}: {status_label(event['status'])}")
            except (ValueError, KeyError, AttributeError):
                pass
        self.progress_buffer = self.progress_buffer[-65536:]

    def update_task_status(self, message):
        if self.process is not None:
            self.task_status.setText(message)

    def set_busy(self, busy):
        self.workspace_busy = busy
        self.overview_panel.update_task(busy)
        self.clear_workspace_button.setEnabled(not busy)
        from .followup import guidance
        test = self.selected_followup()
        self.prepare_followup_button.setEnabled(not busy and bool(test and guidance(test.get("test_id", ""))[0]))
        self.task_banner.setVisible(busy)
        self.task_cancel.setEnabled(busy)
        self.site.setEnabled(not busy)
        self.scenario.setEnabled(not busy)
        for control in self.flags.values():
            control.setEnabled(not busy)
        self.run_button.setEnabled(not busy)
        self.import_button.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)
        self.cancel_button.setVisible(busy)
        self.retry_button.setEnabled(not busy and bool(getattr(self, "last_run_request", None)))
        self.retry_button.setVisible(not busy and bool(getattr(self, "last_run_request", None)))
        self.progress.setVisible(busy)
        # Configuration stays browsable while busy (its Cancel included); only start and save controls lock.
        for control in self.readiness_buttons + [self.discover_receivers_button, self.save_connections,
                                                 self.reload_connections, self.wireless_settings.save_button]:
            control.setEnabled(not busy)
        self.survey_page.set_busy(busy)
        self.update_history_actions()
        for control in (self.capture_button, self.rf_preset, self.rf_sweeps, self.rf_bins, self.rf_lna, self.rf_vga):
            control.setEnabled(not busy)

    def job_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.error("Could not launch the diagnostic worker. Reinstall the complete application bundle.")
            self.cleanup_job()

    def job_finished(self, code, status):
        if self.process is None:
            return
        try:
            result_path = Path(self.job_dir.name) / "result.json"
            if self.cancelled:
                self.statusBar().showMessage("Task cancelled. Recover interrupted captures from Evidence to reopen saved partial evidence.")
            elif result_path.exists():
                obj = json.loads(result_path.read_text(encoding="utf-8"))
                if not obj["ok"]:
                    self.error(obj["error"])
                elif "survey_readiness" in obj["result"]:
                    self.survey_page.flow.accept(obj['result']['survey_readiness'])
                    self.statusBar().showMessage('Survey prerequisite check finished. No acquisition started.')
                elif "readiness" in obj["result"]:
                    check = obj['result']['readiness']
                    self.show_readiness_badges(check)
                    fill(self.readiness_table, [[r['item'], r['state'], r['detail']] for r in check['rows']])
                    self.readiness_caption.setText(f"Snapshot checked {check['checked_utc']} • Site: {check['site_id']} • Scenario: {check['scenario']} • Selected: {', '.join(check['selected']) or 'passive only'}. Recheck after changing settings or devices.")
                    self.show_workspace("Configuration")
                    self.configuration_tabs.show_section("Readiness")
                    self.statusBar().showMessage('Prerequisite check complete. Review missing and untested items; acquisition has not started.')
                elif "survey" in obj["result"]:
                    self.show_workspace("Surveys")
                    self.survey_page.show_session(obj["result"]["survey"], obj["result"]["survey_path"])
                    self.statusBar().showMessage("Survey " + obj["result"]["survey"]["status"] + " • Evidence saved locally")
                    if obj["result"].get("export_warning"):
                        self.error(obj["result"]["export_warning"])
                elif "report" in obj["result"]:
                    self.display_payload(obj["result"])
                    self.show_workspace("Investigate")
                    if obj["result"].get("sweeps"):
                        self.tabs.setCurrentWidget(self.spectrum_panel)
                    self.statusBar().showMessage("Partial collection • Review Collection tab • Evidence saved locally"
                        if obj["result"].get("collection", {}).get("status") in ("partial", "interrupted") else "Diagnostic complete • Evidence saved locally")
                else:
                    self.show_tool_result(getattr(self, "job_action", None), obj["result"])
            else:
                stderr = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
                self.error(f"Task exited ({code}) without a result. {stderr[-1800:]}")
        except (OSError, ValueError, KeyError) as exc:
            self.error(str(exc))
        finally:
            self.cleanup_job()
            self.refresh_history()
            self.survey_page.refresh()

    def show_tool_result(self, action, result):
        """Evidence utilities answer on the Evidence page in words; other checks use Configuration's output."""
        self.tool_output.setPlainText(result["text"])
        if action in ("verify", "recover"):
            from .evidence_ui import utility_summary
            text, ok = utility_summary(action, result["text"])
            self.evidence_result.setText(text)
            self.evidence_result.setProperty("tone", "ok" if ok else "bad")
            self.evidence_result.style().polish(self.evidence_result)
            self.evidence_result.show()
            self.statusBar().showMessage(text.splitlines()[0])
            return
        if self.current_workspace() == "Configuration":
            self.pages.widget(4).ensureWidgetVisible(self.tool_output)
        self.statusBar().showMessage("Check complete" if not result.get("returncode") else "Check completed with issues • Review the output")

    def cleanup_job(self):
        process, self.process = self.process, None
        if process:
            process.deleteLater()
        if self.job_dir:
            self.job_dir.cleanup()
            self.job_dir = None
        survey_path = getattr(self, 'active_survey_path', None)
        self.active_survey_path = None
        if survey_path and str(self.survey_page.session_path) == str(survey_path):
            from .survey import read_session
            try:
                session = read_session(self.config, survey_path)
                if not self.survey_page.detail.isHidden():
                    self.survey_page.show_session(session, survey_path)
                else:
                    self.survey_page.session = session
            except (OSError, ValueError, KeyError) as exc:
                self.statusBar().showMessage('Could not refresh survey results: ' + str(exc))
        self.set_busy(False)
        if getattr(self, 'close_after_job', False):
            QTimer.singleShot(0, self.close)

    def cancel_task(self):
        if self.process is None:
            return
        if getattr(self, 'live_usb_job', False) and not getattr(self, 'usb_cancel_requested', False):
            self.usb_cancel_requested = True
            (Path(self.job_dir.name) / 'cancel').touch()
            self.task_cancel.setEnabled(False); self.cancel_button.setEnabled(False)
            self.statusBar().showMessage('Stopping USB collection and saving partial observations…')
            process = self.process
            QTimer.singleShot(20000, lambda: self.cancel_task() if self.process is process else None)
            return
        self.cancelled = True
        self.task_cancel.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.statusBar().showMessage("Cancelling task… Partial evidence can be recovered from Evidence.")
        pid = int(self.process.processId())
        if pid and os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
        elif pid:
            try:
                if os.getpgid(pid) == pid:
                    os.killpg(pid, signal.SIGTERM)
                else:
                    self.process.kill()
            except ProcessLookupError:
                pass
        self.process.kill()

    def clear_workspace(self):
        if getattr(self, 'workspace_busy', False) or self.process is not None:
            return
        self.last_run_request = None
        self.clear_android_input()
        self.android_input_caption = ''
        self.metric_search.clear()
        self._clear_result_views()
        self.retry_button.setEnabled(False)
        self.retry_button.hide()
        self.progress.hide()
        for name in ('spectrum_dialog', 'comparison_dialog'):
            dialog = getattr(self, name, None)
            if dialog: dialog.close()
        self.statusBar().showMessage('Workspace cleared. Saved tests and reports are unchanged.')

    def _clear_result_views(self):
        self.payload = None
        for view in (self.hypotheses, self.findings, self.next_tests, self.collection_table, self.metrics):
            view.setRowCount(0)
        for view in (self.summary, self.notes, self.followup_details):
            view.clear()
        self.filter_metrics()
        self.result_caption.setText('Workspace clear. Run a diagnostic or open a saved test.')
        for item in self.stat_labels:
            item.setText('—')
            item.setStyleSheet('')
        self.sweep_selector.clear()
        self.select_sweep()
        self.spectrum_readout.clear()
        self.refresh_sdr_report()
        self.cellular_report_view.setHtml('<p>No Android cellular evidence loaded.</p>')
        self.location_report_view.setHtml('<p>No location evidence loaded.</p>')
        self.select_followup()
        for control in (self.export_button, self.view_report_button, self.map_button):
            control.setEnabled(False)

    def display_payload(self, payload):
        self.payload = payload
        report = payload["report"]
        self.result_caption.setText(f"{'SYNTHETIC DEMO • ' if payload['run_id'] == 'demo' else ''}{payload.get('site_id', '')}  /  {payload['run_id']}")
        insufficient = report["status"] == "INSUFFICIENT_EVIDENCE"
        for item, value in zip(self.stat_labels, ["—" if insufficient else report["health_score"], report["data_quality_score"], len(report["findings"]), "Needs evidence" if insufficient else report["status"].replace("_", " ").title()]):
            item.setText(str(value))
        status_color = {"critical": "#ff8585", "impaired": "#ffb36b", "degraded": "#f3d27a", "healthy": "#6be0ca", "unknown": "#a8b8cc"}.get(report["status"].lower(), "#a8b8cc")
        self.stat_labels[-1].setStyleSheet(f"color: {status_color};")
        self.summary.setPlainText("\n\n".join(readable_text(line) for line in report["summary"]) + "\n\n" + core.SCORE_NOTICE)
        from .display_labels import direction_label, severity_label
        fill(self.hypotheses, [[h["title"], f"{round(h['confidence'] * 100)} / 100", severity_label(h["status"]),
                               "\n".join(f"{direction_label(e['direction'])}: {e['statement']}" for e in h["evidence"])] for h in report["hypotheses"]])
        fill(self.findings, [[severity_label(f["severity"]), f["title"], f["observation"], f["recommendation"]] for f in report["findings"]])
        fill(self.next_tests, [[t["priority"], t["title"], t["purpose"], t["action"]] for t in report["next_tests"]])
        self.next_tests.clearSelection()
        self.next_tests.setCurrentCell(-1, -1)
        self.select_followup()

        from .acquisition import collection_summary
        collection = payload.get("collection", {})
        sources = collection.get("metric_sources", {})
        self.summary.setPlainText(collection_summary(collection) + "\n\n" + self.summary.toPlainText())
        fill(self.collection_table, [[source_label(r["source"]), "Required" if r["required"] else "Optional", status_label(r["status"]),
                                     r["duration_s"], "\n".join(r.get("missing_measurements", [])) or "None recorded", "\n".join(readable_text(note) for note in r["notes"])]
                                    for r in collection.get("collectors", [])])
        shown_in = {'wifi_scan': 'Nearby Wi-Fi', 'path_trace': 'Path trace', 'band_survey': 'Band activity',
                    'ble_scan': 'Nearby Bluetooth'}
        from .survey_metrics import metric_title_unit
        ordered = sorted(payload["metrics"].items())
        fill(self.metrics, [[metric_title_unit(k)[0], f'Shown in the {shown_in[k]} section' if k in shown_in and isinstance(v, dict)
                             else json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v,
                             metric_title_unit(k)[1],
                             " → ".join(source_label(source) for source in sources.get(k, [])) or "Not recorded"] for k, v in ordered])
        for row, (key, _) in enumerate(ordered):
            self.metrics.item(row, 0).setToolTip('Key: ' + key)
        for index, record in enumerate(collection.get('collectors', [])):
            self.collection_table.item(index, 0).setToolTip('Technical source: ' + record['source'])
        self.collection_table.setSortingEnabled(True)
        self.metrics.setSortingEnabled(True)
        self.filter_metrics()
        self.notes.setPlainText("\n".join(readable_text(note) for note in payload.get("notes", [])) or "No collection notes recorded.")
        self.wifi_scan_panel.show_scan(payload["metrics"].get("wifi_scan"))
        self.path_trace_panel.show_trace(payload["metrics"].get("path_trace"))
        run_folder = payload.get("artifact_dir") or (self.config.artifacts_dir / payload["run_id"] if payload.get("run_id") else None)
        self.band_activity_panel.show_survey(payload["metrics"].get("band_survey"), run_folder)
        self.bluetooth_panel.show_scan(payload["metrics"].get("ble_scan"))
        self.export_button.setEnabled(bool(payload.get("evidence_zip")))
        self.view_report_button.setEnabled(bool(payload.get("evidence_zip") or payload.get("artifact_dir")))
        # The synthetic demo has no recorded position, so its map would be empty.
        self.map_button.setEnabled(bool(payload.get("run_id")) and payload.get("run_id") != "demo")
        with QSignalBlocker(self.sweep_selector):
            self.sweep_selector.clear()
            for sweep in payload.get("sweeps", []):
                self.sweep_selector.addItem(sweep["label"], sweep)
        self.select_sweep()
        self.refresh_sdr_report()
        from .cellular_report import build_report, report_html as cellular_html
        cellular = report.get('normalized_metrics', {}).get('android_cellular_report')
        if not cellular:
            try:
                from .android_capture import load_capture
                source = Path(payload.get('artifact_dir') or self.config.artifacts_dir / payload['run_id']) / 'android-capture.json'
                if source.exists(): cellular = build_report(load_capture(source)['envelope'])
            except (ValueError, OSError): pass
        self.cellular_report_view.setHtml(cellular_html(cellular) if cellular else '<p>No Android cellular evidence in this run.</p>')
        from .location_report import report_html as location_html
        locations = report.get('normalized_metrics', {}).get('location_report')
        self.location_report_view.setHtml(location_html(locations) if locations else '<p>No location evidence in this run.</p>')
        self.compact_diagnostics(self.tabs.currentIndex())

    def filter_metrics(self):
        query = self.metric_search.text().strip().casefold()
        visible = 0
        for row in range(self.metrics.rowCount()):
            matches = any(query in self.metrics.item(row, column).text().casefold()
                          for column in range(self.metrics.columnCount())) or query in self.metrics.item(row, 0).toolTip().casefold()
            self.metrics.setRowHidden(row, not matches)
            visible += matches
        total = self.metrics.rowCount()
        self.metric_count.setText(f"{visible} of {total} measurements" if visible or not query
                                  else "No matching measurements. Clear the filter to see all values.")

    def compare_spectrum(self):
        from .rf_workflow import compare_sweeps
        after = self.sweep_selector.currentData()
        if not after or not self.payload:
            self.error("Open a saved spectrum before comparing captures.")
            return
        choices = []
        candidates = self.history_rows
        if self.config.db_path.exists():
            store = core.VeilbreakerStore(self.config.db_path)
            try:
                candidates = [dict(r) for r in store.list_runs(site_id=self.payload.get("site_id"), limit=200)]
            finally:
                store.close()
        for row in candidates:
            if row["run_id"] == self.payload["run_id"] or row["site_id"] != self.payload.get("site_id"):
                continue
            if not row.get("artifact_dir"):
                continue
            try:
                folder = Path(row["artifact_dir"])
                collection_file = folder / "collection.json"
                if collection_file.exists() and json.loads(collection_file.read_text(encoding="utf-8")).get("status") == "interrupted":
                    continue
                summaries = json.loads((folder / "sdr_summaries.json").read_text(encoding="utf-8"))
                for sweep in summaries:
                    if (sweep["min_mhz"], sweep["max_mhz"]) == (after["min_mhz"], after["max_mhz"]):
                        choices.append((row, sweep))
            except (OSError, ValueError, KeyError):
                continue
        if not choices:
            self.error("No other saved capture at this site covers the same frequency range. Repeat the preset after your change, then compare.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Veilbreaker • Before / after spectrum")
        layout = QVBoxLayout(dialog)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        body = QVBoxLayout(content)
        selector = QComboBox()
        selector.setAccessibleName("Before capture")
        for row, sweep in choices:
            selector.addItem(f"{row['ts_utc']} • {row['run_id']} • {sweep['label']}")
        body.addWidget(label(f"After: {self.payload['run_id']} • {after['label']}"))
        body.addWidget(label("Choose the before capture. Compare only when antenna, cable and placement are consistent, or their change is your experiment.", "muted"))
        body.addWidget(selector)
        output = label("", "muted")
        body.addWidget(output)
        view = SpectrumView()
        view.set_band_plan(self.spectrum.band_plan, self.spectrum.show_bands)
        body.addWidget(view, 1)
        readout = label("", "muted")
        view.inspected.connect(readout.setText)
        body.addWidget(readout)
        result = {}
        def refresh():
            result.clear()
            view.load_sweep(after)
            row, before = choices[selector.currentIndex()]
            try:
                if self.payload.get("collection", {}).get("status") == "interrupted":
                    raise ValueError("The current capture is interrupted. Repeat it before comparing.")
                comparison = compare_sweeps(before, after, json.loads(row["metrics_json"]).get("sdr_serial"), self.payload["metrics"].get("sdr_serial"))
                comparison.update(before_run_id=row["run_id"], after_run_id=self.payload["run_id"], site_id=row["site_id"])
                result.update(comparison)
                view.set_reference(before)
                peak = result["largest_increase"]
                output.setText(f"{result['bin_count']} aligned bins • Median change {result['median_delta_db']:+.2f} dB • Largest increase {peak['delta_db']:+.2f} dB at {peak['frequency_mhz']:.3f} MHz. Relative power, not calibrated dBm or proof of interference.")
            except (OSError, ValueError, KeyError, TypeError) as exc:
                output.setText(f"Comparison unavailable: {exc}")
            save.setEnabled(bool(result))
        def export():
            target, _ = QFileDialog.getSaveFileName(dialog, "Save spectrum comparison", "spectrum-comparison.json", "JSON (*.json)")
            if target:
                try:
                    Path(target).write_text(json.dumps(result, indent=2), encoding="utf-8")
                except OSError as exc:
                    self.error(str(exc))
        controls = QHBoxLayout()
        controls.addWidget(button("Zoom in", lambda: view.zoom(0.75)))
        controls.addWidget(button("Zoom out", lambda: view.zoom(1.333333)))
        controls.addWidget(button("Reset", view.reset_view))
        save = button("Save comparison…", export)
        controls.addWidget(save)
        controls.addWidget(button("Close", dialog.close))
        body.addLayout(controls)
        scroll.setWidget(content)
        layout.addWidget(scroll)
        selector.currentIndexChanged.connect(refresh)
        refresh()
        self.comparison_dialog = dialog
        dialog.showMaximized()

    def select_sweep(self, *_):
        self.spectrum.load_sweep(self.sweep_selector.currentData())
        self.apply_trace_modes()
        with QSignalBlocker(self.spectrum_threshold):
            self.spectrum_threshold.setValue(self.spectrum.threshold if self.spectrum.threshold is not None else 0.0)
        self.spectrum_threshold.setEnabled(self.spectrum.threshold is not None)
        self.update_spectrum_summary()

    def update_spectrum_summary(self):
        summary = self.spectrum.trace_summary
        self.spectrum_summary.setText(f"{summary['headline']} {summary['next_step']}" if summary else "")

    def apply_trace_modes(self, *_):
        self.spectrum.set_trace_modes({key for key, check in self.trace_checks.items() if check.isChecked()})

    def apply_spectrum_threshold(self, value):
        if self.spectrum.traces:
            self.spectrum.set_threshold(value)
            self.update_spectrum_summary()

    def spectrum_next_peak(self):
        if self.spectrum.next_peak() is None and self.spectrum.points:
            self.spectrum_readout.setText(self.spectrum.marker_readout() or "No further peak to mark.")

    def spectrum_clear_markers(self):
        self.spectrum.clear_markers()
        self.spectrum_readout.setText("Markers cleared.")

    def open_band_plan(self):
        from .bandplan_ui import BandPlanDialog
        self.band_plan_dialog = BandPlanDialog(self)
        self.band_plan_dialog.show()

    def apply_band_plan(self, plan):
        from .bandplan import validate_plan
        from .recovery import atomic_json
        plan = validate_plan(plan)
        atomic_json(self.config.root / 'band-plan.json', plan)
        self.spectrum.set_band_plan(plan, self.band_overlay.isChecked())
        for dialog_name in ('spectrum_dialog', 'comparison_dialog'):
            dialog = getattr(self, dialog_name, None)
            if dialog:
                for view in dialog.findChildren(SpectrumView):
                    view.set_band_plan(plan, self.band_overlay.isChecked())
        self.refresh_sdr_report()

    def refresh_sdr_report(self):
        from .sdr_report import build_sdr_report, report_html
        payload = self.payload or {}
        metadata = {k: payload[k] for k in ('run_id', 'site_id', 'scenario', 'timestamp', 'collection') if k in payload}
        self.sdr_report_data = build_sdr_report(payload.get('sweeps', []), metadata, self.spectrum.band_plan)
        self.render_sdr_report()

    def render_sdr_report(self, *_):
        from .sdr_report import report_html
        if not hasattr(self, 'sdr_report_data'):
            return
        self.sdr_report_view.setHtml(report_html(self.sdr_report_data, interactive=True, technical=self.report_details.isChecked()))

    def inspect_sdr_bin(self, url):
        """Navigate only to a bin from the current report; never dispatch external links."""
        parts = url.toString().split(':')
        if len(parts) != 3 or parts[0] not in ('sdr-bin', 'sdr-band'):
            return
        try:
            range_index, rank = int(parts[1]), int(parts[2])
            if range_index < 0 or rank < 0 or range_index >= self.sweep_selector.count():
                return
            if parts[0] == 'sdr-band':
                band = self.sdr_report_data['ranges'][range_index]['band_summaries'][rank]
                self.sweep_selector.setCurrentIndex(range_index)
                if self.spectrum.points:
                    self.spectrum.set_bounds(band['inspected_min_mhz'], band['inspected_max_mhz'])
                    self.tabs.setCurrentWidget(self.spectrum_panel)
                return
            point = self.sdr_report_data['ranges'][range_index]['strongest_bins'][rank]
        except (ValueError, IndexError, KeyError, AttributeError):
            return
        self.sweep_selector.setCurrentIndex(range_index)
        view = self.spectrum
        if not view.points:
            return
        frequency = point['frequency_mhz']
        low, high = view.full_bounds
        span = max((high-low)*0.05, (high-low)/len(view.points)*4)
        view.set_bounds(frequency-span/2, frequency+span/2)
        view.cursor = min(view.points, key=lambda sample: abs(sample[0]-frequency))
        view.inspected.emit(f"{frequency:.3f} MHz • Maximum {point['maximum_db']:.1f} relative dB • Median {point['median_db']:.1f} relative dB • Reference: " + ('; '.join(point['expected_uses']) or 'No reference entry'))
        self.tabs.setCurrentWidget(self.spectrum_panel)
        view.update()

    def export_sdr_report(self, format):
        from .sdr_report import report_html
        self.refresh_sdr_report()
        path, _ = QFileDialog.getSaveFileName(self, 'Export SDR diagnostic report', f'sdr-report.{format}', f'{format.upper()} (*.{format})')
        if not path:
            return
        try:
            target = Path(path)
            if target.suffix.lower() != '.' + format:
                target = target.with_suffix('.' + format)
            if format == 'csv':
                from .band_summary import band_csv
                content = band_csv(self.sdr_report_data)
            else:
                content = report_html(self.sdr_report_data) if format == 'html' else json.dumps(self.sdr_report_data, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            target.write_text(content, encoding='utf-8', newline='')
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'SDR report export failed', str(exc))

    def search_history(self):
        self.history_timer.stop()
        self.history_offset = 0
        self.refresh_history()

    def page_history(self, change):
        self.history_offset = max(0, self.history_offset + change)
        self.refresh_history()

    def refresh_history(self):
        total = 0
        if not self.config.db_path.exists():
            self.history_offset = 0
            self.history_rows = []
        else:
            try:
                store = core.VeilbreakerStore(self.config.db_path)
                try:
                    rows, total = store.search_runs(self.history_search.text(), offset=self.history_offset)
                    if self.history_offset and not rows:
                        self.history_offset = 0
                        rows, total = store.search_runs(self.history_search.text())
                    self.history_rows = [dict(r) for r in rows]
                finally:
                    store.close()
            except Exception as exc:
                self.statusBar().showMessage(f"Could not read history: {exc}")
                return
        self.history.clearSelection()
        self.history.setCurrentCell(-1, -1)
        self.comparison.clear()
        from .library import list_trash
        removed = {entry['item_id'] for entry in list_trash(self.config) if entry['kind']=='survey'}
        links = {}
        for path in (self.config.root/'surveys').glob('survey-*.json'):
            try:
                survey = json.loads(path.read_text(encoding='utf-8'))
                if survey['survey_id'] in removed: continue
                for step in survey['steps']: links.setdefault(step['run_id'], []).append(survey['name'])
            except (OSError,ValueError,KeyError,TypeError): continue
        history_values=[]
        for row in self.history_rows:
            collection='Not recorded'
            try:
                folder=Path(row['artifact_dir'] or self.config.artifacts_dir/row['run_id'])
                saved_collection = json.loads((folder/'collection.json').read_text(encoding='utf-8'))
                collection = saved_collection.get('status', 'Not recorded') if isinstance(saved_collection, dict) else 'Unavailable'
            except OSError:
                pass
            except (ValueError, TypeError):
                collection = 'Unavailable'
            try:
                saved_report = json.loads(row['report_json'])
                assessment = saved_report.get('status', 'Not assessed') if isinstance(saved_report, dict) else 'Unavailable'
            except (ValueError, TypeError):
                assessment = 'Unavailable'
            history_values.append([row['run_id'],row['ts_utc'],row['site_id'],row['scenario'],collection,assessment,', '.join(links.get(row['run_id'],[])) or 'Standalone',row['note'] or ''])
        fill(self.history, history_values)
        self.history_previous.setEnabled(self.history_offset > 0)
        self.history_next.setEnabled(self.history_offset + len(self.history_rows) < total)
        first = self.history_offset + 1 if self.history_rows else 0
        self.history_count.setText(f"{first}–{self.history_offset + len(self.history_rows)} of {total} matching runs")
        self.history_empty.setText("No matching runs. Try another site, note or date, or clear the search."
                                   if self.history_search.text().strip() else
                                   "No saved runs yet. Run a diagnostic or import metrics to build your history.")
        self.history_empty.setVisible(total == 0)
        self.update_history_actions()
        set_path(self.overview_status, self.config.root)
        self.overview_panel.refresh()

    def update_history_actions(self):
        selected = bool(self.history.selectedItems())
        self.history_open.setEnabled(selected)
        self.history_report.setEnabled(selected)
        self.history_export.setEnabled(selected)
        self.history_compare.setEnabled(selected)
        self.history_survey.setEnabled(selected and not getattr(self, "workspace_busy", False))
        self.history_delete.setEnabled(selected and not getattr(self, "workspace_busy", False))

    def add_history_to_survey(self):
        row = self.selected_run()
        if not row or self.process is not None: return
        from .survey import list_sessions, attach_existing_runs
        from PySide6.QtWidgets import QInputDialog
        try:
            choices = [(path, session) for path, session in list_sessions(self.config)
                if session.get('lifecycle') != 'completed' and session['status'] != 'running'
                and len(session['steps']) < 20 and not any(s['run_id'] == row['run_id'] for s in session['steps'])]
            if not choices:
                self.error('No eligible survey. Create or reopen a survey with a free test slot. Tests already in a survey cannot be added twice.')
                return
            labels = [f"{s['name']} | {s['site_id']} | {len(s['steps'])}/20 tests | {s['survey_id']}" for _, s in choices]
            selected, accepted = QInputDialog.getItem(self, 'Add diagnostic to survey', 'Destination survey', labels, 0, False)
            if not accepted: return
            path, _ = choices[labels.index(selected)]
            session = attach_existing_runs(self.config, path, [row['run_id']])
            self.refresh_history(); self.survey_page.refresh()
            self.show_workspace("Surveys")
            self.survey_page.show_session(session, str(path))
        except (OSError, ValueError) as exc: self.error(str(exc))

    def export_history(self):
        row = self.selected_run()
        if not row: return
        source = self.config.reports_dir / (row['run_id'] + '_evidence.zip')
        if not source.is_file():
            self.error('Evidence ZIP is unavailable for this test. Open the report to inspect retained evidence.')
            return
        target, _ = QFileDialog.getSaveFileName(self, 'Export test evidence', source.name, 'ZIP (*.zip)')
        if target:
            try:
                if Path(target).resolve() != source.resolve(): shutil.copy2(source, target)
            except OSError as exc: self.error(str(exc))

    def delete_history(self):
        if getattr(self, 'workspace_busy', False): return
        row = self.selected_run()
        if not row: return
        from .library import trash_run, run_dependencies
        try:
            deps = run_dependencies(self.config, row['run_id'])
            if deps['cases'] or deps['surveys']:
                self.error('Run is referenced by ' + ', '.join(deps['surveys'] + deps['cases']) + '. Manage the survey from Surveys; case evidence must be retained.')
                if deps['surveys']: self.show_workspace("Surveys")
                return
            if QMessageBox.question(self, 'Delete saved run?', 'Move ' + row['run_id'] + ' and its reports to Trash? Evidence is retained and can be restored.') != QMessageBox.StandardButton.Yes:
                return
            trash_run(self.config, row['run_id'])
            if self.payload and self.payload['run_id'] == row['run_id']: self.clear_workspace()
            self.refresh_history()
        except (OSError, ValueError) as exc: self.error(str(exc))

    def open_trash(self):
        if getattr(self, 'workspace_busy', False): return
        from .library_ui import TrashDialog
        TrashDialog(self.config, self).exec()
        self.refresh_history()
        self.survey_page.refresh()

    def selected_run(self):
        row = self.history.currentRow()
        return self.history_rows[row] if self.history.selectedItems() and 0 <= row < len(self.history_rows) else None

    def open_history(self):
        row = self.selected_run()
        if not row:
            self.statusBar().showMessage("Select a saved run first.")
            return
        self.open_map_run(row['run_id'])

    def open_report_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open saved report', str(self.config.reports_dir), 'Reports and evidence (*.html *.htm *.zip)')
        if path:
            self.show_report_file(path)

    def show_report_file(self, path):
        from .report_viewer import ReportViewer
        try:
            viewer = ReportViewer(self, path)
        except (OSError, ValueError) as exc:
            self.error(f'Could not open report: {exc}')
            return
        self.report_viewer = viewer
        viewer.showMaximized()

    def view_history_report(self):
        row = self.selected_run()
        if not row:
            return
        pack = self.config.reports_dir / f"{row['run_id']}_evidence.zip"
        self.show_report_file(pack if pack.exists() else Path(row.get('artifact_dir') or self.config.artifacts_dir / row['run_id']))

    def open_map_run(self, run_id):
        try:
            store = core.VeilbreakerStore(self.config.db_path)
            try:
                row = store.get_run(run_id)
            finally:
                store.close()
        except (OSError, ValueError, TypeError, KeyError, sqlite3.Error):
            self.error('This saved diagnostic could not be opened. Its evidence may be incomplete or unreadable.')
            return
        if row is None:
            self.error('This diagnostic is unavailable or in Trash.')
            return
        self.display_saved_run(dict(row))

    def show_map(self, model):
        from .map_ui import MapWindow
        if not hasattr(self, 'map_windows'): self.map_windows = []
        window = MapWindow(self, model, self.open_map_run, config=self.config)
        self.map_windows.append(window)
        window.destroyed.connect(lambda *_: self.map_windows.remove(window) if window in self.map_windows else None)
        window.show()

    def view_current_map(self):
        if self.payload:
            from .map_sources import load_run_map_data
            try: self.show_map(load_run_map_data(self.config, self.payload['run_id']))
            except (OSError, ValueError) as exc: self.error(str(exc))

    def view_current_report(self):
        if not self.payload:
            return
        pack = self.payload.get('evidence_zip')
        folder = self.payload.get('artifact_dir') or self.config.artifacts_dir / self.payload['run_id']
        self.show_report_file(Path(pack) if pack and Path(pack).exists() else Path(folder))

    def display_saved_run(self, row):
        previous = self.payload
        try:
            payload = self._read_saved_payload(row)
            self.display_payload(payload)
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
            # Nested report fields can fail after rendering has already changed some views.
            if self.payload is not previous:
                if previous is None:
                    self._clear_result_views()
                else:
                    self.display_payload(previous)
            self.error('This saved diagnostic could not be opened. Its evidence may be incomplete or unreadable.')
            return
        self.show_workspace("Investigate")

    def _read_saved_payload(self, row):
        pack = self.config.reports_dir / f"{row['run_id']}_evidence.zip"
        notes = Path(row["artifact_dir"]) / "collector_notes.txt" if row.get("artifact_dir") else None
        sweep_file = Path(row["artifact_dir"]) / "sdr_summaries.json" if row.get("artifact_dir") else None
        collection_file = Path(row["artifact_dir"]) / "collection.json" if row.get("artifact_dir") else None
        collection = {}
        if collection_file and collection_file.exists():
            try:
                collection = json.loads(collection_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.error("Saved collection details could not be read. The diagnostic report is still available.")
        report = json.loads(row["report_json"])
        metrics = json.loads(row["metrics_json"])
        if not isinstance(report, dict) or not isinstance(metrics, dict):
            raise ValueError("Expected a saved report and metrics object.")
        return {
            "collection": collection, "report": report, "metrics": metrics,
            "run_id": row["run_id"], "site_id": row["site_id"], "artifact_dir": row.get("artifact_dir"),
            "notes": notes.read_text(encoding="utf-8", errors="replace").splitlines() if notes and notes.exists() else [],
            "evidence_zip": str(pack) if pack.exists() else None,
            "sweeps": json.loads(sweep_file.read_text(encoding="utf-8")) if sweep_file and sweep_file.exists() else [],
        }

    def compare_history(self):
        row = self.selected_run()
        if not row:
            self.statusBar().showMessage("Select a saved run first.")
            return
        store = core.VeilbreakerStore(self.config.db_path)
        try:
            previous = store.preceding_run(row)
            older = dict(previous) if previous else None
        finally:
            store.close()
        if not older:
            self.comparison.setPlainText("No preceding run for this site and scenario.")
            return
        from .comparison import compare_runs
        self.comparison.setPlainText(compare_runs(older, row))

    def export_evidence(self):
        if not self.payload or not self.payload.get("evidence_zip"):
            return
        source = Path(self.payload["evidence_zip"])
        target, _ = QFileDialog.getSaveFileName(self, "Save evidence bundle", source.name, "ZIP archive (*.zip)")
        if target:
            try:
                if Path(target).resolve() != source.resolve():
                    shutil.copy2(source, target)
                self.statusBar().showMessage(f"Evidence saved: {target}")
            except OSError as exc:
                self.error(str(exc))

    def sync_network_settings(self):
        for key, field in self.network_fields.items():
            field.setText(getattr(self.config, key) or "")
        self.throughput_port.setValue(self.config.iperf3_port)
        self.hardware_settings.sync(self.config)
        self.instrument_settings.sync(self.config)
        if hasattr(self, "wireless_settings"):
            self.wireless_settings.load(self.config)
        self.config_editor.setPlainText(json.dumps(self.config.to_dict(), indent=2))
        self.connection_snapshot = self.connection_values()
        set_path(self.settings_location, core.default_config_path())
        set_path(self.settings_data_path, self.config.root)
        self.update_settings_feedback()

    def connection_values(self):
        values = {"network": {key: field.text() for key, field in self.network_fields.items()},
                  "port": self.throughput_port.value(), "hardware": self.hardware_settings.values(),
                  "instruments": self.instrument_settings.values()}
        if hasattr(self, "wireless_settings"):
            values["wireless"] = self.wireless_settings.values()
        return values

    def update_settings_feedback(self):
        if not hasattr(self, "connection_snapshot"):
            return
        dirty = self.connection_values() != self.connection_snapshot
        try:
            advanced_dirty = json.loads(self.config_editor.toPlainText()) != self.config.to_dict()
        except ValueError:
            advanced_dirty = True
        self.settings_feedback.setText("Unsaved connection changes · Save connection settings to apply."
                                       if dirty else "Connection settings match the saved configuration.")
        if advanced_dirty:
            self.settings_feedback.setText(self.settings_feedback.text() + " Advanced JSON has unsaved edits.")

    def save_network_settings(self):
        from .settings_form import apply_network_settings, apply_hardware_settings, apply_instrument_settings
        try:
            raw = json.loads(self.config_editor.toPlainText())
            if raw != self.config.to_dict():
                raise ValueError("Save or reload your advanced JSON edits before saving connection settings")
            cfg = apply_network_settings(raw, self.network_fields["public_ping_target"].text(),
                                         self.network_fields["dns_test_host"].text(),
                                         self.network_fields["iperf3_server"].text(), self.throughput_port.value())
            cfg = apply_hardware_settings(cfg.to_dict(), self.hardware_settings.values())
            cfg = apply_instrument_settings(cfg.to_dict(), self.instrument_settings.values())
            # Wireless survey values are part of the same save, so they are never silently reloaded.
            wireless = self.wireless_settings.values()
            if not wireless["profiles"]:
                raise ValueError("Tick at least one wireless band profile")
            raw = cfg.to_dict()
            raw["wireless"] = wireless
            self.persist_settings(core.AppConfig.from_dict(raw), update_context=False)
            return True
        except (OSError, ValueError, TypeError) as exc:
            self.error(f"Settings were not saved: {exc}")
            return False

    def save_wireless_settings(self):
        # One save for connection and wireless values: neither discards the other's edits.
        if self.save_network_settings():
            self.wireless_settings.feedback.setText("Wireless survey settings saved. They apply to the next run.")

    def persist_settings(self, cfg, update_context=True):
        from .recovery import atomic_json
        destination = core.default_config_path()
        destination.parent.mkdir(parents=True, exist_ok=True)
        atomic_json(destination, cfg.to_dict())
        self.config = cfg
        self.sync_network_settings()
        if update_context:
            self.site.setText(cfg.site_id)
            self.scenario.setCurrentIndex(self.scenario.findData(cfg.scenario))
        self.update_run_plan()
        self.refresh_history()
        self.survey_page.refresh()
        self.instruments_panel.reload(cfg)
        self.statusBar().showMessage(f"Settings saved: {destination}")

    def save_settings(self):
        try:
            cfg = core.AppConfig.from_dict(json.loads(self.config_editor.toPlainText()))
            if self.connection_values() != self.connection_snapshot:
                raise ValueError("Save or reload your connection edits before saving advanced JSON")
            if not isinstance(cfg.data_dir, str) or not cfg.data_dir.strip():
                raise ValueError("data_dir must be a nonempty path")
            if cfg.scenario not in core.SCENARIO_OVERRIDES:
                raise ValueError("Unknown scenario")
            self.persist_settings(cfg)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            self.error(f"Settings were not saved: {exc}")

    def reload_settings(self):
        try:
            self.config = core.load_config(None)
            self.sync_network_settings()
            self.site.setText(self.config.site_id)
            self.scenario.setCurrentIndex(self.scenario.findData(self.config.scenario))
            self.update_run_plan()
            self.refresh_history()
            self.survey_page.refresh()
            self.instruments_panel.reload(self.config)
        except Exception as exc:
            self.error(str(exc))

    def open_data_folder(self):
        self.config.root.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.config.root)))

    def error(self, message):
        self.statusBar().showMessage(message)
        QMessageBox.warning(self, "Veilbreaker", message)

    def closeEvent(self, event):
        from .background_dialog import defer_background_close
        if defer_background_close(self,event):return
        if self.process is not None and not getattr(self, 'close_after_job', False):
            answer = QMessageBox.question(
                self, "Veilbreaker", "A task is still running. Cancel it and close Veilbreaker?\n\n"
                "Results already collected are kept; the unfinished part is not.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                event.ignore()
                return
        if self.process is not None and getattr(self, 'live_usb_job', False):
            self.close_after_job = True
            event.ignore()
            if not getattr(self, 'usb_cancel_requested', False): self.cancel_task()
            return
        if self.process is not None:
            self.cancel_task()
            self.process.waitForFinished(5000)
        for window in list(getattr(self, 'map_windows', [])): window.close()
        self.instruments_panel.shutdown()
        if self.isVisible():
            self.save_window_state()
        event.accept()


def smoke(destination):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    if os.name == "nt":
        for name in ("segoeui.ttf", "segoeuib.ttf", "consola.ttf"):
            QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    with tempfile.TemporaryDirectory(prefix="veilbreaker-smoke-") as folder:
        window = MainWindow(core.AppConfig(data_dir=folder))
        errors = []
        window.error = errors.append
        window.show()
        from PySide6.QtTest import QTest
        import time
        source = Path(folder) / "smoke-metrics.json"
        source.write_text(json.dumps(demo_payload()["metrics"]), encoding="utf-8")
        window.site.setText("Packaging check (synthetic)")
        window.start_job("analyze", input=str(source))
        deadline = time.monotonic() + 30
        while window.process is not None and time.monotonic() < deadline:
            QTest.qWait(30)
        if window.process is not None:
            window.cancel_task()
            window.process.waitForFinished(5000)
            raise RuntimeError("GUI analysis worker timed out")
        if errors or window.history.rowCount() != 1:
            raise RuntimeError(f"GUI worker/history failed: {errors}")
        window.show_demo()
        app.processEvents()
        target = Path(destination)
        target.mkdir(parents=True, exist_ok=True)
        for index, name in enumerate(["overview", "investigate", "evidence", "surveys", "configuration", "tools", "settings"]):
            window.nav.setCurrentRow(index)
            QTest.qWait(80)
            app.processEvents()
            if not window.grab().save(str(target / f"{name}.png")):
                raise RuntimeError("Could not save GUI screenshot")
        assert window.metrics.rowCount() == len(demo_payload()["metrics"])
        assert not window.export_button.isEnabled()
        from .field_tools import TOOLS
        from .rf_tools import TOOLS as RF_TOOLS
        from .rf_tools_ui import RFToolsDialog
        calculators = RFToolsDialog(window)
        for tool in TOOLS:
            calculators.selector.setCurrentIndex(calculators.selector.findData(tool.key))
            calculators.run_calculation()
            if calculators.snapshot is None or not calculators.save_button.isEnabled():
                raise RuntimeError(f'Packaged field calculator failed: {tool.key}')
        calculators.close()
        window.close()
    (target / "gui-smoke.json").write_text(json.dumps({"passed": True, "version": __version__, "pages": 7, "rf_calculators": len(RF_TOOLS),
                                                         "field_calculators": len(TOOLS)}), encoding="utf-8")
    return 0


def main():
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    if len(sys.argv) > 1 and sys.argv[1] == '--map-smoke':
        from .map_smoke import smoke as map_smoke
        return map_smoke(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    if len(sys.argv) > 1 and sys.argv[1] == "--smoke-test":
        return smoke(sys.argv[2])
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Veilbreaker")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    try:
        window = MainWindow()
    except Exception as exc:
        QMessageBox.critical(None, "Veilbreaker could not start", f"{exc}\n\nCheck configuration at {core.default_config_path()}.")
        return 2
    window.show()
    return app.exec()

"""The saved evidence workspace and its contextual actions."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QMenu, QPlainTextEdit, QPushButton, QWidget

from .ui_icons import set_button_icon
from .widgets import FlowLayout


def utility_summary(action, text):
    """(readable text, ok) for a verify or recover worker result."""
    import json
    try:
        data = json.loads(text)
    except ValueError:
        return f"{'Verification' if action == 'verify' else 'Recovery'} returned an unreadable result.", False
    if action == "verify":
        status, message = data.get("status"), data.get("message", "")
        if status == "verified":
            return f"Verified. {message}", True
        if status == "unverified":
            return f"Not verified: {message}", False
        return f"This bundle failed verification. {message}", False
    recovered, notes = data.get("recovered") or [], data.get("notes") or []
    lines = [f"Recovered {len(recovered)} interrupted capture{'s' if len(recovered) != 1 else ''}. "
             "They are partial and are labelled as recovered in History." if recovered
             else "No interrupted captures needed recovery."]
    lines += [f"Skipped {note}" for note in notes]
    return "\n".join(lines), not notes


def _disclosure(title, expanded_title, contents):
    """Create an accessible disclosure without creating or destroying actions."""
    toggle = QPushButton(title)
    toggle.setCheckable(True)
    toggle.setAccessibleName(title)
    contents.hide()

    def update(expanded):
        contents.setVisible(expanded)
        toggle.setText(expanded_title if expanded else title)
        toggle.setAccessibleName(expanded_title if expanded else title)

    toggle.toggled.connect(update)
    return toggle


def _action_group():
    container = QWidget()
    layout = FlowLayout(container)
    return container, layout


def build_history_context_menu(window, position):
    """Build a menu for the clicked run using the existing guarded actions."""
    row = window.history.indexAt(position).row()
    if row < 0 or row >= len(window.history_rows):
        return
    window.history.selectRow(row)
    selected = window.selected_run()
    if not selected:
        return
    run_id = selected['run_id']
    menu = QMenu(window.history)

    def invoke(control):
        current = window.selected_run()
        if not current or current.get('run_id') != run_id or not control.isEnabled():
            window.statusBar().showMessage('Selection changed. Choose the saved run again.')
            return
        control.click()

    for control in (window.history_open, window.history_report, window.history_export,
                    window.history_compare, window.history_survey, window.history_delete):
        action = menu.addAction(control.text())
        action.setEnabled(control.isEnabled())
        action.triggered.connect(lambda _checked=False, target=control: invoke(target))
    return menu


def show_history_context_menu(window, position):
    menu = build_history_context_menu(window, position)
    if menu is not None:
        try:
            menu.exec(window.history.viewport().mapToGlobal(position))
        finally:
            menu.deleteLater()


def build_evidence_page(window, page, label, button, table):
    """Build Evidence while preserving the main window's history controller."""
    widget, layout = page("Evidence", "Review runs, reports, comparisons and preserved capture files.")
    window.history_offset = 0
    window.history_search = QLineEdit()
    window.history_search.setPlaceholderText("Search all runs: site, note, run ID, scenario or UTC date")
    window.history_search.setAccessibleName("Search saved runs")
    window.history_search.setClearButtonEnabled(True)
    layout.addWidget(window.history_search)
    window.history_timer = QTimer(window)
    window.history_timer.setSingleShot(True)
    window.history_timer.setInterval(250)
    window.history_timer.timeout.connect(window.search_history)
    window.history_search.textChanged.connect(lambda: window.history_timer.start())
    window.history_search.returnPressed.connect(window.search_history)

    actions = FlowLayout()
    window.history_open = button("Open selected run", window.open_history, True)
    set_button_icon(window.history_open, "evidence")
    window.history_report = button("View report", window.view_history_report)
    actions.addWidget(window.history_open)
    actions.addWidget(window.history_report)
    actions.addWidget(button("Open report…", window.open_report_file))
    actions.addWidget(button("Refresh", window.refresh_history))

    more, more_actions = _action_group()
    window.history_export = button("Export selected evidence…", window.export_history)
    window.history_compare = button("Compare to previous", window.compare_history)
    window.history_survey = button("Add to survey…", window.add_history_to_survey)
    window.history_delete = button("Delete selected run", window.delete_history)
    for action in (window.history_export, window.history_compare, window.history_survey, window.history_delete):
        more_actions.addWidget(action)
    window.history_more_button = _disclosure("More run actions", "Hide run actions", more)
    actions.addWidget(window.history_more_button)
    layout.addLayout(actions)
    layout.addWidget(more)

    window.history = table(["Run", "UTC", "Site", "Scenario", "Collection", "Assessment", "Survey", "Note"])
    window.history.setToolTip('Select a saved run or right-click it for actions.')
    window.history.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    window.history.customContextMenuRequested.connect(lambda position: show_history_context_menu(window, position))
    window.history.itemActivated.connect(lambda *_: window.open_history())
    window.history.itemSelectionChanged.connect(window.update_history_actions)
    layout.addWidget(label('Right-click a run for actions.', 'muted'))
    layout.addWidget(window.history, 2)
    window.history_empty = label("", "muted")
    layout.addWidget(window.history_empty)
    paging = QHBoxLayout()
    window.history_previous = button("Newer page", lambda: window.page_history(-200))
    window.history_next = button("Older page", lambda: window.page_history(200))
    window.history_count = label("", "muted")
    paging.addWidget(window.history_previous)
    paging.addWidget(window.history_next)
    paging.addWidget(window.history_count)
    paging.addStretch()
    layout.addLayout(paging)

    window.comparison = QPlainTextEdit()
    window.comparison.setReadOnly(True)
    window.comparison.setPlaceholderText("Comparison uses the preceding saved run at the same site and scenario. Numeric deltas describe change; they do not automatically mean improvement.")
    layout.addWidget(window.comparison, 1)

    utilities, utility_actions = _action_group()
    window.verify_evidence_button = button("Verify evidence ZIP…", window.verify_evidence)
    window.recover_button = button("Recover interrupted captures", lambda: window.start_job("recover"))
    utility_actions.addWidget(window.verify_evidence_button)
    utility_actions.addWidget(window.recover_button)
    utility_actions.addWidget(button("Trash / restore", window.open_trash))
    from .case_ui import show_cases
    utility_actions.addWidget(button("Confirmed cases…", lambda: show_cases(window)))
    window.evidence_result = label("", "muted")
    window.evidence_result.setObjectName("evidenceResult")
    window.evidence_result.setWordWrap(True)
    window.evidence_result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    window.evidence_result.hide()
    window.evidence_utilities_button = _disclosure("Evidence utilities", "Hide evidence utilities", utilities)
    utilities_row = QHBoxLayout()
    utilities_row.addWidget(window.evidence_utilities_button)
    utilities_row.addStretch(1)
    layout.addLayout(utilities_row)
    layout.addWidget(utilities)
    layout.addWidget(window.evidence_result)
    window.add_scroll_page(widget)

# GUI Overhaul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every Veilbreaker Desktop workspace easy to navigate and visually consistent at 1280×720 and above, without changing data, analysis or behaviour.

**Architecture:** One new section-list widget (`section_nav.py`) mirrors the QTabWidget method names, so Investigate and Configuration swap their tab widgets for it with minimal call-site change. Shared styling goes into `STYLE` and small helpers in `gui.py`. Tools keeps its multi-tab workspace but drops the nested tab layer.

**Tech Stack:** Python 3.11+, PySide6 6.11, unittest, headless Qt (`QT_QPA_PLATFORM=offscreen`).

**Spec:** `docs/superpowers/specs/2026-12-21-gui-overhaul-design.md`

## Global Constraints

- Charcoal-and-teal palette only: colours already in `STYLE` (`#0d151c`, `#080f15`, `#121e27`, `#1a2d38`, `#304653`, `#65dbe7`, `#72e2ed`, `#dce8ed`, `#adbec8`).
- The seven workspaces in `WORKSPACES` keep their names and order.
- No change to collectors, analysis, reports, calculator outputs, saved files, `android-companion/` or the version number.
- No accessible name, keyboard shortcut (Alt+1…7, Ctrl+K, Ctrl+F) or command-palette target may be lost.
- Tests that relied on tab indices are rewritten to select by name and keep asserting the same behaviour. No test is deleted or loosened.
- Run tests from the repo root: `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -p <module>.py`.

## Review Focus

1. **Narrow windows (< 1050 px, sidebar hidden):** section lists must still show every section with no horizontal clipping. Test in Task 2.
2. **Keyboard-only use:** a section list takes focus and the arrow keys move between sections, skipping group headings. Test in Task 2.
3. **Clicking a group heading:** it must not change the shown panel or emit `currentChanged`, because `compact_diagnostics` reacts to that signal. Test in Task 2.
4. **Ctrl+F on Investigate:** it must still open Metrics and focus its filter after the move. Test in Task 3.
5. **Long names or large fonts:** a section name that does not fit elides, and its full text is available as a tooltip. Test in Task 2.

---

### Task 1: Shared finish and screenshot tool

**Files:**
- Modify: `src/veilbreaker/gui.py` (`STYLE`, new helper `path_field`, `build_tools` readiness buttons, `build_settings` location and buttons)
- Modify: `src/veilbreaker/toolbox_ui.py` (header uses the same margins as `page()`)
- Modify: `src/veilbreaker/evidence_ui.py` (`_disclosure` toggle not full width)
- Modify: `src/veilbreaker/overview_ui.py` (evidence location as a path field)
- Create: `tools/gui_screenshots.py`
- Test: `tests/test_gui_finish.py` (new)

**Interfaces:**
- Produces: `path_field(value: str, accessible_name: str) -> QLineEdit` in `gui.py`, read-only, shows the full path as a tooltip, elides on the left. `MainWindow.settings_location` becomes that field (configuration path). New `MainWindow.settings_data_path` holds the data path. Command: `python tools/gui_screenshots.py OUT_DIR WIDTH HEIGHT [demo]` writes `<workspace>.png` and `<workspace>__<section>.png`.

- [ ] **Step 1: Write the failing tests** in `tests/test_gui_finish.py`. Use the window setup from `tests/test_gui.py`, `resize(1440, 900)` and `show()`.
  - `test_style_has_themed_scrollbars_and_menus`: `STYLE` contains `QScrollBar:vertical`, `QScrollBar::add-line:vertical` with `height: 0`, `QMenuBar` and `QMenu::item:selected`.
  - `test_page_titles_share_one_left_edge`: for each name in `WORKSPACES`, call `show_workspace`, find the visible `QLabel` with objectName `title` on `pages.currentWidget()`, and map its `x()` to window coordinates. All values are equal.
  - `test_no_stretched_action_buttons`: for each workspace, every visible `QPushButton` on the current page has `width() <= 600`.
  - `test_storage_locations_are_read_only_fields`: `settings_location` and `settings_data_path` are `QLineEdit`, `isReadOnly()`, their text equals the config path and `str(config.root)`, and their tooltip equals their text.
- [ ] **Step 2: Run** `python -m unittest discover -s tests -p test_gui_finish.py`. Expected: 4 failures (style rules missing, Tools title offset about 19 px, stretched buttons, `settings_location` is a QLabel).
- [ ] **Step 3: Implement.**
  - **STYLE:**
    - 10 px scrollbars, `#080f15` track, `#304653` handle, `#65dbe7` on hover, zero-size add/sub-line.
    - `QMenuBar` with background `#080f15`, bottom border `#263944`. `QMenu` with background `#121e27`, border `#304653`, selected item `#12404c`.
  - **`path_field`:** use `QLineEdit.setCursorPosition(0)` after setting the text.
  - **Tools header:** give the `ToolboxPage` layout `setContentsMargins(28, 24, 28, 22)` and `setSpacing(16)`, matching `page()`.
  - **Stretched buttons:**
    - Readiness "Check selected diagnostic prerequisites", "Open settings" and "Cancel running task": move each into a `FlowLayout` row.
    - Settings "Open data folder" and "Save advanced JSON": the same.
    - `_disclosure` toggles: add them to a `QHBoxLayout` row with `addStretch(1)` after.
  - **Overview:** any line that prints a filesystem path uses `path_field`.
  - **Screenshots:** copy the scratch tool (the `shoot.py` approach: iterate `WORKSPACES`, each visible `QTabWidget` or section list, `grab()`) into `tools/gui_screenshots.py`. Iterate sections through `count()` and `setCurrentIndex()` so it works for both widget kinds.
- [ ] **Step 4: Run** `test_gui_finish.py`, `test_gui.py`, `test_gui_enhancements.py`, `test_gui_text_hygiene.py`, `test_overview_workspace.py` and `test_evidence_workspace.py`. Expected: OK.
- [ ] **Step 5: Screenshots.** `python tools/gui_screenshots.py <scratch>/after1 1280 720 demo` and the same at `1440 900`. Compare with the "before" set (the same command on `main`) and send the owner the Overview, Settings and Configuration Readiness pair.
- [ ] **Step 6: Commit** `git commit -m "GUI: themed scrollbars and menus, aligned headers, compact actions, path fields"`.

### Task 2: Section-list widget

**Files:**
- Create: `src/veilbreaker/section_nav.py`
- Modify: `src/veilbreaker/gui.py` (`STYLE` rules for `QListWidget#sectionList`)
- Test: `tests/test_section_nav.py` (new)

**Interfaces:**
- Produces `class SectionNavigator(QWidget)`:
  - `currentChanged = Signal(int)`
  - `__init__(self, accessible_name: str, parent: QWidget | None = None)`
  - `add_group(self, title: str) -> None`: a heading row that cannot be selected.
  - `addTab(self, widget: QWidget, title: str) -> int`: returns the panel index. Headings are not counted.
  - `count() -> int`, `widget(index: int) -> QWidget | None`, `indexOf(widget: QWidget) -> int` (-1 if absent), `tabText(index: int) -> str`
  - `currentIndex() -> int`, `setCurrentIndex(index: int) -> None`, `currentWidget() -> QWidget | None`, `setCurrentWidget(widget: QWidget) -> None`
  - `show_section(self, title: str) -> None`: raises `ValueError` naming the valid titles if unknown.
  - `section_list: QListWidget` (objectName `sectionList`, fixed width 184 px) and `stack: QStackedWidget`.
- Matches QTabWidget behaviour: adding the first panel selects it and emits `currentChanged(0)`.

- [ ] **Step 1: Write the failing tests:**
  - `test_tab_widget_compatible_api`: add group "A", then panels p0 "One" and p1 "Two", group "B", then p2 "Three".
    - `count() == 3`, `tabText(2) == "Three"`, `indexOf(p1) == 1`, `widget(5) is None`.
    - `setCurrentWidget(p2)` results in `currentIndex() == 2` and `stack.currentWidget() is p2`.
  - `test_heading_click_changes_nothing`: record the `currentChanged` emissions, click the heading row's rect with `QTest.mouseClick` on `section_list.viewport()`. `currentIndex()` is unchanged and nothing was emitted.
  - `test_arrow_keys_skip_headings`: focus `section_list` on "Two", press `Key_Down` and get "Three"; press `Key_Up` and get "Two".
  - `test_show_section_by_name_and_unknown_name`: `show_section("One")` selects index 0. `show_section("Nope")` raises `ValueError` containing `"One"`.
  - `test_long_titles_have_tooltips_and_fit`: a title of 60 characters has a tooltip equal to the title, and `section_list.horizontalScrollBar().maximum() == 0`.
  - `test_all_sections_visible_without_internal_scroll`: with 3 headings and 11 panels, after `show()`, `section_list.verticalScrollBar().maximum() == 0`.
- [ ] **Step 2: Run** `test_section_nav.py`. Expected: ImportError.
- [ ] **Step 3: Implement** `SectionNavigator`:
  - Heading rows have `Qt.ItemFlag.NoItemFlags` and keep their panel mapping in `Qt.UserRole`. Panel rows store the stack index.
  - Keyboard movement over headings: Qt skips items that are not enabled.
  - Set the list's minimum height from the sum of `sizeHintForRow` plus its frame, so it never scrolls internally.
  - Text elides with `ElideRight`.
  - STYLE: `QListWidget#sectionList::item` padding `6px 10px`. Heading items are styled by setting `item.setForeground` to `#65dbe7` and a bold font.
- [ ] **Step 4: Run** `test_section_nav.py`. Expected: OK.
- [ ] **Step 5: Commit** `git commit -m "Add section list widget with tab-compatible API"`.

### Task 3: Investigate results use grouped sections

**Files:**
- Modify: `src/veilbreaker/gui.py` (`build_diagnostics`, `focus_search`, `compact_diagnostics`, the workflow strip, every `self.tabs.setCurrentIndex(n)`)
- Modify: `src/veilbreaker/bandplan_ui.py:78` and `src/veilbreaker/overview_ui.py:171` (they already use `setCurrentWidget` and keep working; leave unchanged unless the tests show otherwise)
- Modify tests: `tests/test_gui_enhancements.py` (lines near 103, 146, 238), `tests/test_spectrum.py` (31, 74–87, 126, 134), `tests/test_overview_workspace.py` (106, 130). Replace numeric indices with `show_result(name)` or `tabText(currentIndex())` name checks. The list at `test_gui_enhancements.py:146` becomes the new order below.
- Test: `tests/test_gui_finish.py` (add the Investigate tests)

**Interfaces:**
- Consumes: `SectionNavigator` (Task 2).
- Produces:
  - `RESULT_GROUPS` in `gui.py`: `(("Assessment", ("Summary", "Hypotheses", "Findings", "Next tests")), ("Measurements", ("Metrics", "Collection", "Collection notes")), ("Radio and location", ("Spectrum", "SDR report", "Cellular", "Location")))`.
  - `MainWindow.show_result(name: str) -> None`.
  - `MainWindow.tabs` is now a `SectionNavigator` (accessible name "Investigation results").

- [ ] **Step 1: Write the failing tests** (in `test_gui_finish.py`):
  - `test_result_sections_follow_groups`: `[tabs.tabText(i) for i in range(tabs.count())]` equals the flattened `RESULT_GROUPS`.
  - `test_every_result_section_reachable_at_1280x720`: resize to 1280×720 and show. `tabs.section_list.verticalScrollBar().maximum() == 0`. For each name, `show_result(name)` makes `tabText(currentIndex()) == name`.
  - `test_ctrl_f_on_investigate_opens_metrics_filter`: `show_workspace("Investigate")`, `show_result("Summary")`, `focus_search()`. The current section is "Metrics" and `metric_search.hasFocus()`.
  - `test_workflow_steps_are_a_flat_guide`: the workflow strip contains three `›` separator labels and no `QPushButton`.
- [ ] **Step 2: Run** `test_gui_finish.py`. Expected: the new tests fail (tab order and `show_result` missing).
- [ ] **Step 3: Implement.**
  - Build `self.tabs = SectionNavigator("Investigation results")` and add panels by iterating `RESULT_GROUPS` over a name→panel dict.
  - `show_result` calls `self.tabs.show_section`. `focus_search` calls `show_result("Metrics")`.
  - The `spectrum_report_button` lambda calls `show_result("SDR report")`.
  - Workflow strip: `workflowStep` labels lose border and background in `STYLE`, and `›` labels go between them.
  - Keep `setMinimumHeight(320)` on the navigator only if Step 1's 1280×720 test still passes. Otherwise use the list's own minimum.
- [ ] **Step 4: Update** the index-based tests listed under Files to use names, then run `test_gui_finish.py`, `test_gui_enhancements.py`, `test_spectrum.py`, `test_overview_workspace.py`, `test_gui.py`, `test_command_palette.py` and `test_bandplan*.py`. Expected: OK.
- [ ] **Step 5: Screenshots** of Investigate at both sizes (demo loaded), sent to the owner.
- [ ] **Step 6: Commit** `git commit -m "Investigate: grouped result sections and flat workflow guide"`.

### Task 4: Tools as one browser

**Files:**
- Modify: `src/veilbreaker/toolbox_ui.py` (`ToolboxPage.__init__`, `_workspace_tab_changed`, `_show_browse_for_search`, `close_workspace_tab`, `activate_record`)
- Modify tests: `tests/test_visual_toolbox.py`, `tests/test_tool_registry.py`, `tests/test_offline_field_references.py`, `tests/test_network_planning_ui.py`, `tests/test_rf_accuracy.py`. Replace `page.tabs` with `page.workspace_tabs`, and replace hard-coded tab counts with `PINNED_TAB_COUNT + n`.
- Test: `tests/test_gui_finish.py` (add the Tools tests)

**Interfaces:**
- Produces:
  - `ToolboxPage.PINNED_TAB_COUNT = 7`.
  - Pinned tab order: `("Browse", "Calculators", "Networking", "Wi-Fi channels", "Cellular channels", "Signal guide", "References && charts")`.
  - `self.tabs` attribute removed.
  - `self.browse` is the Browse tab widget, holding `result_count`, `discovery` (no maximum height) and `empty_state`.
  - `activate_record` selects the matching pinned tab with `workspace_tabs.setCurrentWidget(...)`, keeping its existing focus and selection behaviour.

- [ ] **Step 1: Write the failing tests:**
  - `test_tools_has_no_nested_tab_layer`: `ToolboxPage` has no `QTabWidget` descendant other than `workspace_tabs`. The first 7 `tabText` values equal the pinned order.
  - `test_pinned_tabs_cannot_close_and_fit_at_1280`: `close_workspace_tab(i)` for i < 7 leaves `count()` unchanged. At 1280×720 the tab bar's `tabRect(6).right() <= tabBar().width()`.
  - `test_browse_grid_uses_page_height`: at 1440×900 on Browse, `discovery.height() >= 400`.
  - `test_search_returns_to_browse_and_keeps_open_tabs`: open one calculator card, type in `global_search`. The current tab is Browse and `count() == 8`.
- [ ] **Step 2: Run.** Expected: failures for the nested layer, height and count.
- [ ] **Step 3: Implement.** Move the discovery widgets into `self.browse` and add it as tab 0. Add the six panels as tabs 1–6, removing their close buttons the same way tab 0 does today. `close_workspace_tab` ignores `index < PINNED_TAB_COUNT`. The record-to-panel mapping in `activate_record` stays as it is, with targets changed to `workspace_tabs`.
- [ ] **Step 4: Update** the listed tests, then run `test_visual_toolbox.py`, `test_tool_registry.py`, `test_offline_field_references.py`, `test_network_planning_ui.py`, `test_rf_accuracy.py`, `test_command_palette.py` and `test_gui_finish.py`. Expected: OK. Note that `test_visual_toolbox` is slow, about 2 minutes.
- [ ] **Step 5: Screenshots** of Tools (Browse plus each pinned tab) at both sizes, sent to the owner.
- [ ] **Step 6: Commit** `git commit -m "Tools: single browser with pinned tool tabs"`.

### Task 5: Configuration as the equipment home; Settings tidied

**Files:**
- Modify: `src/veilbreaker/gui.py` (`build_tools`, `build_settings`, `check_selected_readiness`, line near 1114, `MainWindow.show_configuration`, text near 693, 888 and 923, the follow-up "Open settings" near 544)
- Modify: `src/veilbreaker/command_palette.py` (lines 25–27, 111–114)
- Modify: `src/veilbreaker/readiness.py` (29, 34, 47) and `src/veilbreaker/followup.py` (8, 15, 18, 21): "in Settings" becomes "in Configuration"
- Modify tests: `tests/test_command_palette.py` (the expected sections become `Network`, `Cellular`, `Starlink`, `HackRF` on `configuration_tabs`, and `settings_tabs` is gone), plus any test that asserts the changed strings (`grep -rn "in Settings" tests/`)
- Test: `tests/test_gui_finish.py`

**Interfaces:**
- Consumes: `SectionNavigator`.
- Produces:
  - `CONFIGURATION_GROUPS = (("Connections", ("Network", "Cellular", "Starlink", "HackRF")), ("Receiver", ("RF receiver",)), ("Field readiness", ("Readiness", "Offline data")))`.
  - `MainWindow.configuration_tabs` is a `SectionNavigator`.
  - `MainWindow.show_configuration(name: str) -> None`.
  - `MainWindow.connection_actions` is the save/reload bar, visible only while a Connections section is current.
  - `MainWindow.settings_tabs` is removed.
  - `HardwareSettings(self.configuration_tabs, config)` is unchanged in signature.
  - `MainWindow.advanced_json_toggle` is the disclosure for the JSON editor, collapsed by default.

- [ ] **Step 1: Write the failing tests:**
  - `test_configuration_sections_flat`: the `configuration_tabs` texts equal the flattened `CONFIGURATION_GROUPS`, and Configuration has no `QTabWidget` descendant.
  - `test_connection_save_bar_follows_section`: `show_configuration("Starlink")` makes `connection_actions.isVisible()` true. `show_configuration("Readiness")` makes it false.
  - `test_readiness_points_to_configuration`: the Readiness panel contains no visible text "in Settings" and has a button "Edit connections" that opens the "Network" section.
  - `test_advanced_json_collapsed_but_unchanged`: on Settings, `config_editor.isVisible()` is false. After `advanced_json_toggle.click()` it is true, and the editor's text still parses to `config.to_dict()`.
- [ ] **Step 2: Run.** Expected: failures.
- [ ] **Step 3: Implement.**
  - Build the navigator from `CONFIGURATION_GROUPS`. The Network form moves from `build_settings` into `build_tools`, and `build_settings` keeps only storage and advanced JSON.
  - `HardwareSettings` adds Cellular, Starlink and HackRF to the navigator after Network.
  - Show or hide `connection_actions` on `currentChanged`.
  - `check_selected_readiness` and line ~1114 call `show_configuration("Readiness")`.
  - The command palette maps every target by name with `show_configuration`.
  - The follow-up and Readiness "Open settings" buttons become "Edit connections", which calls `show_configuration("Network")`.
  - Readiness caption: "Readiness checks the tests selected on Investigate using the connection details in this workspace. Serial-port listing does not open ports. Results are snapshots, not live connection status."
  - Advanced JSON uses `_disclosure("Advanced configuration (JSON)", "Hide advanced configuration", advanced)`.
- [ ] **Step 4: Update** the listed tests, then run `test_command_palette.py`, `test_gui*.py`, `test_hardware_settings*.py`, `test_readiness*.py`, `test_followup*.py` and `test_gui_finish.py`. Expected: OK.
- [ ] **Step 5: Screenshots** of Configuration (every section) and Settings at both sizes, sent to the owner.
- [ ] **Step 6: Commit** `git commit -m "Configuration: flat equipment sections; Settings: storage and collapsed JSON"`.

### Task 6: Overview quick access, full verification and handoff

**Files:**
- Modify: `src/veilbreaker/overview_ui.py` (quick-access panel)
- Modify: `docs/planning/AGENT_HANDOFF.md`, `README.md` (any screenshot or navigation text that names moved tabs; `grep -n "Browse tools\|settings tab\|Connections" README.md docs/*.md`)
- Test: `tests/test_overview_workspace.py`

**Interfaces:**
- Consumes: `show_result`, `show_configuration`, `ToolboxPage.activate_record`.
- Produces: `OverviewWorkspace.quick_links: dict[str, QPushButton]` with keys `"Field calculators"`, `"Spectrum inspector"`, `"Cellular channels"`, `"Readiness check"`, `"Offline data packs"` and `"Evidence history"`.

- [ ] **Step 1: Write the failing test** `test_quick_links_open_their_targets`. Clicking each link selects:
  - "Field calculators": Tools, pinned "Calculators"
  - "Spectrum inspector": Investigate, "Spectrum"
  - "Cellular channels": Tools, "Cellular channels"
  - "Readiness check": Configuration, "Readiness", with no job started (`patch.object(window, "start_job")` not called)
  - "Offline data packs": Configuration, "Offline data"
  - "Evidence history": the Evidence workspace
- [ ] **Step 2: Run.** Expected: AttributeError.
- [ ] **Step 3: Implement** a "Quick access" card under Recent evidence, using a `FlowLayout` of compact buttons. Links only: no new data.
- [ ] **Step 4: Run** `test_overview_workspace.py`, then the full suite in the background (about 13–15 minutes). Expected: all OK, 1 skipped.
- [ ] **Step 5: Final screenshots** of every workspace and section at 1280×720 and 1440×900, sent to the owner with a before/after pair per workspace.
- [ ] **Step 6: Docs and handoff.** Update README navigation text if any is stale, and add an `AGENT_HANDOFF.md` entry: what moved where, the new APIs (`show_result`, `show_configuration`, `SectionNavigator`, `PINNED_TAB_COUNT`), the tests rewritten from indices to names, and that screenshots are offscreen renders, not Windows display validation.
- [ ] **Step 7: Commit, push** to `claude/sleepy-maxwell-cb546k` and confirm CI on Windows and Ubuntu.

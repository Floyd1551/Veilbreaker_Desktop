# Calculator Charts and Field Library Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Calculators draw charts where a picture helps, and the Tools references become a grouped, cross-linked offline field library with troubleshooting guides.

**Architecture:** `calculator_charts.chart_data(snapshot)` builds chart descriptions by re-running `field_tools.calculate` over a sweep (or rebuilding steps from inputs), and one `CalculatorChart` widget paints them. Articles become typed records in a `references` package; `toolbox_reference.REFERENCES` stays as a derived `(title, body)` view. One link router in `ToolboxPage` opens tools, articles and (through a signal to `MainWindow`) workspaces and sections.

**Tech Stack:** Python 3.11+, PySide6 6.11 (`QPainter`, `QTextBrowser`), unittest, headless Qt.

**Spec:** `docs/superpowers/specs/2026-12-21-calculator-charts-and-field-library-design.md`

## Global Constraints

- Charts are drawn with Qt only. No new third-party dependencies.
- Charts redraw only on a successful Calculate and clear when inputs change (same as results).
- Every chart shows the text `Calculated from entered values · not a measurement`.
- Calculator outputs, copied text, saved JSON, reports, saved evidence, `android-companion/` and the version number do not change.
- Palette: colours already in `gui.STYLE` (`#0d151c`, `#080f15`, `#121e27`, `#1a2d38`, `#304653`, `#65dbe7`, `#72e2ed`, `#dce8ed`, `#adbec8`), plus the amber `#e9b75c` already used for warnings in the diagrams.
- Existing tests are not weakened. The 11 existing article titles, their `2026-10-30` stamps, sources and "Limitations" text stay. Expanded articles may add sections only.
- New articles carry `Reviewed 2026-12-21`, a **Limitations** section and a **Sources** section with at least one `https://` primary-source link.
- No content on transmitting, jamming, interception, bypassing controls or interfering with others. Troubleshooting is receive-side and diagnostic only.
- Facts must be well established. Standards or datasheet values are labelled "recheck before operational use". Anything uncertain is left out.
- Troubleshooting guides follow: Symptom → Checks (ordered) → What each result means → Veilbreaker tool or test → Escalate. Escalate names who owns the fault (carrier, Starlink support, equipment vendor, network owner), says "follow your organisation's escalation process" and lists what to attach (saved evidence ZIP, readiness snapshot, steps already tried).
- Internal links: `veilbreaker://tool/<calculator key | subnet | cell_channel | signal_guide | wifi_channels>`, `veilbreaker://reference/<slug>`, `veilbreaker://workspace/<workspace>`, `veilbreaker://result/<Investigate section>`, `veilbreaker://configuration/<Configuration section>`, with section names percent-encoded (`SDR%20report`). CLI commands appear as text.
- The styled Tools page must still fit 900 px at 760×650 after a polarization calculation (`test_styled_tools_page_fits_laptop_height_after_calculation`, `test_rf_calculators_search_open_and_fit_field_width`).
- Run tests from the repo root with `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -p <module>.py`.

## Review Focus

1. **Section names with spaces in links** (`veilbreaker://result/SDR%20report`): they must open the right section. Test in Task 4.
2. **Search terms that only occur in markup** (`href`, `cellpadding`): they must not match any article. Library search uses plain text. Test in Task 4.
3. **Sweeps where some points are invalid** (near-field FSPL below 0 dB): skip those points and still draw the rest. If no point is valid, there's no chart. Test in Task 1.
4. **Extreme or ideal inputs** (power ±limits, VSWR 1 or 10000, angle 90°, infinite loss): `chart_data` doesn't raise, and every plotted value is finite. Test in Task 1.
5. **A chart showing in a small window:** the 900 px height guards still pass. Tests in Task 3 (existing guards plus the chart-visible assertion).

---

### Task 1: Sweep charts (`calculator_charts.py`)

**Files:**
- Create: `src/veilbreaker/calculator_charts.py`
- Test: `tests/test_calculator_charts.py`

**Interfaces:**
- Consumes: `field_tools.calculate(tool_id, inputs) -> snapshot`, `field_tools.REGISTRY[tool_id].fields` (each `Field(key, label, default, minimum, maximum)`).
- Produces: `chart_data(snapshot: dict | None) -> dict | None` and `NOTICE = 'Calculated from entered values · not a measurement'`. A curve chart dict is `{'kind': 'curve', 'title': str, 'x_label': str, 'y_label': str, 'log_x': bool, 'log_y': bool, 'x': list[float], 'y': list[float], 'marker': (float, float), 'marker_label': str, 'cap': float | None, 'cap_label': str | None, 'annotations': list[str], 'notice': NOTICE, 'summary': str}`.

Curve charts for `fspl` (x distance km, y loss dB, log x, annotation `+6 dB per doubling of distance`), `noise` (x bandwidth MHz, y thermal noise dBm, log x; `annotations` state the input-referred receiver noise at the entered bandwidth, i.e. the noise-figure offset), `cable_loss` (x length m, y total feed loss dB), `return_loss` and `vswr` (x VSWR, y reflected power %, log x), `polarization` (x angle 0–90°, y relative power %), `tcp_bdp` (x RTT ms, y BDP bytes, log x and log y), `tcp_window_rate` (x RTT ms, y window-limited rate Mbit/s, log both, `cap` = path rate, `cap_label` `Path rate ceiling`).

- [ ] **Step 1: Write the failing tests** in `tests/test_calculator_charts.py`:
  - `test_marker_matches_calculator_output`: for each of the eight curve tools, using default field values, `chart_data(calculate(tool, defaults))['marker'][1]` equals the snapshot output it plots (`Free-space path loss (dB)`, `Thermal noise (dBm)`, `Total feed loss (dB)`, `Reflected power (%)` ×2, `Relative received power (%)`, `Bandwidth-delay product (bytes)`, `Window-limited rate (Mbit/s)`) within 1e-9 relative.
  - `test_every_sweep_point_comes_from_calculate`: for `fspl` at 2400 MHz / 1 km, each `(x, y)` equals `calculate('fspl', {'frequency': 2400, 'distance': x})['outputs']['Free-space path loss (dB)']`.
  - `test_invalid_sweep_points_are_skipped` (Review Focus 3): `fspl` at 1 MHz, 0.00001 km gives a chart with no NaN, where every x has a valid calculation and fewer points than the full sweep. If a patched `calculate` raises for every swept point, `chart_data` returns `None`.
  - `test_extreme_inputs_give_finite_points` (Review Focus 4): `vswr` 1 and 10000, `polarization` 90, `return_loss` 0.01 and 120, `tcp_window_rate` with rtt 0.001. No exception, and all x, y and marker values are finite.
  - `test_non_chart_tools_return_none`: `cascade_nf`, `fiber_budget` and `None`.
  - `test_notice_and_summary`: `notice == NOTICE`; `summary` contains the marker value formatted with `:.4g`.
- [ ] **Step 2: Run it** with `python -m unittest discover -s tests -p test_calculator_charts.py`. Expected: ImportError.
- [ ] **Step 3: Implement `chart_data` and the eight curve builders.** Sweep 41 points around the entered value: log axes ×0.1 to ×10, linear axes from the field minimum to 2× the entered value (angle 0–90). Clamp to each field's minimum and maximum, include the entered value exactly, and call `calculate` per point, skipping `ValueError` and non-finite results. Drop zero or negative values on log axes.
- [ ] **Step 4: Run it.** Expected: OK.
- [ ] **Step 5: Commit** `Calculator charts: sweep curves from the calculators' own maths`.

### Task 2: Step, layout and scale charts

**Files:**
- Modify: `src/veilbreaker/calculator_charts.py`
- Test: `tests/test_calculator_charts.py`

**Interfaces:**
- Consumes: Task 1 `chart_data`, `NOTICE`.
- Produces these chart kinds from `chart_data`:
  - `{'kind': 'steps', 'title', 'unit': str, 'steps': list[(label: str, value: float, running: float)], 'final': float, 'reference': float | None, 'reference_label': str | None, 'shortfall': bool, 'notice', 'summary'}`. Used for `eirp`: TX power, +TX gain, −TX loss, ending at EIRP. Used for `link_budget`: TX power, +TX gain, −TX loss, −path loss, +RX gain, −RX loss, −additional loss, ending at the received level. Its `reference` is the sensitivity and `shortfall` is margin < 0.
  - `{'kind': 'stack', 'segments': list[(label, value)], 'total': float, 'unit', ...}` for `latency_budget`.
  - `{'kind': 'layout', 'segments': list[(label, bytes)], 'total': float, 'unit': 'bytes', ...}` for `mtu_mss`: Encapsulation, IP header, TCP header, TCP payload (MSS), summing to the link MTU.
  - `{'kind': 'scale', 'unit_marks': list[(label, dBm)], 'marker': float, 'marker_label': str, ...}` for `power_dbm`, `power_mw` and `power_w` (marks at −90, −60, −30, 0, 30 and 60 dBm, labelled 1 pW, 1 nW, 1 µW, 1 mW, 1 W and 1 kW). For `wavelength`, the marks are the ITU band edges 3 kHz … 300 GHz with names VLF, LF, MF, HF, VHF, UHF, SHF and EHF; `marker` is the frequency in MHz on a log axis; annotations give the full, half and quarter wavelength.
- [ ] **Step 1: Write the failing tests:**
  - `test_step_charts_end_at_calculator_output`: the last `running` equals `EIRP (dBm)`, `Estimated received power (dBm)`, `One-way budget (ms)` (stack total) and `Link MTU` / `TCP MSS (bytes)` (layout total and payload segment).
  - `test_link_budget_shortfall`: sensitivity −40 with defaults gives `shortfall` True, `reference == -40`.
  - `test_power_scale_marker`: `power_w` 1 gives marker 30.0. `power_mw` 1e-30 stays finite.
  - `test_wavelength_band`: 2400 MHz → `marker_label` contains `UHF`; 146 → `VHF`; annotations contain the quarter wave `0.0312` for 2400 MHz (`:.3g` of `Quarter wavelength (m)`).
- [ ] **Step 2: Run it.** Expected: failures for the missing kinds.
- [ ] **Step 3: Implement** the four kinds, rebuilding intermediate steps from `snapshot['inputs']` (spec ruling: outputs unchanged; equality tested).
- [ ] **Step 4: Run it.** Expected: OK.
- [ ] **Step 5: Commit** `Calculator charts: budgets, layouts and scales`.

### Task 3: `CalculatorChart` widget in the calculator panel

**Files:**
- Modify: `src/veilbreaker/calculator_charts.py` (add the widget), `src/veilbreaker/rf_tools_ui.py`
- Test: `tests/test_calculator_charts.py`, `tests/test_gui_finish.py`

**Interfaces:**
- Consumes: `chart_data`.
- Produces: `CalculatorChart(QWidget)` with `set_snapshot(snapshot | None)`, attribute `data`, accessible name `Calculated chart`, and accessible description = `data['summary']`. Hidden when `data` is None. `RFToolsDialog.chart` is the instance.
- [ ] **Step 1: Write the failing tests:**
  - `test_every_chart_kind_paints`: for every tool with chart data, `widget.set_snapshot(...)`, `widget.resize(600, 220)`, `widget.grab()` returns a non-null pixmap with no exception.
  - `test_calculator_shows_chart_after_calculate_and_clears_on_edit`: in `RFToolsDialog(embedded=True)` select `fspl`. After `run_calculation()`, `chart.data` is not None and `chart.isHidden()` is False. After editing an input, `chart.data is None`.
  - `test_chart_and_diagram_coexist`: for polarization after calculation, both `flow_diagram.data` and `chart.data` are set.
  - In `tests/test_gui_finish.py`, extend `test_styled_tools_page_fits_laptop_height_after_calculation` to also assert `panel.chart.data is not None` (Review Focus 5).
- [ ] **Step 2: Run it.** Expected: failures.
- [ ] **Step 3: Implement** the painter for all five kinds, in palette colours, with the axis labels, marker, notice and amber shortfall. Wire it into `RFToolsDialog` next to `diagram` / `flow_diagram` (`invalidate` clears it, `run_calculation` sets it).

  To keep the height guards, put the diagram, flow diagram, chart and result text in one `QScrollArea` output area with a minimum height of 220. If both guards still exceed 900 px, record a ruling and reduce the chart's minimum height; never relax a guard.
- [ ] **Step 4: Run** `test_calculator_charts`, `test_gui_finish`, `test_visual_toolbox`, `test_rf_accuracy`, `test_tool_handoff` and `test_tool_presets`. Expected: OK.
- [ ] **Step 5: Screenshot** the eight curve tools and the four other kinds with a small script. Look at each and fix anything unreadable at 760 and 1280 wide.
- [ ] **Step 6: Commit** `Calculators: show charts for results`.

### Task 4: References package, links, library UI and routing

**Files:**
- Create: `src/veilbreaker/references/__init__.py`, `src/veilbreaker/references/links.py`, and one module per group: `rf.py`, `cellular.py`, `wifi.py`, `satellite_gnss.py`, `sdr.py`, `networking.py`, `power_fiber.py`, `field.py`.
- Modify: `src/veilbreaker/toolbox_reference.py`, `tool_registry.py`, `toolbox_ui.py`, `tool_workspace_ui.py`, `rf_tools_ui.py`, `gui.py`
- Test: `tests/test_field_library.py`, `tests/test_tool_registry.py` (category tuple)

**Interfaces:**
- Produces:
  - `references.Article` (frozen dataclass): `slug: str, title: str, group: str, reviewed: str, body: str, related_tools: tuple[str, ...] = (), keywords: tuple[str, ...] = ()`.
  - `references.GROUPS = ('RF fundamentals', 'Cellular', 'Wi-Fi', 'Satellite and GNSS', 'SDR', 'Networking', 'Power and fiber', 'Field procedures')`.
  - `references.GROUP_CATEGORY` maps them to `'RF', 'Cellular', 'Wi-Fi', 'Satellite & GNSS', 'SDR', 'Networking', 'Fiber & Power', 'Field procedures'`.
  - `references.ARTICLES: tuple[Article, ...]`, in group order, with `by_slug(slug) -> Article` and `plain_text(article) -> str`.
  - `references.links.parse_link(url: str) -> tuple[str, str]`: kind is one of `tool | reference | workspace | result | configuration | external`, and the target is unquoted. Raises `ValueError` for any other scheme or kind.
  - `references.links.internal_links(body: str) -> list[str]`.
  - `tool_registry.CATEGORIES = ('RF', 'Cellular', 'Wi-Fi', 'Satellite & GNSS', 'SDR', 'Networking', 'Fiber & Power', 'Field procedures', 'References')`. Reference records take their category from `GROUP_CATEGORY` via the title, falling back to `_reference_category`. The record id stays `'reference:' + _slug(title)`.
  - `ToolboxPage.navigate_requested = Signal(str, str)` (kind, name). `ToolboxPage.open_link(url: str)` routes `tool` to `activate_record`, `reference` to `show_article(slug)` (selects it in the pinned library), the three window kinds to `navigate_requested`, and `external` to `QDesktopServices.openUrl`.
  - `MainWindow.navigate_to(kind, name)` routes workspace to `show_workspace`, result to `show_workspace('Investigate')` then `show_result`, and configuration to `show_configuration`.
  - `RFToolsDialog.related_references: QLabel` lists articles whose `related_tools` include the current calculator, as `veilbreaker://reference/<slug>` links, and emits `link_requested = Signal(str)`.
- [ ] **Step 1: Move the 11 existing articles** byte-for-byte into the group modules (Cellular channel numbering, Wireless measurements → `cellular`; RF power, Propagation, RF thermal noise → `rf`; Survey coverage → `wifi`; IPv4/IPv6, DHCP/DNS/MTU, Ethernet frame → `networking`; PoE, Fiber optics → `power_fiber`), with `reviewed='2026-10-30'`. `toolbox_reference.REFERENCES = tuple((a.title, a.body) for a in ARTICLES)`.
- [ ] **Step 2: Write the failing tests** in `tests/test_field_library.py`:
  - `test_article_structure`: unique slugs, `slug == tool_registry._slug(title)`, group in `GROUPS`, body contains `Reviewed` or the `2026-10-30` stamp, `Limitations`, `Sources` or `Reference`, and at least one `https://` link. For new articles (`reviewed == '2026-12-21'`), the body contains `Reviewed 2026-12-21`.
  - `test_internal_links_resolve`: every internal link in every article parses, and its target exists. Tools are checked against calculator keys plus `subnet`, `cell_channel`, `signal_guide` and `wifi_channels`. References are checked against slugs. Workspaces, results and configuration sections are checked against `gui.WORKSPACES`, `RESULT_GROUPS` and `CONFIGURATION_GROUPS`. Every `related_tools` entry is a known tool.
  - `test_parse_link_percent_encoding` (Review Focus 1): `parse_link('veilbreaker://result/SDR%20report') == ('result', 'SDR report')`. `https://x` gives `external`. `ftp://x` and `veilbreaker://bogus/x` raise.
  - `test_markup_only_terms_do_not_match` (Review Focus 2): library search for `href` and `cellpadding` gives no results. Search for `splice optical wavelength` finds the fiber article.
  - `test_library_lists_groups_and_scrolls_to_match`: `ToolboxPage().reference_list` shows the group headings in `GROUPS` order (empty groups omitted). Searching `interframe gap` selects the Ethernet article, and the viewer's text cursor `hasSelection()` is on `interframe gap`.
  - `test_links_route`: `open_link('veilbreaker://tool/fspl')` selects the Calculators tab with `fspl`. `open_link('veilbreaker://reference/<slug>')` shows that article. A `navigate_requested` spy receives `('configuration', 'Readiness')`. On a `MainWindow`, `navigate_to('result', 'SDR report')` shows Investigate › SDR report.
  - `test_related_references_on_calculator`: a fixture article with `related_tools=('fspl',)` (patched into `ARTICLES`) appears as a link on the `fspl` calculator, and clicking it emits `link_requested`.
  - Update `tests/test_tool_registry.py::test_categories` to the new tuple. The registry change is intentional; record a ruling.
- [ ] **Step 3: Run it.** Expected: ImportError, then failures.
- [ ] **Step 4: Implement** the package, `parse_link`, the registry categories, and the library tab:
  - Keep the search box above a grouped topic list (reuse `SectionNavigator`'s list styling: `QListWidget#sectionList`, disabled headings) beside one `QTextBrowser`. Keep the tab title `References && charts`.
  - `setOpenLinks(False)` and route `anchorClicked` to `open_link` in the pinned viewer and in `ReferenceArticle` (which gains `link_requested = Signal(str)`; `ToolboxPage` connects it).
  - Search matches `plain_text(article)` and the title, then calls `QTextBrowser.find` for the first query term.
  - In `MainWindow`, connect `toolbox_page.navigate_requested` to `navigate_to`.
- [ ] **Step 5: Run** `test_field_library`, `test_offline_field_references`, `test_tool_registry`, `test_visual_toolbox`, `test_command_palette`, `test_gui_finish` and `test_gui`. Expected: OK.
- [ ] **Step 6: Commit** `Field library: grouped articles, in-app links and routing`.

### Tasks 5–8: Content (one group set per task)

Each content task follows the same steps. Agents may draft in parallel; the executor reviews every article line by line against the Global Constraints before committing.

- [ ] **Step 1: Write the failing test** `test_<group>_content` in `tests/test_field_library_content.py`. It asserts the listed articles exist by slug and that each body contains its pinned fragments (case-insensitive), plus the guide pattern headings (`Symptom`, `Checks`, `What it means`, `In Veilbreaker`, `Escalate`) for every guide.
- [ ] **Step 2: Run it.** Expected: KeyError / AssertionError.
- [ ] **Step 3: Draft the articles** in the group module(s), with `related_tools`, internal links and sources. Agents must read the relevant Veilbreaker code (collectors, settings, CLI help) so that the "In Veilbreaker" steps name real controls, sections and commands.
- [ ] **Step 4: Review the drafts.** Remove uncertain claims, check numbers against the app's formulas, and confirm there is no transmit or interference guidance.
- [ ] **Step 5: Run** `test_field_library_content`, `test_field_library` and `test_offline_field_references`. Expected: OK.
- [ ] **Step 6: Commit** `Field library: <groups>`.

**Task 5: RF fundamentals.** New articles:
- `frequency-wavelength-and-band-names`: `299.792458 / f (MHz)`, `HF`, `3–30 MHz`, `VHF`, `30–300 MHz`, `UHF`, `300 MHz–3 GHz`, `SHF`.
- `antennas-gain-beamwidth-and-polarization`: `dBi = dBd + 2.15`, `beamwidth`, `polarization`.
- `coax-cables-and-connectors`: `velocity factor`, `datasheet`, `N-type`, `SMA`, `RP-SMA`.
- `vswr-return-loss-and-matching`: `2:1`, `9.54 dB`, `11.1%`, `1.5:1`, `4%`.
- `path-loss-and-fade-margin`: `32.44`, `20 log10`, `6 dB`, `fade margin`.
- `troubleshooting-interference-and-noise`, a receive-side guide: `noise floor`, `Spectrum`, and no "transmit", "jam" or "jamming" (assert absent).

Expanded: `rf-power-and-decibels` gains `0 dBm = 1 mW`, `30 dBm = 1 W` and `dBW = dBm − 30`.

**Task 6: Cellular and Wi-Fi.** New articles:
- `cellular-bands-in-bundled-data`: rendered at import from the bundled band data used by `cell_visibility.channel_plan`; asserts it contains the table version string that module exposes. No hand-typed band facts.
- `troubleshooting-cellular-strong-signal-but-slow`: `SINR`, `RSRQ`, `veilbreaker://tool/signal_guide`.
- `troubleshooting-cellular-no-service`: `SIM`, `APN`, `registration`.
- `troubleshooting-cellular-modem-not-detected`: `veilbreaker modem drivers` (as text; the agent confirms the CLI command exists), `veilbreaker://configuration/Readiness`.
- `wi-fi-channels-and-widths`: `1, 6 and 11`, `DFS`, `5925–7125 MHz`, `preferred scanning channels`.
- `wi-fi-generations-and-standards`: `802.11n`, `802.11ac`, `802.11ax`, `802.11be`, `Wi-Fi 6E`.
- `troubleshooting-wi-fi-connected-but-slow`, `troubleshooting-wi-fi-drops-and-roaming`.

Expanded: `wireless-measurements-rssi-rsrp-rsrq-and-sinr` gains `−140 to −44 dBm` (RSRP reporting range, labelled recheck) and the statement that the SINR definition is modem-specific.

**Task 7: Satellite and GNSS, and SDR.** New articles:
- `starlink-terminal-basics`: `obstruction`, `192.168.100.1`, `veilbreaker://configuration/Starlink`. The agent lists the fields Veilbreaker's Starlink collector actually reads, taken from the code. No hand-typed Starlink specifications.
- `troubleshooting-starlink-obstructed-or-dropping`, `troubleshooting-starlink-high-latency`.
- `gnss-basics-for-surveys`: `1575.42 MHz`, `HDOP`, `multipath`, `3D fix`.
- `sdr-basics-sample-rate-gain-and-overload`: `sample rate`, `DC`, `overload`, `LNA`, `VGA`.
- `hackrf-one-receive-use`: `1 MHz to 6 GHz`, `20 Msps`, `8-bit`, `half-duplex`, `−5 dBm` (maximum input, recheck), `veilbreaker://configuration/HackRF`. It must say Veilbreaker uses HackRF for receive only.
- `reading-a-spectrum-display`: `median`, `maximum`, `noise floor`, `veilbreaker://result/Spectrum`.
- `troubleshooting-sdr-not-found`: `udev`, `Zadig`, `WinUSB`, `veilbreaker://configuration/Readiness`.

**Task 8: Networking, power and fiber, field procedures.** New articles:
- `tcp-throughput-window-bdp-and-loss`: `1.22`, `Mathis`, `veilbreaker://tool/tcp_window_rate`.
- `latency-jitter-and-packet-loss`: `jitter`, `percentile`.
- `troubleshooting-network-layer-by-layer`: `link`, `gateway`, `DNS`, `MTU`, `veilbreaker://tool/subnet`.
- `common-ports-for-field-diagnostics`: `53`, `67`, `123`, `443`, `5201`, `9200`.
- `fiber-connectors-and-inspection`: `LC`, `SC`, `APC`, `UPC`, `green`, `blue`, `inspect`, `1310`, `1550`, `850`.
- `field-power-batteries-and-runtime`: `Wh = Ah × V`, `LiFePO4`, `3.2 V`, `veilbreaker://tool/battery_runtime`.
- `evidence-first-field-method`: `one variable`, `repeat`, `veilbreaker://workspace/Evidence`.
- `site-survey-checklist`: `veilbreaker://workspace/Surveys`.
- `glossary-of-units-and-abbreviations`: `dBm`, `dBi`, `EIRP`, `RSRP`, `MTU`, `HDOP`.

### Task 9: Docs, verification and handoff

**Files:**
- Modify: `README.md` (Tools and references text), `docs/planning/AGENT_HANDOFF.md`

- [ ] **Step 1: Run the full suite** in the background (about 13 minutes). Expected: OK, 1 skipped.
- [ ] **Step 2: Take screenshots** of the library (a group list and a guide) and four charts at 1280×720 and 760×640, then send them to the owner.
- [ ] **Step 3: Update the README** Tools bullet (charts, library groups, guides, in-app links). Add a handoff entry covering:
  - the new modules and APIs (`chart_data`, `CalculatorChart`, `references`, `parse_link`, `open_link`, `navigate_to`, `CATEGORIES`)
  - the content accuracy rules
  - that source links were not live-verified from this environment
- [ ] **Step 4: Commit, push** to `claude/sleepy-maxwell-cb546k` and confirm CI on Windows and Ubuntu.

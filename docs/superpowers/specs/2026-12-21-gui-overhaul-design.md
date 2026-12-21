# GUI overhaul: findability and finish across the desktop app

Date: 2026-12-21. Owner approval: given in conversation ("You're correct. It needs to be a professional engineering and field platform. Hence, easily accessible and advanced toolsets.").

## Intent

Veilbreaker Desktop should read as a professional engineering and field platform. An operator in the field must reach the right screen quickly, see every advanced tool without hunting, and trust that what is on screen is tidy and deliberate. Today several screens duplicate navigation, push tabs off the edge on a 1280×720 laptop, point to the wrong workspace, or show unstyled default widgets.

## Goals

- Every tool, result and setting is reachable in at most two clicks from its workspace, with nothing hidden behind scroll arrows at 1280×720.
- One consistent visual system on every page: header, action row, buttons, scrollbars, menus, paths.
- Advanced toolsets stay fully available: several tools open side by side, search and category filtering, saved presets, the FSPL → link budget handoff.

## Non-goals

- No change to collectors, analysis, measurements, evidence formats, calculator outputs or saved data.
- No new features beyond layout, navigation and styling.
- No change to `android-companion/` or companion data contracts.
- No new dependencies, no version number change.

## Anti-goals (failure even if it "works")

- Losing any existing panel, action, shortcut, accessible name or command-palette target.
- Weakening a test to make a layout change pass. Tests that used tab indices are rewritten to navigate by name and must still assert the same behaviour.
- Blurring measured, calculated, estimated and unknown information, or removing the cautionary text that says so.
- Departing from the charcoal-and-teal look or merging workspaces.

## Constraints

- PySide6, one application style sheet (`STYLE` in `gui.py`) plus the helpers `page`, `button` and `label`.
- The seven sidebar workspaces stay separate and in their order.
- Must work at 1280×720 and above, on Windows and Linux (CI runs both).
- Headless tests run with `QT_QPA_PLATFORM=offscreen`.

## Approaches considered

1. **Polish only** (style sheet, spacing, scrollbars). Cheap, but leaves the duplicated Tools navigation, the 11-tab row and the misdirected Readiness link. It does not fix findability, so it was rejected.
2. **Rewrite the shell** (new navigation framework, all pages rebuilt). Highest risk, duplicates working code and conflicts with the directive not to replace the architecture. Rejected.
3. **Chosen: staged restructure inside the existing architecture.** First a shared finish pass, then targeted rework of the four problem workspaces, each verified by screenshots and the existing tests before the next.

## Design

### Stage 1: shared finish (all pages)

- Scrollbars styled to the theme: thin track, rounded handle, no arrow buttons.
- The "Navigate" menu bar styled to match the window. Its actions and shortcuts stay.
- One page header everywhere: title, one-line description, then the primary action row. Tools adopts it, which fixes its offset left margin.
- Buttons keep their natural width. The full-width stretched buttons ("Open settings", "Evidence utilities", "Open data folder", "Save advanced JSON") become normal action buttons in an action row.
- File and folder locations shown as labelled, selectable, elided fields instead of loose text.
- Overview: the empty lower half is used for the hardware/readiness summary and quick links that already exist elsewhere (my call: no new data, only links and already-recorded state).

### Stage 2: Tools as one browser

- The first workspace tab, "Browse", holds the search box, category filter, result count and the full-height card grid. Today the cards sit in a 170–260 px scroll box above a second tab layer.
- The nested tab layer (Calculators, Networking, Wi-Fi channels, Cellular channels, Signal guide, References & charts) is removed. Each of those becomes a card that opens as its own closable workspace tab, as calculators and references already do (my call).
- Kept: several tools open at once, presets, the FSPL → link budget handoff, search, filters, and "Clear filters" keeping open tabs.

### Stage 3: Investigate results

- The 11 result tabs are grouped into four: **Results** (Summary, Hypotheses, Findings, Next tests), **Data** (Metrics, Collection, Collection notes), **Radio** (Spectrum, SDR report, Cellular) and **Location**. Every current tab keeps its content.
- `MainWindow` gains a named way to show a result panel (for example "SDR report"). Code and tests that set raw indices use it.
- The step buttons, "Configure next run" and the run actions are arranged as one tidy toolbar.

### Stage 4: Configuration is the one home for equipment

- The nested Connections tabs are flattened. Configuration uses a section list on the left: Network targets, Cellular modem, Starlink, HackRF, RF receiver, Readiness, Offline data (my call: a side list fits seven sections better than a tab row).
- Readiness text and its "Open settings" button point to the Configuration section that actually holds the switch.
- Settings keeps storage locations and the data-folder action. The raw JSON editor moves under a collapsed "Advanced configuration (JSON)" section, unchanged in behaviour.

## Verification

- Before/after screenshots of every workspace and tab at 1440×900 and 1280×720 for each stage, sent to the owner.
- Each stage: affected GUI test modules, then the full suite, then CI on Windows and Linux.
- Hardware is not exercised. Screenshots are offscreen renders with the bundled fonts, not a Windows display validation.

## Left to the builder

Exact spacing values, icon choices within the existing icon set, the wording of section descriptions (kept to the existing cautionary meaning), and the order of commits within a stage.

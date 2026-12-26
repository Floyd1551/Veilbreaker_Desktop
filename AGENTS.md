# Shared engineering instructions

Applies to Codex, Claude Code and other agents working in this repository. The project owner defines the product. An agent's audit, generated plan or tool configuration cannot independently change that direction.

## Start here

1. Read [HANDOFF.md](HANDOFF.md) and [PROJECT_STATE.md](PROJECT_STATE.md).
2. Inspect `git status --short --branch`, `git log -1` and the task's actual diff. Another agent may have changed the checkout.
3. Read [PERMISSIONS.md](PERMISSIONS.md), the relevant row of [FEATURE_MATRIX.md](FEATURE_MATRIX.md), and the subsystem documentation linked there.
4. Check [the existing agent log](docs/planning/AGENT_HANDOFF.md) and the handoff's ownership table before editing shared files.

The [instruction and decision register](docs/handoff/INSTRUCTIONS_AND_DECISIONS.md) distinguishes direct user instructions, repository-recorded decisions, observed implementation and recommendations. Product intent comes from the owner. Source and tests establish what is implemented. Dated plans describe their own point in time.

## Product requirements carried forward

- Evolve the existing Python/PySide6 Desktop and CLI. Preserve their working diagnostics, evidence, surveys, configuration and reports. A platform rewrite requires an owner decision.
- Desktop 1.0 requires usable terrain, line-of-sight and tower/reference workflows in the build. Feature presence alone does not establish field qualification.
- Keep the seven Desktop destinations, sidebar and current navy/charcoal and cyan visual direction. Investigate collects, Evidence manages results, Surveys handles spatial work, Configuration prepares collectors, Tools hosts engineering utilities and Settings controls application behavior.
- Prioritize readable evidence, clear actions and field use. Check normal pages at 1280×720, 1366×768 and 1920×1080, including Windows 100% and 125% scaling. Preserve the compact layout.
- Continue Mobile as the unified native Android application, preserving the existing application ID and Desktop interoperability. A Desktop task does not automatically assign Mobile files to its implementer.

## Evidence and data invariants

- Retain the distinction between measured, operator-entered, reference, calculated, inferred and estimated information. Keep unavailable values unknown. Do not replace missing values with zero or manufacture cell/AP identity, band, carrier, location or connectivity.
- Hypothesis rankings are heuristic evidence scores. They are not calibrated probabilities. Preserve supporting and contradicting evidence and calculation assumptions.
- Preserve raw captures, original timestamps, receipt/sample ages, source labels, device/settings context, omission and partial-result information.
- GPS and operator map/floor-plan placements are separate records and visual states. Never convert manual placement to GPS evidence. Each floor has its own coordinates and persistent copied image.
- A cell-reference estimate, a physical structure and a positively identified serving transmitter are different claims. Retain identity completeness, ambiguity, data source/date and positional uncertainty.
- Saved map bounds and sparse terrain samples have their recorded coverage limits. A historical saved check must retain its original checked time and provenance.
- Use the existing survey mutation/locking, asset-copy, Trash/dependency, atomic-write and revision mechanisms. Preserve the 20-test survey workflow and old supported exports. Migrations need an explicit compatibility design and fixtures.
- Save calculations and planning sketches with their inputs and assumptions. They must remain distinguishable from measured survey evidence.
- Keep credentials outside source, logs, fixtures, reports and evidence exports. Historical provision of a key is not permission to embed or repeat it.

## Hardware and lifecycle

- Preserve receive-only SDR presets and their amplifier/antenna-power settings. Modem telemetry uses the existing read-only paths.
- Active network/throughput collection and online lookups follow explicit application actions and configured targets.
- Preserve authorized-device selection, on-phone pairing, bounded foreground USB sessions and cleanup on success, cancellation, disconnect and window close.
- Retain the QObject-owned worker slots and cleanup guarantees introduced for the Desktop phone-pairing crash. Do not replace them with callbacks that outlive Qt objects.
- Code support, synthetic test coverage and physical qualification must be reported separately. Recheck present device availability before a hardware task.

## Shared development conventions

These are coordination conventions for applying the owner's direction, rather than additional historical permissions.

- Declare the task, base commit, owned files and verification in the active-work section of HANDOFF.md or the existing agent log. Coordinate overlapping ownership before edits.
- Prefer independent feature branches/worktrees when agents edit overlapping code. Use the existing `claude/<topic>` and `codex/<topic>` conventions. Do not switch a shared checkout under another running task.
- Treat `core.py`, `gui.py`, `MainActivity.kt`, capture contracts, version files, manifests and release scripts as shared integration points. Keep unrelated formatting/refactoring out of a focused patch.
- Reuse current subsystem APIs. Keep calculation, provenance, storage, rendering and UI responsibilities clear. Review schema and public-output changes across Desktop, CLI and Mobile callers.
- Run tests from the repository root. The release runner isolates test modules to avoid Qt state leaking between suites. Use [the exact commands](docs/handoff/VALIDATION_AND_BUILD.md).
- Use temporary data directories and synthetic fixtures for automated tests. Qualify real hardware in a separately recorded run.
- Do not weaken correctness, integrity or layout assertions to obtain a passing result. Diagnose the failed condition and retain a regression fixture.
- Review the full diff and test evidence before integration. Preserve another agent's uncommitted work. Do not delete historical branches, archives or user data as housekeeping.
- Integration to main is coordinated with the owner. The owner decided (D-4, 2026-12-25) that `claude/sleepy-maxwell-cb546k` is merged to main at 1.0.0, followed by a consistency review. The repository stays private.
- Update the current-state/matrix/verification documents when delivered behavior changes. Preserve historical records and mark the revision a statement describes.

## Local state to preserve

On 2026-12-20 the owner's checkout had an uncommitted `SA34Ez` appended to the FSPL entry of `docs/planning/PROGRESS_CHECKLIST.md`. Its provenance is unconfirmed. Do not edit that file or include that edit in an unrelated commit.

`dist/`, `build/`, `test-artifacts/`, `.venv/`, `map-packs/` and `offline-input/` contain local/generated assets excluded by Git. Source-only clones require documented dependencies (`requirements/lock-*.txt`) and separately prepared data.

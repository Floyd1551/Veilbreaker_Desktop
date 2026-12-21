# Agent coordination and handoff log

Shared log for agents working on Veilbreaker Desktop (Codex, Claude). Add newest entries at the top. Record what was verified, not just what was changed. The project owner has final authority over scope, architecture and releases.

## 2026-12-21 — Codex: field-planning Tools batch completed on feature branch

Owner requested continued additional feature sets. Base `90a4e7a`; branch `codex/field-planning-tools-dec21` in isolated sibling checkout `Veilbreaker-Field-Tools`. Delivered six additive planning calculators, five offline reference pages, snapshot-driven schematics and existing-workbench integration. Plan: [field-planning tools](../superpowers/plans/2026-12-21-field-planning-tools.md); operator guide: [field tools](../field-planning-tools.md). New modules/tests were owned by calculator, reference and visualization helpers; root owned `field_tools.py`, `tool_registry.py`, `toolbox_reference.py`, `rf_tools_ui.py`, relevant inventory/UI tests and documentation. Existing preset reload now retains full numeric precision. No existing calculator formulas, collectors/core, navigation, band tables, Mobile, versions or release scripts changed. Claude's current calculator audit and two review findings remain separate. Original checkout's unowned checklist edit is preserved; no main/Claude merge is included.

Verification: 846 tests/133 isolated modules passed; 48 production-style source viewport cases at 100%/125% Qt scaling passed, including 1280×720, 1366×768 and 1920×1080. Schematics additionally rendered at 220–900 px. Independent review passed after optical-headroom and preset-precision regression fixes. Source-only results are not installer/native-DPI/physical hardware qualification. No additional product task remains in progress for this lane; future integration uses the feature branch and preserves Claude's separate fixes.

## 2026-12-21 America/Chicago — Codex: owner-requested documentation commit

Owner requested committing the prepared shared handoff. Base `f4f1c68`; owned scope is the root handoff/instruction files, `docs/handoff/*`, the preserved Mobile directive, and README/agent-log indexes. Product source, datasets, binaries and Claude's unmerged candidate are excluded. The pre-existing `PROGRESS_CHECKLIST.md` suffix edit remains separate and unstaged. Verification for this delivery checks UTF-8, local document links, credentials, staged whitespace and exact documentation-only scope; the prior software test results remain tied to their recorded revisions.

## 2026-12-20 America/Chicago — Codex: shared engineering handoff

Created the root [HANDOFF](../../HANDOFF.md), [AGENTS](../../AGENTS.md), [PROJECT_STATE](../../PROJECT_STATE.md), [FEATURE_MATRIX](../../FEATURE_MATRIX.md), [PERMISSIONS](../../PERMISSIONS.md) and Claude entry pointer, with source-linked architecture, instructions, safe environment, validation/build and candidate-review documents in `docs/handoff`. Preserved the full owner-supplied [Mobile master directive](MOBILE_MASTER_DIRECTIVE.md). The existing entries below remain historical records; their UTC-authored dates differ from this local date.

Verified current main `f4f1c68` (Desktop 0.77.0rc1, production-identical to starting `9ce54e1`) and separately reviewed owner-supplied Claude `643b313`, eight unmerged commits beyond main. Fetched origin and fast-forwarded only to the already remote-main commit. Did not merge the candidate or change product source. The pre-existing local progress-checklist `SA34Ez` edit remains untouched.

Fresh checks: baseline 794 tests/129 isolated Python modules, current-main map module 26 tests, Android forced compilation/unit run 317 tests/90 suites, and isolated Claude candidate 831 tests/135 modules passed. Remote Desktop CI success checked for main and candidate. No installer/APK build, installation or physical hardware operation was performed for this handoff. Current installed Windows CLI is 0.68.0rc1 versus source/artifacts 0.77.0rc1.

Candidate review reproduced a partial-AT-response note inconsistency despite passing tests; baseline already parsed partial responses. See [CLAUDE_REVIEW](../handoff/CLAUDE_REVIEW.md) before shared core/GUI work. The handoff lists independent next-work lanes; they are recommendations, not product changes implemented by this task.

## Working conventions

- Desktop only. Do not change `android-companion/` or companion data contracts (`android-capture-v1`, mobile walk / survey capture imports) without an assigned task.
- Claude works on `claude/<topic>` branches; Codex has historically used `codex/<topic>`. Neither merges to `main` without the owner.
- Run tests from the repository root: `python -m unittest discover -s tests`. Fixtures use root-relative paths such as `examples/android-cellular-v1.json`; running from `tests/` produces false errors.
- Headless Linux needs the Qt runtime libraries listed in `.github/workflows/build.yml` plus `QT_QPA_PLATFORM=offscreen`.
- Some dialog-size tests depend on the system font. Ubuntu CI uses DejaVu Sans. See the open item below.

## 2026-12-21 — Claude: initial repository assessment

**State found**

- Branch `claude/sleepy-maxwell-cb546k` created at `main` = `9ce54e1` (2026-12-20, "Save named field areas…"). Clean working tree, no uncommitted work.
- Version `0.77.0rc1` in both `pyproject.toml` and `src/veilbreaker/__init__.py`. PySide6 6.11.2 desktop, Python ≥3.11 (CI 3.13).
- No `AGENTS.md` or `CLAUDE.md` existed. Instructions live in `README.md`, `docs/ROADMAP.md`, `docs/planning/` and `docs/superpowers/{specs,plans}`.
- Remote `codex/*` branches (android-usb-input, cellular-band-visibility, cellular-report-pairing, guided-field-survey, phone-location-surveys, survey-phone-capture) date from 13–24 October. Each is 50 commits behind `main` and appears to be history that was folded into `main` by other means. No active Codex branch was found. **Do not delete them without the owner's confirmation.**
- Linear has only the four default onboarding issues (team "Floyd1551"). The working roadmap is `docs/ROADMAP.md` plus `docs/planning/PROGRESS_CHECKLIST.md`. The checklist was last updated 2026-10-28 and does not cover later work (command center, Ctrl+K search, mobile walk attachment, named field areas).

**Baseline tests (Linux container, Python 3.13.18, offscreen Qt)**

- 794 tests: 793 pass, 1 skipped, 1 failure (`test_survey_spatial_ui … test_floor_metric_selector_legend_and_selected_scan_details`, see open items). It passes when DejaVu Sans is the default font, which matches Ubuntu CI.

**CI finding: Windows desktop build red on `main` since at least 2026-11-25**

- Six consecutive "Build and verify desktop releases" runs failed on `windows-latest` (`237db24` through `9ce54e1`). Ubuntu passed each time. Android companion CI passes.
- Single cause in every run: `test_map_ui.MapUiTests.test_bundled_conus_map_is_default_when_no_saved_choice`. `map_pack.inspect_pack` intentionally stores `path.resolve()`. On the Windows runner the temp directory is the 8.3 short name `C:\Users\RUNNER~1\…`, which resolves to `C:\Users\runneradmin\…`, so the comparison with the unresolved test path fails.
- Because the failure stops `build_release.py` at source tests, no Windows release artifacts or installer were built or verified for those commits.

**Changes on this branch**

- `tests/test_map_ui.py`: compare against `pack.resolve()`. The product behavior (canonical stored path) is unchanged. The assertion is not weaker: it still requires the bundled pack to be the one loaded. Verified locally on Linux (26/26). **Windows confirmation requires the CI run for this branch.**
- `README.md`: corrected two stale statements. The build checks seven desktop pages, not five, and Linux is exercised in Ubuntu 24.04 CI. Physical Linux desktop and Wayland qualification are still stated as pending.

**Open items for the next agent**

1. Confirm the Windows CI job for this branch passes past source tests. If it does, the owner can merge to restore a green `main`.
2. Spatial dialog height margin: `SpatialDialog` reaches 725 px with the Inter font against the test's 720 px laptop limit (5 px headroom with DejaVu). Users with taller UI fonts may get a dialog taller than a 720 px screen. This needs a layout decision (scrollable detail panel or compacted controls), not a relaxed test.
3. `docs/planning/PROGRESS_CHECKLIST.md` should be brought up to date with the November–December features. This should be done by whoever owns the roadmap wording, so it was not edited here.
4. Decide whether to keep or prune the stale `codex/*` remote branches.

**Not verified**

- No hardware (HackRF, modem, Android, GPS, Starlink) was available. No packaged build (`tools/build_release.py`) was run in this container. Only the source unit tests were run.

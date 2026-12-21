# Agent coordination and handoff log

Shared log for agents working on Veilbreaker Desktop (Codex, Claude). Add newest entries at the top. Record what was verified, not just what was changed. The project owner has final authority over scope, architecture and releases.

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

# Veilbreaker: verified project state

Snapshot: **2026-12-20, America/Chicago**. This document describes an inspected revision, not a continuously updated status service. Start with [HANDOFF.md](HANDOFF.md); consult [FEATURE_MATRIX.md](FEATURE_MATRIX.md) for source-linked capability detail and [validation/build evidence](docs/handoff/VALIDATION_AND_BUILD.md) for reproducible commands.

## December 21 development follow-up

At the owner's request to continue additional feature sets, Codex implemented the [field-planning Tools batch](docs/field-planning-tools.md) on isolated branch `codex/field-planning-tools-dec21`, based on the published handoff commit `90a4e7a`. It adds six calculators, five offline reference pages and snapshot-driven diagrams. Its catalog has 31 numeric calculators and 16 articles (51 discovery records). Preset reload now preserves saved numeric precision. Existing calculation, evidence and survey formats are unchanged.

The original revision/version/qualification snapshot below remains historical. This increment does not update the installed 0.68 build, regenerate release artifacts, qualify hardware or integrate Claude's branch. Its implementation plan and verification record are in [the December 21 plan](docs/superpowers/plans/2026-12-21-field-planning-tools.md).

## Revision and working tree

| Item | Verified state |
| --- | --- |
| Repository | `https://github.com/Floyd1551/Veilbreaker_Desktop` |
| Development folder | `C:\Users\floyd\Development Projects\Veibreaker-Desktop` — the folder spelling differs from the product/repository name |
| Active branch / local HEAD | `main`, `f4f1c68a759d44b13da1c9fc0478a7cf79b739e7` |
| Fetched remote main | Same `f4f1c68` at audit time |
| Audit starting revision | `9ce54e16cfed3dd9704f284e7947d674b5886929` |
| Change during this assignment | Fetched origin and fast-forwarded to the already remote-main `f4f1c68`. It changes README, an existing agent log and a canonical-path test assertion; **production source is identical to `9ce54e1`**. |
| Claude candidate supplied by owner | `643b31315a3ca93514fd02b46e0559269cbe5b23`, fetched as `origin/claude/sleepy-maxwell-cb546k` |
| Candidate relation | Eight additional unmerged commits beyond `f4f1c68`. Reviewed and tested separately, not merged by this task. See [Claude review](docs/handoff/CLAUDE_REVIEW.md). |
| Listed worktrees | One, this checkout. No separate active Claude worktree was listed locally. This does not establish where a remote agent runs. |

The existing agent log and fetched commits use December 21 UTC timestamps while this audit uses December 20 in America/Chicago. Preserve those authored dates. Historical `codex/*` branches exist; their existence does not identify a current assigned task or justify deleting them.

At task start, the only dirty tracked file was `docs/planning/PROGRESS_CHECKLIST.md`: an appended `SA34Ez` after “source limitations retained.” That edit's author/intent is unavailable. It has been preserved. New handoff documents and the small documentation index updates are this assignment's work. No product source, schemas, runtime configuration or release binaries are changed by the handoff.

The owner requested committing the prepared documents on 2026-12-21. The documentation delivery descends from the audited `f4f1c68` baseline; use Git history for its resulting commit ID rather than interpreting the snapshot's baseline as the latest documentation revision. Recheck `git status --short --branch` before integration. The pre-existing checklist edit is excluded from this delivery, and the Claude product candidate remains unmerged. A local commit does not by itself establish a remote push.

## Versions: source, artifacts and installed application

| Location | Observed version/state |
| --- | --- |
| Desktop/CLI source | **0.77.0rc1**, in `pyproject.toml` and `src/veilbreaker/__init__.py` |
| Source CLI / existing frozen CLI | Both report 0.77.0rc1 and passed `selftest` during this audit |
| Current local Windows release artifacts | 0.77.0rc1 installer and portable ZIP; recomputed hashes match sidecars |
| Ordinary installed Windows CLI | **0.68.0rc1** at `%LOCALAPPDATA%/Programs/Veilbreaker/veilbreaker.exe`; it is older than source/artifacts |
| Android source | **0.8.39-dev**, version code **48**, application ID `com.veilbreaker.companion` |
| Existing debug APK | 0.8.39-dev package, but built before the source's BuildConfig-based envelope version change; its captures emit 0.8.30-dev |
| Complete-download ZIP | `Veilbreaker-Complete-0.76.0rc1-2026-12-20.zip`, revision `7c3899f`; older than current main |
| Editable distribution metadata | Stale installed metadata (0.20.0rc1); not the application's source version. Reinstall the editable package when reproducing an environment. |

No installer, APK or complete ZIP was rebuilt or installed for this documentation assignment. Artifact names alone do not demonstrate installation, device qualification or source identity. Exact paths, hashes and procedure limitations are in [VALIDATION_AND_BUILD.md](docs/handoff/VALIDATION_AND_BUILD.md).

## Repository structure

```text
AGENTS.md / CLAUDE.md          shared agent instructions / Claude entry pointer
HANDOFF.md                    engineering entry point and work boundaries
PROJECT_STATE.md              this revision/state snapshot
FEATURE_MATRIX.md             implementation and qualification inventory
PERMISSIONS.md                authorization evidence and scope
src/veilbreaker/               Python CLI, Qt UI, engine, storage, maps, tools
  assets/                     branding, band/reference and vendored map assets
android-companion/            unified native Kotlin Mobile + USB companion
tests/                        Python unittest modules and fixtures
examples/                     synthetic/example metrics and import contracts
docs/                         guides, release records, roadmap, approved specs
  handoff/                    architecture, decisions, environment, validation
  planning/AGENT_HANDOFF.md    preserved chronological coordination log
  superpowers/{specs,plans}/  dated designs and implementation plans
tools/                        release, smoke, dataset and installer verification
installer/                    Inno Setup and Linux install/uninstall scripts
.github/workflows/             Windows/Linux release CI and Android CI
pyproject.toml                Python dependencies and CLI/GUI entry points
Veilbreaker.spec              frozen CLI and GUI packaging
setup.ps1 / run.ps1            Windows development setup and launch
build-release.ps1             native Windows release wrapper
build-installer.ps1           Inno Setup wrapper
```

Ignored local directories include `.venv`, `build`, `dist`, `test-artifacts`, `map-packs`, `offline-input`, Android Gradle caches and local settings. A clean clone does not contain the large datasets or generated installers. No project `AGENTS.md`, `CLAUDE.md`, `.codex` or `.claude` instruction set existed at the start of this audit; the existing planning/specification documents were retained.

## Runtime, persistence and interfaces

Desktop and CLI share Python >=3.11 and one engine; Desktop uses PySide6 6.11.2. Pinned extras are pyserial 3.5, rasterio 1.4.4, pyproj 3.7.2 and PyInstaller 6.22.0. Native Android uses Kotlin 2.0.21, Android Gradle Plugin 8.7.3, Gradle 8.9 and Java 17, API 29 minimum and compile/target 35. There is no Gradle wrapper. See [architecture](docs/handoff/ARCHITECTURE.md) rather than assuming a web or Compose stack.

Desktop data normally lives in `%LOCALAPPDATA%/Veilbreaker` or `${XDG_DATA_HOME:-~/.local/share}/veilbreaker`; `VEILBREAKER_DATA_DIR`, explicit configuration and legacy `~/.veilbreaker` selection can change that. Application installation, source checkout and evidence storage are separate. Storage spans SQLite history/Trash, capture/report files, locked JSON survey journals, spatial sidecars, copied floor-plan/photo assets, regional data and revisioned `field-areas.sqlite3`. Never relocate or edit one component as if it were the entire database.

Public boundaries include CLI output, report/evidence formats, survey ZIPs, Android capture/session contracts and USB pairing. Preserve source/freshness/identity information and backward compatibility. A schema or capture-version change affects both applications and needs coordinated fixtures/migration review.

## Current capability summary

- Shared explainable diagnostics, collector/scenario configuration, ranked evidence-based hypotheses, findings, next tests, baselines and confirmed cases.
- Host/Wi-Fi/network telemetry, active ping/DNS/iperf tests, serial modem adapters, Starlink paths, Android saved/live USB input, receive-only HackRF capture and location inputs.
- Native in-app HTML and saved evidence viewing, comparisons, recovery, report/evidence export, history filtering, dependency-aware Trash and workspace clearing.
- Up to 20 diagnostic entries per survey, existing-run attachment, lifecycle/queue/templates, reports/comparisons, observations/photos, saved calculation attachments and Mobile walk attachments.
- Geographic/manual/multi-floor placement with copied assets, scale calibration, provenance, unplaced measurements, measured metric coloring/details and per-cell filtering.
- Local PMTiles map rendering, OpenCellID estimated-cell import, FCC structure references, managed regional terrain/structure packs, cross-tile terrain/LOS/Fresnel assessment, report imagery and named saved field areas.
- Searchable tabbed engineering Tools: **25 numeric calculators, three inspectors, one Wi-Fi planner and 11 reference articles** in 40 registry records. Presets and explicit FSPL-to-link-budget handoff exist.
- Unified Android Mobile: public-API cellular/Wi-Fi/GNSS visibility, charts/sky view/maps, diagnostics, surveys/reports, walk journals, tools/planning and optional online cell-reference lookup; **38 calculators and 69 library records (59 references plus 10 guides)**.

These are implementation findings, not claims that every hardware path is physically qualified. [FEATURE_MATRIX.md](FEATURE_MATRIX.md) specifies limitations. In particular, no production interpolated heatmap, universal proprietary modem visibility, Mobile USB SDR acquisition, complete equipment library or general Desktop PDF generator was located. Terrain/reference tools exist; end-to-end 1.0 acceptance remains open.

The staged CONUS data is also bounded: the current release manifest records a CONUS overview, 145,127 supported MCC 311 cell-reference rows and 51 derived structure packs. Those counts do not establish all-carrier cell coverage, precise serving towers or complete high-resolution CONUS terrain.

## Verification and qualification

Fresh audit results:

| Snapshot/check | Result |
| --- | --- |
| Starting main source `9ce54e1` | **794 tests / 129 isolated Python modules passed**, no failures/skips |
| Fast-forwarded main `f4f1c68` changed map tests | **26 passed**; production code unchanged |
| Android current source | **317 tests / 90 suites**, zero failures/errors/skips; forced compilation and execution |
| Isolated exported Claude `643b313` | **831 tests / 135 modules passed**, no failures/skips |

GitHub's Desktop release workflow was independently checked: main runs [50730687535](https://github.com/Floyd1551/Veilbreaker_Desktop/actions/runs/50730687535) and [50729132526](https://github.com/Floyd1551/Veilbreaker_Desktop/actions/runs/50729132526), and Claude run [50734232356](https://github.com/Floyd1551/Veilbreaker_Desktop/actions/runs/50734232356) completed successfully. The workflow covers Windows and Ubuntu builds; CI success does not qualify a physical modem, field accuracy or the installed local app.

Historical physical evidence includes the September HackRF receive sweep and Windows host collection, plus the user-confirmed full Android-input diagnostic after the 0.35.0rc2 cleanup fix. Broad modem/Starlink/GNSS/USB peripheral and physical Linux matrices remain unqualified in available records. No hardware was operated for this audit.

## Defects, debt and next priorities

1. **Reconcile Claude's candidate before overlapping GUI/core work.** Its AT timeout note contradicts retained parsed partial data; see the reproduced finding in [CLAUDE_REVIEW.md](docs/handoff/CLAUDE_REVIEW.md). No new metric regression is claimed: baseline already parsed partial responses.
2. **Close 1.0 field acceptance, not merely feature checkboxes.** Exercise complete offline area preparation, tower ambiguity, terrain/no-data, LOS limitations, survey/report portability and failure/recovery using representative equipment and locations.
3. **Unify release identity and qualification.** Installed Desktop, source, APK envelope and complete ZIP differ. Production signing, upgrade/clean-machine/scaling coverage and current physical-device validation remain work.
4. **Correct documentation drift.** Older checklists call implemented per-cell selection, observations/calculation attachments, measured coloring and terrain batches pending. Preserve historical records and the unowned local checklist edit; use the audited matrix for present behavior.
5. **Contain shared integration debt.** Large core/UI modules and multi-file survey storage require clear ownership, atomic APIs and focused regression tests. Avoid a broad rewrite as a substitute for release acceptance.
6. **Then expand requested capabilities incrementally.** Guarded interpolation, additional engineering/reference batches, equipment library, richer correlations and Mobile peripheral/modeling work remain separate scoped increments.

These priorities are engineering recommendations derived from the owner's goals, rather than new user-approved scope. The detailed task lanes and decisions requiring owner coordination are in [HANDOFF.md](HANDOFF.md) and the [instruction register](docs/handoff/INSTRUCTIONS_AND_DECISIONS.md).

# Veilbreaker shared engineering handoff

**Prepared 2026-12-20, America/Chicago.** This is the shared entry point for Claude Code and Codex. It is based on inspected source, Git history, available owner instructions and fresh verification, with uncertainty identified explicitly. The owner defines the product; neither agent's audit independently changes it.

**Current baseline:** Desktop/CLI **0.77.0rc1**, local `main` at **`f4f1c68`**. Android source is **0.8.39-dev / code 48**. Claude's owner-supplied **`643b313`** is an **eight-commit unmerged candidate**, reviewed separately. The documentation assignment adds no product functionality and does not merge that candidate.

**Later development, 2026-12-21:** the owner subsequently requested additional feature sets. Codex's independent `codex/field-planning-tools-dec21` branch starts from published handoff `90a4e7a` and adds [six field-planning calculators, five reference pages and schematics](docs/field-planning-tools.md). The original docs-only assignment and baseline statements above describe the prior task, not a prohibition on this subsequent development. Claude's newer candidate is still separate; consult live refs and its log before overlapping work.

## Start here

1. Read [AGENTS.md](AGENTS.md), [PROJECT_STATE.md](PROJECT_STATE.md) and [PERMISSIONS.md](PERMISSIONS.md).
2. Inspect current `git status --short --branch`, HEAD and the intended diff. This snapshot does not override changes made after its date.
3. Read the relevant section of [FEATURE_MATRIX.md](FEATURE_MATRIX.md) and [ARCHITECTURE.md](docs/handoff/ARCHITECTURE.md).
4. Read [CLAUDE_REVIEW.md](docs/handoff/CLAUDE_REVIEW.md) before overlapping GUI/core work, and preserve [the existing coordination log](docs/planning/AGENT_HANDOFF.md).
5. Agree file ownership; use the exact [verification/build commands](docs/handoff/VALIDATION_AND_BUILD.md). Report the tested revision, synthetic-versus-physical scope and remaining limits.

The feature matrix inventories the implemented subsystems, rather than treating older unchecked roadmap boxes as current truth. The [instruction register](docs/handoff/INSTRUCTIONS_AND_DECISIONS.md) distinguishes direct instructions, secondary records, inferred preferences and engineering recommendations. [LOCAL_ENVIRONMENT.md](docs/handoff/LOCAL_ENVIRONMENT.md) summarizes Codex configuration without credentials.

## Product: original goal and current direction

Veilbreaker was reconstructed from recovered **0.9.3 multimodem** source into an explainable Windows/Linux Desktop and CLI with installers. The current direction is a field engineering workstation for network, cellular, Wi-Fi, RF, satellite and infrastructure diagnosis, not a set of unrelated dashboards. Keep the existing Python/PySide6 product, native Android integration and working data paths.

The operator should be able to **configure → collect → analyze → preserve**, with flexible navigation rather than a restrictive wizard. A result should explain what was measured, what is missing, what the operator entered, which references/calculations were used, what was inferred and what would test the explanation next. Hypothesis scores rank evidence; they are not calibrated probabilities.

Desktop's seven workspaces are **Overview, Investigate, Evidence, Surveys, Configuration, Tools, Settings**. Evidence owns stored results/reports/comparisons/recovery. Configuration prepares collectors, devices and targets. Settings controls app-level behavior. Tools is a searchable tabbed engineering workbench with offline references and diagrams. Surveys preserve spatial context without changing captured facts.

The owner defines Desktop 1.0 as including usable terrain, LOS and tower information **in the build**, with in-app data-pack preparation, now targeting **CONUS**. Those software foundations exist, but feature presence, nationwide map bounds and automated tests do not close field qualification or establish complete all-carrier data coverage. The full WLANPros inventory and all advanced modeling are not established prerequisites for 1.0.

Mobile is the unified native Kotlin application and USB companion, retaining `com.veilbreaker.companion` and Desktop contracts. Its objective is a usable, modern connectivity instrument with cellular/Wi-Fi/GNSS visibility, diagnostics, surveys/walks, reports, tools, useful references and permitted online enrichment. Android/OEM public API limits remain visible. It does not expose an unrestricted proprietary modem feed.

The [preserved full Mobile master directive](docs/planning/MOBILE_MASTER_DIRECTIVE.md) distinguishes:

- **P0 / 1.0:** core workflows, measurement integrity, stability, navigation, diagnostics, survey recording, persistence and reliable reporting.
- **P1:** richer visualization/references, configurable dashboards, geographical analysis and broader integration.
- **P2:** sophisticated propagation, specialized hardware, extensive providers, automation and multi-site analytics; these must not delay reliable 1.0.

Its Home/Analyze/Survey/Tools/Projects structure is explicitly a **proposal to evaluate**, not a replacement mandate for either current Mobile navigation or Desktop's seven destinations. Preserve source/freshness, show overview → analysis → engineering detail, support actionable start/cancel controls and avoid silently sending traffic or measurements to third-party services. Light/dark themes, roughly three-action common diagnostics, large text/TalkBack, outdoor readability, touch targets and measured battery/performance remain design/qualification requirements, not all completed features.

## Architecture and current state at a glance

Desktop/CLI share Python >=3.11, pyserial 3.5, PySide6 6.11.2, optional rasterio/pyproj and PyInstaller packaging. QtWidgets owns native pages; QProcess workers handle long collection/analysis jobs. QtWebEngine/WebChannel display local offline maps where available; QTextBrowser displays bounded saved HTML reports. Android uses Kotlin/Android Views and Canvas, minimum API 29 and compile/target 35, Java 17 and Gradle 8.9. It is not a web or Compose rewrite. Detailed modules, dependencies, data flow and lifecycle rules are in [ARCHITECTURE](docs/handoff/ARCHITECTURE.md).

Current source includes diagnostics and active tests, modem/Starlink/HackRF/location paths, strict Android imports/live USB, evidence/reports/recovery/Trash, survey lifecycle and attachments, maps/floors/measured metrics, terrain/LOS/cell/structure references, area preparation and engineering tools. Partial/planned capability is explicitly listed in [FEATURE_MATRIX](FEATURE_MATRIX.md), including unimplemented production interpolation, equipment libraries, Mobile peripheral capture and broad private modem access.

The repository's main storage is local SQLite plus owned files, locked survey journals, spatial sidecars/assets, revisioned field areas and separate data packs. Reports retain source/assumptions. Do not edit captured facts to fit a visual, flatten missing values to zero, replace manual coordinates with GPS or identify a serving transmitter from proximity/PCI alone.

## Development history that matters

| Milestone | Verified record and significance |
| --- | --- |
| Recovery and first Desktop/CLI package | `ec7e9cf`, 2026-09-30; reconstructed application, installers and evidence verification |
| In-app reports and SDR interpretation | October commits, including `0a09dea` for embedded HTML and later spectrum/waterfall/report improvements; current details are in the matrix |
| Android USB crash resolution | [0.35.0rc2 record](docs/release-0.35.0rc2.md); native Qt deferred-cleanup failure fixed through QObject-owned slots, regression cycles and user-confirmed full phone-input diagnostic |
| Approved spatial/tools/data direction | October specifications and [field workstation direction](docs/planning/FIELD_WORKSTATION_DIRECTION.md); manual GPS distinction, multiple floors, searchable tooling, measured points before estimates |
| Terrain and structure workflow | [1.0 requirements](docs/planning/V1_FIELD_PLATFORM.md), [tower gates](docs/planning/TOWER_WORKFLOW_2026-11-18.md); later real-data local integration was synthetic-position, not a live field campaign |
| Mobile walks and richer Desktop workflow | `237db24` walk attachment; `2bb196a` evidence-backed Command Center; `202b490` evidence/survey refinement; `5bab6a7` configuration/tool workflow |
| Command search and named field areas | `7c3899f` Ctrl+K/evidence workflows; `9ce54e1` saved areas/current Mobile capture support |
| Current main CI repair | `f4f1c68`, canonical Windows temp-path assertion plus documentation; product source unchanged |
| Claude candidate | Eight commits ending `643b313`, named navigation, readable report evidence, qualification/failure messages, scrollable placement and UI/text repairs; **unmerged** |

The source/history links are verification evidence, not a reconstruction of every missing assistant conversation. Historical release notes and approved specifications remain intact.

## Verification, known issues and release risks

Fresh source verification for this audit passed **794 tests / 129 isolated modules** at the starting main production source. Current main's changed map module passed **26 tests**. Android forced compilation/unit tests passed **317 tests / 90 suites**. Claude's isolated candidate passed **831 tests / 135 modules**. Main and candidate also have independently checked successful Desktop CI runs. Read [VALIDATION_AND_BUILD](docs/handoff/VALIDATION_AND_BUILD.md) for exact revisions, commands, logs, artifacts and qualification limits.

Passing tests coexist with these material findings:

- **Claude's AT timeout note contradicts accepted partial values.** A synthetic `+CSQ: 15,99` response without final OK produces RSSI -83 while its new note says the fields remain unknown. Baseline already parsed partial responses, so this is not evidence of a newly introduced RSSI regression. Resolve the completeness rule/message and add its regression fixture before relying on that change.
- **Version/deployment mismatch:** installed Windows CLI is 0.68.0rc1, source/artifacts 0.77.0rc1; existing 0.8.39 APK has an older envelope version; the complete-download ZIP is 0.76. These need explicit identification in future delivery, not silent version assumptions.
- **Qualification gaps:** historical Windows/HackRF receive/phone-input success is documented, but broad modem/Starlink/GNSS/USB peripheral/physical Linux qualification is not. A detected descriptor, parsed fixture or CI job is not an equipment certification.
- **Data limitations:** MCC 311 community cell estimates, FCC structures, sparse terrain-area checks and imagery have different coverage, age and uncertainty. They do not establish all-carrier CONUS coverage, detailed terrain everywhere, physical LOS, calibrated RF propagation or a serving-tower relationship.
- **Baseline correctness/UX debt:** some raw-sweep copy errors are silently skipped, partial AT completion lacks a clear baseline policy, a phone-duration error contains mojibake, and production-style dialog/font coverage is incomplete. Claude proposes several relevant fixes; avoid duplicating them independently.
- **Release debt:** setup omits the terrain extra needed by the full frozen spec; no Gradle wrapper or production Android signing; unsigned Windows releases; clean-machine, upgrade/migration, large-text, accessibility and field acceptance remain open.
- **Coordination debt:** several large orchestration/UI files and multiple storage layers are shared hotspots. Older status documents lag implementation. Do not use broad refactoring or weakening tests as a shortcut.

## Recommended roadmap from this snapshot

These are **engineering recommendations applying existing goals**, not newly approved product scope or a claim that each prior phase is complete.

| Priority | Next outcome | Acceptance evidence |
| --- | --- | --- |
| P0: shared baseline | Reconcile Claude candidate and review findings; preserve the new handoff and existing unowned checklist edit | Final diff, accurate AT outcome/message regression, source tests, styled narrow-layout checks, owner-coordinated integration |
| P0: 1.0 offline field slice | Prepare a region, disconnect, reopen installed app, collect/attach survey evidence, inspect cell/structure ambiguity, assess terrain/LOS with assumptions, reopen/export report | Representative real-data/equipment session; absent coverage, nodata, overlapping candidates, partial/cancel/recovery and portable asset checks |
| P0: distribution/qualification | Establish source/artifact/install identity, current Windows/Linux package lifecycle and physical qualification; decide signing/update/migration strategy | Clean-machine checks, reproducible manifests/hashes, preserved user data and dated hardware matrix |
| P0: usability/integrity | Production-style laptop/scaling, color-independent states, actionable failures, dependable reports and imports | Supported resolutions/scales, representative large text/accessibility, permission/disconnect tests; unchanged raw evidence |
| P1: deepen tools/references | Add selected valuable tools and richer sourced articles/diagrams through current registry; improve contextual links | Independent numerical cases, invalid/edge input and unit tests, offline/search/export checks |
| P1: spatial integration | Complete remaining observation/context UX and defensible radio-to-position matching before estimates | Timing/identity/floor provenance fixtures, unplaced/ambiguous states, reopen/export/Trash integrity |
| Later: guarded models/integration | Estimated surfaces, equipment library, broader tool chaining/correlations, Mobile instrumentation and advanced models | Separate scoped design, assumptions/guards and suitable validation; no invented measured coverage |

Maintain [FEATURE_MATRIX](FEATURE_MATRIX.md) when a feature changes; keep older plans as history. Do not mechanically mark every 1.0 box complete because a related source module exists.

## Active work and collision boundaries

| Owner / lane | State at handoff | Files to preserve / coordination |
| --- | --- | --- |
| Owner/unattributed existing edit | `SA34Ez` appended to progress-checklist FSPL line | `docs/planning/PROGRESS_CHECKLIST.md`; leave separate from documentation integration |
| Codex: later field-planning increment | Six additive Tools calculators, five references and schematics; isolated branch from `90a4e7a` | `planning_tools.py`, `planning_references.py`, `planning_diagrams.py`, shared field-tool dispatch/registry/reference/host integration, dedicated tests, exact inventory assertions and documentation; no collectors, existing formulas or Mobile changes |
| Claude: supplied candidate | Eight unmerged commits ending `643b313`; broader current private task/status unavailable | `core.py`, `gui.py`, `command_palette.py`, `overview_ui.py`, `survey_spatial_ui.py`, `survey_ui.py`, `toolbox_ui.py`, six new test modules, spatial tests and planning docs |
| Audit helpers | Architecture, matrix and validation documents completed; no independent product patches or commits | Their findings are incorporated here. Recheck live status rather than assuming a listed agent is still working. |

No other active product task is verified by this audit. The environment's historical agent names and branches alone are not a current assignment registry. Before parallel work, declare base revision, exact owned files, contract impact and test plan in this file or the chronological agent log. Do not switch a shared checkout while another task runs.

High-conflict integration points are `core.py`, `gui.py`, survey journal/UI/spatial modules, regional-pack UI, tool registry/host, Android MainActivity/navigation, shared capture contracts, version definitions and release scripts. One owner at a time. Use focused branches/worktrees and an agreed integrator when changes overlap; retain existing owner-coordinated main integration.

## Independent tasks Claude can begin without duplicating Codex work

The current Codex assignment has no competing product edits. The following are concrete next-work recommendations; taking one does not silently authorize all of them or a broad architecture change. Declare ownership before editing. Each can start with tests/audit on the verified base without touching another lane's files.

| Task | Narrow ownership | Deliverable / acceptance |
| --- | --- | --- |
| **A. Close the candidate collector inconsistency** | Claude's existing `tests/test_collector_failures.py`; coordinate the small `core.py` follow-up within its candidate | Preserve a non-final parseable AT response fixture; align accepted values and completeness note; keep missing-port/tool/timeout cases explicit. No modem/schema expansion. |
| **B. Independent calculator accuracy audit** | `tests/test_rf_accuracy.py`, `tests/test_engineering_tools.py`; no GUI, registry or calculator changes in the first pass | Independent reference examples, unit/edge/overflow/invalid-input cases; document actual discrepancies before fixing formulas. Keeps tools work separate from core/GUI changes. |
| **C. Deepen offline reference content** | `src/veilbreaker/toolbox_reference.py`, `tests/test_offline_field_references.py`; no category/navigation/schema changes | Improve one existing reference batch with original practical explanations, sourced/versioned tables, limitations and next tests; verify offline search and narrow rendering through existing hosts. Coordinate only if a shared renderer becomes necessary. |
| **D. Pack corruption/recovery validation** | Focused new or existing regional-download/terrain tests with synthetic temporary assets; no shared UI/provider API changes in first pass | Interrupted/corrupt download, existing-version retention, nodata/datum/overlap and provenance fixtures. Tests must preserve current schemas and avoid network/hardware reliance. |
| **E. Reproducible 1.0 field acceptance worksheet** | New `docs/qualification/` protocol/results templates; no edits to the dirty historical checklist | Step-by-step offline region/survey/report, failure recovery, equipment/version and Windows/Linux/scaling matrix; separate planned test from observed result. Hardware execution is a subsequent bounded qualification task. |
| **F. Source/artifact/version audit** | A new qualification report and isolated checks; no source version bump, installation or packaging-script change in first pass | Identify artifact hashes/envelope versions/installed executables and propose one consistent next-release delivery. Preserve existing manifests as historical evidence. |

Tasks B/C/D/E/F can run independently of the candidate's shared core/GUI work when their exact files are reserved. Mobile changes require an explicit Mobile lane and cross-contract coordination; a useful separate audit is accessibility/performance against the recovered directive without changing capture formats. Do not run competing builds/installers against shared output directories or the owner's installed application.

## Decisions and permissions that remain shared

Follow [AGENTS](AGENTS.md), [the decision boundaries](docs/handoff/INSTRUCTIONS_AND_DECISIONS.md#decisions-neither-agent-independently-overrides) and [PERMISSIONS](PERMISSIONS.md). In particular, neither agent independently changes the product stack, 1.0 criteria, navigation/workflow roles, evidence semantics, capture/storage contracts, provenance labels, approved USB boundaries, receiver/transmit behavior, provider/credential handling or another agent's work. A recommendation is not permission to force-push, delete branches/data, publish credentials, access private app/modem data or silently add network collection.

Routine reversible work already assigned should proceed without repeated permission requests. The current task specifically excludes product functionality; proposed next work is not implemented here. Root documentation is authoritative as an evidence-backed snapshot and instruction index, not a replacement for the owner's latest applicable decision.

## Unavailable or not established

Complete prior assistant responses and Claude's private conversation, unpublished remote work, present connected-device state, private modem/scanner protocols, broad physical certification and a final provider/license distribution determination are unavailable or not established. Exact approval details for every historical proposal cannot be reconstructed. The full Mobile attachment **was recovered and preserved**, and its historical version/proposed gates are explicitly labeled. Do not fill gaps with invented permissions, qualified devices, dates or measurements.

## Requested handoff coverage index

| Requested area | Where documented |
| --- | --- |
| 1. Version, branch, commit, structure | [PROJECT_STATE](PROJECT_STATE.md) |
| 2. Original goals/current direction | This handoff; [instruction register](docs/handoff/INSTRUCTIONS_AND_DECISIONS.md) |
| 3. Actual architecture/languages/frameworks/dependencies | [ARCHITECTURE](docs/handoff/ARCHITECTURE.md); [pyproject](pyproject.toml); Android build files |
| 4. Implemented features/subsystems | [FEATURE_MATRIX](FEATURE_MATRIX.md) |
| 5. Partial features | Matrix's bounded/partial rows and partial/planned section |
| 6. Planned/unimplemented functionality | Matrix; recommended roadmap; preserved owner directives |
| 7. Hardware/physical validation | Architecture hardware table; [VALIDATION_AND_BUILD](docs/handoff/VALIDATION_AND_BUILD.md) |
| 8. GUI architecture/design requirements | Architecture UI section; AGENTS; Desktop/Mobile direction documents |
| 9. Reasoning/evidence/reporting | Architecture sections 4–5; matrix; Claude report review |
| 10. Surveys/data integrity | Architecture survey/spatial sections; AGENTS evidence invariants |
| 11. Tests/commands/current results | [VALIDATION_AND_BUILD](docs/handoff/VALIDATION_AND_BUILD.md); PROJECT_STATE |
| 12. Defects/limits/debt | Architecture debt; this handoff; [CLAUDE_REVIEW](docs/handoff/CLAUDE_REVIEW.md) |
| 13. Roadmap/priorities | Recommended roadmap above; matrix; original dated plans |
| 14. Explicit user instructions | [INSTRUCTIONS_AND_DECISIONS](docs/handoff/INSTRUCTIONS_AND_DECISIONS.md); preserved Mobile directive |
| 15. Explicit permissions/restrictions | [PERMISSIONS](PERMISSIONS.md), with evidence/scope and unavailable grants |
| 16. Codex/repository configuration, no secrets | [LOCAL_ENVIRONMENT](docs/handoff/LOCAL_ENVIRONMENT.md); AGENTS/CLAUDE |
| 17. Active tasks/uncommitted changes | Active-work table; PROJECT_STATE; live Git status |
| 18. Build/install/package/run | [VALIDATION_AND_BUILD](docs/handoff/VALIDATION_AND_BUILD.md) |
| 19. Parallel boundaries | Independent-task table; architecture ownership section |
| 20. Decisions not independently overridden | Decision boundaries; AGENTS; PERMISSIONS |

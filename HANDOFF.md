# Veilbreaker shared engineering handoff

**Updated 2026-12-26 (UTC)** after the 1.0 review's documentation and release wave. The first version (2026-12-20, Codex) is in Git history. This is the shared entry point for Claude Code and Codex. The owner, Jesse C. Floyd, defines the product; neither agent's audit changes it.

**Current baseline:** Desktop/CLI **0.77.0rc1** on branch **`claude/sleepy-maxwell-cb546k`**, not yet merged; `main` is at `90a4e7a`. Android source is **0.8.39-dev / code 48**. The version becomes 1.0.0 when the planned cycle is complete; the branch is then merged to main (owner decision D-4) and a consistency review follows.

## Start here

1. Read [AGENTS.md](AGENTS.md), [PROJECT_STATE.md](PROJECT_STATE.md) and [PERMISSIONS.md](PERMISSIONS.md).
2. Inspect `git status --short --branch`, HEAD and the intended diff. This snapshot does not override later changes.
3. Read the newest entries of [the coordination log](docs/planning/AGENT_HANDOFF.md). It records each change, what was verified and each install on the owner's PC.
4. Read the relevant section of [FEATURE_MATRIX.md](FEATURE_MATRIX.md) and [ARCHITECTURE.md](docs/handoff/ARCHITECTURE.md), and the [1.0 review](docs/qualification/1.0-review-2026-12-25.md).
5. Agree file ownership and use the [verification and build commands](docs/handoff/VALIDATION_AND_BUILD.md). Report the tested revision, synthetic versus physical scope and remaining limits.

The [instruction register](docs/handoff/INSTRUCTIONS_AND_DECISIONS.md) separates direct instructions, secondary records and recommendations. [LOCAL_ENVIRONMENT.md](docs/handoff/LOCAL_ENVIRONMENT.md) summarises the Codex configuration without credentials.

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

Current source includes diagnostics and active tests, modem/Starlink/spectrum receiver (HackRF, SoapySDR, RTL-SDR)/radar/Bluetooth/location paths, strict Android imports/live USB, evidence/reports/recovery/Trash, survey lifecycle and attachments, maps/floors/measured metrics, terrain/LOS/cell/structure references, area preparation and engineering tools. Partial/planned capability is explicitly listed in [FEATURE_MATRIX](FEATURE_MATRIX.md), including unimplemented production interpolation, equipment libraries, Mobile peripheral capture and broad private modem access.

The repository's main storage is local SQLite plus owned files, locked survey journals, spatial sidecars/assets, revisioned field areas and separate data packs. Reports retain source/assumptions. Do not edit captured facts to fit a visual, flatten missing values to zero, replace manual coordinates with GPS or identify a serving transmitter from proximity/PCI alone.

## Development history that matters

| Milestone | Verified record and significance |
| --- | --- |
| Recovery and first Desktop/CLI package | `ec7e9cf`, 2026-09-30; reconstructed application, installers and evidence verification |
| In-app reports and SDR interpretation | October commits, including `0a09dea` for embedded HTML and later spectrum/waterfall/report improvements; current details are in the matrix |
| Android USB crash resolution | [0.35.0rc2 record](docs/history/release-0.35.0rc2.md); native Qt deferred-cleanup failure fixed through QObject-owned slots, regression cycles and user-confirmed full phone-input diagnostic |
| Approved spatial/tools/data direction | October specifications and [field workstation direction](docs/planning/FIELD_WORKSTATION_DIRECTION.md); manual GPS distinction, multiple floors, searchable tooling, measured points before estimates |
| Terrain and structure workflow | [1.0 requirements](docs/planning/V1_FIELD_PLATFORM.md), [tower gates](docs/planning/TOWER_WORKFLOW_2026-11-18.md); later real-data local integration was synthetic-position, not a live field campaign |
| Mobile walks and richer Desktop workflow | `237db24` walk attachment; `2bb196a` evidence-backed Command Center (now Overview); `202b490` evidence/survey refinement; `5bab6a7` configuration/tool workflow |
| Command search and named field areas | `7c3899f` Ctrl+K/evidence workflows; `9ce54e1` saved areas/current Mobile capture support |
| Current main CI repair | `f4f1c68`, canonical Windows temp-path assertion plus documentation; product source unchanged |
| Claude candidate reviewed by Codex | Eight commits ending `643b313`; see [CLAUDE_REVIEW](docs/handoff/CLAUDE_REVIEW.md). Its AT-timeout finding was fixed in `1d0ca84` |
| Branch work since the review (Claude, `claude/sleepy-maxwell-cb546k`) | Calculator accuracy audit, deeper offline library (56 articles), GUI overhaul (section navigators, Tools browser), calculator charts, field capabilities (spectrum traces, nearby Wi-Fi, path trace, map exports), radar and instruments, wireless survey (band survey, passive Bluetooth), hardware breadth (SoapySDR, RTL-SDR, USB GPS, modem families, hardware catalog), proprietary licensing |
| Pre-1.0 review, 2026-12-25 | [Findings](docs/qualification/1.0-review-2026-12-25.md) in four waves: blockers B-1 to B-10, correctness I-1 to I-21, GUI G-1 to G-26, documentation and release R-1 to R-10, all fixed on the branch |

Older release notes, audits and the verification log are in [docs/history](docs/history/CHANGELOG.md).

## Verification, known issues and release risks

The source gate runs every test module in its own process; the newest handoff-log entry gives the current count (all pass, one Windows-only skip). CI builds and checks Windows and Ubuntu 24.04 on every push, and a `v<version>` tag also creates a **draft** release with `SHA256SUMS`; publishing it is the owner's step. Android: 317 tests in 90 suites when last run on 2026-12-20.

- **Not field-qualified.** No receiver, modem, Starlink terminal, GPS, radar or Bluetooth adapter has completed the [field acceptance protocol](docs/qualification/field-acceptance-protocol-1.0.md). A parsed fixture or CI job is not equipment qualification.
- **Data coverage.** The staged cell reference covers MCC 311 only until the owner stages MCC 310 and 312–316 (D-5). Community cell estimates, FCC structures and terrain packs have different coverage, age and uncertainty, and never establish a serving transmitter.
- **Distribution.** Windows builds are unsigned (personal use; Microsoft Artifact Signing once others install it). Setup has no licence page (D-1); the agreement waits for attorney review. Physical Linux desktop and Wayland use are not qualified.
- **Mobile.** The app has not yet been updated for the Desktop work of December (D-3). There is no Gradle wrapper or production signing.
- **Minor findings.** The 1.0 review lists minor and unverified items that remain open; they are not release blockers.

## Roadmap from this snapshot

| Priority | Next outcome | Acceptance evidence |
| --- | --- | --- |
| P0 | Veilbreaker Mobile update (D-3) | Android unit tests, a rebuilt APK, capture compatibility with Desktop |
| P0 | Version 1.0.0, tag, draft release, install on the owner's PC with history and offline data preserved | CI on the tag, verified hashes, `selftest`, data checksums before and after |
| P0 | Merge to main, then the consistency review | Clean merge, CI on main, review findings recorded |
| P0 | Field acceptance with the owner's equipment | Completed results sheets in `docs/qualification/results/` |
| P1 | Minor findings from the 1.0 review; router status for the owner's routers once their models are confirmed | Tests that fail first; read-only router access with per-session credentials |

## Active work and collision boundaries

| Owner / lane | State | Coordination |
| --- | --- | --- |
| Claude | 1.0 cycle on `claude/sleepy-maxwell-cb546k`; next is the Mobile update | Records each step in the coordination log |
| Codex | No active assignment recorded since 2026-12-21 | Declare base revision and owned files in the log before editing |
| Owner | Field equipment, OpenCellID staging, router models, licensing decisions | Decisions are recorded in PERMISSIONS and the log |

High-conflict files: `core.py`, `gui.py`, survey journal/UI/spatial modules, the tool registry, `MainActivity.kt`, capture contracts, version definitions and release scripts. One owner at a time.

## Decisions and permissions that remain shared

Follow [AGENTS](AGENTS.md), [the decision boundaries](docs/handoff/INSTRUCTIONS_AND_DECISIONS.md#decisions-neither-agent-independently-overrides) and [PERMISSIONS](PERMISSIONS.md). Neither agent independently changes the product stack, 1.0 criteria, navigation roles, evidence semantics, capture or storage contracts, provenance labels, USB boundaries, receive-only behaviour, provider or credential handling, or another agent's work. No force-push, branch deletion, credential publication, private modem access or silent network collection.

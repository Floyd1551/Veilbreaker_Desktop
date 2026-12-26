# Veilbreaker: verified project state

Snapshot: **2026-12-26 (UTC)**, branch `claude/sleepy-maxwell-cb546k`, after the 1.0 review's documentation and release wave. It describes this revision, not a live status. Regenerate it at the 1.0.0 commit. Start with [HANDOFF.md](HANDOFF.md); [FEATURE_MATRIX.md](FEATURE_MATRIX.md) has capability detail and [VALIDATION_AND_BUILD.md](docs/handoff/VALIDATION_AND_BUILD.md) the commands.

The previous snapshot (2026-12-20, `main` at `f4f1c68`, Codex handoff) is in Git history.

## Revision

| Item | State |
| --- | --- |
| Repository | `https://github.com/Floyd1551/Veilbreaker_Desktop`, private (owner decision D-4) |
| Development branch | `claude/sleepy-maxwell-cb546k`, 146 commits beyond the reviewed candidate `643b313`, not yet merged |
| `main` | `90a4e7a`, the Codex handoff documents. The branch is to be merged at 1.0.0 (D-4), followed by a consistency review |
| Release record | Each build's `build-manifest.json` now records the source commit and whether the checkout was clean |

Use `git log` for the exact head; this file is not updated on every commit.

## Versions

| Item | Version |
| --- | --- |
| Desktop and CLI source | **0.77.0rc1** in `pyproject.toml` and `src/veilbreaker/__init__.py`. It becomes 1.0.0 when the planned cycle is complete (owner decision), not before |
| Veilbreaker Mobile source | **0.8.39-dev**, version code 48, application ID `com.veilbreaker.companion`. Updating Mobile for the Desktop work is assigned (D-3) and not yet done |
| Owner's installed Desktop | Installed from CI builds of this branch over earlier builds, keeping history and offline data. The handoff log records each install and its commit |

## Repository structure

```text
AGENTS.md / CLAUDE.md          shared agent instructions / Claude entry pointer
HANDOFF.md                     engineering entry point and work boundaries
PROJECT_STATE.md               this snapshot
FEATURE_MATRIX.md              implementation and qualification inventory
PERMISSIONS.md                 authorization evidence and scope
LICENSE                        Veilbreaker's own terms (proprietary, Jesse C. Floyd)
src/veilbreaker/               Python CLI, Qt UI, engine, storage, maps, tools
android-companion/             native Kotlin Veilbreaker Mobile and USB companion
tests/                         Python unittest modules and fixtures
examples/                      synthetic metrics and import contracts
docs/                          user guides (shipped list: USER_DOCS in tools/build_release.py)
  qualification/               field acceptance protocol, results, readiness, 1.0 review
  history/                     changelog, old release notes, audits, verification log
  handoff/                     architecture, decisions, environment, validation
  planning/AGENT_HANDOFF.md    chronological coordination log (newest first)
  superpowers/{specs,plans}/   dated designs and implementation plans
tools/                         release, smoke, dataset, licence and installer tools
installer/                     Inno Setup script and Linux install/uninstall scripts
requirements/                  full dependency locks per OS, used by CI and setup.ps1
.github/workflows/             Windows/Linux release CI (draft release on v* tags), Android CI
```

Ignored local folders: `.venv`, `venv`, `build`, `dist`, `test-artifacts`, `map-packs`, `offline-input`, Android Gradle caches, IDE folders and `.claude/settings.local.json`.

## Capability summary

- Explainable diagnostics: findings, ranked hypotheses with a heuristic score out of 100 (not a probability), supporting and contradicting evidence, next tests, baselines and confirmed cases.
- Collectors: host, Wi-Fi (including a nearby-network scan), ping/DNS/path MTU and path trace, iperf3, read-only serial modems (generic 3GPP plus Sierra, Quectel, SIMCom, Telit, Fibocom, Cinterion, u-blox and others), Starlink, gpsd and USB NMEA GPS, Android saved and live USB input.
- Spectrum: receive-only HackRF, SoapySDR (`soapy_power`, for example a USRP B210) and RTL-SDR (`rtl_power`); spectrum and waterfall views, band survey of common bands, passive Bluetooth LE listening.
- Radar and instruments: up to four HLK-LD2450 / HLK-LD6004 radar modules or JSON-lines instruments, read only, recorded into integrity-checked captures.
- Evidence: integrity-manifested ZIP bundles, a recorded manifest hash per run, verification, recovery of interrupted captures, Trash with dependency checks.
- Surveys: up to 20 tests per survey, templates, geographic and floor-plan placement, measured-value colouring, observations and photos, Mobile walk attachment, comparison of visits, map exports (KML, CSV, GeoJSON).
- Maps and references: offline PMTiles, OpenCellID estimated cells, FCC structures, regional terrain packs, terrain line of sight and Fresnel checks, named saved field areas.
- Tools: **31 calculators, 3 inspectors, 1 planner and 56 articles** (91 search records, from `build_registry()` on 2026-12-26), with charts, presets and the FSPL-to-link-budget handoff.

These are implemented code paths. They are not physical qualification; see below.

## Verification

| Check | Result |
| --- | --- |
| Source gate (`run_source_tests`, one process per module) | See the newest entry in the [handoff log](docs/planning/AGENT_HANDOFF.md) for the current count; every module passes with one Windows-only skip |
| CI, Windows and Ubuntu 24.04 | Source tests, frozen CLI and GUI, map and terrain smokes, installer and `.deb` lifecycle. Run IDs are in the handoff log |
| Android | Last recorded on 2026-12-20: 317 tests in 90 suites. Mobile source has not changed since |

**Not field-qualified yet.** No receiver, modem, Starlink terminal, GPS, radar or Bluetooth adapter has completed the [field acceptance protocol](docs/qualification/field-acceptance-protocol-1.0.md). Historical physical evidence: a September HackRF receive sweep, Windows host collection and a user-confirmed Android USB diagnostic after the 0.35.0rc2 fix. Passing tests are not hardware validation.

## Open items toward 1.0.0

1. Field acceptance with the owner's equipment, listed in [OWNER_HARDWARE.md](docs/planning/OWNER_HARDWARE.md). See the [readiness tracker](docs/qualification/1.0-readiness-2026-12-23.md).
2. Veilbreaker Mobile update to match the Desktop work (D-3).
3. Version 1.0.0, then a tagged build, install on the owner's PC with data preserved, merge to main and the consistency review.
4. Owner items: OpenCellID exports for MCC 310 and 312–316 (D-5; without them AT&T and T-Mobile cells show "not found"), the FreeXL/SpatiaLite licence option, attorney review of the licence agreement before release to others, and code signing when others install it.

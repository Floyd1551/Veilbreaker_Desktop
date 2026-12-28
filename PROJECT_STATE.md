# Veilbreaker: verified project state

Snapshot: **2026-12-28 (UTC)**, Desktop 1.1.0 and Mobile 1.0.0 (not yet tagged). It describes this revision, not a live status. [FEATURE_MATRIX.md](FEATURE_MATRIX.md) has capability detail.

## Revision

| Item | State |
| --- | --- |
| Repository | `https://github.com/Floyd1551/Veilbreaker_Desktop`, private |
| `main` | Desktop 1.1.0 and Mobile 1.0.0, untagged; the last tag is `v1.0.0` |
| Release record | Each build's `build-manifest.json` records the source commit and whether the checkout was clean |

Use `git log` for the exact head; this file is not updated on every commit.

## Versions

| Item | Version |
| --- | --- |
| Desktop and CLI source | **1.1.0** in `pyproject.toml` and `src/veilbreaker/__init__.py`; 1.0.0 is tag `v1.0.0` |
| Veilbreaker Mobile source | **1.0.0**, version code 100, application ID `com.veilbreaker.companion`: Home, Analyze, Survey, Tools and Projects, project bundles, release signing from a key kept off the repository |
| Installed Desktop on the development PC | **1.0.0**, built from `e5944e0` with the map, MCC 310–314 cell reference and FCC snapshot, installed over 0.77.0rc1 on 2026-12-27 with history and offline data kept |

## Repository structure

```text
PROJECT_STATE.md               this snapshot
FEATURE_MATRIX.md              implementation and qualification inventory
LICENSE                        Veilbreaker's own terms (proprietary, Jesse C. Floyd)
src/veilbreaker/               Python CLI, Qt UI, engine, storage, maps, tools
android-companion/             native Kotlin Veilbreaker Mobile and USB companion
tests/                         Python unittest modules and fixtures
examples/                      synthetic metrics and import contracts
docs/                          user guides (shipped list: USER_DOCS in tools/build_release.py)
  qualification/               field acceptance protocol, results, readiness, 1.0 review
  planning/                    product direction, feature inventories, hardware on hand
  history/                     changelog, old release notes, audits, verification log
tools/                         release, smoke, dataset, licence and installer tools
installer/                     Inno Setup script and Linux install/uninstall scripts
requirements/                  full dependency locks per OS, used by CI and setup.ps1
.github/workflows/             Windows/Linux release CI (draft release on v* tags), Android CI
```

Ignored local folders: `.venv`, `venv`, `build`, `dist`, `test-artifacts`, `map-packs`, `offline-input`, Android Gradle caches and IDE folders.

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
| Source gate (`run_source_tests`, one process per module) | 2026-12-27: 1,670 tests in 192 modules, all passing, one Windows-only skip |
| CI, Windows and Ubuntu 24.04 | Source tests, frozen CLI and GUI, map and terrain smokes, installer and `.deb` lifecycle, on every push and on the `v1.0.0` tag |
| Android | 2026-12-26, 0.8.40-dev: 330 tests in 93 suites, 0 failures, debug APK built locally and in CI |

**Not field-qualified yet.** No receiver, modem, Starlink terminal, GPS, radar or Bluetooth adapter has completed the [field acceptance protocol](docs/qualification/field-acceptance-protocol-1.0.md). Historical physical evidence: a September HackRF receive sweep, Windows host collection and a user-confirmed Android USB diagnostic after the 0.35.0rc2 fix. Passing tests are not hardware validation.

## Open items

1. Field acceptance with the equipment on hand, listed in [OWNER_HARDWARE.md](docs/planning/OWNER_HARDWARE.md). See the [readiness tracker](docs/qualification/1.0-readiness-2026-12-23.md).
2. Publish the `v1.0.0` GitHub release.
3. Attorney review of the licence agreement before release to others, and code signing when others install it.

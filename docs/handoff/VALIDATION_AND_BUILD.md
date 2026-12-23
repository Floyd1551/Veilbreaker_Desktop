# Validation, execution and release procedures

Audited December 20, 2026, in America/Chicago. This document records repository code and local verification, with remote CI evidence identified separately. The handoff assignment changes documentation only. It does not rebuild an installer, install applications or qualify physical hardware.

## Source snapshots used in this audit

| Snapshot | Meaning | Verification |
| --- | --- | --- |
| `9ce54e16cfed3dd9704f284e7947d674b5886929` | Desktop `0.77.0rc1`, the local baseline when the audit began | Full isolated Python suite, fresh Android compilation/unit tests, source CLI self-test |
| `f4f1c68a759d44b13da1c9fc0478a7cf79b739e7` | Current checked-out `main` after its fast-forward during this audit | Production source and Android files are identical to the baseline. Its changed `test_map_ui.py` passed separately. The other changes are README and the existing agent-assessment document. |
| `643b31315a3ca93514fd02b46e0559269cbe5b23` | Claude's unmerged review snapshot | **831 tests across 135 isolated modules passed** against its exported source, with no reported failures or skips. Review finding below remains actionable. |

Use [PROJECT_STATE.md](../../PROJECT_STATE.md) for the shared branch and uncommitted-work snapshot. A passing result at one of these commits is not a claim that subsequently edited code passed.

## Verification performed for the handoff

| Check | Result | Evidence |
| --- | --- | --- |
| Baseline Python source suite | **794 tests across 129 isolated modules passed**, no reported failures or skips | `test-artifacts/handoff-source-tests-2026-12-20.log`, completion marker `HANDOFF_SOURCE_MODULES_PASSED 129` |
| Updated-main map test module | **26 tests passed** at `f4f1c68` | `test-artifacts/handoff-main-f4f1c68-map-tests.log` |
| Android source compilation and unit tests | **317 tests across 90 suites**, zero failures/errors/skips. Forced execution succeeded, with 24 Gradle tasks executed. | `test-artifacts/handoff-android-unit-tests-2026-12-20.log`; XML under `android-companion/app/build/test-results/testDebugUnitTest/` |
| Editable source CLI version and self-test | `0.77.0rc1`, `SELFTEST PASS` | `.venv/Scripts/veilbreaker.exe --version` and `selftest`, run during this audit |
| Existing frozen CLI version and self-test | `0.77.0rc1`, `SELFTEST PASS` | `dist/Veilbreaker/veilbreaker.exe --version` and `selftest`, run during this audit |
| Existing 0.77 installer and portable archive | Both recomputed SHA-256 values match their sidecars | Artifact inventory below |

The Android command used `--rerun-tasks`. An earlier successful invocation reported all tasks up to date, which was insufficient to describe the tests as freshly executed. The forced invocation compiled Kotlin and generated Java and executed the unit-test task. Compiler warnings remain, including deprecated system-bar setters and nullable Java `File` access in existing tests.

Ignored logs and generated test reports exist on this development machine. They are not committed source assets. The committed document retains the summarized results so another machine can reproduce the commands.

### Existing release evidence

`dist/Veilbreaker/build-manifest.json` identifies Desktop `0.77.0rc1`, Python `3.13.15`, `passed: true`, `tests_skipped: false`, and 129 source test modules. Its checks comprise source tests, frozen CLI self-test, Unicode analysis worker, seven GUI pages, offline-map rendering and selection, terrain raster projection/profile, and real CONUS map rendering. The historical local build log is `test-artifacts/desktop-077-final-release.log`.

Existing smoke reports identify version `0.77.0rc1` for both GUI entry points and passing packaged map/terrain checks. The map reports record local pack reads, point selection, metric coloring, antimeridian handling, blocked external requests and URL allowlisting. These are previously generated release artifacts. They were inspected, rather than regenerated, during the docs-only handoff.

The latest local installer lifecycle report found is `test-artifacts/installer-report.json`, dated October 26 and naming `VeilbreakerValidation-0.45.0rc1-Setup-x64.exe`. It records an isolated-identity install, shortcuts, CLI/GUI checks, reinstall and data-preserving uninstall. **It is not a local 0.77 installer lifecycle result.**

A later historical [tower-workflow record](../planning/TOWER_WORKFLOW_2026-11-18.md#windows-installer-check) also records a successful November 19 isolated-identity lifecycle for 0.69.0rc1, after an initial overly deep destination hit a Windows path-length limit. Its dated prose is separate evidence from the older JSON report still present locally. Neither replaces final 0.77 clean-machine qualification.

The handoff's parent audit separately queried GitHub and found the `Build and verify desktop releases` workflow completed successfully for main `f4f1c68`, including runs [50730687535](https://github.com/Floyd1551/Veilbreaker_Desktop/actions/runs/50730687535) and [50729132526](https://github.com/Floyd1551/Veilbreaker_Desktop/actions/runs/50729132526). The workflow definition runs Windows and Ubuntu 24.04 builds. Remote CI is separate evidence from local verification and physical-device qualification.

## Test framework and commands

The release gate uses Python's standard-library `unittest`, not pytest as its primary runner. `tools/build_release.py::run_source_tests()` discovers each importable `test*.py` module and starts it in a fresh interpreter, with a 180-second per-module timeout. It fails for an empty module, a failed result, duplicate test filenames, or a changed test-module inventory. New release tests must therefore be discoverable by `unittest`.

Qt state can leak between suites in a single interpreter. The isolated runner is the preferred full-suite command, even though the README also lists ordinary discovery. On Windows, from the repository root:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -c "import sys; from pathlib import Path; sys.path.insert(0,'tools'); from build_release import run_source_tests; run_source_tests(Path('tests').resolve())"
```

Focused examples:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_gui_enhancements.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_survey_workspace_ui.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_field_area_ui.py -v
.\.venv\Scripts\veilbreaker.exe selftest
```

Use discovery for an existing module whose imports expect `tests` on `sys.path`. For example, running `python -m unittest tests.test_regional_packs_ui` differs from discovery and can fail its existing `from test_cell_reference import ...` import. This is an invocation issue; the isolated release runner passes.

The root suite covers collectors/parsers, reasoning, validation, evidence integrity, cancellation/recovery, SQLite history, surveys/templates/lifecycle/export, phone imports/USB contracts, maps, floor plans, terrain and cell references, tooling calculations, presets, UI sizing/navigation, and named field-area persistence. Unit tests using fake ports, sockets or command results do not qualify a physical device.

### Android tests

The Android project has **no Gradle wrapper**. Its checked-in tool versions are Java 17, Gradle 8.9, Android Gradle Plugin 8.7.3, Kotlin 2.0.21, compile/target SDK 35 and build-tools 35.0.0. It supports Android API 29 and later. JVM tests use JUnit 4.13.2 and `org.json` 20240303. Source and test configuration are in `android-companion/app/build.gradle.kts` and `.github/workflows/android.yml`.

With the tools installed:

```powershell
gradle -p android-companion testDebugUnitTest --no-daemon
```

The current Windows host has a custom cached toolchain, not one reliably available on PATH. The following command was used for the fresh handoff run:

```powershell
$toolchainRoot = Join-Path $env:USERPROFILE '.cache/veilbreaker-android-build'
$env:JAVA_HOME = Join-Path $toolchainRoot 'jdk-17.0.16+8'
$env:ANDROID_HOME = Join-Path $toolchainRoot 'sdk'
$env:ANDROID_SDK_ROOT = $env:ANDROID_HOME
& "$toolchainRoot/gradle-8.9/bin/gradle.bat" -p android-companion testDebugUnitTest --offline --no-daemon --rerun-tasks
```

The cache path is a local convenience, not a portable project requirement. `--offline` requires previously cached dependencies. No APK was assembled or installed during this audit.

## Development setup and normal execution

The project requires Python 3.11 or later. `pyproject.toml` defines the runtime dependency `pyserial==3.5`, optional Desktop Qt `PySide6==6.11.2`, optional terrain `rasterio==1.4.4` and `pyproj==3.7.2`, and optional builder `PyInstaller==6.22.0`.

For a new Windows checkout:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build-windows.txt
.\.venv\Scripts\python.exe -m pip install -e '.[desktop,build,terrain]'
.\run.ps1
```

`setup.ps1` installed `.[desktop,build]` only until 2026-12-22; it and the README now install `.[desktop,build,terrain]`, matching CI (`test_documented_setup_installs_the_extras_ci_builds_with`). A full frozen build uses `Veilbreaker.spec`, which unconditionally collects rasterio, so an older setup needs the terrain extra installed before reproducing a release. `requirements-build-windows.txt` pins the recorded Qt/PyInstaller-related environment but does not contain the complete terrain/transitive dependency set. The artifact manifest records the actual installed package versions.

For CLI-only work, `pip install -e .` is sufficient. Normal source entry points are `veilbreaker` → `veilbreaker.cli:main` and `veilbreaker-desktop` → `veilbreaker.gui:main`. `run.ps1` launches the editable Desktop executable. The source CLI supports `--version`, `--help`, `init`, `run`, `analyze`, `history`, `compare`, `verify`, `recover`, modem/Starlink/SDR commands, surveys and other documented engineering operations. Put global `--config PATH` before the subcommand.

Offline source examples:

```powershell
.\.venv\Scripts\veilbreaker.exe --version
.\.venv\Scripts\veilbreaker.exe selftest
.\.venv\Scripts\veilbreaker.exe analyze examples/cellular-degraded.json --json
```

`analyze` writes a new saved run and evidence using configured application storage. Hardware collection, readiness commands and active network tests have their own side effects and prerequisites. Use isolated data directories for automated checks.

### Source, package metadata and installed application are different observations

During this audit:

- `src/veilbreaker/__init__.py`, `pyproject.toml`, editable CLI and frozen CLI all report `0.77.0rc1`.
- The ordinary per-user installed CLI at `%LOCALAPPDATA%/Programs/Veilbreaker/veilbreaker.exe` reports **`0.68.0rc1`**. Running the Start menu copy is not evidence that current source was installed.
- The editable Python distribution metadata reports `veilbreaker-desktop 0.20.0rc1`, while the existing 0.77 build manifest recorded distribution metadata `0.10.0rc1`. Those are stale installed-package metadata values, not the application's `__version__`. Refresh the editable install when reproducing an environment; retain original manifests as historical provenance.
- Current local environment includes NumPy 2.5.4, PySide6 6.11.2, pyserial 3.5, rasterio 1.4.4, pyproj 3.7.2 and PyInstaller 6.22.0.

Application data defaults to `%LOCALAPPDATA%/Veilbreaker` on Windows and `${XDG_DATA_HOME:-~/.local/share}/veilbreaker` on Linux. `VEILBREAKER_DATA_DIR` and explicit configuration can override this. Existing legacy `~/.veilbreaker` storage can be reused. Installation directories, development source, source dependencies and user evidence are separate locations. See [README](../../README.md) and [PROJECT_STATE](../../PROJECT_STATE.md).

## Windows release and installer

Run builds on their target OS. A Windows release is not a Linux binary.

```powershell
.\build-release.ps1
.\build-installer.ps1 -SkipBuild
```

Or run `build-installer.ps1` alone to perform both. `build-release.ps1` uses `.venv/Scripts/python.exe`. The installer's `-Python` parameter is useful with `-SkipBuild`, as in CI, but does not change the interpreter hardcoded by `build-release.ps1`.

The full process runs the isolated source gate, regenerates the icon, runs PyInstaller, builds the console `veilbreaker.exe` and GUI `VeilbreakerDesktop.exe` sharing `_internal`, runs frozen self-tests/worker/GUI/map/terrain checks, collects third-party licenses, copies documentation, optionally prepares the staged offline data, writes a manifest and creates the portable archive and SHA-256 sidecar. Use the platform display environment in `.github/workflows/build.yml` for rendered map checks; the offscreen source-test command is not a substitute for those checks.

Inno Setup 6 is required for `build-installer.ps1`. It installs per user to `%LOCALAPPDATA%/Programs/Veilbreaker`, registers an uninstaller, adds a Start menu shortcut and optionally a Desktop shortcut. The current installer is unsigned, does not change PATH and preserves application data on uninstall. Keep the portable archive's whole folder together.

The installer script requires a matching verified manifest. `--skip-tests` in the Python builder and `-AllowUntested` in the installer are existing bypasses, not evidence that a release passed. Do not describe artifacts produced through those paths as verified.

For installer lifecycle validation on a developer machine:

```powershell
.\tools\test-installer.ps1 -IsolatedIdentity
```

The isolated switch compiles the same payload with a unique validation AppId and shortcut names. The script checks install, CLI and GUI launch, reinstall, configuration preservation and uninstall, and refuses conflicting existing registrations/paths. It has system-side effects and takes time. This handoff did not execute it.

## Optional offline deployment inputs

`tools/build_release.py` detects the following ignored, locally staged files:

- `map-packs/CONUS-overview-20261019.pmtiles` and its JSON sidecar.
- `offline-input/<MCC>.csv` (or `.csv.gz`) and `<MCC>.json` for each OpenCellID country export; several are merged (see `docs/offline-deployment-data.md`).
- Optional `offline-input/fcc-r_tower-20261025.zip` and its checksum/date JSON sidecar.

When required inputs are present, `tools/prepare_offline_data.py` prepares the release's `offline-data` directory, including a verified local reference database and optional regional structure packs. `VEILBREAKER_OFFLINE_DATA_REQUIRED=1` makes missing required staging inputs fail the build. Do not commit downloaded datasets, dependency environments, test captures or generated installers.

The current manifest records a CONUS overview built October 19, 2026, 145,127 supported cell-reference rows (126,717 LTE and 18,410 NR, MCC 311), 2,896 unsupported source records, and 51 derived structure packs. The OpenCellID export date is unknown; its metadata records the local file-modified date and attribution. Source bounds and record counts do not establish complete service coverage, serving-tower identity or nationwide detailed terrain.

## Linux release and installation

The CI workflow targets Ubuntu 24.04 x64 with Python 3.13 and uses Xvfb/X11 plus software-rendering flags for map checks. Its Linux Qt dependencies are listed directly in `.github/workflows/build.yml`. Build natively:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[desktop,build,terrain]'
xvfb-run -a -s '-screen 0 1280x1024x24' .venv/bin/python tools/build_release.py
```

Follow the workflow's `QT_QPA_PLATFORM=xcb`, `LIBGL_ALWAYS_SOFTWARE=1` and `QTWEBENGINE_CHROMIUM_FLAGS=--ignore-gpu-blocklist` environment when reproducing its headless rendered checks. An interactive installation needs a supported graphics/windowing environment.

The Linux builder creates a native `.tar.gz`. With `dpkg-deb` and a supported architecture, it also creates a `.deb`. `tools/build_linux.py` declares `libc6 >= 2.39` and the listed Qt/XCB dependencies, with amd64/aarch64 architecture mappings. Older glibc distributions and other architectures need their own native build and validation.

Per-user archive installation and removal:

```sh
sh Veilbreaker/installer/install-linux.sh
sh "${XDG_DATA_HOME:-$HOME/.local/share}/veilbreaker-app/installer/uninstall-linux.sh"
```

The installer copies the application to `veilbreaker-app`, adds links under `~/.local/bin`, and creates a desktop entry. It refuses unrelated existing command links. The build tests this lifecycle in a temporary home using `tools/test_linux_install.py`. CI additionally installs the `.deb`, runs CLI self-test and removes the package. Current physical Linux hardware, Wayland and clean-machine qualifications remain separate work.

## Android packaging and Desktop interoperability

```powershell
gradle -p android-companion testDebugUnitTest assembleDebug --no-daemon
```

Outputs are under `android-companion/app/build/outputs/apk/debug/`; reports and contract fixtures are also listed in `.github/workflows/android.yml`. Android source assets reference `../../src/veilbreaker/assets/cellular`, so preserve the repository layout. Android's application ID remains `com.veilbreaker.companion`, with `versionCode 48` and `versionName 0.8.39-dev`. Stable release signing and a Gradle wrapper remain unavailable in this checkout.

Desktop's importer is tested against Android-generated snapshot/session fixtures. Source now emits `BuildConfig.VERSION_NAME`. The existing distributed 0.8.39 APK predates that change and emits `0.8.30-dev` in its capture envelope. Desktop explicitly accepts the audited timing versions 0.8.25-dev, 0.8.30-dev and 0.8.39-dev while retaining timestamp/identity/quality checks. Do not expand the allowlist merely to silence an import error.

ADB/platform-tools, USB drivers and external receiver utilities are not part of the APK or Desktop installer. Device installation or replacement requires the normal authorized device workflow. This audit compiled/tests source and inspected existing APK metadata without installing it or collecting sensor data.

## Current artifact inventory

Checksums below were recomputed during this audit and matched sidecars where present.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `dist/Veilbreaker-0.77.0rc1-Setup-x64.exe` | 588,724,616 | `8e8fa466fa8753e790065856b66d923fd3133a92c57b78a39685a3e74a5d34b0` |
| `dist/Veilbreaker-0.77.0rc1-windows-amd64.zip` | 686,668,772 | `b3f86664f43c3b25377b463cd2d9d41baeb097373640a9137820ba6bb0bb7936` |
| `android-companion/app/build/outputs/apk/debug/app-debug.apk` | 3,833,188 | `33e806809e42716ad7a45d6c683f55a2f0a5edbe34a0de2f69bde60b285665c6` |

The downloaded complete-project ZIP, `Veilbreaker-Complete-0.76.0rc1-2026-12-20.zip`, is an older snapshot. Its internal manifest identifies Desktop 0.76, Mobile 0.8.39 and Git revision `7c3899fefd3227cfa8dfed4ae809c1e9d9eb9c1a`; it has 1,546 payload records and is 1,742,800,049 bytes. The current repository and 0.77 artifacts supersede that ZIP for ongoing development. No archive was rebuilt for this handoff.

## Claude snapshot review

Claude's snapshot was exported from Git to `test-artifacts/handoff-claude-643b313`, leaving active production files unchanged. The isolated test invocation explicitly sets `PYTHONPATH` to that export's `src` and imports its own `tools/build_release.py`. This prevents the editable package from accidentally testing main instead. The log is `test-artifacts/handoff-claude-643b313-source-tests.log`.

The parent audit separately verified successful remote `Build and verify desktop releases` run [50734232356](https://github.com/Floyd1551/Veilbreaker_Desktop/actions/runs/50734232356) at Claude's commit. This branch remains unmerged and is not part of the 0.77 local installer above.

A targeted synthetic reproduction found an internal contradiction in Claude's AT timeout changes. Its fake serial port returns `+CSQ: 15,99` without final `OK`. `CellularModemCollector.collect()` still returns `csq_rssi_code=15` and `rssi=-83`, while its added note says the command timed out and its fields remain unknown. The relevant changes are in `1bd40e9`/`src/veilbreaker/core.py`. Passing regression tests do not resolve that behavior decision. Review whether partial responses should remain usable with an accurate note or be discarded, then make the behavior and test expectations agree before integrating the change. The handoff does not change that code.

The complete isolated Claude run passed **831 tests across 135 modules**, with zero reported failures or skips, and exited with `HANDOFF_CLAUDE_SOURCE_MODULES_PASSED 135`. Its six added modules cover collector failure cases, GUI text, modem-matrix declarations, report rendering, UTF-8 repository text and workspace-name navigation. The run used synthetic hardware fixtures and did not qualify physical devices. Its full-suite success coexists with the targeted AT note/data contradiction above.

## Handoff document verification

The final documentation check decoded the 14 handoff/index/directive documents as UTF-8, resolved 576 local Markdown links with no missing targets, and checked their local heading anchors. It also verified that the preserved Mobile directive's wording matches the original attachment after line-ending/BOM normalization. The original attachment SHA-256 is `624f0fca24785f103d4b34d2e9dafe1aa4e4d883c31dd2792767bd81ac5b2dd0`.

The same check independently totaled the retained Python logs (794/129 and 831/135) and Android XML reports (317/90, zero failures/errors/skips). Git scope review found documentation-only changes plus the untouched, pre-existing progress-checklist edit. No completion claim here implies that all older repository Markdown is UTF-8 or that old status prose has been rewritten.

# Veilbreaker Desktop + CLI

An explainable field diagnostic workstation for Windows and Linux. It covers network, cellular, Wi-Fi, RF, satellite and infrastructure work: it collects evidence, ranks possible causes, explains them, and keeps the raw data that supports them. Current version: **0.77.0rc1**, the release candidate for 1.0.

Veilbreaker keeps track of where each value comes from: measured, calculated, estimated, inferred, entered by the operator, or unknown. Missing values stay unknown and are never shown as zero. Hypothesis scores rank evidence; they are not probabilities. Every hardware path is receive-only or read-only, and no active test runs unless you ask for it.

## The seven workspaces

- **Overview**: the latest saved values, recent evidence, and Quick access shortcuts. Quick access only opens a page; it never starts a check.
- **Investigate**: choose a site and scenario, then the collectors to run: ping and DNS, path MTU and path trace, guided follow-up, cellular modem, Starlink, spectrum receiver, band survey, nearby Bluetooth, radar and instruments, throughput, and Android phone input. Results open in a section list (Assessment, Measurements, Radio and location) showing the summary, ranked hypotheses, supporting and contradicting evidence, findings, next tests, metrics and collector notes.
- **Evidence**: reopen and compare saved runs, verify evidence ZIPs, recover interrupted captures, read reports in the app, and move runs to Trash, with dependency checks.
- **Surveys**: up to 20 diagnostics per survey, with templates, map or floor-plan placement, measured-value colouring, observations, photos, Mobile walk sessions, comparison of repeat visits, reports, and KML/CSV/GeoJSON exports.
- **Configuration**: one section list for all equipment: Network, Cellular, Starlink, Spectrum receivers, GPS and Instruments share one save bar. Field readiness has readiness checks, offline data packs and the Hardware catalog.
- **Tools**: 31 calculators, 3 inspectors, a Wi-Fi channel planner and 56 reference articles, all offline. Open several in tabs and save input presets. Results are labelled as calculated, never as measured.
- **Settings**: where the configuration file and data folder are, plus the advanced JSON configuration.

Press **Ctrl+K** to jump to a workspace, setting, calculator or article. Alt+1 to Alt+7 open the workspaces in order. Ctrl+F searches the current page: metrics on Investigate, runs on Evidence, sessions on Surveys, tools on Tools; on other pages it opens Search Veilbreaker. **Help** lists the shortcuts and opens the user guide, the third-party notices and the data folder.

The [field workflows](docs/field-workflows.md) guide walks through a whole job. Hardware support is described in [hardware and tool support](docs/hardware-support.md), [spectrum receivers](docs/receivers.md), [GPS sources](docs/gps.md), [radar and instruments](docs/radar-and-instruments.md) and the [wireless survey](docs/wireless-survey.md). Offline data is covered in [offline maps](docs/offline-maps.md), [cell references and terrain](docs/cell-references-and-terrain.md), [regional data packs](docs/regional-data-packs.md), [field areas](docs/field-areas.md) and [offline deployment data](docs/offline-deployment-data.md). For the Android app, see [Veilbreaker Mobile](docs/android-companion-install.md).

## Install on Windows

1. Run `Veilbreaker-0.77.0rc1-Setup-x64.exe`. It installs for your account only, in `%LOCALAPPDATA%\Programs\Veilbreaker`, and does not need administrator rights or Python.
2. The installer is not code-signed, so Windows 11 SmartScreen may show "Windows protected your PC". Check that the file's SHA-256 matches the published `.sha256` file, then choose **More info** and **Run anyway**.
3. Setup adds a Start menu shortcut and, if you choose, a desktop shortcut. It does not change your PATH. The CLI is `%LOCALAPPDATA%\Programs\Veilbreaker\veilbreaker.exe`.

To uninstall, open **Settings › Apps › Installed apps**, find Veilbreaker, and choose **Uninstall**. Your history, evidence and offline data stay in the data folder (see below).

To run without installing, use the portable ZIP: it holds `VeilbreakerDesktop.exe`, the `veilbreaker.exe` CLI and their shared `_internal` folder. Keep the whole folder together.

## Install on Linux

Builds target Ubuntu 24.04 x64. Other distributions, older glibc versions and ARM need their own native build.

- **Debian package (system-wide):** run `sudo apt install ./Veilbreaker-0.77.0rc1-amd64.deb`, then start Veilbreaker from the applications menu or with `veilbreaker-desktop`. To remove it, run `sudo apt remove veilbreaker-desktop`.
- **Per-user archive:** extract `Veilbreaker-0.77.0rc1-linux-x86_64.tar.gz` and run `sh Veilbreaker/installer/install-linux.sh`. To remove it, run `sh "${XDG_DATA_HOME:-$HOME/.local/share}/veilbreaker-app/installer/uninstall-linux.sh"`.

Neither uninstall deletes your diagnostic data. The desktop needs X11 or Wayland and the system Qt graphics libraries; `ip`, `ping` and optionally `iw` supply network measurements.

## First run

On **Overview**, choose **Explore demo** to look around with synthetic evidence, or **Import metrics…** to analyse a saved JSON snapshot without collecting anything. Set up equipment in **Configuration**, then start a run from **Investigate**. Long operations run in a separate process and can be cancelled. A cancelled run keeps its partial files and is never marked successful.

## Data, privacy and upgrades

Data is stored in `%LOCALAPPDATA%\Veilbreaker` on Windows and `${XDG_DATA_HOME:-~/.local/share}/veilbreaker` on Linux. An existing `~/.veilbreaker` folder is reused, `VEILBREAKER_DATA_DIR` overrides the location, and a `data_dir` set in the configuration decides where the database and evidence go.

Configuration, history, cases, surveys, evidence and offline data packs are kept apart from the application. Installing a new version over an old one keeps them, and uninstalling never deletes them. Close the app and back up the data folder before an upgrade. The configuration schema is still version 1.

Evidence files are plain text and can contain network identifiers, locations and adapter output, so check a bundle before sharing it. GPS is read when gpsd answers or a GPS serial port is set (`gps.source` `auto`); set `gps.source` to `off` to stop it. Modem IMEI and the Starlink terminal ID are read only when `cellular.collect_device_identifiers` or `starlink.collect_device_identifiers` is true. Online lookups happen only when you ask for them.

## Command line

```sh
veilbreaker --help
veilbreaker init
veilbreaker doctor
veilbreaker selftest
veilbreaker run --active --guided --site branch-01
veilbreaker analyze examples/cellular-degraded.json --json
veilbreaker history
veilbreaker compare BEFORE_RUN_ID AFTER_RUN_ID
veilbreaker verify path/to/evidence.zip
veilbreaker modem list --json
veilbreaker modem status --port COM5 --driver auto
veilbreaker starlink status --json
veilbreaker sdr info
veilbreaker sdr sweep --range wifi:2400:2500 --json
```

On Linux, use a serial device such as `/dev/ttyUSB2` in place of `COM5`. Other commands: `survey`, `recover`, `platform-info`, `baseline`, `case add/list`, `test pmtu/path`, `modem drivers/probe` and `starlink doctor`. Put the global `--config PATH` option before the command.

## Development

Requires Python 3.11 or later; builds use Python 3.13. Source is in `src/veilbreaker`, tests in `tests`, sample inputs in `examples`, build tools in `tools`, installer scripts in `installer`, and the Android app in `android-companion`. Agents working on the project start with [HANDOFF.md](HANDOFF.md) and [AGENTS.md](AGENTS.md); [PROJECT_STATE.md](PROJECT_STATE.md) and [FEATURE_MATRIX.md](FEATURE_MATRIX.md) describe the current state.

Windows:

```powershell
.\setup.ps1
.\run.ps1
.\.venv\Scripts\veilbreaker.exe selftest
```

Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[desktop,build,terrain,bluetooth]' -c requirements/lock-linux.txt
.venv/bin/veilbreaker-desktop
.venv/bin/veilbreaker selftest
```

`requirements/lock-windows.txt` and `requirements/lock-linux.txt` pin every dependency used by CI and `setup.ps1`; each file names the command that regenerates it. Use `pip install -e .` for the CLI alone. `build`, `dist`, `test-artifacts`, `.venv`, `map-packs` and `offline-input` stay local and are not committed, and neither are configuration, databases or captured evidence.

## Build and verify

```sh
python tools/build_release.py
```

Build on each target OS. The build checks that `pyproject.toml` and the package agree on the version. It runs every test module in its own process, builds both executables with Windows version information, exercises the frozen CLI and offline analysis, captures all seven workspaces, bundles the user guides, licence texts and any staged offline data, and writes an archive with a checksum. The build manifest records the source commit, whether the checkout was clean, the runtime, and the installed packages.

On Windows, `build-installer.ps1` adds the Inno Setup 6 installer, and `tools/test-installer.ps1` checks install, reinstall and uninstall in an isolated folder. On Linux, the build also makes the `.deb` when `dpkg-deb` is available and tests the per-user install in a temporary home.

GitHub Actions builds and checks Windows and Ubuntu 24.04 on every push. Pushing a `v<version>` tag also creates a **draft** GitHub release with the installers, archives and `SHA256SUMS`; the tag must match the package version. A draft is published only by the owner.

## Qualification limits

Passing tests and CI runs are not hardware validation. No receiver, modem, Starlink terminal, GPS receiver, radar module or Bluetooth adapter has yet completed the [field acceptance protocol](docs/qualification/field-acceptance-protocol-1.0.md); the [qualification folder](docs/qualification/README.md) keeps the results sheets and the readiness tracker. Physical evidence so far: a HackRF receive sweep at 2400–2500 MHz, Windows host collection, and an Android USB diagnostic.

- Spectrum levels are relative dB, not calibrated dBm. A short energy sweep does not identify a protocol or prove interference.
- Community-estimated cell positions and FCC structures do not identify the serving tower. A build made on the owner's PC bundles every staged OpenCellID export: MCC 310, 312, 313 and 314 (downloaded 2026-12-27) with the October MCC 311. Builds made by CI carry no offline data.
- Windows `netsh` Wi-Fi parsing reads English field names; on other display languages the Wi-Fi state stays unknown, with a note. Ping reachability and timing do not depend on the language, but the sent count and loss come from the English summary. Non-English Windows has not been tested.
- Frozen builds use a separately installed `grpcurl` for Starlink. External utilities and device drivers are not bundled.
- Physical Linux desktops and Wayland have not been qualified.

Release history is in the [changelog](docs/history/CHANGELOG.md); the draft [1.0.0 release notes](docs/release-notes-1.0.0.md) summarise this release.

## Licence

Copyright © 2026 Jesse C. Floyd. All rights reserved. Veilbreaker is proprietary software; see [LICENSE](LICENSE) for the terms of use (`LICENSE.txt` in a build). It includes open-source components under their own licences. Their notices and the written offer for LGPL and MPL source are in `THIRD-PARTY-NOTICES.txt` and the `third-party-licenses` folder of every build, and in the app under **Help › Third-party notices**.

# Veilbreaker Desktop 1.0.0 release notes

**1.0.0, 2026-12-27**, tag `v1.0.0`.

Veilbreaker 1.0 is the first full release of the field diagnostic workstation for Windows and Linux. It is for personal use by its owner; builds are unsigned, and setup shows no licence page. Release history is in the [changelog](history/CHANGELOG.md).

## What is in 1.0

**Diagnosis**
- Explainable findings and ranked hypotheses. Each hypothesis has a heuristic score out of 100, which is not a probability, together with its supporting and contradicting evidence and the next tests to run.
- Six scenario profiles. Site baselines, comparison of runs, and confirmed cases with similarity matching.
- Every value is labelled measured, calculated, estimated, inferred, entered by the operator or unknown. Missing values stay unknown.

**Collection**
- Host, interface and Wi-Fi collection, including a scan of nearby networks.
- Ping, DNS, path MTU and path trace with the point where loss begins, guided follow-up, and iperf3 throughput in both directions. Active tests run only when chosen.
- Read-only serial modems: generic 3GPP, plus vendor commands for Sierra, Quectel, SIMCom, Telit, Fibocom, Cinterion, u-blox and others. Test and private networks are recognised (MCC 001, MCC 999, CBRS).
- Starlink status, history, alerts and obstruction.
- Location from gpsd, USB NMEA GPS, JSON adapters and Android, with source, age and accuracy.
- Veilbreaker Mobile input from saved captures or live over USB, using on-phone pairing and bounded sessions.

**Spectrum and sensing (all receive-only)**
- HackRF, SoapySDR devices such as the USRP B210, and RTL-SDR. Spectrum and waterfall views with traces, markers and occupancy.
- Band survey of common bands, with NOAA Weather Radio transmitter candidates from an imported list.
- Passive Bluetooth LE listening. Addresses are shortened, and device names stay out of reports unless chosen.
- Up to four HLK-LD2450 or HLK-LD6004 radar modules or JSON-lines instruments, recorded into integrity-checked captures, with an interference strip.

**Evidence and surveys**
- Integrity-manifested evidence ZIPs, verification, recovery of interrupted captures, reports viewed in the app, and Trash with dependency checks.
- Surveys of up to 20 diagnostics, with templates, map and multi-floor placement, measured-value colouring, observations and photos, Mobile walk sessions, comparison of visits, reports, and KML, CSV and GeoJSON exports.

**Maps, references and tools**
- Offline PMTiles maps (a CONUS overview when staged), OpenCellID estimated cells, FCC structures, regional terrain packs, terrain line of sight and Fresnel checks, and named saved field areas.
- 31 calculators, 3 inspectors, a Wi-Fi channel planner and 56 reference articles with charts, presets and links between them.

**Application**
- Seven workspaces: Overview, Investigate, Evidence, Surveys, Configuration, Tools and Settings.
- Ctrl+K search, Alt+1 to Alt+7, and Ctrl+F on each page. A Help menu with the shortcuts, user guide, notices and data folder. Window size and the last workspace are remembered.
- Layouts checked at 1280×720, 1366×768 and 1920×1080, at 100% and 125% scaling.
- A per-user Windows installer, a portable ZIP, a Debian package and a per-user Linux archive. Installing over an earlier build keeps history and offline data.

## What the release contains

**Built by CI from the tag** (a draft GitHub release, published by the owner):
- `Veilbreaker-1.0.0-Setup-x64.exe`, the per-user Windows installer.
- `Veilbreaker-1.0.0-windows-amd64.zip`, the portable Windows build.
- `Veilbreaker-1.0.0-amd64.deb` and `Veilbreaker-1.0.0-linux-x86_64.tar.gz` for Linux.
- `SHA256SUMS`. Each build also carries `build-manifest.json` with the source commit, Python version and test results.

CI builds carry no offline data.

**Built on the owner's PC from the same tag**, with the offline data bundled:
- The Protomaps CONUS overview map, zoom 0–10, built 2026-10-19 (ODbL).
- One cell reference merged from the OpenCellID country exports for MCC 310, 311, 312, 313 and 314, downloaded 2026-12-27 (CC BY-SA 4.0). Supported LTE and NR records only, with each MCC's file name, date and SHA-256 in the build manifest.
- The FCC Antenna Structure Registration snapshot of 2026-10-25.

**Veilbreaker Mobile 0.8.40-dev**, a debug APK from Android CI run 52019130915 (commit `15a8952`). The Mobile source has not changed since, so it matches the release commit.

## Compatible Veilbreaker Mobile

Veilbreaker Mobile **0.8.40-dev** (version code 49, application ID `com.veilbreaker.companion`) is the matching Mobile build, for both saved captures and live USB input. It adds the nine calculators Desktop gained in December (with the same formulas), names test and private networks (MCC 001, MCC 999, CBRS 315-010) and sends no OpenCellID lookup for them, replaces the old "Outpost Relay" header with the product name, and adds an About page with the copyright and third-party notices. Captures from 0.8.25-dev, 0.8.30-dev, 0.8.39-dev and 0.8.40-dev keep their survey timing on import; the capture format is unchanged. See [installing Veilbreaker Mobile](android-companion-install.md).

## Known limits

- **Nothing is field-qualified yet.** No receiver, modem, Starlink terminal, GPS, radar or Bluetooth adapter has completed the [field acceptance protocol](qualification/field-acceptance-protocol-1.0.md). Passing tests and CI runs are not hardware validation. The physical evidence so far is a HackRF receive sweep at 2400–2500 MHz, Windows host collection and an Android USB diagnostic.
- **Cell references cover MCC 310–314.** The owner's build bundles the OpenCellID exports for MCC 310 to 314, downloaded 2026-12-27, with each date and the licence. MCC 315 holds only three CBRS private-network cells, which are never looked up, and MCC 316 has no export. Installers built by CI carry no offline data. Community-estimated positions and FCC structures never identify the serving tower.
- Spectrum levels are relative dB, not calibrated dBm. A short sweep does not identify a protocol or prove interference.
- Windows Wi-Fi parsing reads English `netsh` field names. Non-English Windows has not been tested.
- Starlink in frozen builds needs a separately installed `grpcurl`. Device drivers and receiver host tools are not bundled.
- Physical Linux desktops and Wayland are not qualified. Builds target Ubuntu 24.04 x64.
- No interpolated heat maps, equipment library or general PDF export.
- Builds are unsigned, so Windows SmartScreen asks before the first run (see the [README](../README.md#install-on-windows)).

## Licence

Copyright © 2026 Jesse C. Floyd. All rights reserved. Proprietary; see `LICENSE.txt` in the build. Open-source components, their licences and the written offer for LGPL and MPL source are listed in `THIRD-PARTY-NOTICES.txt`. Bundled data keeps its own licence: OpenStreetMap (ODbL), OpenCellID (CC BY-SA 4.0) and FCC public data.

## Verifying a download

Each release lists its files in `SHA256SUMS`, and each archive and installer also has its own `.sha256` file. `build-manifest.json` in the build records the source commit, whether the checkout was clean, the runtime and the installed packages.

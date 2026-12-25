# Hardware breadth, generic receiver naming and release licensing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Check the whole application, make receiver sections hardware-neutral, add SoapySDR/rtl_power receivers (B210 first), more modem families, private-network recognition, USB NMEA GPS, a hardware catalog and the release licensing pieces.

**Architecture:** A `receivers.py` factory returns the existing `HackRFCollector` or a new `SweepToolCollector` subclass; every caller that built `HackRFCollector` directly uses the factory. Modem families are `ModemDriver` subclasses registered in `MODEM_DRIVERS`. GPS gets a `make_gps_collector(config)` factory. Licensing text lives in one `legal.py` module.

**Tech Stack:** Python 3.13, PySide6 6.11.2, pyserial, unittest. External tools: `hackrf_sweep`, `soapy_power`, `rtl_power`/`rtl_test`.

**Spec:** `docs/superpowers/specs/2026-12-25-hardware-breadth-design.md`

## Global Constraints

- Receive-only and read-only. No argument that transmits, no writes to GPS ports, only documented read-only AT queries.
- Never fabricate measurements: absent fields stay unknown; levels from every receiver are "relative dB".
- Every new driver is labelled "fixture-tested, not physically qualified" in the catalog and hardware-support doc.
- Old configuration files load unchanged; HackRF stays the default receiver with unchanged commands.
- No version number change. No router credentials stored.
- Seven workspaces stay separate; charcoal/teal styling via existing helpers.
- Tests run with `/tmp/claude-0/s/283526464444/scratchpad/t.sh <modules>`; the full gate with `run_source_tests`.

## Review Focus

1. A saved configuration with `receiver` set to an unknown string: load falls back to `hackrf` with a note, not a crash (test in Task 2).
2. `soapy_power --detect` exits 0 but prints no device: recorded as no receiver found, not as present (test in Task 2).
3. NMEA lines with bad checksums, a GGA with fix quality 0, or a port that sends binary: no position is reported (tests in Task 5).
4. A PLMN such as 315-010 appearing alongside public cells in one capture: only the private cells get the private label (test in Task 4).
5. The band survey's stored sweep rates for HackRF must not be applied to a B210 (rates keyed by receiver; test in Task 2).

---

### Task 1: Baseline check

**Files:** fixes only, wherever a defect is found; tests beside the defect.

- [ ] **Step 1:** Run the full gate. Expected: exit 0, 1,409 tests, 1 skip.
- [ ] **Step 2:** Run `tools/gui_screenshots.py` for all seven workspaces at 1280×720, 1366×768, 1920×1080, scale 1.0 and 1.25, offscreen. Look at every image. Expected: no clipped text, overlapping widgets, empty panels or horizontal scrollbars on the main pages.
- [ ] **Step 3:** For each defect: failing test first where behaviour is testable (layout minimum sizes, text presence), then the fix, then the test green.
- [ ] **Step 4:** Commit fixes, one commit per defect group.

### Task 2: Receiver types

**Files:**
- Create: `src/veilbreaker/receivers.py`, `tests/test_receivers.py`
- Modify: `src/veilbreaker/core.py` (`SDRConfig`, config loading, three `HackRFCollector(` sites), `src/veilbreaker/band_survey.py`, `src/veilbreaker/jobs.py`, `src/veilbreaker/readiness.py`

**Interfaces:**
- Produces: `SDRConfig.receiver: str = "hackrf"`, `SDRConfig.device: Optional[str] = None`, `SDRConfig.gain_db: int = 30`, `SDRConfig.sample_rate_hz: int = 2_000_000`.
- Produces: `receivers.RECEIVER_TYPES: Dict[str, str]` = `{"hackrf": "HackRF", "soapy_power": "SoapySDR (soapy_power)", "rtl_power": "RTL-SDR (rtl_power)"}`.
- Produces: `receivers.make_receiver(config: SDRConfig, artifact_dir: Path) -> HackRFCollector`.
- Produces: `receivers.SweepToolCollector(HackRFCollector)` with `tools_available()`, `info()`, `sweep_range(r, *, timeout_s=None)`, `receiver_title: str`, `tool_names: Tuple[str, str]` (discovery tool, sweep tool).
- Produces: `receivers.receiver_title(config) -> str` for user-visible text.

- [ ] **Step 1: Failing tests** in `tests/test_receivers.py` with a fake `run_command`:
  - `test_default_is_hackrf`: `make_receiver(SDRConfig(), tmp)` is exactly `HackRFCollector`.
  - `test_unknown_receiver_falls_back_to_hackrf`: loading a config JSON with `"receiver": "foo"` gives `receiver == "hackrf"` and a load note naming `foo`.
  - `test_soapy_power_argv`: sweep of `SDRRange("x", 700, 800)` with `device="driver=uhd"`, `gain_db=40`, `bin_width_hz=100000`, `sweeps=2` runs exactly `[exe, "-f", "700M:800M", "-B", "100000", "-u", "2", "-g", "40", "-r", "2000000", "-F", "rtl_power", "-O", <out>, "-q", "-d", "driver=uhd"]`.
  - `test_rtl_power_argv`: same range, `device="0"`, `gain_db=30` runs `[exe, "-f", "700M:800M:100000", "-g", "30", "-1", "-d", "0", <out>]`.
  - `test_rtl_power_rejects_outside_24_1766`: range 1800–1900 raises `ValueError` naming 24–1766 MHz.
  - `test_soapy_detect_with_device_is_present` / `test_soapy_detect_without_device_is_absent`: output with a `driver=uhd` line gives `sdr_present True`, `sdr_receiver "soapy_power"`; rc 0 with no `driver=` line gives `sdr_present False` and a note "found no SoapySDR devices".
  - `test_rtl_test_found` / `test_rtl_test_none`: "Found 1 device(s):" → present; "No supported devices found." → absent.
  - `test_capture_records_receiver`: the `.capture.json` holds `receiver`, `tool` and the full command.
  - `test_sweep_parses_existing_csv_format`: a two-row rtl_power CSV fixture gives a `SweepSummary` with the same median as `HackRFCollector.parse_sweep_csv` on the same file.
  - `test_band_survey_rates_are_keyed_by_receiver`: a stored HackRF rate is not used when `receiver == "soapy_power"`.
  - `test_callers_use_the_factory`: `readiness`, `jobs` discovery and `band_survey._default_factory` return a `SweepToolCollector` when `receiver == "rtl_power"`.
- [ ] **Step 2:** Run. Expected: import errors / failures.
- [ ] **Step 3:** Implement. Validation: soapy_power 1–6000 MHz, bin 1,000–5,000,000 Hz, gain 0–76 dB; rtl_power 24–1766 MHz, bin 1,000–2,800,000 Hz, gain 0–50 dB; whole MHz as for HackRF. `tool_path` reuses the HackRF search (configured folder, PATH, radioconda `Library/bin`, plus radioconda `Scripts` for `soapy_power.exe`). Errors use the tool name. `band_survey` messages use `receiver_title(config)`; `LEVEL_UNIT = 'relative dB (uncalibrated receiver)'`; rate store key becomes `f"{receiver}:{profile}"` with old HackRF keys still read for `hackrf`.
- [ ] **Step 4:** Run `test_receivers test_band_survey test_readiness test_jobs test_collector_failures`. Expected: OK.
- [ ] **Step 5:** Commit.

### Task 3: Generic receiver naming and settings

**Files:**
- Modify: `src/veilbreaker/gui.py`, `hardware_settings.py`, `command_palette.py`, `readiness.py`, `survey_flow_ui.py`, `wireless_survey_ui.py`, `band_survey.py`, `jobs.py`
- Test: `tests/test_receiver_naming.py`

**Interfaces:**
- Consumes: `receivers.RECEIVER_TYPES`, `receivers.receiver_title`.
- Produces: Configuration section name `"Spectrum receivers"` (replaces `"HackRF"` in `CONFIGURATION_GROUPS`); job action `"receiver_info"` (`"hackrf_info"` kept as an alias); readiness items `"Receiver tools"`-style rows named after the tool (`soapy_power`, `rtl_power`, `hackrf_sweep`) and `"Receiver connection"`.

- [ ] **Step 1: Failing tests:**
  - `test_configuration_sections_have_no_hackrf_title`: no section name in `CONFIGURATION_GROUPS` contains "HackRF"; "Spectrum receivers" is present.
  - `test_run_option_texts_are_generic`: the `sdr` and `band_survey` run-option descriptions contain no "HackRF" and contain "receiver".
  - `test_discover_button_text`: the button reads "Discover receivers".
  - `test_readiness_rows_follow_receiver`: with `receiver="soapy_power"`, readiness rows include `soapy_power` and "Receiver connection", and no row mentions `hackrf_sweep`.
  - `test_spectrum_receivers_fields`: the section has a Receiver choice with the three types, Host tools folder, HackRF serial, Device (SoapySDR device string or RTL index).
  - `test_hackrf_only_controls_hidden_for_other_receivers`: in Configuration › RF receiver, amplifier, antenna power, LNA and VGA controls are hidden when the receiver is `rtl_power` and shown for `hackrf`; a Gain control shows for non-HackRF receivers.
  - `test_command_palette_finds_spectrum_receivers`: searching "b210" or "soapy" finds "Spectrum receivers".
- [ ] **Step 2:** Run. Expected: failures.
- [ ] **Step 3:** Implement. Survey step label `'sdr': 'Spectrum receive'`. References to "Configuration › RF receiver" for tool folders change to "Configuration › Spectrum receivers". Leave factual model and tool names (`hackrf_info` output, `display_labels` run-source "SDR · HackRF", detected device text). The B210 sharing note goes into the readiness "Receiver connection" row when `receiver == "soapy_power"`: "A radio in use by other software (for example a private network) cannot sweep; stop that software first."
- [ ] **Step 4:** Run `test_receiver_naming test_gui* test_readiness test_command_palette test_wireless_survey_ui`. Expected: OK.
- [ ] **Step 5:** Commit.

### Task 4: Private and test networks

**Files:**
- Create: `src/veilbreaker/plmn.py`, `tests/test_plmn.py`
- Modify: `src/veilbreaker/cell_matching.py`, `src/veilbreaker/cellular_report.py` (status wording)

**Interfaces:**
- Produces: `plmn.private_network_label(mcc, mnc) -> Optional[str]` returning `"test network (MCC 001)"`, `"private network (MCC 999, ITU-T E.212 internal use)"`, `"CBRS shared HNI 315-010 (private network)"`, else `None`. MNC compared as digits with leading zeros kept (`"010"` and `"10"` both match 315-010).
- Produces: match status `"private or test network"` with `row["private_network"]` holding the label.

- [ ] **Step 1: Failing tests:** each of the three labels; `310-260` → `None`; `315-10` and `315-010` both CBRS; in `match_capture`, a capture with one 315-010 cell and one 310-260 cell gives `"private or test network"` only for the first and the normal status for the second; the private status is used even when no reference is installed.
- [ ] **Step 2:** Run. Expected: failures.
- [ ] **Step 3:** Implement; check before the reference lookup.
- [ ] **Step 4:** Run `test_plmn test_cell_matching test_cellular_report`. Expected: OK.
- [ ] **Step 5:** Commit.

### Task 5: USB GPS over NMEA

**Files:**
- Create: `src/veilbreaker/nmea.py`, `tests/test_nmea.py`
- Modify: `src/veilbreaker/core.py` (`GPSConfig`, `AppConfig.gps`, the two collector lists), `src/veilbreaker/hardware_settings.py` (Connections › GPS section), `gui.py` (`CONFIGURATION_GROUPS` gains "GPS" under Connections)

**Interfaces:**
- Produces: `core.GPSConfig(source: str = "auto", port: Optional[str] = None, baud: int = 9600, gpsd_host: str = "127.0.0.1", gpsd_port: int = 2947)`; sources `auto`, `gpsd`, `serial`, `off`.
- Produces: `nmea.parse_sentences(lines: Iterable[str]) -> Dict[str, Any]` with keys `gps_lat`, `gps_lon`, `gps_alt_m`, `gps_fix`, `gps_mode`, `gps_speed_mps`, `gps_track_deg`, `gps_satellites`, `gps_hdop`, `gps_source = "nmea_serial"`; `nmea.NMEASerialCollector(port, baud, timeout_s=3.0)` (a `Collector`, name `"gps_serial"`); `core.make_gps_collector(config: GPSConfig) -> Optional[Collector]`.

- [ ] **Step 1: Failing tests:**
  - GGA `$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47` → lat 48.1173, lon 11.516667 (to 1e-6), alt 545.4, satellites 8, hdop 0.9, `gps_fix True`.
  - RMC `$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A` → speed 11.52 m/s (22.4 kn × 0.514444, 2 dp), track 84.4.
  - GSA mode 3 → `gps_mode 3`; mode 1 → `gps_fix False`.
  - Bad checksum, GGA fix quality 0, RMC status `V`, binary noise: no `gps_lat`.
  - `$GN`/`$GP`/`$GL` talkers all accepted.
  - `make_gps_collector(GPSConfig(source="off"))` is `None`; `"serial"` without port is `None` plus nothing raised; `"auto"` returns the gpsd collector when gpsd answers, else the serial collector when a port is set.
  - The serial collector opens the port read-only in behaviour: the fake serial object records no `write` calls.
  - Old config without `gps` loads with `source == "auto"`.
- [ ] **Step 2:** Run. Expected: failures.
- [ ] **Step 3:** Implement. Read lines for up to `timeout_s`; stop early once GGA and RMC both seen. A port that cannot open gives note "GPS port COMx could not be opened: …; location remains unknown."
- [ ] **Step 4:** Run `test_nmea test_collector_failures test_config*`. Expected: OK.
- [ ] **Step 5:** Commit.

### Task 6: Modem families

**Files:**
- Create: `docs/qualification/modem-at-formats-2026-12-25.md`, `src/veilbreaker/modem_vendors.py`, `tests/test_modem_vendors.py`, fixtures `tests/fixtures/modems/<driver_id>.txt`
- Modify: `src/veilbreaker/core.py` (register drivers; `detect_modem_driver` order; compatibility matrix rows), `hardware_settings.py` (driver choices)

**Interfaces:**
- Consumes: `core.ModemDriver`, `parse_generic_3gpp`, `_at_lines`, `_csv_fields`.
- Produces: driver ids `quectel_lte`, `simcom`, `telit`, `fibocom`, `cinterion`, `ublox`, each only if the formats document records an authoritative manual for it. Each sets `cellular_driver`, `cellular_adapter_level = "native_vendor"` and the existing keys (`rsrp`, `rsrq`, `sinr`, `rssi`, `band`, `earfcn`/`nrarfcn`, `pci`, `cell_id`, `tac`, `mcc`, `mnc`, `rat`) only from fields the manual defines, with the manual's scaling.

- [ ] **Step 1:** Write `modem-at-formats-2026-12-25.md` from the vendor-manual research: per command the manual title, version, URL, syntax, field meanings, units and scaling, and the manual's example line. Families without an authoritative source are listed as "not implemented: no authoritative format".
- [ ] **Step 2: Failing tests:** per implemented driver, parsing its fixture (the manual's example) yields the documented values; `matches()` picks the driver for its model strings (for example "Quectel EG25-G", "SIMCom SIM8262A", "Telit FN990", "Fibocom FM350", "Cinterion PLS62", "u-blox SARA-R5") and `detect_modem_driver` keeps `sierra_em9`/`quectel_rm5xx` for their models; an unparseable line leaves the generic values and adds no vendor keys; `commands()` contains only query commands (each ends in `?` or is a documented read form).
- [ ] **Step 3:** Run. Expected: failures.
- [ ] **Step 4:** Implement in `modem_vendors.py`; register at the end of `core.py` without import cycles (the module imports from `core` lazily inside a `register(drivers)` function).
- [ ] **Step 5:** Run `test_modem_vendors test_cellular* test_collector_failures`, plus `core.selftest()`. Expected: OK.
- [ ] **Step 6:** Commit.

### Task 7: Hardware catalog

**Files:**
- Create: `src/veilbreaker/hardware_catalog.py`, `src/veilbreaker/hardware_catalog_ui.py`, `docs/hardware-roadmap.md`, `tests/test_hardware_catalog.py`
- Modify: `gui.py` (`CONFIGURATION_GROUPS`: "Hardware catalog" under "Field readiness"), `command_palette.py`

**Interfaces:**
- Produces: `CatalogEntry(family: str, category: str, status: str, interface: str, note: str)`; `STATUSES = ("Field-qualified", "Fixture-tested", "Planned", "Not planned")`; `CATALOG: Tuple[CatalogEntry, ...]`; `catalog_rows(category: Optional[str] = None) -> List[CatalogEntry]`.

- [ ] **Step 1: Failing tests:** every status is one of `STATUSES`; every "Planned" and "Not planned" entry has a non-empty note; no entry is "Field-qualified" (nothing is yet); every receiver type in `RECEIVER_TYPES` and every driver in `MODEM_DRIVERS` has a "Fixture-tested" entry; the planned queue contains USRP B210 field qualification, KrakenSDR, Signal Hound, tinySA, RF Explorer, SCPI spectrum analyzers, Ekahau project import, Ekahau Sidekick, iBwave export import, NetAlly AirCheck/EtherScope, u-blox F9P, Windows Location API and cellular routers; every family appears in `docs/hardware-roadmap.md`; the UI section shows a table with a category filter.
- [ ] **Step 2:** Run. Expected: failures.
- [ ] **Step 3:** Implement. Category names: Spectrum receivers, Cellular modems, Cellular routers, Location, Radar and instruments, Wi-Fi and Bluetooth, Survey software. Planned notes say what each needs (for example KrakenSDR: "reads bearings from its local software; for locating interference sources, not people").
- [ ] **Step 4:** Run `test_hardware_catalog test_gui* test_command_palette`. Expected: OK.
- [ ] **Step 5:** Commit.

### Task 8: Release licensing

**Files:**
- Create: `src/veilbreaker/legal.py`, `LICENSE`, `installer/LICENSE-AGREEMENT.txt`, `tools/archive_lgpl_sources.py`, `tools/third_party/qtwebengine/` (attribution text + `manifest.json`), `tests/test_legal.py`
- Modify: `gui.py` (Help › About Veilbreaker), report HTML footers (`core.report_to_html`, `survey_report.report_html`, `cellular_report`), `tools/third_party_notices.py`, `installer/Veilbreaker.iss` (`LicenseFile`), `tools/build_linux.py` (ship `LICENSE`), README

**Interfaces:**
- Produces: `legal.COPYRIGHT_HOLDER` (owner-supplied name), `legal.copyright_line(year: int = 2026) -> str` = `"Copyright © 2026 <holder>. All rights reserved."`, `legal.OPENCELLID_ATTRIBUTION = "Contains cell data from OpenCellID (opencellid.org), licensed CC BY-SA 4.0."`, `legal.about_text() -> str`.

- [ ] **Step 1: Failing tests:** About text holds the version, the copyright line and "Third-party notices"; every report footer holds the copyright line; a report whose metrics or matches used the cell reference carries `OPENCELLID_ATTRIBUTION`, one without does not; the notices contain the LGPL written offer ("for three years", the component names Qt, PySide6, Shiboken, GEOS, libiconv) and the Qt WebEngine attribution text whose checksum matches `manifest.json` (build fails on a mismatch); `archive_lgpl_sources.py` with a fake fetcher writes each archive and a `manifest.json` of names, URLs and SHA-256 into the given folder and refuses a folder inside the repository; the `.iss` has `LicenseFile=..\installer\LICENSE-AGREEMENT.txt`; the agreement text contains "DRAFT — for attorney review" and the LGPL carve-out sentence.
- [ ] **Step 2:** Run. Expected: failures.
- [ ] **Step 3:** Implement. Qt WebEngine attribution: fetch Qt's "Qt WebEngine licensing / third-party code" documentation for 6.11 once, store as text with source URL and SHA-256. LGPL source URLs pinned to the bundled versions (read versions from the build environment).
- [ ] **Step 4:** Run `test_legal test_third_party_notices test_build_environment test_survey_report*`. Expected: OK.
- [ ] **Step 5:** Commit.

### Task 9: Documentation, gate, CI

**Files:** `docs/hardware-support.md`, `docs/receivers.md` (new: radioconda, `pip install soapy_power`, B210 device string `driver=uhd`, sharing note), `docs/gps.md` or a GPS section in an existing guide, README, FEATURE_MATRIX, field acceptance protocol (receiver steps RX-1… for soapy_power/rtl_power and GPS serial steps), results template, readiness tracker, `docs/planning/AGENT_HANDOFF.md` (entry; owner decisions: version 1.0.0 at the end of the planned cycle, merge at 1.0.0 followed by a whole-repository consistency review, Codex not engaged since the move to Claude).

- [ ] **Step 1:** Update the documents; counts computed from code.
- [ ] **Step 2:** Full gate. Expected: exit 0, all tests, 1 skip.
- [ ] **Step 3:** Commit, push, check CI on both platforms.

### Task 10: Install and check on the owner's PC

- [ ] **Step 1:** Install the CI Windows build over the current one with the established procedure (hash `offline-data` and owner files, save `history`, silent install, compare, `selftest`).
- [ ] **Step 2:** Screenshots of the installed build's workspaces at the six size/scale combinations on Windows; open Configuration › Spectrum receivers, GPS and Hardware catalog. Fix anything broken (back to the owning task's tests).
- [ ] **Step 3:** Record in the handoff, commit, push.

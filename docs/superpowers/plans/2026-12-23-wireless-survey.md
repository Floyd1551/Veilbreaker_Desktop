# Wireless Survey Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a receive-only wireless environment survey: HackRF band-activity profiles (including NOAA Weather Radio with operator-imported transmitter candidates) and a passive Bluetooth LE scan. Both are run options and survey options, with Investigate sections, map metrics, a survey-report section and documentation.

**Architecture:**
- New pure modules for profiles and channel grids (`wireless_profiles`), activity analysis (`wireless_activity`), the NOAA reference (`noaa_reference`) and BLE parsing and summary (`ble_scan`).
- Two collectors (`band_survey.BandSurveyCollector`, `ble_scan.BLEScanCollector`) that `VeilbreakerApplication.run` calls the same way it calls the Wi-Fi scan collector.
- Each collector stores one summary dict in metrics (`band_survey`, `ble_scan`) plus scalar map metrics.
- The band survey reuses `HackRFCollector.sweep_range` and `spectrum_traces.load_samples`. It never enters `sweep_summaries`.
- UI lives in `wireless_survey_ui.py`.

**Tech Stack:** Python 3.11+, PySide6 6.11.2, hackrf host tools (`hackrf_sweep`), bleak 3.1.0 (MIT; optional `bluetooth` extra), unittest.

**Spec:** `docs/superpowers/specs/2026-12-23-wireless-survey-design.md` (approved 2026-12-23; read its Anti-goals and Owner decisions before every task)

## Global Constraints

**Listen only and protect people**
- Listen only. Never transmit, connect, pair, probe or send BLE scan requests.
- `ble_scan` uses `scanning_mode="passive"` only. When passive scanning is unavailable it reports "Passive Bluetooth scanning is not available on this system: <reason>" and never falls back to active scanning.
- No decoding of contents. Band activity shows energy only. From BLE advertisements, use only: name, 16-bit company ID, service IDs, appearance, TX power, address type, and the iBeacon/Eddystone frame *kind* (no identifiers from inside them).
- Survey places, not people. No device history, no tracking across scans, no watch/alerts and no "find this device".
- Saved evidence stores Bluetooth addresses only shortened, e.g. `AC:23:3F:xx:xx:xx`. A full address must never appear in any file, metric or log.
- Device names are kept in run evidence (including the run's evidence ZIP). They are left out of reports and exports unless the operator ticks "Include device names" for that one export.
- Land-mobile radio (150–174, 450–470 MHz) is band-level numbers only:
  - no per-channel chart, peak-frequency list or bin-level output in the section, reports or exports;
  - 100 kHz bins;
  - the raw sweep CSV is still saved as evidence.

**Labels and wording**
- HackRF levels are "relative dB (uncalibrated)", never dBm.
- BLE RSSI is "dBm, adapter-reported, uncalibrated".
- Busy % is calculated. Categories are inferred. NOAA matches are "candidate transmitter, not confirmed: Veilbreaker does not decode the station identification".
- Never print "absent". Use the states "Active", "Quiet in this capture" and "Not covered", and for NOAA "Heard", "Weak or intermittent", "Not detected in this capture" and "Not covered".

**Analysis**
- Noise floor: the 20th percentile of the profile range's bins, per sweep. Default busy threshold: 10 dB above the floor.
- Channel grids are formulas in code, anchored to the bundled US band plan by label.
- The band-plan file format does not change. The operator-imported plan is not used by profiles.
- Survey length: Quick 30 s, Standard 120 s (default), Thorough 300 s. These are totals with every profile selected. Each range's `hackrf_sweep` call has a timeout of at most 120 s; longer budgets are split into repeated calls.

**Integration**
- When `sdr` and `band_survey` are both selected, the existing SDR sweep runs first and the band survey after it. Band-survey sweeps are not added to `sweep_summaries`.
- No version bump.
- `android-companion/` is untouched.
- `docs/planning/PROGRESS_CHECKLIST.md` is not edited.
- Edits to `core.py`, `gui.py` and survey modules are additive.

**Verification**
- Test command: `PYTHONPATH=tests:src QT_QPA_PLATFORM=offscreen FONTCONFIG_FILE=/tmp/claude-0/s/283526464444/scratchpad/fonts.conf /tmp/claude-0/s/283526464444/scratchpad/venv/bin/python -m unittest <modules>`.
- Gate: `run_source_tests` (see Task 10).
- Commit trailer:
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01C836xbVWcFKpCmGHaoxked
  ```
  No model IDs in files.

## Review Focus

1. **`hackrf_sweep` slower than estimated.** Expected: the range times out, the profile is reported "failed: timed out", the measured-rate store is lowered, and the next run asks for fewer sweeps. It must not crash or hang the run. Test: `BandSurveyCollectorTests.test_timeout_lowers_stored_rate` (Task 4).
2. **A truncated last CSV row** (the HackRF unplugged mid-sweep) or bins with unequal sweep counts. Expected: per-sweep analysis uses the common sweep count and the result notes how many sweeps were analysed. Test: `ActivityTests.test_unequal_sweep_counts_use_common_count` (Task 2).
3. **A BLE advertisement whose name contains a full MAC address, or an address in a service-data string.** Expected: names are stored as given (operator evidence). The shortened address is the only address field, and `json.dumps(result)` contains none of the scan's full addresses as an address field. Test: `BLESummaryTests.test_no_full_address_in_result` (Task 6).
4. **A NOAA CSV with a BOM, Windows line endings, extra columns, lower-case call signs or `162.4` written for `162.400`.** Expected: accepted and normalised. A frequency that is not one of the seven, or a latitude out of range, is rejected with the row number. Test: `NOAAReferenceTests.test_normalises_common_spreadsheet_output` (Task 5).
5. **The bleak WinRT backend in a non-main thread** (runs run in a job thread in the GUI). Expected: `passive_scan` runs `asyncio.run` in a fresh thread it creates, so no Qt/COM apartment is shared, and any exception becomes `ScanUnavailable` with its message. Test: `BLEScanCollectorTests.test_backend_exception_becomes_unavailable_note` (Task 6).

---

### Task 1: Profiles, channel grids and band-plan entries

**Files:**
- Create: `src/veilbreaker/wireless_profiles.py`
- Modify: `src/veilbreaker/assets/us-band-plan.json`
- Modify: `docs/planning/AGENT_HANDOFF.md`: new top entry "2026-12-23 — Claude: wireless survey (in progress)" declaring the files above and in Tasks 2–10, including the high-conflict files `core.py`, `gui.py`, `survey.py` and `survey_metrics.py`.
- Test: `tests/test_wireless_profiles.py`

**Interfaces:**
- Produces:
  - `Grid(label: str, first_mhz: float, spacing_mhz: float, width_mhz: float, count: int, names: tuple[str, ...] = ())`. A frozen dataclass. With an empty `names`, channel names are `f"{label} {n}"` from `numbers`.
  - `Channel(name: str, centre_mhz: float, low_mhz: float, high_mhz: float, grid: str)`
  - `Profile(key, title, ranges: tuple[tuple[int, int], ...], bin_width_hz: int, grids: tuple[Grid, ...], weight: int, band_level_only: bool, plan_labels: tuple[str, ...])`
  - `PROFILES: dict[str, Profile]`, in this order: `noaa`, `ism433`, `ism915`, `ism2400`, `ism5800`, `fm`, `tv`, `aviation`, `land_mobile`
  - `channels(profile: Profile) -> list[Channel]`
  - `DURATIONS = {'quick': 30, 'standard': 120, 'thorough': 300}`
  - `budget_seconds(keys: Sequence[str], duration: str) -> dict[str, float]`

- [ ] **Step 1: Write the failing tests** (`ProfileTests`). Exact values:
  - Every `Profile.ranges` endpoint is an `int` with min < max inside 1–6000. `PROFILES['land_mobile']` has `band_level_only=True`, `bin_width_hz == 100_000`, `grids == ()` and `ranges == ((150, 174), (450, 470))`.
  - NOAA: `[c.name for c in channels(PROFILES['noaa'])] == ['WX2','WX4','WX5','WX3','WX6','WX7','WX1']`, centres 162.400 … 162.550 MHz in 0.025 MHz steps, width 0.025, `bin_width_hz == 5000`, range (162, 163).
  - 2.4 GHz:
    - Zigbee/Thread channel 11 centre 2405.0, channel 26 centre 2480.0, width 2.0;
    - BLE: 40 channels; RF centres 2402, 2426 and 2480 are named `BLE 37`, `BLE 38` and `BLE 39`; 2404 is `BLE 0`; 2478 is `BLE 36`;
    - Wi-Fi channel 1 centre 2412, channel 13 centre 2472, width 20;
    - range (2400, 2484).
  - 902–928 MHz:
    - LoRa 125 kHz uplink: 64 channels, first 902.3, last 914.9;
    - LoRa 500 kHz uplink: 8 channels, 903.0 … 914.2;
    - LoRa downlink: 8 channels, 923.3 … 927.5;
    - Z-Wave single channels centred 908.42 and 916.0;
    - range (902, 928).
  - FM: 100 channels, 88.1 … 107.9, width 0.2.
  - TV:
    - US channels 2–36 except none in 72–76; channel 2 spans 54–60, 4 spans 66–72, 5 spans 76–82, 7 spans 174–180, 14 spans 470–476, 36 spans 602–608;
    - ranges ((54, 88), (174, 216), (470, 608)).
  - 5.8 GHz: Wi-Fi channels 149–177, centres 5745 … 5885, width 20; range (5725, 5895) (see ruling note below).
  - ADS-B/UAT: single channels 1090.0 and 978.0, ranges ((1085, 1095), (975, 981)).
  - 433 MHz: single band channel 433.05–434.79 and a 433.92 MHz channel 0.2 wide, range (433, 435).
  - `budget_seconds(list(PROFILES), 'standard')`: sums to 120 within 0.01, with `noaa` and `ism2400` each between 18 and 24. `budget_seconds(['noaa'], 'quick') == {'noaa': 30.0}`. An unknown key or duration raises `ValueError`.
  - Every `plan_labels` entry exists exactly in `bandplan.default_plan()['bands']` labels (`BandPlanTests.test_profiles_anchor_to_bundled_plan`).
- [ ] **Step 2: Run them and watch them fail.**
  - Run: `… -m unittest test_wireless_profiles`
  - Expected: `ModuleNotFoundError: No module named 'veilbreaker.wireless_profiles'`.
- [ ] **Step 3: Implement `wireless_profiles.py`.**
  - Weights: `noaa` 2, `ism2400` 2, all others 1. `budget_seconds` splits `DURATIONS[duration]` in proportion to weight.
  - Plan-label anchors come from the existing entries (`NOAA Weather Radio WX1 (162.550 MHz)`, `FM broadcast`, `902-928 MHz ISM / Part 15`, the LoRaWAN, BLE and 802.15.4 entries) plus new entries.
  - **Ruling to ledger:** the 5.8 GHz sweep is 5725–5895, not the spec's 5725–5875, because the spec's channel 177 grid sits at 5875–5895. The cost if wrong is 20 MHz of extra sweep.
- [ ] **Step 4: Add band-plan entries.** Add these to `assets/us-band-plan.json` in the existing entry shape, each with a primary `source` URL:
  - "433 MHz ISM (Region 2 amateur / Part 15)" 433.05–434.79;
  - "Z-Wave US 908.42 MHz" and "Z-Wave US 916 MHz" (as narrow 0.2 MHz entries);
  - "Broadcast TV VHF low (ch 2–6)" 54–88;
  - "Broadcast TV VHF high (ch 7–13)" 174–216;
  - "Broadcast TV UHF (ch 14–36)" 470–608;
  - "ADS-B 1090 MHz" 1089–1091;
  - "UAT 978 MHz" 977–979;
  - "Land mobile VHF" 150–174;
  - "Land mobile UHF" 450–470.

  Sources: eCFR 47 CFR 15.231 / 97.301, 73.603, 87.475 or 90.20, and Z-Wave Alliance ITU-T G.9959 for Z-Wave. Leave any label that already exists alone.
- [ ] **Step 5: Run the tests again.**
  - Run: `… -m unittest test_wireless_profiles test_bandplan`
  - Expected: OK. If a band-plan test counts entries, update the count and add a ruling.
- [ ] **Step 6: Commit** the module, the asset, the tests and the handoff entry. Message: "Wireless survey: band profiles and channel grids".

### Task 2: Channel activity analysis

**Files:**
- Create: `src/veilbreaker/wireless_activity.py`
- Test: `tests/test_wireless_activity.py`

**Interfaces:**
- Consumes:
  - `Channel` and `Profile` (Task 1);
  - `spectrum_traces.load_samples(csv_path, min_mhz, max_mhz) -> {centre_mhz: [dB per sweep]}`.
- Produces:
  - `per_sweep(samples) -> tuple[list[float], list[list[float]]]`: sorted bin frequencies, and `sweeps[k][i]`, the level of bin i in sweep k. It truncates to the common (minimum) sweep count.
  - `channel_activity(freqs, sweeps, channels, bin_width_mhz, threshold_db=10.0) -> list[dict]`. Each dict has the keys `name`, `centre_mhz`, `low_mhz`, `high_mhz`, `grid`, `busy_pct`, `peak_excess_db`, `sweeps`, `coverage` and `state`.
  - `band_level(freqs, sweeps, threshold_db=10.0) -> dict`. Keys: `busy_pct` (mean over sweeps of the % of bins above floor + threshold), `peak_excess_db` and `sweeps`. There are no frequency keys.
  - `noaa_state(busy_pct: float | None) -> str`
  - `FLOOR_PERCENTILE = 20`

- [ ] **Step 1: Write the failing tests** (`ActivityTests`).
  - **Fixture:** NOAA bins every 0.005 MHz over 162.3875–162.5625, 4 sweeps, all −80 dB. In sweeps 0 and 1, the WX3 bins (162.4625–162.4875) are −60 dB. In every sweep, the WX4 bins are −75 dB.
  - **WX3:** `busy_pct == 50.0`, `peak_excess_db == 20.0`, `state == 'Active'`, `noaa_state(50.0) == 'Heard'`.
  - **WX4:** `busy_pct == 0.0`, `state == 'Quiet in this capture'`, `noaa_state(0.0) == 'Not detected in this capture'`.
  - **Weak state:** `noaa_state(25.0) == 'Weak or intermittent'`.
  - **Coverage:**
    - a channel with no bin centre inside it has `coverage == 'none'`, `busy_pct is None`, `state == 'Not covered'`, and `noaa_state(None) == 'Not covered'`;
    - a channel half outside the bins is `'partial'`;
    - a channel inside them is `'full'`.
  - **Crowded floor:** in a crowded fixture where 60% of bins sit at −60 and 40% at −90, a channel at −60 still reads `busy_pct == 100.0`. This proves the floor is the 20th percentile, not the median.
  - **`band_level`:** a fixture where 1 of 10 bins exceeds the threshold in every sweep gives `busy_pct == 10.0`, and the result's keys are exactly `{'busy_pct', 'peak_excess_db', 'sweeps'}`.
  - **`test_unequal_sweep_counts_use_common_count`:** bins with 4, 4 and 3 samples give `len(sweeps) == 3`.
- [ ] **Step 2: Run them and watch them fail.**
  - Run: `… -m unittest test_wireless_activity`
  - Expected: `ModuleNotFoundError`.
- [ ] **Step 3: Implement.**
  - Per sweep, the floor is the `FLOOR_PERCENTILE`th percentile of that sweep's bins. Use the existing `core.percentile(values, 0.20)`.
  - A channel's per-sweep level is its maximum bin. Busy means level − floor ≥ threshold.
  - `peak_excess_db` is the maximum over sweeps of (level − floor), rounded to 0.1.
  - `busy_pct` is rounded to 0.1.
  - Coverage is 'full' when both channel edges are within `bin_width_mhz` of a bin centre inside the channel, 'partial' when some bins are inside, and 'none' otherwise.
- [ ] **Step 4: Run the tests again.** Expected: OK.
- [ ] **Step 5: Commit.** Message: "Wireless survey: channel activity analysis".

### Task 3: Wireless survey configuration and the sweep timeout

**Files:**
- Modify: `src/veilbreaker/core.py`:
  - a new `WirelessSurveyConfig` dataclass next to `SDRConfig`;
  - an `AppConfig.wireless` field;
  - parsing in `from_dict`;
  - a keyword-only `timeout_s=None` added to `HackRFCollector.sweep_range`.
- Test: `tests/test_wireless_config.py`

**Interfaces:**
- Produces:
  - `WirelessSurveyConfig(profiles: List[str] = all PROFILES keys, duration: str = 'standard', threshold_db: float = 10.0, ble_seconds: int = 20)`, reached as `config.wireless`.
  - `HackRFCollector.sweep_range(r, *, timeout_s: Optional[float] = None) -> SweepSummary`. When `timeout_s` is given, it replaces the computed timeout, clamped to 10–120 s.

- [ ] **Step 1: Write the failing tests.**
  - **Round-trip:** `AppConfig.from_dict({'wireless': {...}})` round-trips valid values.
  - **Lenient parsing:**
    - unknown profile keys are dropped, and an empty result restores all keys;
    - a bad duration becomes `'standard'`;
    - `threshold_db` is clamped to 3–30;
    - `ble_seconds` is clamped to 10–60;
    - a non-dict `wireless` keeps the defaults.
  - **Timeout passed through:** with a fake `run_command` patched into `core`, `sweep_range(r, timeout_s=45)` passes `45` as the timeout.
  - **Timeout clamped:** `timeout_s=500` passes `120`.
  - **Default unchanged:** with no `timeout_s`, the existing formula is used (`test_default_timeout_unchanged`).
- [ ] **Step 2: Run them and watch them fail.**
  - Run: `… -m unittest test_wireless_config`
  - Expected: AttributeError or TypeError.
- [ ] **Step 3: Implement.** Keep both changes additive. Import `PROFILES` lazily inside the parser to avoid a circular import.
- [ ] **Step 4: Run the tests, plus the existing HackRF and config tests.**
  - Run: `… -m unittest test_wireless_config test_hackrf_failures test_config`, with whatever names the existing HackRF and config test modules actually have (`ls tests | grep -i -E "hackrf|config"`).
  - Expected: OK.
- [ ] **Step 5: Commit.** Message: "Wireless survey: configuration and per-call sweep timeout".

### Task 4: Band survey collector

**Files:**
- Create: `src/veilbreaker/band_survey.py`
- Test: `tests/test_band_survey.py`

**Interfaces:**
- Consumes: Tasks 1–3, `HackRFCollector(config, artifact_dir)` with `.info()` and `.sweep_range(r, timeout_s=)`, `noaa_reference.load_reference` and `candidates` (Task 5; import lazily so Task 4 tests run before Task 5 exists by injecting `reference=None`).
- Produces:
  - `BandSurveyCollector(sdr_config, wireless_config, artifact_dir, root, *, position=None, reference=None, hackrf=None, clock=time.monotonic)`
    - `.collect() -> tuple[dict, list[str]]` (same shape as `WiFiScanCollector.collect`);
    - `position` is `(lat, lon)` or None.
  - Result `metrics['band_survey']` (schema 1):
    - `{'schema': 1, 'duration', 'threshold_db', 'floor_percentile': 20, 'level_unit': 'relative dB (uncalibrated HackRF)', 'profiles': [...], 'notes': [...]}`;
    - each profile: `{'key','title','status': 'complete'|'failed','error': str|None,'band_level_only','ranges': [{'min_mhz','max_mhz','bin_width_hz','sweeps','elapsed_s','csv'}],'channels': [...],'band_level': dict|None,'noaa': [{'channel','state','busy_pct','candidates': [...]}]|None}`.
  - For `land_mobile`, `channels == []`, `band_level` is set, and no frequency appears anywhere in the profile dict except the range edges.
  - Scalar metrics:
    - `band_survey_noaa_heard` (int; count of 'Heard');
    - `band_survey_<key>_busiest_pct` for every complete non-band-level profile;
    - `band_survey_land_mobile_busy_pct`.
  - Rate store: `root / 'wireless-sweep-rates.json'`, `{"<min>-<max>@<bin_hz>": sweeps_per_second}`.

- [ ] **Step 1: Write the failing tests** (`BandSurveyCollectorTests`). They use a fake `hackrf` object whose `sweep_range` writes a synthetic `hackrf_sweep` CSV (same format as the existing HackRF tests' fixtures) and returns a `SweepSummary`, plus a fake `clock`.
  - **No HackRF:** with no HackRF present (`info()` returns `sdr_present` False), `collect()` returns `({}, ['Band survey not run: no HackRF detected. Connect one and check Configuration › RF receiver.'])`.
  - **NOAA only:** a 2 s clock yields a profile with `status == 'complete'`, 7 channels, a `noaa` list of 7, and `band_survey_noaa_heard` matching the fixture.
  - **Land mobile:** the result has `channels == []` and `band_level` keys `{'busy_pct','peak_excess_db','sweeps'}`. `json.dumps` of the profile contains no frequency string other than the range edges `"150"`, `"174"`, `"450"` and `"470"` (`test_land_mobile_has_no_channel_detail`).
  - **Sweep counts follow the budget and rate store:** with a stored rate of 10 sweeps/s for NOAA and a 21.8 s budget, the fake receives `sweeps == 218` (via the `sdr_config` copy passed to it) and `timeout_s == min(120, 3*21.8+10)`. After a run where the clock shows 10 s for 218 sweeps, the store holds 21.8.
  - **Budget split:** a 300 s budget for one range is split into three calls of 100 s each, and their CSVs are analysed together.
  - **`test_timeout_lowers_stored_rate`:** the fake raises `RuntimeError('hackrf_sweep timed out after 75 s; …')`. The profile is `status 'failed'` with that error, other profiles still run, and the stored rate becomes `sweeps/timeout`.
  - **Survey-length note:** every result notes "Survey length: Standard (about 120 s with every profile selected); actual time is recorded per range."
- [ ] **Step 2: Run them and watch them fail.**
  - Run: `… -m unittest test_band_survey`
  - Expected: `ModuleNotFoundError`.
- [ ] **Step 3: Implement.**
  - **Sweep count:**
    - with no stored rate, the default rate is `20.0 / max(1, ceil(span_mhz / 20))` sweeps/s;
    - `sweeps = clamp(round(rate * range_budget), 3, 10000)`;
    - each range's budget is the profile budget split equally across its ranges.
  - **Calls:**
    - each call uses `dataclasses.replace(sdr_config, bin_width_hz=profile.bin_width_hz, sweeps=n)` and a fresh `HackRFCollector`, unless `hackrf` is injected;
    - `timeout_s = min(120, 3 * call_budget + 10)`;
    - split into `ceil(range_budget / 100)` calls.
  - **Analysis:** load `load_samples(csv, min, max)` for each CSV and concatenate per bin, then run `per_sweep` and the Task 2 functions.
  - **NOAA candidates:** add these only when both `position` and `reference` are given.
  - **Informational note:** add a note, not a finding, for any 2.4 GHz Zigbee/Thread channel with busy % ≥ 25: "2.4 GHz: Zigbee/Thread channel N busy X% of sweeps; overlaps Wi-Fi channel(s) …. Observation, not a cause."
- [ ] **Step 4: Run the tests again.** Expected: OK.
- [ ] **Step 5: Commit.** Message: "Wireless survey: band survey collector".

### Task 5: NOAA transmitter reference

**Files:**
- Create: `src/veilbreaker/noaa_reference.py`, `src/veilbreaker/noaa_reference_ui.py`
- Modify: `src/veilbreaker/gui.py`: a "NOAA Weather Radio transmitters…" button in Configuration › Offline data, opening `NOAAReferenceDialog(self.config.root, self)`.
- Test: `tests/test_noaa_reference.py`

**Interfaces:**
- Produces:
  - `FREQUENCIES = (162.400, 162.425, 162.450, 162.475, 162.500, 162.525, 162.550)`
  - `parse_csv(text: str) -> list[dict]`: rows of `call_sign, frequency_mhz, site, latitude, longitude, power_w (float|None), source (str)`. Raises `ValueError("Row N: …")`.
  - `import_reference(root: Path, csv_path: Path, source_text: str) -> dict`: writes `root/'noaa-weather-radio'/'transmitters.json'` atomically (`recovery.atomic_json`) with `{'schema': 1, 'label': 'operator-supplied reference', 'imported', 'source', 'file_name', 'sha256', 'transmitters'}`.
  - `load_reference(root) -> dict | None`: None if missing or invalid.
  - `candidates(reference, frequency_mhz, lat, lon, limit=3, radius_km=150.0) -> list[{'call_sign','site','distance_km','bearing_deg','power_w'}]`: nearest first. Uses `geodesy.distance_bearing(lon1, lat1, lon2, lat2)`; distance rounded to 0.1 km, bearing to 1°.

- [ ] **Step 1: Write the failing tests** (`NOAAReferenceTests`).
  - **Candidates:** point (34.7, −86.6); T1 162.475 at (34.7, −86.4); T2 162.475 at (35.9, −86.6); T3 162.475 at (36.1, −86.6); T4 162.400 at (34.7, −86.5).
    - `candidates(ref, 162.475, 34.7, -86.6)` gives call signs `['T1','T2']`;
    - T1's distance is ≈ 18.3 km (delta 0.2) with bearing 90;
    - T3 (≈ 155.7 km) is excluded.
  - **Errors:** frequency 162.6 raises `ValueError` matching `^Row 2: frequency`; latitude 95 raises with "latitude"; call sign "K#1" raises.
  - **`test_normalises_common_spreadsheet_output`:** a BOM, `\r\n`, an extra column, a lower-case `kec61` and `162.4` all parse, giving `call_sign 'KEC61'` and `frequency_mhz 162.4`.
  - **Import round-trip:** the stored SHA-256 equals `hashlib.sha256(file bytes)` and the label is "operator-supplied reference".
  - **Corrupt store:** a corrupt store gives `load_reference(root) is None`.
  - **Dialog (offscreen):** `NOAAReferenceDialog` shows "No transmitter list imported." before import and "N transmitters · SHA-256 abcdef12… · source: …" after. A validation error is shown in the dialog and nothing is written.
- [ ] **Step 2: Run them and watch them fail.**
  - Run: `… -m unittest test_noaa_reference`
  - Expected: `ModuleNotFoundError`.
- [ ] **Step 3: Implement both modules and the Offline data button.** Accept `frequency_mhz` matching a member of `FREQUENCIES` within 0.0005. Read the file as `utf-8-sig`.
- [ ] **Step 4: Run the tests again.** Expected: OK.
- [ ] **Step 5: Commit.** Message: "Wireless survey: operator-imported NOAA transmitter reference".

### Task 6: Passive Bluetooth LE scan

**Files:**
- Create: `src/veilbreaker/ble_scan.py`
- Modify:
  - `pyproject.toml`: a `bluetooth = ["bleak==3.1.0"]` extra;
  - `tools/third_party_notices.py`: `EXTRAS = ('desktop', 'terrain', 'bluetooth')`;
  - `.github/workflows/build.yml`: install `.[desktop,build,terrain,bluetooth]`;
  - `requirements-build-windows.txt`: `bleak==3.1.0`, `winrt-runtime==4.2.1`, and the eight `winrt-windows-*` packages bleak lists, each `==4!10.0.28000.3231`;
  - `Veilbreaker.spec`: add `collect_submodules('bleak')` (or the bleak hidden imports `bleak.backends.winrt.scanner`, `bleak.backends.bluezdbus.scanner`) to hiddenimports.
- Test: `tests/test_ble_scan.py`

**Interfaces:**
- Produces:
  - `Advert(address, address_type, name, manufacturer_ids: tuple[int,...], service_uuids: tuple[str,...], appearance: int|None, tx_power: int|None, rssi: int, t: float, beacon: str|None)`
  - `shorten(address: str) -> str`
  - `beacon_kind(manufacturer_data: dict[int, bytes], service_data: dict[str, bytes]) -> str|None`
  - `category(advert) -> tuple[str, str]`
  - `summarise(adverts, seconds: int, passive: bool) -> dict`
  - `ble_csv(result, include_names=False) -> str`
  - `class ScanUnavailable(Exception)`
  - `passive_scan(seconds: int) -> list[Advert]`
  - `advert_from_bleak(device, adv, t) -> Advert`
  - `BLEScanCollector(seconds, scan=passive_scan).collect() -> tuple[dict, list[str]]`
  - Metrics: `ble_scan` (dict), `ble_device_count`, `ble_beacon_count`, `ble_strongest_rssi_dbm`, `ble_scan_seconds`, `ble_passive`

**Exact rules:**
- `shorten('ac:23:3f:a1:b2:c3') == 'AC:23:3F:xx:xx:xx'`. Anything that is not 6 hex octets gives `'unknown'`.
- iBeacon: company 0x004C with data starting `02 15` and length ≥ 23. Eddystone: service data key `0000feaa-0000-1000-8000-00805f9b34fb`.
- Categories:
  - a beacon kind gives `('beacon', 'iBeacon frame' | 'Eddystone frame')`;
  - otherwise appearance category (`appearance >> 6`):
    - {1, 2} → 'phone or computer';
    - {3, 13, 17, 18} → 'wearable';
    - {33, 34, 37, 41} → 'audio';
    - {12, 14, 16, 21, 49} → 'sensor';
    - other non-zero → 'other';
  - otherwise 16-bit service IDs:
    - 0x180D, 0x1814, 0x1816 → 'wearable';
    - 0x1809, 0x1810, 0x181A → 'sensor';
    - 0x184E, 0x1850 → 'audio';
  - otherwise `('unknown', 'no appearance or recognised service')`.
  - The rule text names the value used, e.g. `'appearance category 3'` or `'service 0x180D'`.
- Result:
  - `{'schema': 1, 'scan_seconds', 'passive': True, 'device_count', 'beacon_count', 'category_counts', 'strongest_rssi_dbm', 'rssi_unit': 'dBm, adapter-reported, uncalibrated', 'devices': [...], 'notes': [...]}`;
  - device rows: `short_address, address_type, random_address (bool|None), name, company_ids ['0x004C'], services ['0x180D' | full UUID], appearance, tx_power, rssi_min, rssi_median, rssi_max, adverts, first_s, last_s, category, category_rule`, sorted by `rssi_max` descending;
  - the notes always include "About N devices: a device that changes its address appears more than once, and devices that did not advertise during the scan are missed." and "Company and service IDs are shown as numbers."

- [ ] **Step 1: Write the failing tests** (`BLESummaryTests`, `BLEScanCollectorTests`). Build `Advert`s directly.
  - **Grouping:** three adverts from one address with RSSI −70, −60 and −65 give one device with min −70, median −65, max −60 and `adverts` 3.
  - **Categories:** each mapping above gets one assertion, including the iBeacon frame (`0x004C: bytes([0x02, 0x15]) + bytes(21)`).
  - **`test_no_full_address_in_result`:** none of the scan's full addresses appears anywhere in `json.dumps(result)` (using upper- and lower-case and dash variants). The scan uses two devices, one named `"AC:23:3F:A1:B2:C3 sensor"`; assert on the `short_address` fields, and assert the name is kept verbatim.
  - **CSV:** `ble_csv(result)` has no `name` column. `ble_csv(result, include_names=True)` has it.
  - **No scanner:** `BLEScanCollector(20, scan=fake_raising(ScanUnavailable('passive scanning requires BlueZ 5.56 with experimental features')))` gives `({'ble_passive': False}, ['Passive Bluetooth scanning is not available on this system: passive scanning requires BlueZ 5.56 with experimental features'])`.
  - **`test_backend_exception_becomes_unavailable_note`:** a scan raising `OSError('adapter off')` gives the same shape of note, with "adapter off".
  - **Normal scan:** `ble_device_count == 2`, `ble_scan_seconds == 20` and `ble_passive is True`.
  - **`advert_from_bleak`:** it is tested with simple fake objects:
    - Linux style: `platform_data = (path, {'Appearance': 0x00C0, 'AddressType': 'random'})` gives appearance 192 and `random_address True`;
    - Windows style: `platform_data[1]` carries `.advertisement.data_sections` with a type 0x19 section `b'\xc0\x00'` and `.bluetooth_address_type == 1`;
    - missing or odd platform data gives None for both, with no exception.
  - **`test_never_requests_active_scanning`:** patch a fake `bleak` module into `sys.modules` and assert `BleakScanner` is constructed with `scanning_mode='passive'`; on Linux, `bluez` carries `or_patterns`. A `BleakError` from the constructor becomes `ScanUnavailable` with no second construction.
- [ ] **Step 2: Run them and watch them fail.**
  - Run: `… -m unittest test_ble_scan`
  - Expected: `ModuleNotFoundError`.
- [ ] **Step 3: Implement.**
  - **Running the scan:** `passive_scan` runs `asyncio.run(_scan(seconds))` inside a new `threading.Thread` it starts and joins (timeout `seconds + 15`).
  - **Platform and library checks:** it raises `ScanUnavailable` on macOS ("macOS does not support passive Bluetooth scanning"), when bleak is missing ("the Bluetooth library (bleak) is not installed"), and on any exception from the scanner.
  - **Detection:** collect adverts via `detection_callback`. Linux `or_patterns` (`bleak.args.bluez.OrPattern`) match the AD Flags type with values 0x02, 0x04, 0x05, 0x06, 0x1A and 0x1E.
  - **Full addresses:** use full addresses only as dict keys inside `summarise` and discard them.
- [ ] **Step 4: Run the tests again, then the third-party notices tests** (`ls tests | grep -i notice`).
  - Run: `… -m unittest test_ble_scan test_third_party_notices`
  - Expected: OK. bleak is not installed in the test venv; the notices tests must still pass. If they enumerate extras, update their expectation with a ruling.
- [ ] **Step 5: Commit.** Message: "Wireless survey: passive Bluetooth LE scan (bleak, optional)".

### Task 7: Run, CLI, survey and readiness wiring

**Files:**
- Modify `src/veilbreaker/core.py`:
  - `run(..., band_survey: bool = False, ble_scan: bool = False, ...)`;
  - CLI flags `--band-survey` and `--ble-scan` next to `--wifi-scan`, passed through at the `run(...)` call;
  - the new scalar keys added to the metric type sets near line 231.
- Modify `src/veilbreaker/survey.py`: add `band_survey` and `ble_scan` to `FLAGS`.
- Modify `src/veilbreaker/survey_flow_ui.py`: labels 'Band survey' and 'Nearby Bluetooth'.
- Modify `src/veilbreaker/readiness.py`: rows for both options.
- Modify `src/veilbreaker/survey_metrics.py`: the new `METRICS` entries.
- Test: `tests/test_wireless_run.py`

**Interfaces:**
- Consumes: `BandSurveyCollector` (Task 4), `BLEScanCollector` (Task 6), `noaa_reference.load_reference` (Task 5).
- Produces:
  - **Survey map metrics:** these `survey_metrics.METRICS` entries:
    - `'ble_device_count': ('Bluetooth devices (lower bound)', 'devices')`;
    - `'ble_strongest_rssi_dbm': ('Strongest Bluetooth signal', 'dBm')`;
    - `'band_survey_noaa_heard': ('NOAA channels heard', 'channels')`;
    - `'band_survey_ism2400_busiest_pct': ('2.4 GHz busiest channel', '%')`;
    - `'band_survey_ism915_busiest_pct': ('902–928 MHz busiest channel', '%')`;
    - `'band_survey_land_mobile_busy_pct': ('Land mobile band activity', '%')`.
  - **Readiness items:**
    - for `band_survey`: 'hackrf_info', 'hackrf_sweep', 'Band profiles' and 'HackRF connection';
    - for `ble_scan`: 'Bluetooth library' (Available/Missing, from `importlib.util.find_spec('bleak')`) and 'Bluetooth adapter':
      - Windows: 'Untested', "Passive scanning is supported by Windows; the adapter must be on.";
      - Linux: 'Untested', "Needs BlueZ 5.56 or later with experimental features enabled (bluetoothd --experimental) and kernel 5.10 or later.";
      - macOS: 'Missing', "macOS does not support passive Bluetooth scanning."

- [ ] **Step 1: Write the failing tests.**
  - **Band survey:** `run(band_survey=True)` with `BandSurveyCollector` patched to a fake returning `({'band_survey': {...}, 'band_survey_noaa_heard': 2}, ['n'])` stores both in the run's `metrics.json`. The note appears as `band_survey: n`. `sdr_summaries.json` is absent (sweeps are kept separate).
  - **Both selected:** with `sdr=True` as well, the HackRF collector is called before the band survey. Patch both and record the order.
  - **Bluetooth:** `run(ble_scan=True)` with `BLEScanCollector` faked puts `ble_scan` in `metrics.json` with names present (run evidence keeps names).
  - **Position:** when the passive metrics carry `gps_lat`/`gps_lon`, the fake receives `position=(lat, lon)`.
  - **Flags:** `survey.FLAGS` contains both new flags, and `validate_steps` accepts them.
  - **CLI:** `--band-survey --ble-scan` parse to True.
  - **Readiness:** for `{'ble_scan': True}` with `platform.system` patched to 'Darwin', the 'Bluetooth adapter' row is 'Missing'.
- [ ] **Step 2: Run them and watch them fail.**
  - Run: `… -m unittest test_wireless_run`
  - Expected: TypeError (unexpected keyword argument).
- [ ] **Step 3: Implement.** In `run`:
  - place the band survey block immediately after the existing `if sdr or self.config.sdr.enabled:` block;
  - place the BLE block after `wifi_scan`;
  - use `self.acquisition.collect` with `expected=(("band_survey_noaa_heard",),)` when `noaa` is among the profiles (otherwise `()`), and `(("ble_device_count",),)`.
- [ ] **Step 4: Run the new tests plus `test_survey*`, `test_readiness*` and the CLI tests.** Expected: OK.
- [ ] **Step 5: Commit.** Message: "Wireless survey: run options, CLI, survey flags and readiness".

### Task 8: Investigate sections, run cards and Configuration section

**Files:**
- Create: `src/veilbreaker/wireless_survey_ui.py`
- Modify `src/veilbreaker/gui.py`:
  - `RESULT_GROUPS` gains `("Wireless survey", ("Band activity", "Nearby Bluetooth"))` after "Radio and location";
  - `CONFIGURATION_GROUPS[1]` becomes `("Receiver", ("RF receiver", "Wireless survey"))`;
  - run cards, readiness item map, `update_run_plan`, `shown_in`, and result display.
- Test: `tests/test_wireless_survey_ui.py`

**Interfaces:**
- Consumes: the result dicts from Tasks 4 and 6, `channels()` (Task 1), `spectrum_traces.load_samples`/`traces`, `ble_csv`.
- Produces:
  - `BandActivityPanel.show_survey(result: dict | None, artifact_dir: Path | None)`
  - `BluetoothPanel.show_scan(result: dict | None)`
  - `WirelessSurveySettings.load(config)` / `.values() -> dict` (keys as `WirelessSurveyConfig`)
  - Run cards:
    - `("band_survey", "Band survey", "Receive-only HackRF sweeps of the selected band profiles.")`;
    - `("ble_scan", "Nearby Bluetooth", "Passive listening; nothing is sent.")`;
    - icons: reuse the existing names used by `sdr` and `wifi_scan`.

**Copy fixed by this plan:**
- Band activity, no result: "No band survey in this run. Select Band survey in the run options; it needs a HackRF."
- Land mobile card: "Band-level numbers only. Activity on individual channels in these bands is not shown: they carry police, fire and other public-safety radio."
- NOAA, no reference: "Import a NOAA transmitter list in Configuration › Offline data to list candidate transmitters."
- NOAA, no position: "This run has no position, so no candidate transmitters are listed."
- Candidate suffix: "candidate transmitter, not confirmed: Veilbreaker does not decode the station identification".
- Chart axis: "relative dB (uncalibrated)".
- Nearby Bluetooth, no result: "No Bluetooth scan in this run. Select Nearby Bluetooth in the run options."
- Export checkbox: "Include device names" (unchecked by default), tooltip "Names such as 'Jesse's iPhone' identify people. Leave this off for reports you share."

- [ ] **Step 1: Write the failing tests** (offscreen):
  - **Profiles:** `show_survey` with a two-profile fixture (`noaa` and `land_mobile`) lists both profiles.
  - **NOAA:** selecting `noaa` fills a 7-row table and the NOAA card.
  - **Land mobile:** selecting `land_mobile` hides the chart and table, and shows the land-mobile copy with `busy_pct` and `peak_excess_db` only.
  - **Chart traces:** the chart reads traces from a fixture CSV in a temp artifact dir; assert that `chart.frequencies` is non-empty.
  - **Bluetooth table:** `BluetoothPanel.show_scan(fixture)` fills a 2-row table with the short address in column 0.
  - **Export:** writing to a temp path calls `ble_csv` with `include_names=False` by default, and `True` when the box is ticked.
  - **Settings:** `WirelessSurveySettings.load(cfg)` then `values()` round-trips, and saving through the main window persists `config.wireless`.
  - **Main window:**
    - has sections named "Band activity" and "Nearby Bluetooth";
    - has flag checkboxes `band_survey` and `ble_scan`;
    - `show_result` with a payload containing both dicts calls both panels;
    - the Metrics table shows "Shown in the Band activity section" and "Shown in the Nearby Bluetooth section".
- [ ] **Step 2: Run them and watch them fail.**
  - Run: `… -m unittest test_wireless_survey_ui`
  - Expected: `ModuleNotFoundError`.
- [ ] **Step 3: Implement.**
  - **Chart:** a custom `QWidget` in the existing theme. It draws median and max traces, with channel spans shaded teal (`#2a8f88`) with alpha scaled by busy %. It has accessible names on every control.
  - **Saving:** the Configuration section saves through the same path the "RF receiver" section uses.
- [ ] **Step 4: Run the tests again, plus `test_gui*`, and run the layout check.**
  - Run: `… -m unittest test_wireless_survey_ui` plus the existing GUI test modules.
  - Run: `tools/gui_screenshots.py` (or the existing screenshot tool) at 1280×720, 1366×768 and 1920×1080, at 100% and 125%, for both new sections and the Configuration section. Look at each image yourself.
  - Expected: OK, with no clipped controls.
- [ ] **Step 5: Commit.** Message: "Wireless survey: Investigate sections, run cards and settings".

### Task 9: Survey report section

**Files:**
- Modify `src/veilbreaker/survey_report.py`:
  - add `wireless_html(session, wireless=None, reference=None)`;
  - add a `wireless=None` parameter to `report_html`, inserted after the instrument section.
- Modify the GUI caller that builds `report_html(..., instruments=...)` so it also passes `wireless` (a list of `{'label', 'placement', 'metrics'}` per step, from the stored run metrics) and `reference=load_reference(config.root)`.
- Test: `tests/test_survey_wireless_report.py`

**Interfaces:**
- Consumes: the `band_survey` and `ble_scan` dicts (Tasks 4 and 6), `noaa_reference.candidates` (Task 5).
- Produces: an HTML section "Wireless survey" with one row per point:
  - point label;
  - NOAA channels heard, each with up to 3 candidates computed from the point's placement when it has one;
  - the busiest channel and busy % per profile;
  - land mobile as band busy % only;
  - Bluetooth device count and category counts.

  There are never any names or addresses.

- [ ] **Step 1: Write the failing tests.**
  - **Contents:** a session with two points and metrics fixtures renders "NOAA channels heard", "candidate transmitter, not confirmed" and the category counts.
  - **No identifying data:** the HTML contains neither a fixture device name nor a short address (`test_report_has_no_names_or_addresses`).
  - **Land mobile:** it shows "Land mobile" with a % but no MHz value other than the band edges.
  - **Empty:** with no wireless data, the section is omitted.
- [ ] **Step 2: Run them and watch them fail.**
  - Run: `… -m unittest test_survey_wireless_report`
  - Expected: ImportError or AttributeError.
- [ ] **Step 3: Implement**, escaping all text with the module's existing `text()` helper.
- [ ] **Step 4: Run the tests again, plus `test_survey_report*`.** Expected: OK.
- [ ] **Step 5: Commit.** Message: "Wireless survey: survey report section".

### Task 10: Field library, documentation, gate, CI and handoff

**Files:**
- Modify:
  - `src/veilbreaker/references/rf.py`: three articles;
  - `tests/test_field_library_content.py`: `DECEMBER_23_ARTICLES` gains the three slugs;
  - `README.md`: a bullet, with the article count 53 → 56;
  - `FEATURE_MATRIX.md`: a "Wireless survey" row, references 56, records 91;
  - `docs/hardware-support.md`: Bluetooth adapter rows for Windows and Linux, plus a HackRF band-survey note;
  - `docs/qualification/field-acceptance-protocol-1.0.md`: §13 "Wireless survey", WS-1…WS-10; Sign-off becomes §14;
  - `field-acceptance-results-template.md`: WS rows;
  - `docs/qualification/1.0-readiness-2026-12-23.md`: a row;
  - `docs/planning/AGENT_HANDOFF.md`: complete the entry.
- Create: `docs/wireless-survey.md`, the user guide.

**Articles** (the standard headings and the reviewed-date convention of the existing December 23 article):
- `surveying-other-wireless-bands`, "Surveying other wireless bands";
- `noaa-weather-radio`, "NOAA Weather Radio";
- `ble-advertising`, "Bluetooth Low Energy advertising".

**Field acceptance WS steps:**
1. NOAA at a known location, compared with a weather radio.
2. NOAA candidates with an imported list.
3. 2.4 GHz with a Zigbee/Thread device on and off.
4. 902–928 MHz near a LoRa or Z-Wave device.
5. Land mobile shows band-level numbers only.
6. BLE in a quiet room versus a busy one.
7. Linux passive scan refused, with no active fallback.
8. No HackRF.
9. No Bluetooth adapter.
10. Quick, Standard and Thorough timing recorded.

**Steps:**
- [ ] **Step 1: Write the failing test.** The field-library content test lists the three slugs and checks each article's headings and one fragment each: "passive", "not proof of absence" and "162.400".
- [ ] **Step 2: Run it and watch it fail.**
  - Run: `… -m unittest test_field_library_content`
  - Expected: FAIL, article missing.
- [ ] **Step 3: Write the articles and docs.**
- [ ] **Step 4: Run the full gate.**
  - Run: `PYTHONPATH=tests:src QT_QPA_PLATFORM=offscreen FONTCONFIG_FILE=… python -c "import sys; from pathlib import Path; sys.path.insert(0,'tools'); from build_release import run_source_tests; run_source_tests(Path('tests').resolve())"`, and sum the "Ran N tests" lines.
  - Expected: all OK. The total is 1,288 plus the new tests, with 1 skip.
- [ ] **Step 5: Commit, push and check CI.**
  - Commit the docs and handoff.
  - Push: `git push origin claude/sleepy-maxwell-cb546k`.
  - Check CI: `gh api "repos/floyd1551/veilbreaker_desktop/actions/runs?head_sha=<sha>"` until complete.
  - Expected: Windows and Linux succeed, and the Windows installer artifact includes bleak and winrt in `third-party-notices`.
- [ ] **Step 6: Install on the owner's PC** (durably authorized: "You can replace my install at any time"). Do this only if jcf-win is reachable. Follow the previous install procedure: hash-check `offline-data` and owner files before and after, check that `history` is identical, run `selftest`.
  - If jcf-win is unreachable, say so in the handoff and the final message, and do not report the install as done.

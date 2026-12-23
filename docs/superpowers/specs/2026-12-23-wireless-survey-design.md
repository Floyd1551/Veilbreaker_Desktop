# Wireless survey: band activity, NOAA Weather Radio and nearby Bluetooth

Date: 2026-12-23. Owner: Jesse Floyd. Status: approved by the owner 2026-12-23 ("Continue with your recommendations"), with the five decisions below.

## Intent

The owner wants Veilbreaker to survey the other wireless technologies at a site, not only Wi-Fi and cellular. It does not have to explain a connection problem. The aim is a picture of the site's radio environment:

- which technologies are present;
- how busy each band and channel is;
- which broadcasts reach the site.

Results are recorded at survey points next to the existing Wi-Fi and cellular results.

The owner's words:
- "Any major applicable type."
- "the NOAA bands in the 163 range would be good" (NOAA Weather Radio, 162.400–162.550 MHz).
- "Bluetooth looks ok, but I don't want it to be like a hacker surveillance platform."

The owner chose approach A (below). They accepted the band list and the rules in "Anti-goals" ("That sounds perfectly fine").

## Goals

1. **Band activity.** A new Investigate section runs receive-only HackRF sweeps over a chosen set of band profiles. For each band it shows activity, and for each channel it shows how busy the channel was, using the channel grids the band is known to use.
2. **NOAA Weather Radio.** Activity on each of the seven WX channels. If the operator has imported a transmitter reference, each heard channel also gets the most likely transmitters, labelled as candidates.
3. **Nearby Bluetooth.** A timed *passive* BLE scan from the computer's own Bluetooth adapter. It lists what nearby devices broadcast publicly, summarised by category.
4. **Surveys.** Both are new run options and survey options, like Nearby Wi-Fi:
   - each produces saved evidence and survey-point metrics;
   - each can be used as a map metric;
   - each has report and export entries.
5. **Documentation.** A user guide, hardware-support rows, FEATURE_MATRIX rows, field acceptance steps, and field-library articles.

## Non-goals (now)

- A live, continuous monitor or waterfall. This is approach B, which can be built later on top of this.
- Audio playback of NOAA Weather Radio, and decoding its SAME alert headers.
- Zigbee/Thread/Z-Wave/LoRa packet reception. That needs radios the owner does not have, and it is decoding (see Anti-goals).
- Classic Bluetooth discovery, active BLE scanning, and connecting to devices to read their services (GATT). All three transmit.
- Any change to the Android companion, or to shared contracts other than the additive survey options below.
- macOS. Passive BLE scanning is not supported there.

## Anti-goals: "not a hacker surveillance platform"

These rules are binding. A build that breaks one fails, even if it works.

1. **Listen only.**
   - Never transmit, connect, pair, probe or send scan requests.
   - The BLE scan is passive. If passive scanning is unavailable, the scan reports "not available" and **never falls back to active scanning**.
   - HackRF sweeps stay receive-only, with the amplifier and antenna power off by default, as today.
2. **No decoding of contents.**
   - Band activity shows that energy is present in a band or channel, never what it carries.
   - The only content read is what a BLE advertisement publicly declares and the operating system already parses: name, manufacturer ID, service IDs, transmit power and appearance.
   - Nothing is read from inside manufacturer data beyond its 16-bit company ID. The only exception is the widely published, documented beacon frame formats used to name a category (iBeacon, Eddystone); identifiers inside them are not stored.
3. **Survey places, not people.**
   - No feature follows a particular device over time or across scans or surveys.
   - There are no "watch for this device" alerts, no device history and no "find this device".
   - Comparisons are by counts and categories, never by device identity.
4. **Minimise identifying data.**
   - Saved evidence stores a Bluetooth address only in shortened form (first three bytes, the rest masked: `AC:23:3F:xx:xx:xx`).
   - Full addresses are used only in memory during one scan, to group repeated advertisements.
   - Reports and exports leave out device names by default, because names such as "Jesse's iPhone" identify people. A per-export choice can include them. Saved evidence keeps names, so the operator can see them in the app. **Owner decision:** the run's automatic evidence ZIP counts as saved evidence (the operator's own records) and keeps names. Reports and exports are what get handed to others, and they leave names out by default.
5. **Land-mobile radio (150–174, 450–470 MHz) is shown as band activity only**, the same as every other band. These bands carry police and fire radio. No listing or labelling of individual users or agencies.

   **Owner decision:** for 150–174 and 450–470 MHz, show only band-level numbers:
   - how busy the band was overall, and its peak level above the floor;
   - no per-channel chart, no peak-frequency list and no bin-level output in the section, reports or exports;
   - the sweep uses a coarse 100 kHz bin width.

   The raw sweep CSV is still saved as evidence.

## Constraints

- **Value types.** Show which values are measured, calculated, estimated, inferred, operator-stated or unknown:
  - HackRF levels are relative dB, not dBm.
  - Bluetooth RSSI is the adapter's reported dBm, which is uncalibrated.
  - "Busy %" is calculated.
  - Device categories are inferred.
  - Transmitter matches are candidates.
- **Absence of evidence.** "Not detected" never means "not present". The antenna, gain, sweep length and location all limit detection, and the text says so.
- **Offline-first.** Nothing needs the internet at survey time.
- **Hardware is modular.** With no HackRF, or no Bluetooth adapter (or one without passive support), the option shows as unavailable with a readable reason. Nothing else breaks.
- **One HackRF at a time.** Band profiles run one after another in a run. This feature does not share the HackRF with other HackRF use in the same run.
- **High-conflict files.** Edits to `core.py`, `gui.py`, survey modules and the tool registry follow the coordination rules: declare the work in `docs/planning/AGENT_HANDOFF.md`, keep changes additive, and record shapes in the handoff.
- **Layouts.** Check at 1280×720, 1366×768 and 1920×1080, at 100% and 125%.
- **No version bumps.**

## Approaches considered

- **A. Survey profiles on what exists (chosen).**
  - Band profiles run through the existing HackRF sweep collector and the existing US band plan, which already lists NOAA WX1–WX7, FM, 902–928 MHz ISM, LoRa and Bluetooth.
  - Bluetooth is a new collector shaped like Nearby Wi-Fi.
  - Results flow through runs, evidence bundles, reports, surveys and the map unchanged.
  - Trade-off: no live view. Each profile is a sweep that takes seconds.
  - Chosen because it fits surveying places and keeps every result traceable to saved evidence.
- **B. Live wireless monitor**, like the radar panel. Rejected for now: it duplicates the HackRF handling, needs a second capture format, and stays outside runs.
- **C. Spectrum overlays only.** Rejected: no survey-point results, no map, no NOAA match.

## Design

### Band profiles

A profile is one sweep with its own fixed settings and a channel grid. Ranges are whole MHz, because `hackrf_sweep` accepts only whole MHz (`HackRFCollector._validate` in `core.py`).

The current SDR configuration has one bin width for all ranges (`SDRConfig.bin_width_hz`). Profiles carry their own bin width and sweep count, and they run the existing `HackRFCollector.sweep_range` with a per-profile copy of the SDR settings. Gains, amplifier and antenna power still come from Configuration. The stored `SDRConfig` shape does not change.

**Survey length (owner decision).**
- Three durations: **Quick** (about 30 s), **Standard** (about 2 min, the default) and **Thorough** (about 5 min), chosen in Configuration.
- These are totals with every profile selected. Each profile gets a sweep count scaled to its share. In Standard, NOAA and 2.4 GHz get about 20 s each and the rest less.
- The builder sets the exact sweep counts per profile and duration from measured sweep rates, and records them in the result.
- Each range still respects the existing 120 s timeout. A profile that would exceed it is split into repeated sweeps.

| Profile | Sweep (MHz) | Bin width | Channel grid (nominal) | Notes |
|---|---|---|---|---|
| NOAA Weather Radio | 162–163 | 5 kHz | WX2 162.400, WX4 162.425, WX5 162.450, WX3 162.475, WX6 162.500, WX7 162.525, WX1 162.550; 25 kHz each | Names as in the band plan |
| 433 MHz devices | 433–435 | 10 kHz | 433.92 MHz marker; band 433.05–434.79 | Common for remote sensors and fobs |
| 902–928 MHz ISM | 902–928 | 25 kHz | LoRaWAN US915: 64×125 kHz uplink from 902.3 MHz in 200 kHz steps, 8×500 kHz uplink from 903.0 MHz in 1.6 MHz steps, 8×500 kHz downlink from 923.3 MHz in 600 kHz steps. Z-Wave US markers at 908.42 and 916.0 MHz | Utility meters and many sensors also use this band |
| 2.4 GHz | 2400–2484 | 100 kHz | IEEE 802.15.4 (Zigbee/Thread) ch 11–26: centre 2405 + 5·(k−11) MHz, 2 MHz wide. BLE 40 channels, 2402–2480 MHz, 2 MHz apart; advertising channels 37 = 2402, 38 = 2426, 39 = 2480 MHz. Wi-Fi ch 1–13: 2412 + 5·(n−1) MHz, 20 MHz | Grids overlap; overlaps are not additive |
| 5.8 GHz ISM | 5725–5875 | 250 kHz | Wi-Fi UNII-3 channels 149–177 (20 MHz) | |
| FM broadcast | 88–108 | 25 kHz | 200 kHz channels at 88.1 + 0.2·k MHz | |
| Broadcast TV | 54–88, 174–216, 470–608 (three ranges) | 100 kHz | 6 MHz US TV channels 2–36 (no 72–76 MHz) | |
| ADS-B / UAT | 1085–1095, 975–981 | 25 kHz | 1090 MHz and 978 MHz markers | Activity only |
| Land-mobile radio | 150–174, 450–470 | 100 kHz | none (band-level numbers only) | Anti-goal 5 |

- **Band-plan entries.** Missing band-level entries go into `assets/us-band-plan.json`, each with a source URL like the existing entries: 433 MHz, Z-Wave markers, broadcast TV, ADS-B/UAT and land-mobile ranges. *Builder's call (agent):*
  - **Channel grids live in code,** in a new `wireless_profiles` module: a formula per grid (first centre, spacing, width, count), anchored to the enclosing band-plan entry by label.
  - **The band-plan format does not change,** and per-channel rows are not added, so existing SDR band summaries, `sdr_bands.csv` and the spectrum overlay stay as they are.
  - **Profiles always use the bundled US plan,** not an operator-imported plan.
- **Activity per channel (calculated).**
  - For each sweep: the channel's peak bin, relative to the profile's noise floor for that sweep. *Builder's call (agent):* the floor is the **20th percentile** of all bins in the profile's range, not the median, because in a crowded TV, FM or 2.4 GHz band more than half the bins can be occupied. The percentile is recorded with the result.
  - **Busy %** is the share of sweeps where that difference exceeded the threshold. The default threshold is 10 dB, adjustable in the section, like the existing spectrum occupancy threshold.
  - Each channel reports:
    - peak relative level (dB above floor);
    - busy %;
    - how many sweeps covered it;
    - coverage (full, partial or none, from `band_summary`).
- **States.** "Active", "Quiet in this capture" or "Not covered". Never "absent".

### NOAA Weather Radio

- Each WX channel shows its peak level above the floor, its busy %, and a state: "Heard" (busy % ≥ 50%), "Weak or intermittent" (> 0 and < 50%) or "Not detected in this capture".
- **Transmitter reference.** No NWS download with transmitter coordinates could be found or verified. The station listing pages load their tables with JavaScript, and no CSV or JSON export was found. So Veilbreaker does not bundle a list. Instead:
  - **Configuration › Data** gains "NOAA Weather Radio transmitters…". It imports an operator-supplied CSV with the columns `call_sign, frequency_mhz, site, latitude, longitude`, plus an optional `power_w` and `source`.
  - The import is validated: the frequency must be one of the seven, latitude and longitude must be in range, and the call sign must be 3–6 letters and digits.
  - The import is stored with its SHA-256 and source text, and labelled "operator-supplied reference".
- **Candidates.** For each heard channel at a point with a position, list reference transmitters on that frequency within 150 km, nearest first, up to three. Each shows call sign, site, distance and bearing (calculated with the existing `geodesy` haversine function). They are labelled "candidate transmitter, not confirmed: Veilbreaker does not decode the station identification".
- Without a position or a reference, the channel states still show, with a note saying what would add candidates.

### Nearby Bluetooth (passive BLE)

- **Library:** `bleak` (MIT), as an optional dependency in the way other optional integrations are handled. It is recorded in the third-party licensing notice and in the release build's dependency list.
- **Scan:** `BleakScanner` with `scanning_mode="passive"`. The duration is set per run: 10–60 s, default 20 s.
  - **Windows:** passive scanning is supported by the Windows backend.
  - **Linux:** passive scanning needs BlueZ ≥ 5.56 with experimental features enabled, kernel ≥ 5.10, and match patterns (`bluez={"or_patterns": ...}`). Veilbreaker supplies patterns that cover common advertising flags. The collection note says Linux passive coverage can be partial. If BlueZ refuses passive scanning, the result is "Passive Bluetooth scanning is not available on this system: <reason>". No fallback to active.
- **Appearance and address type** (builder's call, agent). bleak's common advertisement data does not include either.
  - **Linux:** read from the device properties BlueZ reports.
  - **Windows:** read from the advertisement's own appearance section (AD type 0x19) and the event's address type. This is still public data the device itself declares in its advertisement, so it is within anti-goal 2.
  - Where neither source is available, the value is "unknown".
- **Per device in the scan** (grouped in memory by full address; only the shortened address is saved):
  - shortened address and address type (public or random), where the backend reports it;
  - advertised name, if any;
  - company ID number(s) from manufacturer data;
  - 16-bit service IDs;
  - appearance value;
  - advertised transmit power;
  - RSSI minimum, median and maximum (dBm, adapter-reported, uncalibrated);
  - advertisement count;
  - first and last seen, as seconds into the scan;
  - inferred category.
- **Categories (inferred):** beacon (iBeacon or Eddystone frame), phone or computer, wearable, audio, sensor, other, unknown. They come from appearance values and the documented service IDs. Each category shows which rule placed it there.
- **Manufacturer and service names.** The Bluetooth SIG's assigned-numbers licence for redistribution could not be confirmed. Nordic's BSD-3 database is available, but its data originates from the SIG. Until the owner decides (see Open decision 1), the app shows company and service IDs as numbers, for example "Company ID 0x004C". It names only a short list of categories defined by the open beacon formats.
- **Counts:** "about N devices". The note says that address rotation can make one device appear as several, and that devices which did not advertise during the scan are missed.
- **Summary metrics:**
  - `ble_device_count`;
  - `ble_beacon_count`;
  - `ble_strongest_rssi_dbm`;
  - `ble_scan_seconds`;
  - `ble_passive` (true only when passive scanning was used).

### Where it appears

- **Investigate group "Wireless survey"** with two sections:
  - **"Band activity"**: a profile list; for the selected profile, a channel chart with the grid drawn over the median and maximum traces, and a channel table; a NOAA card when that profile was run.
  - **"Nearby Bluetooth"**: category counts, a device table and the collection notes.
- **Run options**, next to Nearby Wi-Fi:
  - "Band survey: receive-only HackRF sweeps of the selected band profiles";
  - "Nearby Bluetooth: passive listening; nothing is sent".

  Profile selection lives in Configuration, with the receiver settings.
- **Surveys:**
  - new flags `band_survey` and `ble_scan` in the survey step options, additive to `FLAGS`;
  - metrics added to `survey_metrics` for map colouring: `ble_device_count`, `noaa_channels_heard`, and the busy % of the busiest channel in each profile;
  - survey report and export sections follow the instrument-capture pattern.
- **Findings:** none that claim a diagnosis. At most an informational note ("2.4 GHz: Zigbee/Thread channel 15 busy 40% of sweeps; overlaps Wi-Fi channel 1"), labelled "observation, not a cause".

### Separation from existing SDR runs (builder's call, agent)

- **Separate outputs.** Band-survey sweeps are kept out of the existing `sweep_summaries`, so they do not reach:
  - `sdr_summaries.json`, `sdr_report.*` or `sdr_bands.csv`;
  - the `sdr_<label>_*` metrics;
  - the capture context or baseline check;
  - the SDR-PERSISTENT findings.

  They get their own files (`band_survey.json` plus the per-range CSVs) and their own report section.
- **When both are selected.** If a run selects both the existing SDR sweep and the band survey, the SDR sweep runs first, then the band survey, one after the other on the same HackRF. Neither replaces the other.

### Evidence

- Band survey: the existing HackRF sweep CSVs and capture records, one per profile range, plus a calculated summary JSON that is recomputed from the CSVs when shown.
- Bluetooth: the scan JSON, with shortened addresses only. These files go into the run's evidence bundle and manifest, as the existing collectors do.

### Field library

- "Surveying other wireless bands": what band activity can and cannot show, antennas, and why a quiet band is not proof of absence.
- "NOAA Weather Radio": channels, typical coverage, and how to confirm a transmitter by listening on a weather radio.
- "Bluetooth Low Energy advertising": passive versus active scanning, address rotation, and privacy.

Each article carries sources, limitations and the standard headings.

### Field acceptance

A new protocol section, with Sign-off moved to the next number:
- a NOAA capture at a known location, compared with a weather radio;
- 2.4 GHz with a known Zigbee or Thread device on and off;
- 902–928 MHz near a known LoRa or Z-Wave device;
- a BLE scan in a quiet room versus a busy one, with a count of the known devices;
- Linux passive scanning refused;
- no HackRF;
- no Bluetooth adapter.

## Owner decisions (2026-12-23)

1. **Police and fire bands:** band-level numbers only, at a coarse resolution (anti-goal 5).
2. **Survey length:** Quick, Standard and Thorough, with Standard (about 2 min) as the default (see Band profiles).
3. **Bluetooth names:** kept in the run's evidence ZIP; left out of reports and exports by default (anti-goal 4).
4. **Manufacturer names:** company and service IDs are shown as numbers only for now. Bundling Nordic's BSD-3 database stays a later decision for the owner.
5. **NOAA transmitter list:** imported by the operator as a CSV, validated, with candidate transmitters listed near each point (as designed).

## Left to the builder

- The exact module split.
- How profile selection is shown in Configuration.
- Chart styling within the existing theme.
- Linux BlueZ match patterns.
- Fixture formats.
- Category rule tables, within the limits above.
- Default threshold UI.
- How evidence files are named.

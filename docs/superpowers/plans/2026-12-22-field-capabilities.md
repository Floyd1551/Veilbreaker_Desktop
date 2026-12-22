# Field Capabilities Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add four capabilities common in comparable field tools:
- spectrum traces with markers and occupancy;
- a nearby Wi-Fi scan;
- a per-hop path trace;
- KML/CSV survey map export.

Each one leads with a plain-language summary and keeps full detail for professionals.

**Architecture:**
- Each capability is a pure analysis module with no Qt and no subprocess calls, tested against recorded OS output. A thin collector or view wires it in.
- The collectors plug into `VeilbreakerApplication.run` as new boolean options. They are stored as nested metric dicts, like `sdr_capture_context`.
- Findings come from new engine rules in `core.ProfessionalVeilbreakerEngine.analyze`.
- Results appear in two new Investigate result sections and on the existing Spectrum section and Survey map.

**Tech Stack:** Python 3.11+, PySide6 (QPainter widgets), unittest, stdlib `xml.etree.ElementTree` and `csv`.

**Spec:** `docs/superpowers/specs/2026-12-22-field-capabilities-design.md`

## Global Constraints

- Charcoal/teal style; seven workspaces unchanged. New Investigate result sections go in the existing `Measurements` group only.
- Offline-first. No new network destinations: the Wi-Fi scan only reads the OS scan list, and the path trace targets only `config.public_ping_target`.
- Labels must keep their kind:
  - Spectrum: "relative dB (uncalibrated)". Never dBm.
  - Wi-Fi signal: "signal quality % (driver-reported, not dBm)".
  - Inferred values carry an `…_source` field saying "reported" or "inferred …".
- A missing value stays absent or "Not reported". It is never 0.
- Interpretations of occupancy and hop loss carry the spec caveats verbatim in substance:
  - occupancy is not proof of interference or of a transmitter's identity;
  - routers often deprioritise replies to these probes.
- Existing evidence formats stay readable. New metric keys are additive, and old survey sessions without the new flags still run.
- Windows and Linux; macOS gets "not implemented" notes, never a crash.
- No `android-companion/` or shared-contract changes. Do not weaken existing assertions.
- Tests: `PYTHONPATH=tests:src`, `QT_QPA_PLATFORM=offscreen`, unittest style matching `tests/test_spectrum.py`. Full gate: `python -c "import sys; from pathlib import Path; sys.path.insert(0,'tools'); from build_release import run_source_tests; run_source_tests(Path('tests').resolve())"`.
- Plain-language summaries for entry-level users:
  - each feature's summary function returns a `headline` (what was seen) and a `next_step` (what to try);
  - the UI shows those above the detailed table or chart.
- Field-library articles carry a `<b>Reviewed 2026-12-22.</b>` stamp and use `Article(id, title, GROUP, '2026-12-22', html, related_tools=(), keywords=(...))` in `src/veilbreaker/references/<group>.py`.

**Ruling recorded at plan time:** the spec lists "line-of-sight paths" in the map export. Path assessments are not persisted with survey sessions; they exist only in the path-assessment dialog and its HTML report. The export therefore covers positioned points, their measured values and their observations. The spec's line is amended to match. Persisting assessments would be a storage-contract change that needs its own assignment.

## Review Focus

1. **Localized or permission-blocked Windows output.**
   - `netsh wlan show networks` on non-English Windows, or on Windows 11 24H2 without location permission, must give a clear note and no fabricated networks.
   - `tracert` in another language must still parse hop numbers, times and IPs.
   - Tests: Task 3 `test_localized_netsh_is_unrecognised_not_empty` and `test_location_permission_message`; Task 6 `test_localized_tracert_parses_numbers`.
2. **Option injection through the target.** A ping target such as `-w 99999` or `8.8.8.8 & calc` must be refused before any command runs. Test: Task 6 `test_target_rejects_options_and_shell_text`.
3. **Single-sweep or tiny captures.** With one sweep or one bin, hold traces equal the sweep, the summary says to capture more sweeps, and nothing divides by zero. Test: Task 1 `test_single_sweep_traces_are_equal_and_flagged`.
4. **Spreadsheet formula injection in CSV export.** A point label or note beginning with `=`, `+`, `-` or `@` must be neutralised. Negative numeric values such as −95 dBm must stay numeric. Test: Task 9 `test_csv_neutralises_formula_text_not_negative_numbers`.
5. **Old survey sessions resume.** A session saved before the new flags existed must still run and must validate when steps are appended. Test: Task 4 `test_old_session_options_without_new_flags_run`.

---

### Task 1: Spectrum trace analysis

**Files:**
- Create: `src/veilbreaker/spectrum_traces.py`
- Test: `tests/test_spectrum_traces.py`

**Interfaces:**
- Consumes: `core.HackRFCollector.parse_sweep_csv(path) -> list[SweepBin(hz, power_db)]` (existing).
- Produces:
  - `load_samples(csv_path: Path, min_mhz: float, max_mhz: float) -> dict[float, list[float]]`: MHz centre → per-sweep relative dB samples, keys sorted, same range rule as `rf_workflow.read_trace`.
  - `traces(samples) -> dict` with keys `frequencies_mhz`, `max`, `min`, `median`, `mean` (each a list aligned to frequencies), `sweeps` (int, the largest sample count of any bin), `single_sweep` (bool).
  - `default_threshold(samples) -> float`: the median of the per-bin medians + 6.0, rounded to 0.1. This matches `HackRFCollector.summarize`.
  - `occupancy(samples, threshold_db: float) -> list[tuple[float, float]]`: (MHz, % of that bin's samples ≥ threshold).
  - `find_peaks(frequencies, values, count=5, min_separation_mhz=None) -> list[tuple[float, float]]`: the strongest local maxima, strongest first. The default separation is twice the bin spacing, at least 1 MHz.
  - `summary(tr, occ, threshold_db) -> dict` with keys `headline`, `next_step`, `busy_bins_pct`, `threshold_db`.

`mean` is a power average. Convert each sample to linear (`10**(dB/10)`), average, then convert back with `10*log10`. Do not take an arithmetic mean of dB values. Record this in the docstring, because it is the professional-grade choice that differs from naive tools.

- [ ] **Step 1: Write the failing tests** in `tests/test_spectrum_traces.py`. Build the CSV fixtures with `hackrf_sweep` row format: `date, time, hz_low, hz_high, bin_width, num_samples, dB, dB…`.

```python
def test_holds_and_power_average(self):
    # two sweeps over one 1 MHz segment with 2 bins
    csv = write_rows([('2026-12-22','10:00:00',100000000,101000000,500000,10,-60.0,-40.0),
                      ('2026-12-22','10:00:01',100000000,101000000,500000,10,-50.0,-40.0)])
    tr = spectrum_traces.traces(spectrum_traces.load_samples(csv, 100, 101))
    self.assertEqual(tr['frequencies_mhz'], [100.25, 100.75])
    self.assertEqual(tr['max'], [-50.0, -40.0]); self.assertEqual(tr['min'], [-60.0, -40.0])
    self.assertAlmostEqual(tr['mean'][0], -52.596, places=2)   # power average, not -55.0
    self.assertEqual(tr['sweeps'], 2); self.assertFalse(tr['single_sweep'])

def test_single_sweep_traces_are_equal_and_flagged(self):
    tr = spectrum_traces.traces(spectrum_traces.load_samples(one_row_csv, 100, 101))
    self.assertTrue(tr['single_sweep']); self.assertEqual(tr['max'], tr['min'])
    s = spectrum_traces.summary(tr, spectrum_traces.occupancy(samples, -45.0), -45.0)
    self.assertIn('more sweeps', s['next_step'])

def test_occupancy_percent_per_bin(self):
    occ = spectrum_traces.occupancy({100.25: [-60, -50, -40, -30]}, -45.0)
    self.assertEqual(occ, [(100.25, 50.0)])

def test_peaks_respect_separation_and_order(self):
    peaks = spectrum_traces.find_peaks([1,2,3,4,5,6], [-90,-40,-90,-90,-50,-90], count=5, min_separation_mhz=1)
    self.assertEqual(peaks, [(2, -40), (5, -50)])

def test_summary_never_says_dbm_or_interference(self):
    s = spectrum_traces.summary(tr, occ, -45.0)
    self.assertNotIn('dBm', s['headline'] + s['next_step'])
    self.assertIn('relative', s['headline'])
    self.assertIn('not proof', s['next_step'].lower() + s['headline'].lower())

def test_empty_range_raises_clear_error(self):
    with self.assertRaisesRegex(ValueError, 'No readable samples'):
        spectrum_traces.traces({})
```

- [ ] **Step 2: Run the tests and confirm they fail.** Run: `python -m unittest tests.test_spectrum_traces -v`. Expected: ImportError for `spectrum_traces`.
- [ ] **Step 3: Implement `spectrum_traces.py`** to the interfaces above. Headline copy, which the spec fixes in substance:
  - **headline:** "Across {sweeps} sweeps the strongest level was {max:.1f} dB relative at {mhz:.3f} MHz. {busy:.0f}% of frequency bins were above the {threshold:.1f} dB threshold in at least half the sweeps."
  - **next_step**, single sweep: "Only one sweep was captured, so hold traces equal it. Capture more sweeps to see how the band varies."
  - **next_step**, otherwise: "Compare max hold with the average. A large gap means an intermittent signal. Busy bins show where energy was present, which is not proof of interference or of a transmitter's identity."
- [ ] **Step 4: Run the tests and confirm they pass.** Run: `python -m unittest tests.test_spectrum_traces -v`. Expected: OK (6 tests).
- [ ] **Step 5: Commit**: `git add src/veilbreaker/spectrum_traces.py tests/test_spectrum_traces.py && git commit -m "Spectrum: hold and power-average traces, occupancy, peak find"`

### Task 2: Spectrum view traces, markers and occupancy

**Files:**
- Modify: `src/veilbreaker/spectrum.py` (`SpectrumView`)
- Modify: `src/veilbreaker/gui.py` (Spectrum panel near `self.spectrum_context`, lines ~661–694)
- Modify: `src/veilbreaker/references/sdr.py` (one article)
- Test: `tests/test_spectrum_traces_view.py`

**Interfaces:**
- Consumes: everything Task 1 produces.
- Produces, on `SpectrumView`:
  - `trace_modes: set[str]`, default `{'median', 'max'}`. Today's rendering of a cyan median and an amber dashed maximum must stay unchanged by default.
  - `set_trace_modes(modes: set[str])`, valid members `median`, `max`, `min`, `mean`. Unknown members raise `ValueError`.
  - `set_threshold(db: float | None)`: draws a dotted threshold line and a 6 px occupancy strip along the plot bottom. Strip shade is proportional to each bin's occupancy %.
  - `markers: list[float]` (MHz), at most 4. `add_marker(mhz=None)` uses the cursor when no argument is given. `clear_markers()`. `next_peak() -> float | None` adds a marker at the strongest peak not already marked.
  - `marker_readout() -> str`: one line per marker, `M1 {mhz:.3f} MHz · {median:.1f} dB relative`. With two or more markers it adds `ΔM2−M1 {Δmhz:+.3f} MHz · {Δdb:+.1f} dB`.
  - `trace_summary: dict | None`, the result of Task 1's `summary` for the loaded sweep.
  - Keys: `M` adds a marker at the cursor; `P` runs `next_peak`; `Delete` clears markers.
  - The before/after reference mode keeps its current behaviour, with markers allowed and trace modes ignored.

Add the GUI controls in a second `FlowLayout` row under the band row:
- checkboxes "Median", "Max hold", "Min hold", "Average (power)";
- a `QDoubleSpinBox` "Occupancy threshold (dB rel.)" with range −200..50 and step 1, defaulting to `default_threshold` on load;
- buttons "Next peak" and "Clear markers".

Put a word-wrapped label `self.spectrum_summary` above the chart. It shows `headline` and then `next_step`. The existing `self.spectrum_readout` shows `marker_readout()` whenever markers exist.

Article id `spectrum-traces-markers-and-occupancy`, title "Reading spectrum traces, markers and occupancy". It covers:
- what max/min hold and power average show;
- why averages use linear power;
- markers and delta;
- what occupancy is and is not;
- relative versus calibrated levels.

Keywords: `('max hold', 'min hold', 'occupancy', 'marker', 'waterfall')`.

- [ ] **Step 1: Write the failing tests**

```python
def test_default_modes_preserve_existing_rendering(self):
    view = SpectrumView(); self.assertEqual(view.trace_modes, {'median', 'max'})

def test_markers_delta_and_peak(self):
    view = loaded_view(two_sweep_summary)          # helper writes CSV + summary dict
    first = view.next_peak(); second = view.next_peak()
    self.assertNotEqual(first, second)
    text = view.marker_readout()
    self.assertIn('M1', text); self.assertIn('ΔM2−M1', text); self.assertNotIn('dBm', text)

def test_marker_limit_is_four(self):
    view = loaded_view(...); [view.add_marker(100.25) for _ in range(6)]
    self.assertEqual(len(view.markers), 4)

def test_unknown_trace_mode_rejected(self):
    with self.assertRaises(ValueError): SpectrumView().set_trace_modes({'peak'})

def test_gui_shows_plain_summary_and_threshold(self):
    window = MainWindow(core.AppConfig(data_dir=folder)); window.display_payload(payload_with_sweep)
    self.assertIn('sweeps', window.spectrum_summary.text())
    self.assertAlmostEqual(window.spectrum_threshold.value(), expected_default, places=1)

def test_article_registered(self):
    from veilbreaker.library import article   # use the existing lookup the field-library tests use
    self.assertIsNotNone(article('spectrum-traces-markers-and-occupancy'))
```

Before writing `test_article_registered`, check which lookup `tests/test_field_library.py` uses and use the same one.

- [ ] **Step 2: Run the tests and confirm they fail.** Run: `python -m unittest tests.test_spectrum_traces_view -v`. Expected: AttributeError on `trace_modes`.
- [ ] **Step 3: Implement** the view API, the paint changes, the GUI row and the article.
- [ ] **Step 4: Run the tests.** Run `python -m unittest tests.test_spectrum_traces_view tests.test_spectrum tests.test_field_library tests.test_gui_finish -v`. Expected: OK.
- [ ] **Step 5: Commit**: `git commit -m "Spectrum: trace modes, markers with delta, occupancy strip, plain summary"` with the four files.

### Task 3: Nearby Wi-Fi scan parsing and channel analysis

**Files:**
- Create: `src/veilbreaker/wifi_scan.py` (pure part only in this task)
- Create: `tests/fixtures/wifi_scan/netsh-win11.txt`, `netsh-win10-noband.txt`, `netsh-german.txt`, `netsh-location-denied.txt`, `nmcli-terse.txt`
- Test: `tests/test_wifi_scan.py`

**Interfaces:**
- Produces:
  - `parse_netsh_bssids(text: str) -> list[dict] | None`. `None` means the output was not recognised (localized); `[]` means it was recognised and empty. Each AP dict has keys:
    - `ssid`: str, with `''` for hidden networks; the UI shows "(hidden network)";
    - `bssid`: lower-case str;
    - `signal_pct`: float or None;
    - `channel`: int or None;
    - `band`: `'2.4 GHz'`/`'5 GHz'`/`'6 GHz'` or None;
    - `band_source`: `'reported'` | `'inferred from channel'` | `'inferred from channel and radio type'` | None;
    - `radio_type`, `authentication`: str or None.
  - `parse_nmcli(text: str) -> list[dict]`: the same keys plus `frequency_mhz` and `in_use` (bool). Band comes from frequency, with `band_source='reported'`.
  - `infer_band(channel: int | None, radio_type: str | None) -> tuple[str | None, str | None]`: returns (band, band_source) using the rule below; `(None, None)` when the band can't be determined. The parsers use it whenever no band or frequency is reported.
  - `netsh_failure_note(text: str) -> str | None`: if the text mentions location permission, returns "Windows needs location permission for Wi-Fi scan results (Settings › Privacy & security › Location). Nearby networks remain unknown."
  - `channel_congestion(aps) -> list[dict]`, one row per (band, channel), sorted by band then channel. Keys:
    - `band`, `channel`;
    - `aps` (count on exactly this channel);
    - `overlapping_aps` (count on other channels in the same band whose nominal 20 MHz footprints overlap; only 2.4 GHz can be non-zero);
    - `strongest_signal_pct`.

    APs without both band and channel are excluded and counted in a separate `unplaced` total, returned by `scan_summary`.
  - `scan_summary(aps, congestion, connected=None) -> dict`. `connected` is a `(band, channel)` tuple or None. Keys:
    - `ap_count`, `network_count` (distinct non-empty SSIDs plus hidden networks counted per BSSID), `unplaced`;
    - `busiest`: `{'band', 'channel', 'aps'}` or None;
    - `connected_channel_aps`: other APs sharing or overlapping the connected channel, or None;
    - `quietest_24`: the channel among 1, 6 and 11 with the fewest APs plus overlaps, or None;
    - `headline`, `next_step`.

Band inference, used only when no `Band` line or frequency is reported. This is the decision the implementer cannot derive:

```
6 GHz channel numbers are 1,5,9,…,233 (≡1 mod 4).
if channel in 1..14:
    if channel % 4 != 1:                       -> '2.4 GHz', 'inferred from channel'
    elif radio_type in ('802.11b','802.11g','802.11n','802.11ac'): -> '2.4 GHz', 'inferred from channel and radio type'
    else: band None                             # could be 6 GHz
elif 36 <= channel <= 177 and channel % 4 == 0: -> '5 GHz', 'inferred from channel'
elif channel in (149,153,157,161,165,169,173,177) and radio_type in ('802.11a','802.11n','802.11ac'):
                                                -> '5 GHz', 'inferred from channel and radio type'
else: band None
```

2.4 GHz overlap: channels whose numbers differ by less than 5 overlap (20 MHz footprint, 5 MHz spacing). This matches `wifi_channels.inspect_pair`.

- [ ] **Step 1: Write the fixtures and failing tests.**

Fixture `netsh-win11.txt`:

```
Interface name : Wi-Fi
There are 3 networks currently visible.

SSID 1 : HomeNet
    Network type            : Infrastructure
    Authentication          : WPA2-Personal
    Encryption              : CCMP
    BSSID 1                 : AA:BB:CC:00:00:01
         Signal             : 88%
         Radio type         : 802.11ax
         Band               : 5 GHz
         Channel            : 36
    BSSID 2                 : aa:bb:cc:00:00:02
         Signal             : 70%
         Radio type         : 802.11n
         Band               : 2.4 GHz
         Channel            : 6
SSID 2 :
    Network type            : Infrastructure
    Authentication          : Open
    Encryption              : None
    BSSID 1                 : aa:bb:cc:00:00:03
         Signal             : 40%
         Radio type         : 802.11n
         Band               : 2.4 GHz
         Channel            : 3
```

`netsh-win10-noband.txt` is the same with the `Band` lines removed and one extra AP on channel 1 with radio type `802.11ax`. `netsh-german.txt` uses the German field names (`Signal`, `Kanal`, `Funktyp`, `Authentifizierung`). `netsh-location-denied.txt` holds a two-line message containing "location permission". `nmcli-terse.txt` is in the `-t -f SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY,IN-USE` form, with escaped colons, for example `HomeNet:AA\:BB\:CC\:00\:00\:01:36:5180 MHz:88:WPA2:*`. Include one hidden network.

```python
def test_netsh_aps_and_reported_band(self):
    aps = wifi_scan.parse_netsh_bssids(fixture('netsh-win11.txt'))
    self.assertEqual(len(aps), 3); self.assertEqual(aps[0]['bssid'], 'aa:bb:cc:00:00:01')
    self.assertEqual((aps[0]['band'], aps[0]['band_source']), ('5 GHz', 'reported'))
    self.assertEqual(aps[2]['ssid'], '')

def test_band_inference_rules(self):
    aps = {a['bssid']: a for a in wifi_scan.parse_netsh_bssids(fixture('netsh-win10-noband.txt'))}
    self.assertEqual(aps['aa:bb:cc:00:00:02']['band_source'], 'inferred from channel')        # ch 6
    self.assertEqual(aps['aa:bb:cc:00:00:01']['band_source'], 'inferred from channel')        # ch 36
    self.assertIsNone(aps['aa:bb:cc:00:00:04']['band'])                                       # ch 1, 802.11ax

def test_localized_netsh_is_unrecognised_not_empty(self):
    self.assertIsNone(wifi_scan.parse_netsh_bssids(fixture('netsh-german.txt')))

def test_location_permission_message(self):
    self.assertIn('location permission', wifi_scan.netsh_failure_note(fixture('netsh-location-denied.txt')))

def test_nmcli_escaped_colons_and_frequency_band(self):
    aps = wifi_scan.parse_nmcli(fixture('nmcli-terse.txt'))
    self.assertEqual(aps[0]['bssid'], 'aa:bb:cc:00:00:01'); self.assertEqual(aps[0]['band'], '5 GHz')
    self.assertTrue(aps[0]['in_use'])

def test_congestion_counts_24ghz_overlap(self):
    aps = [ap('2.4 GHz', 1), ap('2.4 GHz', 3), ap('2.4 GHz', 6), ap('2.4 GHz', 6), ap('5 GHz', 36)]
    rows = {(r['band'], r['channel']): r for r in wifi_scan.channel_congestion(aps)}
    self.assertEqual(rows[('2.4 GHz', 6)]['aps'], 2); self.assertEqual(rows[('2.4 GHz', 6)]['overlapping_aps'], 1)  # ch 3
    self.assertEqual(rows[('2.4 GHz', 1)]['overlapping_aps'], 1)
    self.assertEqual(rows[('5 GHz', 36)]['overlapping_aps'], 0)

def test_summary_plain_language_and_units(self):
    s = wifi_scan.scan_summary(aps, wifi_scan.channel_congestion(aps), connected=('2.4 GHz', 6))
    self.assertEqual(s['connected_channel_aps'], 2)   # one other on 6 + one overlapping on 3
    self.assertIn('channel 6', s['headline']); self.assertNotIn('dBm', s['headline'])
    self.assertEqual(s['quietest_24'], 11)

def test_unknown_band_aps_are_counted_not_placed(self):
    s = wifi_scan.scan_summary([ap(None, 1)], wifi_scan.channel_congestion([ap(None, 1)]))
    self.assertEqual(s['unplaced'], 1)
```

- [ ] **Step 2: Run the tests and confirm they fail.** Run: `python -m unittest tests.test_wifi_scan -v`. Expected: ImportError.
- [ ] **Step 3: Implement the pure functions.** Recognition rule for netsh: output that contains `SSID` headers but no English `Signal`/`Channel` fields returns None. Summary copy:
  - **headline:** "{ap_count} access points on {network_count} networks are in range. Channel {busiest.channel} ({band}) is the busiest, with {n}."
  - If a connected channel is known, add: "Your connection's channel {c} is shared with or overlapped by {k} others."
  - **next_step:**
    - if `connected_channel_aps ≥ 5` and the connection is on 2.4 GHz: "Consider channel {quietest_24} or a 5 GHz connection; busy channels share airtime."
    - else: "Channel use looks manageable from this spot. Signal values are driver-reported quality %, not dBm."
- [ ] **Step 4: Run the tests and confirm they pass.** Expected: OK (8 tests).
- [ ] **Step 5: Commit**: `git commit -m "Wi-Fi scan: netsh and nmcli parsing, band inference, channel congestion"` with the module, fixtures and tests.

### Task 4: Wi-Fi scan collector, run option and finding

**Files:**
- Modify: `src/veilbreaker/wifi_scan.py` (add the collector)
- Modify: `src/veilbreaker/core.py`:
  - `VeilbreakerApplication.run` gets the `wifi_scan: bool = False` parameter;
  - the `run` argparse gets `--wifi-scan`, passed through at the `app.run(` call near line 5477;
  - the engine gets a new `_wifi_neighbourhood(m, findings, evidence)`, called after `self._wifi(...)`.
- Modify: `src/veilbreaker/readiness.py`, `src/veilbreaker/survey.py` (`FLAGS`), `src/veilbreaker/survey_metrics.py` (`METRICS`)
- Test: `tests/test_wifi_scan_collector.py`

**Interfaces:**
- Consumes: Task 3's functions; `core.Collector`, `core.run_command`, `core.command_exists`.
- Produces:
  - `WiFiScanCollector(connected: tuple | None).collect() -> (metrics, notes)`.
  - Metrics on success:
    - `wifi_scan`: dict with `source` (`'windows_netsh_bssid'`/`'linux_nmcli'`), `scanned_utc`, `aps` (sorted by signal, highest first, capped at 200), `congestion`, `summary`;
    - flat keys `wifi_scan_ap_count` (int), `wifi_scan_busiest_channel_aps` (int), and `wifi_scan_connected_channel_aps` (int, only when a connected channel is known).
  - Commands:
    - Windows: `['netsh','wlan','show','networks','mode=bssid']`, 10 s timeout;
    - Linux: `['nmcli','-t','-f','SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY,IN-USE','device','wifi','list','--rescan','auto']`, 20 s timeout.
  - Notes:
    - Windows always adds: "Windows reports its most recent scan; it may not be from this moment."
    - Unrecognised output: "netsh output not recognised (the parser reads English field names); nearby networks remain unknown."
    - Other platforms: "Nearby Wi-Fi scan is not implemented for {system}."
  - `run(..., wifi_scan=False)`:
    - collects via `self.acquisition.collect("wifi_scan", …, expected=(("wifi_scan_ap_count",),))` after `collect_passive`;
    - takes `connected` from the metrics `wifi_channel` plus the band derived from `wifi_radio_type`/`wifi_channel` by the same inference function (exposed as `wifi_scan.infer_band(channel, radio_type)`).
  - Engine finding `WIFI-SCAN-001`:
    - fires when `wifi_scan_connected_channel_aps >= 5`;
    - `Severity.NOTICE`, `Domain.WIFI` (use the existing Wi-Fi domain enum member), confidence 0.6;
    - title "Busy Wi-Fi channel";
    - observation "{n} other access points share or overlap the connected channel.";
    - interpretation "Devices on shared channels take turns, which can lower throughput and raise latency. This is a count of beacons heard, not a measurement of airtime.";
    - recommendation "Compare channel choices in the Nearby Wi-Fi section; in 2.4 GHz use 1, 6 or 11, or move the connection to 5 GHz.";
    - evidence key `wifi_scan_connected_channel_aps`.
  - Readiness: Windows checks `netsh` and Linux checks `nmcli`, each via `executable(...)`. Add the row ("Wi-Fi scan", "Untested", "Windows may require location permission; adapter must be enabled.").
  - `survey.FLAGS` gains `"wifi_scan"`. `survey_metrics.METRICS` gains `'wifi_scan_ap_count': ('Nearby access points', 'APs')` and `'wifi_scan_connected_channel_aps': ('APs sharing connected channel', 'APs')`.
  - Add `wifi_scan_ap_count` and `wifi_scan_connected_channel_aps` to `MetricNormalizer.INTS`.

- [ ] **Step 1: Write the failing tests.** Patch `platform.system`, `core.command_exists` and `core.run_command` to return the Task 3 fixtures.

```python
def test_windows_collect_metrics_and_note(self): ...  # wifi_scan_ap_count == 3, source == 'windows_netsh_bssid', note mentions 'most recent scan'
def test_localized_output_leaves_metrics_unknown(self): ...  # metrics == {}, note mentions 'not recognised'
def test_permission_denied_note(self): ...                 # returncode 1 + location text -> note from netsh_failure_note, metrics == {}
def test_engine_busy_channel_finding(self):
    report = core.ProfessionalVeilbreakerEngine(core.profile_for_scenario('general')).analyze({'wifi_scan_connected_channel_aps': 6})
    self.assertIn('WIFI-SCAN-001', [f.finding_id for f in report.findings])
def test_engine_silent_below_threshold(self): ...          # 4 -> no WIFI-SCAN-001
def test_run_option_collects(self): ...                    # app.run(wifi_scan=True) with collector patched -> metrics contain wifi_scan
def test_old_session_options_without_new_flags_run(self):
    # a step whose options dict predates wifi_scan/path_trace
    steps = survey.validate_steps([{'label': 'A', 'options': {'active': False}}])
    self.assertFalse(steps[0]['options']['wifi_scan'])
    # and core.VeilbreakerApplication.run(**{'active': False, 'sdr': False}) still accepts the legacy subset
def test_readiness_lists_scan_tool(self): ...
```

Before writing the engine tests, check what `profile_for_scenario` and the scenario id are called in `tests/test_*engine*` and use the same names.

- [ ] **Step 2: Run the tests and confirm they fail.** Run: `python -m unittest tests.test_wifi_scan_collector -v`. Expected: AttributeError/TypeError for `WiFiScanCollector` and the `wifi_scan` keyword.
- [ ] **Step 3: Implement** the collector, run option, CLI flag, engine rule, readiness row, survey flag and metric entries.
- [ ] **Step 4: Run the tests.** Run `python -m unittest tests.test_wifi_scan_collector tests.test_wifi_scan` plus `tests.test_survey*` and `tests.test_readiness*` (whichever exist). Expected: OK.
- [ ] **Step 5: Commit**: `git commit -m "Wi-Fi scan: collector, run option, readiness, busy-channel finding"`.

### Task 5: Nearby Wi-Fi result section, channel chart and article

**Files:**
- Create: `src/veilbreaker/wifi_scan_ui.py`
- Modify: `src/veilbreaker/gui.py`:
  - `RESULT_GROUPS` "Measurements" gets `"Nearby Wi-Fi"` after `"Collection notes"`;
  - the collector cards gain `("wifi_scan", "Nearby Wi-Fi", "Read the operating system's list of nearby Wi-Fi networks. Receive-only.")` with icon `'wifi'` through the existing `{'active': 'network', …}` mapping;
  - `display_payload` fills the panel.
- Modify: `src/veilbreaker/references/wifi.py` (article)
- Test: `tests/test_wifi_scan_ui.py`

**Interfaces:**
- Consumes: the `metrics['wifi_scan']` dict from Task 4.
- Produces:
  - `ChannelChart(QWidget)` with `set_rows(congestion: list[dict], band: str)`. It draws one bar per channel: an AP count stacked with an overlap count in a lighter shade. The connected channel is outlined. The x-axis shows the channel and the y-axis the count. The accessible name lists the top three channels.
  - `WiFiScanPanel(QWidget)` with `show_scan(scan: dict | None)`. Layout from top to bottom:
    - the headline label;
    - the `next_step` label;
    - a band selector (bands present only);
    - the `ChannelChart`;
    - a `QTableWidget` with columns Network, BSSID, Band, Band source, Channel, Signal quality %, Radio, Security, sortable.

    With `None` it shows "Not run. Select Nearby Wi-Fi under Run diagnostic, then run."
  - Article id `nearby-wifi-scan`, title "Nearby Wi-Fi scan: reading channel congestion". It covers:
    - beacon-based scanning;
    - quality % versus dBm;
    - same-channel versus overlapping channels;
    - why counts are not airtime;
    - Windows cached scans and the location permission;
    - hidden networks.

    Keywords: `('scan', 'BSSID', 'congestion', 'site survey', 'neighbor')`.

- [ ] **Step 1: Write the failing tests.**
  - `test_panel_empty_state` checks the empty-state text.
  - `test_panel_shows_headline_table_and_bands` checks the row count equals the AP count, the band selector holds exactly the bands present, and the "Band source" column shows "inferred from channel" for an inferred AP.
  - `test_chart_rows_for_band` checks that `ChannelChart.bars()` (a test-visible list of `(channel, aps, overlapping)`) matches the input.
  - `test_result_section_and_collector_card_exist` checks that `window.flags['wifi_scan']` exists and that "Nearby Wi-Fi" is a tab.
  - `test_article_registered`.
- [ ] **Step 2: Run the tests and confirm they fail.** Expected: ImportError.
- [ ] **Step 3: Implement** the panel, chart, GUI wiring and article. Run `tools/screenshot` (the GUI-1 screenshot tool) at 1280×720 on the Nearby Wi-Fi section with a demo scan. Check by eye that nothing is clipped.
- [ ] **Step 4: Run** `python -m unittest tests.test_wifi_scan_ui tests.test_gui_finish tests.test_field_library -v`. Expected: OK.
- [ ] **Step 5: Commit**: `git commit -m "Wi-Fi scan: Nearby Wi-Fi section with channel chart and field article"`.

### Task 6: Path trace parsing, aggregation and loss onset

**Files:**
- Create: `src/veilbreaker/path_trace.py` (pure part)
- Create: `tests/fixtures/path_trace/tracert-en.txt`, `tracert-fr.txt`, `traceroute-linux.txt`
- Test: `tests/test_path_trace.py`

**Interfaces:**
- Produces:
  - `valid_target(target: str) -> str`:
    - returns the stripped target;
    - raises `ValueError("Path trace target must be a host name or IP address.")` unless it fully matches `^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,252})$` or is a valid IP per `ipaddress.ip_address`.
  - `trace_argv(target, system: str, max_hops=20) -> list[str]`: Windows `['tracert','-d','-h',str(max_hops),'-w','1000',target]`; Linux `['traceroute','-n','-m',str(max_hops),'-w','1','-q','3',target]`.
  - `parse_tracert(text) -> tuple[str | None, list[dict]]`. Returns the destination IP from the header line (the bracketed IP, or the bare IP) and the hops.
  - `parse_traceroute(text) -> tuple[str | None, list[dict]]`. Each hop dict has keys:
    - `hop`: int;
    - `address`: str or None, where None means no reply, a hidden hop;
    - `rtts_ms`: list of float or None per probe.

    Parse by tokens: an IP token sets the address, a number followed by `ms` is an RTT, `<1 ms` → 0.5, and `*` → None. The locale's "Request timed out." text is ignored. Only digits, `ms`, `*` and IPs are read.
  - `aggregate(hops, pings: dict[str, PingResult]) -> list[dict]`. Per hop: `hop`, `address`, `trace_rtts_ms`, `sent`, `replies`, `loss_pct`, `best_ms`, `avg_ms`, `worst_ms`, `jitter_ms` from the ping result. All are None when the address is None.
  - `loss_onset(rows, destination_reached: bool, threshold_pct=20.0) -> dict` with keys `onset_hop`, `onset_address`, `deprioritised_hops` (list of hop numbers) and `kind`:
    - `'path'` when loss starts at a hop and continues to the last responding hop, and the destination was reached or is not answering;
    - `'deprioritised'` when loss appears only at intermediate hops and later hops are clean;
    - `'none'`.

```
responding = rows with address and loss_pct is not None, in hop order
onset = first r in responding where r.loss >= T and all later responding r'.loss >= T
deprioritised = [r.hop for r in responding if r.loss >= T and (onset is None or r.hop < onset.hop)]
kind = 'path' if onset else ('deprioritised' if deprioritised else 'none')
```

  - `trace_summary(rows, onset, target, destination_reached) -> dict` with keys `headline` and `next_step`. The copy, which the spec fixes in substance:
    - **'path'**: "Packet loss starts at hop {n} ({address}) and continues to the end of the path ({dest_loss:.0f}% at the last hop)."
      - next_step for hop 1: "Hop 1 is your local gateway: check the local link or Wi-Fi first."
      - next_step otherwise: "Share this trace with the network owner for hop {n}. Routers often deprioritise replies to these probes, so confirm with an application test."
    - **'deprioritised'**: "Some routers along the path ({hops}) drop probe replies, but later hops are clean, so traffic is passing normally."
    - **'none'**: "No sustained loss on {k} hops to {target}."
    - If the destination was not reached, append: "The trace did not reach {target}; the last hops may filter probes."

- [ ] **Step 1: Write the fixtures and failing tests.**

Fixture `tracert-en.txt`:

```
Tracing route to dns.google [8.8.8.8]
over a maximum of 20 hops:

  1    <1 ms    <1 ms    <1 ms  192.168.1.1
  2     9 ms     8 ms    10 ms  10.20.0.1
  3     *        *        *     Request timed out.
  4    12 ms    11 ms    13 ms  8.8.8.8

Trace complete.
```

`tracert-fr.txt` is the same with French prose (`Détermination de l'itinéraire vers dns.google [8.8.8.8]`, `Délai d'attente de la demande dépassé.`). `traceroute-linux.txt` has `-n` output that includes a line with two addresses (`3  10.0.0.1  9.1 ms 10.0.0.2  9.3 ms *`).

```python
def test_parse_tracert(self):
    dest, hops = path_trace.parse_tracert(fixture('tracert-en.txt'))
    self.assertEqual(dest, '8.8.8.8'); self.assertEqual([h['address'] for h in hops], ['192.168.1.1','10.20.0.1',None,'8.8.8.8'])
    self.assertEqual(hops[0]['rtts_ms'], [0.5, 0.5, 0.5]); self.assertEqual(hops[2]['rtts_ms'], [None]*3)
def test_localized_tracert_parses_numbers(self):
    self.assertEqual(path_trace.parse_tracert(fixture('tracert-fr.txt')), path_trace.parse_tracert(fixture('tracert-en.txt')))
def test_traceroute_multiple_addresses_keeps_first_responder(self): ...  # hop 3 address '10.0.0.1', rtts [9.1, 9.3, None]
def test_target_rejects_options_and_shell_text(self):
    for bad in ('-w 99999', '8.8.8.8 & calc', '', 'a'*300, 'host;rm'):
        with self.assertRaises(ValueError): path_trace.valid_target(bad)
    self.assertEqual(path_trace.valid_target(' dns.google '), 'dns.google')
def test_onset_path_loss(self): ...          # losses [0, 0, 40, 50] -> kind 'path', onset_hop 3
def test_onset_deprioritised(self): ...      # losses [0, 60, 0, 0] -> kind 'deprioritised', deprioritised_hops [2]
def test_hidden_hops_do_not_count_as_loss(self): ...   # address None rows excluded from onset
def test_summary_hop1_points_to_local_link(self): ...
def test_summary_caveat_present_for_path_loss(self):
    self.assertIn('deprioritise', s['next_step'])
```

- [ ] **Step 2: Run the tests and confirm they fail.** Run: `python -m unittest tests.test_path_trace -v`. Expected: ImportError.
- [ ] **Step 3: Implement the pure functions.**
- [ ] **Step 4: Run the tests and confirm they pass.** Expected: OK (9 tests).
- [ ] **Step 5: Commit**: `git commit -m "Path trace: tracert/traceroute parsing, per-hop aggregation, loss onset"`.

### Task 7: Path trace collector, run option and finding

**Files:**
- Modify: `src/veilbreaker/path_trace.py` (collector)
- Modify: `src/veilbreaker/core.py`:
  - `run(..., path_trace: bool = False)`;
  - `--path-trace` CLI flag;
  - a new `_path_trace_reasoning(m, findings, evidence)` called after `_staged_path_reasoning`;
  - `path_trace_hops`, `path_trace_loss_onset_hop` and `path_trace_destination_loss_pct` added to the normalizer.
- Modify: `src/veilbreaker/readiness.py`, `src/veilbreaker/survey.py` (`FLAGS` gains `"path_trace"`), `src/veilbreaker/survey_metrics.py` (`'path_trace_destination_loss_pct': ('Loss at last hop', '%')`)
- Test: `tests/test_path_trace_collector.py`

**Interfaces:**
- Consumes: Task 6's functions; `core.ping_host(target, count, timeout_s)`; `core.run_command`.
- Produces `PathTraceCollector(target: str).collect() -> (metrics, notes)`:
  - validate the target, run `trace_argv` with a timeout of 90 s, then parse;
  - ping each distinct hop address with `ping_host(addr, count=10, timeout_s=15)` through a `ThreadPoolExecutor(max_workers=8)`;
  - then `aggregate`, `loss_onset` and `trace_summary`.
  - Metrics:
    - `path_trace`: dict with `target`, `destination`, `destination_reached`, `tool`, `started_utc`, `rows`, `onset`, `summary`;
    - flat keys `path_trace_hops` (int), `path_trace_loss_onset_hop` (int, only when kind is 'path'), and `path_trace_destination_loss_pct` (float, when the last responding hop has a loss value).
  - Notes:
    - missing tool: "tracert/traceroute not installed; path trace not run.";
    - no target configured: "Set a public ping target in Configuration › Network to trace a path.";
    - other platforms: "Path trace is not implemented for {system}."
  - In `run`, it executes when `path_trace=True`, using `self.config.public_ping_target`, with `expected=(("path_trace_hops",),)`.
  - Engine `PATH-TRACE-001`:
    - fires when `path_trace_loss_onset_hop` is present;
    - `Severity.WARNING`, the existing transport/path `Domain` member used by `_staged_path_reasoning`, confidence 0.7;
    - title "Packet loss begins along the path";
    - observation "Loss of at least 20% starts at hop {n} and continues to the last responding hop.";
    - interpretation "Persistent loss from one hop onward points at that hop or the link into it. Routers often deprioritise replies to these probes, so confirm with an application-level test.";
    - recommendation "If hop 1, check the local link or Wi-Fi; otherwise share the trace with the owner of hop {n}.";
    - evidence keys `path_trace_loss_onset_hop`, `path_trace_destination_loss_pct`.
  - Readiness: `tracert` on Windows, `traceroute` on Linux, `ping`, plus the "Trace target" row (Configured/Missing).

- [ ] **Step 1: Write the failing tests.** Patch `run_command` to return the Task 6 fixtures, and patch `core.ping_host` to return `PingResult` values per address.
  - `test_collect_rows_and_flat_metrics`
  - `test_missing_target_note`
  - `test_invalid_target_never_runs_command`: assert `run_command` is not called for `'-w 1'`
  - `test_engine_path_loss_finding`
  - `test_engine_silent_for_deprioritised`
  - `test_run_option_collects`
  - `test_readiness_lists_trace_tool`
- [ ] **Step 2: Run the tests and confirm they fail.** Expected: AttributeError/TypeError.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `python -m unittest tests.test_path_trace_collector tests.test_path_trace -v` plus the survey and readiness tests. Expected: OK.
- [ ] **Step 5: Commit**: `git commit -m "Path trace: collector with per-hop ping, run option, loss-onset finding"`.

### Task 8: Path trace result section and article

**Files:**
- Create: `src/veilbreaker/path_trace_ui.py`
- Modify: `src/veilbreaker/gui.py`:
  - "Measurements" gets `"Path trace"` after `"Nearby Wi-Fi"`;
  - the collector card `("path_trace", "Path trace", "Trace the route to the ping target and measure loss and latency at each hop. Sends bounded probes.")` with icon `'network'`;
  - `display_payload` wiring.
- Modify: `src/veilbreaker/references/networking.py` (article)
- Test: `tests/test_path_trace_ui.py`

**Interfaces:**
- Consumes: the `metrics['path_trace']` dict from Task 7.
- Produces:
  - `PathTracePanel(QWidget)` with `show_trace(trace: dict | None)`:
    - headline and next_step labels;
    - a `QTableWidget` with columns Hop, Address, Loss %, Best ms, Avg ms, Worst ms, Jitter ms, Replies;
    - hidden hops show "No reply (hidden hop)" across the row, never 0;
    - the onset row and later rows are tinted amber, and deprioritised hops are marked "probe replies limited" in the Loss % cell tooltip;
    - empty state: "Not run. Select Path trace under Run diagnostic, then run."
  - Article id `path-trace-per-hop-loss`, title "Path trace: finding where loss begins". It covers:
    - how tracert/traceroute and per-hop echo work;
    - reading loss that persists versus intermediate-only loss;
    - ICMP deprioritisation;
    - asymmetric routes;
    - hop 1 as the local link;
    - what to send to a provider.

    Keywords: `('traceroute', 'tracert', 'MTR', 'hop', 'packet loss')`.

- [ ] **Step 1: Write the failing tests.**
  - `test_empty_state`
  - `test_hidden_hop_text_not_zero`
  - `test_onset_rows_marked`: check the background role colour on rows ≥ onset
  - `test_result_section_and_card`
  - `test_article_registered`
- [ ] **Step 2: Run the tests and confirm they fail.**
- [ ] **Step 3: Implement.** Take a 1280×720 screenshot with the GUI screenshot tool and review it.
- [ ] **Step 4: Run** `python -m unittest tests.test_path_trace_ui tests.test_gui_finish tests.test_field_library -v`. Expected: OK.
- [ ] **Step 5: Commit**: `git commit -m "Path trace: per-hop section and field article"`.

### Task 9: Survey map export (KML, CSV, GeoJSON with measurements)

**Files:**
- Create: `src/veilbreaker/map_export.py`
- Modify: `src/veilbreaker/map_ui.py`:
  - the button `'Export GeoJSON…'` becomes `'Export map data…'`;
  - `export()` offers the filters `GeoJSON (*.geojson)`, `KML for Google Earth (*.kml)` and `CSV for QGIS or spreadsheets (*.csv)`, and dispatches on the chosen filter;
  - update any test that clicks the old label.
- Modify: `src/veilbreaker/references/field.py` (article)
- Test: `tests/test_map_export.py`

**Interfaces:**
- Consumes:
  - the survey map model (`features.features[*].properties` with `run_id`, `label`, `observation_id`, `quality{label,qualified}`, `horizontal_accuracy_m`, `fix_utc`, `manual`, `placed_utc`);
  - `model['run_metrics'][run_id]` and `model['run_context'][run_id][metric_key]`;
  - `survey_metrics.METRICS`, `clean_metrics`, `provenance_label`, `point_metric`;
  - `survey_observation_export._safe`;
  - `map_data.export_geojson` (unchanged).
- Produces:
  - `export_rows(model, feature_ids) -> list[dict]`, one dict per exported feature. Keys:
    - `run_id`, `label`, `observation_id`, `latitude`, `longitude`;
    - `position_source`: `'GPS fix'` or `'Operator placement'`;
    - `position_kind`: `'measured'` for a GPS fix, `'operator-confirmed'` for a placement;
    - `location_quality`, `horizontal_accuracy_m`, `time_utc` (`fix_utc` or `placed_utc`);
    - `measurements`: `{key: {'value', 'unit', 'label', 'kind': 'measured', 'provenance'}}` for `METRICS` keys present in that run. A key that is absent stays absent.
  - `to_csv(rows) -> str`, wide format:
    - the base columns above in that order;
    - then, for each metric key present in any row (ordered as in `METRICS`), the column pair `"{key} ({unit})"` and `"{key} source"`;
    - empty cells mean not measured;
    - every str field passes through `_safe`, and numbers are written with `repr`-free `format(value, 'g')`.
  - `to_kml(rows, metric_key: str | None, model) -> str`:
    - KML 2.2 built with `xml.etree.ElementTree`, `Document/name` "Veilbreaker survey export";
    - one `Placemark` per row: `name` is the label; `description` is plain text listing the position source, quality and each measurement as "{label}: {value} {unit} — {provenance}"; `ExtendedData/Data` per base field and measurement; `Point/coordinates` as `"{lon},{lat},0"`;
    - when `metric_key` is given, a per-placemark `Style/IconStyle/color` comes from `point_metric` (`#rrggbb` → `ff{bb}{gg}{rr}`);
    - operator placements get "Operator placement — not a GPS fix" first in the description.
  - `to_geojson(model, feature_ids) -> str`: like `map_data.export_geojson`, but each feature's properties gain an additive `measurements` dict.
  - Article id `exporting-survey-maps`, title "Exporting survey maps to Google Earth and QGIS". It covers:
    - which format suits which tool;
    - measured versus operator-placed positions;
    - run metrics being per run, not per fix;
    - not interpolating in GIS without labelling the result as estimated;
    - the coordinate order and the WGS 84 datum.

    Keywords: `('KML', 'Google Earth', 'QGIS', 'GeoJSON', 'CSV', 'GIS')`.

- [ ] **Step 1: Write the failing tests.** Use a model fixture built in the test with one GPS feature (run r1, `rsrp` −95, context sources `['cellular_modem']`), one manual placement (run r2, no metrics) and one feature with label `'=HYPERLINK("x")'`.

```python
def test_rows_keep_kinds_and_absent_metrics(self):
    rows = map_export.export_rows(model, ids)
    self.assertEqual(rows[0]['position_kind'], 'measured'); self.assertEqual(rows[1]['position_kind'], 'operator-confirmed')
    self.assertEqual(rows[1]['measurements'], {})
    self.assertEqual(rows[0]['measurements']['rsrp']['kind'], 'measured')
def test_csv_neutralises_formula_text_not_negative_numbers(self):
    text = map_export.to_csv(map_export.export_rows(model, ids))
    self.assertIn("'=HYPERLINK", text); self.assertIn(',-95,', text)
def test_csv_blank_means_not_measured(self): ...      # r2 rsrp cell is '' not 0
def test_kml_is_wellformed_and_ordered_lon_lat(self):
    root = ET.fromstring(map_export.to_kml(rows, 'rsrp', model))
    coords = root.findall('.//{http://www.opengis.net/kml/2.2}coordinates')
    self.assertEqual(coords[0].text, '-97.1,32.7,0')
def test_kml_escapes_markup(self): ...                # label '<b>&' round-trips via ET without raw markup
def test_kml_operator_placement_disclaimer(self): ...
def test_geojson_additive_measurements_keep_existing_properties(self): ...
def test_map_window_offers_three_formats(self): ...   # patch QFileDialog.getSaveFileName -> (path, 'KML for Google Earth (*.kml)'); file starts with '<?xml'
```

- [ ] **Step 2: Run the tests and confirm they fail.** Run: `python -m unittest tests.test_map_export -v`. Expected: ImportError.
- [ ] **Step 3: Implement** `map_export.py`, the MapWindow export dispatch and the article.
- [ ] **Step 4: Run** `python -m unittest tests.test_map_export tests.test_map_ui tests.test_map_data tests.test_field_library -v`. Expected: OK.
- [ ] **Step 5: Commit**: `git commit -m "Survey map: KML, CSV and GeoJSON export with measured values and provenance"`.

### Task 10: Acceptance steps, documentation and handoff

**Files:**
- Modify: `docs/qualification/field-acceptance-protocol-1.0.md`. Add a section "11. Field capabilities" with these steps:
  - FC-1: spectrum holds and markers on a saved multi-sweep run;
  - FC-2: occupancy threshold;
  - FC-3: Nearby Wi-Fi on Windows with location permission granted and denied;
  - FC-4: Nearby Wi-Fi on Linux;
  - FC-5: path trace to the configured target;
  - FC-6: path trace with the target unset;
  - FC-7: KML opened in Google Earth;
  - FC-8: CSV loaded in QGIS as delimited text.
- Modify: `docs/qualification/field-acceptance-results-template.md` (regenerate the rows from the protocol IDs, the same way as before)
- Modify: `FEATURE_MATRIX.md`. Add rows for the four capabilities, each with status "Implemented; fixture-tested; field qualification pending".
- Modify: `docs/planning/AGENT_HANDOFF.md`, with an entry for this work: the base revision, the files, no contract impact, additive metric keys, the test results, and a note that it is not hardware-validated.
- Modify: `docs/superpowers/specs/2026-12-22-field-capabilities-design.md` (only the line-of-sight ruling, if Task 9 did not already amend it)
- Test: `tests/test_qualification_docs.py` (existing; it must pass unchanged)

- [ ] **Step 1: Edit** the protocol and regenerate the results template.
- [ ] **Step 2: Run** `python -m unittest tests.test_qualification_docs -v`. Expected: OK. This proves the sheet rows equal the protocol IDs.
- [ ] **Step 3: Update** FEATURE_MATRIX and AGENT_HANDOFF.
- [ ] **Step 4: Run the full isolated gate** (command in Global Constraints). Expected: exit 0, test count above 1038, one Windows-only skip.
- [ ] **Step 5: Commit** these documents by path and push with `git push origin claude/sleepy-maxwell-cb546k`. Check CI with `gh api "repos/floyd1551/veilbreaker_desktop/actions/runs?head_sha=$(git rev-parse HEAD)"`. Record the run result in AGENT_HANDOFF in a follow-up commit.

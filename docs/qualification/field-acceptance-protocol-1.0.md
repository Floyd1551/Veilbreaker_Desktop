# Veilbreaker Desktop 1.0 field acceptance protocol

Version 1, 2026-12-22. This is the planned test. Record what actually happened in a copy of the [results sheet](field-acceptance-results-template.md), never in this file. The protocol follows the 1.0 checklist in [V1_FIELD_PLATFORM](../planning/V1_FIELD_PLATFORM.md) and the release gates in the progress checklist. It replaces neither.

## Rules

- **One build, one sheet.** A run of this protocol qualifies only the build identified in section 0. Another build needs a new sheet, even when the version string is the same; see the [version audit](source-artifact-version-audit-2026-12-22.md).
- **Planned and observed stay apart.** Each step states an expected outcome. The sheet records what was seen, in the tester's words, with the evidence file that shows it.
- **Results:**
  - **Pass:** the expected outcome was seen on real equipment or data.
  - **Fail:** something else was seen.
  - **Blocked:** a prerequisite was missing; name it.
  - **Not run.**
  - **N/A:** the step doesn't apply to this build; say why.

  Automated tests, CI runs and the demo dataset never make a step Pass.
- **Label every value as measured, calculated, estimated, inferred, operator-confirmed or unknown,** the way the application does. Never fill a field with an assumed value. Leave it blank and write "unknown".
- **No transmission.** No step transmits, intercepts, bypasses or interferes. The HackRF is used receive-only. If a step seems to need more, stop and record it as Blocked.
- **Keep the evidence.** Name files `<sheet-id>_<step-id>_<short-description>.<ext>`. Keep screenshots, exported reports and evidence ZIPs with the sheet. Store the sheet and its evidence together, and record their SHA-256 values at the end.
- **Order.** Run sections 1–2 first. Sections 3–9 assume a working install. Section 10 can run after any section. Section 14 needs only the equipment you have.

## 0. Identify the run

Fill this in on the sheet before any step. A step whose identity fields are blank cannot Pass.

| Item | Record |
|---|---|
| Build | Version from Settings or `veilbreaker --version`; installer or archive file name and SHA-256; CI run ID and source commit, or "local build, commit unknown" |
| Build manifest | SHA-256 of `build-manifest.json` in the install folder; its `version`, `checks` and `offline_data` source dates |
| Machine | OS name, edition and build; CPU; memory; disk free; display resolution and Windows scaling (or Linux desktop and scale) |
| Network | How "offline" is enforced in section 4 (adapter disabled, cable out, airplane mode) and how it was confirmed |
| Phone | Model and Android version; Companion APK file name and SHA-256; version the app reports in its captures |
| SDR | Receiver model and serial; firmware as reported by **Discover HackRF**; antenna |
| GPS | Source (phone or receiver), model, and how fix quality is reported |
| Datasets | For each map, terrain, cell-reference and structure pack used: name, source, source date, license, SHA-256 (from **Installed packs**) |
| Area | Name and WGS84 bounds (west, south, east, north); site description; at least one location with known terrain and one with a known tower |

## 1. Installation lifecycle

Windows uses the per-user installer (`Veilbreaker-<version>-Setup-x64.exe`), which installs into `%LOCALAPPDATA%\Programs\Veilbreaker`. User data lives separately, in `%LOCALAPPDATA%\Veilbreaker` unless Settings names another folder.

| ID | Action | Expected |
|---|---|---|
| IN-1 | On a Windows account that has never had Veilbreaker, run the installer | Installs without administrator rights; the Start menu entry opens the application; Settings shows the expected version |
| IN-2 | Run `veilbreaker selftest` from the install folder | Exit 0 and a self-test summary; no network needed |
| IN-3 | Upgrade path. Copy the data folder and the old install folder elsewhere, with a hash list. Then install the candidate over the previous release | Existing runs, surveys, field areas and regional packs open unchanged. Settings are kept. The version shown is the candidate's |
| IN-4 | After IN-3, list files in the install folder that the candidate's archive doesn't contain | Record them. Leftover files from the old version are a finding, because the installer replaces files but does not remove obsolete ones |
| IN-5 | Uninstall from Windows Settings → Apps | Program folder removed; data folder kept |
| IN-6 | Reinstall the candidate | Data from before IN-5 opens unchanged |
| IN-7 | Linux: install the `.deb` with the package manager, launch from the desktop menu, run `veilbreaker selftest`, then remove the package | Same expectations as IN-1, IN-2 and IN-5; the user data folder is kept |
| IN-8 | Linux: install from the archive with `installer/install-linux.sh`, then remove with `uninstall-linux.sh` | Same as IN-7 |

## 2. Display and legibility

| ID | Action | Expected |
|---|---|---|
| DS-1 | Open all seven workspaces at 1280×720, 1366×768 and 1920×1080, each at 100% and 125% Windows scaling | No clipped text, buttons or labels; every control reachable by scrolling; nothing overlaps |
| DS-2 | At the smallest size, open a calculator in Tools, calculate, and look at the result | The result is in view after **Calculate** without scrolling by hand |
| DS-3 | Narrow the window below 1050 px wide | Compact navigation replaces the sidebar and every workspace stays reachable |

Record screenshots only for failures and one passing set per size.

## 3. Prepare a field area (online)

**Configuration → Field readiness → Offline data → Regional terrain and structure packs…**

| ID | Action | Expected |
|---|---|---|
| AP-1 | In **Add / download**, enter the area bounds and choose **Find USGS terrain for area**, then **Review suggested tiles…** | Each tile shows its source, date, size and whether it is already installed |
| AP-2 | **Download selected tiles** | Progress shows downloading, checking raster data and installing. Each installed tile appears in **Installed packs** with its provider, source date, license, bounds, SHA-256 and integrity status |
| AP-3 | **Install included CONUS structures** | Physical-structure packs installed; the counts reported match **Installed packs** |
| AP-4 | Open a survey map, choose **Cell references / assess path…**, and choose **Install included cell reference** or import an authorized dataset | The reference source, license and dataset date appear in the dialog |
| AP-5 | In **Area preview**, enter the same bounds, choose **Check local data**, then **Save new** with the area name | The result lists maps, terrain, cell references and structures with their gaps. The area is saved with its check time |
| AP-6 | In a survey, choose **Prepare report map…** and **Download USGS aerial preview** for the site | Imagery is saved with its bounds, source, date and hash. Leave N/A if aerial imagery isn't needed for the site |
| AP-7 | **Installed packs → Verify SHA-256** on every pack | All verify |

## 4. Work offline

| ID | Action | Expected |
|---|---|---|
| OF-1 | Enforce offline as recorded in section 0 and confirm it (for example, a browser can't load a site) | Confirmation recorded |
| OF-2 | Close and reopen Veilbreaker | It opens normally with no waits or errors about the network |
| OF-3 | **Area preview → Load area**, then **Check local data** | Same datasets and gaps as AP-5, with a new check time |
| OF-4 | Open the survey map | The CONUS overview renders; receiver positions are labelled as receiver positions, not tower locations |
| OF-5 | Try one online-only action, such as **Find USGS terrain for area** | A clear unavailable or failed message; no hang; installed packs unaffected |
| OF-6 | Tools: open five calculators from different categories and two field-library articles, and follow one link inside an article | Everything works offline; the link opens inside the application |

## 5. Survey with real equipment

**Surveys → New survey**. Name the survey after the sheet ID.

| ID | Action | Expected |
|---|---|---|
| SV-1 | Build a survey of at least four points with the tests the site needs, then **Save survey** | The survey is saved without starting a test |
| SV-2 | **Run next unrun test / continue session** at point 1 | The result shows in Investigate. Missing measurements are shown as unknown, not zero |
| SV-3 | At point 2: **Capture next point with phone…**, connect over USB, approve the code on the phone, then **Connect and capture this point** | Phone evidence is attached to the point. Identity, freshness and location quality are labelled. Capture pauses after one point |
| SV-4 | At point 3: **Configuration → Receiver → RF receiver**, **Discover HackRF**, then **Capture selected preset** (receive only) | The sweep is saved with receiver, frequency range, bin width and gain. The SDR report doesn't claim interference or carrier identity |
| SV-5 | **Survey map** | Points with GPS evidence are placed. Points without GPS are not given an invented position |
| SV-6 | **Operator observations…**: record a feature with GPS at one point, and a survey-wide observation without GPS; attach a photo to one | Both saved with time and ID. Unknown material is accepted. The photo is attached and no GPS position is taken from it |
| SV-7 | Take repeat measurements on either side of the observed feature, keeping device, band and antenna orientation | Both runs are attached. The report shows the difference as measured values, without asserting material loss |
| SV-8 | **Survey calculations…**: attach a calculation snapshot, such as free-space path loss for the site | The snapshot keeps its inputs, units, assumptions and version. Changing an input afterwards doesn't change any measurement |

## 6. Towers, cell references and line of sight

From the survey map: **Cell references / assess path…**

| ID | Action | Expected |
|---|---|---|
| TL-1 | **Match serving cells in selected test** on a run with a complete serving-cell identity | Status shows the match type. The reference's source and dataset date are shown with it |
| TL-2 | Match a run where only partial identity (for example PCI and EARFCN) is known | The application presents candidates, not an identification. Ambiguity is kept in the saved context |
| TL-3 | **Nearby structures / assess path…** at the same point | Physical structures are listed separately from estimated cell locations. No structure is linked to a carrier without supporting evidence |
| TL-4 | **Assess selected path…**, then **Use installed terrain** or **Use installed path coverage**; enter antenna heights and frequency; **Calculate terrain profile** | The profile shows terrain, Earth curvature and the Fresnel zone. Contributing tiles are listed with checksums and source dates. Assumptions are stated, including that bare-earth terrain omits buildings and vegetation |
| TL-5 | Repeat TL-4 for a path that leaves installed coverage or crosses no-data | Gaps are reported as gaps. Unknown elevation is not drawn as zero. The assessment says it is incomplete |
| TL-6 | **Keep assessment in context**, then **Save context to survey** | The context, with assumptions and candidates, is saved to the survey |
| TL-7 | Compare TL-4's profile with the site, a known LOS or a published survey | Record the comparison as observed. Agreement here is evidence for this path only |

## 7. Reports and portability

| ID | Action | Expected |
|---|---|---|
| RP-1 | **View survey report / save HTML…** | The report includes measurements, observations, photos, calculation snapshots, LOS context and map, with measured, observed and modelled information visibly separate |
| RP-2 | **Complete survey**, then **Reopen survey**, edit one observation, and check **View edit history** | The original time and ID are kept and the edit history shows both values |
| RP-3 | **Export survey and all available evidence…** | A ZIP with an integrity manifest |
| RP-4 | **Evidence → Verify evidence ZIP…** on RP-3's file | Verified |
| RP-5 | Copy the ZIP to a second machine (the other OS if possible) that is offline, verify it and open the report | Verifies and renders without network access |
| RP-6 | Change one byte of a copy of the ZIP and verify it | Verification fails. Record the message; it names the damaged entry when the archive itself still opens |

## 8. Failure and recovery

| ID | Action | Expected |
|---|---|---|
| FR-1 | Disconnect the network during **Download selected tiles** | The tile fails with a clear message. Packs installed earlier are unchanged and verify. A retry after reconnecting succeeds |
| FR-2 | Cancel a tile download | Cancelled. Nothing partial appears in **Installed packs** |
| FR-3 | Unplug the phone during a phone capture | Partial evidence is kept and labelled. The point can be captured again |
| FR-4 | Unplug the HackRF during a sweep | The run ends with a clear error. Evidence captured before the unplug is kept |
| FR-5 | End the Veilbreaker process from Task Manager during a survey run, then reopen and use **Recover interrupted captures** | The run is saved with status "interrupted" and the unfinished collector is named. Acquisition is not resumed. Other survey data is intact |
| FR-6 | Unplug the GPS source during a survey point | Location is marked unknown or stale, never reused as current |
| FR-7 | Fill or remove the destination during an evidence export (for example, a USB drive pulled out) | The export fails with a clear message. The survey itself is unchanged |
| FR-8 | Expired or invalid provider credentials | N/A in this build: no provider used here needs a credential. Revisit if one is added |

## 9. Toolbox and references (offline)

| ID | Action | Expected |
|---|---|---|
| TB-1 | Check three calculator results against an independent reference (a datasheet, a textbook or another trusted tool) | Agreement within the stated rounding. Record both values and the source |
| TB-2 | Give each calculator from TB-1 an invalid input (negative distance, zero frequency) | A clear message; no crash or misleading result |
| TB-3 | Search the field library for a troubleshooting topic relevant to the site | Relevant articles are found and their sources and review dates are shown |

## 10. Field capabilities

These steps cover the spectrum traces, Nearby Wi-Fi, path trace and map export added on 2026-12-22. They are fixture-tested; these steps are their first check against real hardware and real networks.

| ID | Action | Expected |
|---|---|---|
| FC-1 | Open a saved SDR run with at least 10 sweeps in **Investigate › Spectrum**. Turn on Max hold and Min hold, press **M** at two peaks and **P** for the next peak | Max hold sits on or above the median and Min hold on or below it at every frequency. Markers read frequency and "dB relative", and the delta line shows ΔM2−M1. Nothing is labelled dBm |
| FC-2 | Raise the occupancy threshold until the gold strip clears, then lower it | The busy percentage in the summary follows the threshold. The summary says occupancy is not proof of interference or of a transmitter's identity |
| FC-3 | On Windows 11, run with **Nearby Wi-Fi** selected, first with location access for desktop apps granted, then denied | Granted: the access point count, channel chart and table appear, with the note that Windows reports its most recent scan. Denied: no access points are invented; the collection note names location permission and the section stays "Not run" or empty |
| FC-4 | On Linux with NetworkManager, run with **Nearby Wi-Fi** selected | Access points are listed with reported bands. Compare the count and the strongest networks with another scanner on the same machine, and record both |
| FC-5 | With the public ping target set, run with **Path trace** selected | Hops are listed in order, hidden hops read "No reply (hidden hop)", and loss and delay per hop are shown with the number of echo requests. Compare with a manual `tracert -d` or `traceroute -n` and record differences |
| FC-6 | Clear the public ping target, check readiness, then run with **Path trace** selected | Readiness shows "Trace target" as Missing. The run completes; the collection note asks for a target; no trace command is started |
| FC-7 | On the survey map, choose a metric and **Export map data…** as KML; open the file in Google Earth | Placemarks sit at the surveyed positions with the same colours as the map. Operator placements say "Operator placement — not a GPS fix". Descriptions list each measurement with its source |
| FC-8 | Export the same points as CSV and load it in QGIS as delimited text (X longitude, Y latitude, EPSG:4326) | Points line up with the GeoJSON export of the same view. Empty metric cells stay empty (not zero), and negative values such as RSRP stay numeric |

## 12. Radar and instruments

These steps cover the read-only radar support added on 2026-12-23. They are fixture-tested; these steps are their first check against real modules. Measure distances with a tape from the front face of the module. Record firmware versions if the manufacturer's tool shows them.

| ID | Action | Expected |
|---|---|---|
| RAD-1 | Configure an LD2450 (wall) in **Configuration › Instruments**, then **Connect** in **Investigate › Radar and instruments** with the room empty | Connected; about 10 frames/s; rejected frames and discarded bytes stay at or near 0; no targets, or only ones you can explain (a fan, a mirror) |
| RAD-2 | A person stands on the centre line at 1, 2 and 4 m, then at 2 m at +45° and −45° | Distance within about 0.2 m of the tape; angle within about 10° and on the correct side (record which sign the module uses for left and right) |
| RAD-3 | Repeat RAD-1 and RAD-2 with an LD6004 mounted on a wall | As above; z is reported; zone states change as the person moves between zones. Note any difference from the community-documented format |
| RAD-4 | Mount the LD6004 on the ceiling, set Mounting to Ceiling, and walk under and around it | The view is centred on the sensor; horizontal distance grows as the person walks away; z is roughly the ceiling height minus the person's height |
| RAD-5 | Connect a module on the wrong baud rate, then with TX disconnected | Rejected frames or discarded bytes rise; after 3 s the card says "No valid frames: check wiring, power and baud rate"; nothing crashes |
| RAD-6 | Open the port in Hi-Link's tool, then press Connect in Veilbreaker | "Serial port … is in use or unavailable"; the app stays responsive |
| RAD-7 | Connect both modules and **Record** for 2 minutes while a person walks, then **Stop recording** | One capture with both devices listed under Recorded captures; the strip is visible; reopening the capture works |
| RAD-8 | Record with two modules, then unplug one module's USB cable during the recording | Only that card shows an error and returns to a connectable state; the other device and the recording continue; the saved capture is complete |
| RAD-9 | Record, then end the Veilbreaker process from Task Manager; restart and press **Finalize** on the partial capture | The partial is listed; Finalize gives a capture marked interrupted with a note about incomplete lines |
| RAD-10 | Attach a capture to a survey point; view the report; export the survey | The report has "Attached instrument captures" with calculated summaries; the export contains `instrument-capture-<sha256>.json` and verifies |
| RAD-11 | Edit one number in a saved capture file with a text editor, then try to attach it | Refused: "failed integrity validation" |
| RAD-12 | Face the two radars at each other about 2 m apart, record 2 minutes; then turn one away and record again | Compare coincident seconds between the two captures and record them. A difference is an observation, not proof of interference |

## 13. Wireless survey

These steps cover the receive-only band survey and the passive Bluetooth scan added on 2026-12-23. They are fixture-tested; these steps are their first check against real hardware. Use the same HackRF, antenna and gain for steps you compare. Record the survey length and profiles for every run.

| ID | Action | Expected |
|---|---|---|
| WS-1 | At a location with known NOAA Weather Radio coverage, run a Band survey with only the NOAA profile; tune a weather radio through WX1–WX7 at the same spot | The channel the radio receives clearly is Heard or Weak or intermittent; channels with no reception are Not detected in this capture. Record any disagreement |
| WS-2 | Import a NOAA transmitter CSV in **Configuration › Offline data**, record its SHA-256, then repeat WS-1 with GPS or an operator placement | Up to three candidates per heard channel, nearest first, each labelled "candidate transmitter, not confirmed". A bad row is refused with its row number |
| WS-3 | 2.4 GHz profile with a Zigbee or Thread device near the antenna: once powered, once off | The device's channel is busier when powered; a note names the overlapping Wi-Fi channels and says "Observation, not a cause" when busy ≥ 25% |
| WS-4 | 902–928 MHz profile near a LoRa or Z-Wave device that reports regularly | Activity on the device's channel or grid; record how many sweeps were busy and the survey length |
| WS-5 | Land-mobile profile anywhere | Band-level numbers only: busy % of the band and strongest level above the floor; no channel chart, table or frequency list in the section, the survey report or the exports. The raw sweep file is in the run evidence |
| WS-6 | **Nearby Bluetooth** in a quiet room, then the same spot and time with people and devices present | Device count and categories rise in the busy room; addresses are shortened (`AC:23:3F:xx:xx:xx`); names appear in the app but not in the survey report or a CSV export unless **Include device names** is ticked |
| WS-7 | On Linux, run Nearby Bluetooth with BlueZ experimental features off (or BlueZ older than 5.56) | "Passive Bluetooth scanning is not available on this system: …"; no active scan is started (check with `btmon` that no scan requests are sent) |
| WS-8 | Run a Band survey with no HackRF connected | "Band survey not run: no HackRF detected …"; the rest of the run completes |
| WS-9 | Run Nearby Bluetooth on a machine with Bluetooth off or no adapter | A not-available note with the reason; the rest of the run completes |
| WS-10 | Run Quick, Standard and Thorough with every profile selected; note the wall-clock time of each, then run Standard again | Times near 30, 120 and 300 s plus start-up; the second Standard run asks for sweep counts from the measured rates (`wireless-sweep-rates.json`) and its time is closer to 120 s. No range exceeds 120 s |

## 14. Receivers, GPS and private networks

These steps cover the receivers, USB GPS and private-network labels added on 2026-12-25. They are fixture-tested; these steps are their first check against real hardware. Use only the equipment you have and mark the rest N/A. The owner has a HackRF now and plans a USRP B210. Receive only, throughout.

| ID | Action | Expected |
|---|---|---|
| RX-1 | HackRF selected: **Configuration › RF receiver › Discover receivers**, then a 2400–2500 MHz capture | The board and its serial are listed; the trace appears; the capture's `.capture.json` names `hackrf` and the `hackrf_sweep` command |
| RX-2 | Select SoapySDR with a B210 (or another SoapySDR device), Device `driver=uhd`; Discover receivers | `soapy_power --detect` lists the device. Readiness shows the note that a radio in use by other software cannot sweep |
| RX-3 | SoapySDR: the same 2400–2500 MHz capture as RX-1, same antenna and place, gain 30 dB | A trace in relative dB; `.capture.json` names `soapy_power` and the command. Record the strongest peak in both captures; levels are not expected to match (both uncalibrated) |
| RX-4 | While the B210 serves a private network (or other software holds it), start a SoapySDR capture | The capture fails with the tool's error and the rest of the run completes; nothing is sent to the radio beyond the sweep command |
| RX-5 | Select RTL-SDR with a dongle; Discover receivers; capture 900–930 MHz | `rtl_test -t` output is shown; the trace appears. A range outside 24–1766 MHz is refused before the tool runs |
| RX-6 | Select a receiver whose tools are not installed, then run a Band survey | "Band survey not run: the <receiver> host tools (<tools>) were not found. …"; the rest of the run completes |
| GP-1 | **Configuration › GPS**: source `serial`, the USB GPS port and baud; run outdoors with a clear sky | Position, fix quality, satellites and HDOP from the receiver, labelled with source `gps_serial`. Compare with a known position and record the difference |
| GP-2 | Repeat GP-1 indoors, or with the antenna covered, until the receiver loses its fix | No position is recorded and no older position is reused; the note reads "GPS port … gave no position within 3 s; location remains unknown." |
| GP-3 | With the GPS on its port and a cellular modem attached, run with modem auto-discovery | The modem is found; the GPS port is not probed (no AT commands in the GPS's output) |
| GP-4 | Unplug the GPS during a run | "GPS port … could not be opened" or "read failed", with the system's error and "location remains unknown"; the rest of the run completes |
| PN-1 | With a phone or modem on a private network (MCC 001, 999 or 315-010), match the capture against the cell references | The cell is labelled "private or test network" and is not reported as "no reference match"; the cellular report's MCC / MNC row carries the label |

## 15. Sign-off

The sheet ends with:
- counts of Pass, Fail, Blocked, Not run and N/A;
- every Fail and Blocked with an issue reference;
- the tester's name and date;
- SHA-256 values for the sheet and its evidence folder.

The owner decides whether the build meets 1.0. This protocol does not decide that.

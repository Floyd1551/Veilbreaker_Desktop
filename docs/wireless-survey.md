# Wireless survey

Status as of 2026-12-23. Implemented and fixture-tested. **Not yet qualified with real hardware**: the field acceptance protocol, section 12, has the steps (WS-1 to WS-10).

The wireless survey adds two run options that show which other wireless systems are active where you stand:

- **Band survey**: receive-only sweeps of common bands with the chosen spectrum receiver (HackRF, a SoapySDR device or an RTL-SDR), with how busy each channel was.
- **Nearby Bluetooth**: a passive listen for Bluetooth Low Energy advertisements.

Neither one diagnoses your connection directly. They record the radio surroundings of a point, so you can compare points, visits and times of day.

> **Receive only.** The band survey only listens. Nearby Bluetooth only listens: it never sends scan requests, connects or pairs. Nothing is decoded beyond what each section below names.

## What the values mean

| Kind | Examples | Label in the app |
| --- | --- | --- |
| Measured (uncalibrated) | Sweep levels, relative dB; Bluetooth RSSI, dBm as the adapter reports it | "relative dB (uncalibrated)", "adapter-reported, uncalibrated" |
| Calculated | Busy %, strongest level above the floor, device counts, NOAA channel states | "Calculated" |
| Inferred | Bluetooth device categories, with their basis | "Inferred" |
| Operator-supplied reference | The NOAA transmitter list you import | "operator-supplied reference" |
| Candidate | A NOAA transmitter that could explain a heard channel | "candidate transmitter, not confirmed" |

## Set up

1. **Configuration › Wireless survey.**
   - Tick the profiles to sweep. All are ticked by default.
   - Choose the survey length: **Quick** (about 30 s), **Standard** (about 120 s, the default) or **Thorough** (about 300 s). The time is shared between the ticked profiles, so fewer profiles get more sweeps each.
   - Set the busy threshold (3–30 dB above the floor; default 10 dB).
   - Set the Bluetooth listening time (10–60 s; default 20 s).
   - Press **Save wireless survey settings**.
2. **Band survey** needs a spectrum receiver and its sweep tool, chosen in Configuration › Spectrum receivers: `hackrf_sweep` for a HackRF, `soapy_power` for a SoapySDR device such as a USRP B210, or `rtl_power` for an RTL-SDR. See [Spectrum receivers](receivers.md). The gain settings in Configuration › RF receiver apply; for a HackRF, so do the amplifier and antenna power settings. An RTL-SDR covers 24–1766 MHz only, so the 2.4 GHz and 5.8 GHz profiles cannot run on it.
3. **Nearby Bluetooth** needs a Bluetooth adapter and the bundled `bleak` library.
   - **Windows:** any adapter Windows supports.
   - **Linux:** BlueZ 5.56 or later running with experimental features (`bluetoothd --experimental`), and kernel 5.10 or later. Otherwise the scan says why it cannot run. It never falls back to active scanning.
   - **macOS:** not available. macOS has no passive scanning.
4. **NOAA transmitters (optional).** In **Configuration › Offline data**, choose **NOAA Weather Radio transmitters…** and import a CSV:

   ```
   call_sign,frequency_mhz,site,latitude,longitude,power_w,source
   ABC12,162.550,Example Hill,35.12,-90.05,1000,NWS station listing 2026-12
   ```

   - `power_w` and `source` are optional.
   - Call signs are 3–6 letters or digits, and frequencies must be one of the seven NOAA channels.
   - A bad row is refused with its row number. The file is limited to 5,000 rows.
   - Veilbreaker stores the list with its SHA-256 and labels it an operator-supplied reference. It bundles no list of its own.

**Run diagnostic** shows whether each part is ready.

## Run

Select **Band survey**, **Nearby Bluetooth** or both, under Run diagnostic or in a survey step. Each saves its notes and evidence even when it cannot run, and the rest of the run carries on.

- When both the SDR sweep and the band survey are selected, the SDR sweep runs first. Band-survey sweeps never enter the SDR report or its baseline.
- Each range is swept in calls of at most about 35 s and 1,000 sweeps; a call is stopped if it runs past three times its expected length (at most 120 s). Veilbreaker learns how fast your receiver sweeps each range and stores that in `wireless-sweep-rates.json`. Later surveys then fit their time budget more closely. `rtl_power` makes one sweep per call, so for an RTL-SDR the survey counts the sweeps it actually got and learns no rate.

## Band survey

| Profile | Swept | Shown |
| --- | --- | --- |
| NOAA Weather Radio | 162–163 MHz | WX1–WX7, with candidate transmitters |
| 433 MHz devices | 433–435 MHz | The 433.05–434.79 MHz band |
| 902–928 MHz ISM | 902–928 MHz | LoRaWAN US915 grids, Z-Wave 908.42 and 916 MHz |
| 2.4 GHz | 2400–2484 MHz | Zigbee/Thread 11–26, Bluetooth LE 0–39, Wi-Fi 1–13 |
| 5.8 GHz ISM | 5725–5895 MHz | Wi-Fi 149–177 |
| FM broadcast | 88–108 MHz | 88.1–107.9 MHz |
| Broadcast TV | 54–88, 174–216, 470–608 MHz | US channels 2–36 |
| ADS-B / UAT | 1085–1095, 975–981 MHz | 1090 and 978 MHz |
| Land-mobile radio | 150–174, 450–470 MHz | **Band-level numbers only** |

**Investigate › Band activity** shows each profile in turn:

- a headline, the notes, a chart with the busy channels shaded, and a channel table;
- each channel's busy % (the share of sweeps in which its strongest bin was at least the threshold above that sweep's noise floor);
- each channel's strongest level above the floor;
- each channel's coverage and state: **Active**, **Quiet in this capture** or **Not covered**.

The noise floor of each sweep is the 20th percentile of its bins.

- **NOAA.** Each channel is shown as one of:
  - **Heard**: busy in at least half the sweeps;
  - **Weak or intermittent**;
  - **Not detected in this capture**;
  - **Not covered**.

  When a transmitter list is imported and the point has a position, up to three candidates within 150 km are listed for each heard or weak channel, nearest first, with distance and bearing. The position is an operator placement, or the run's GPS. A candidate is not confirmed: Veilbreaker does not decode the station identification.
- **2.4 GHz.** When a Zigbee/Thread channel is busy in at least 25% of sweeps, a note names the Wi-Fi channels that overlap it. This is an observation, not a cause.
- **Land mobile.** Public-safety and business radio share these bands. Veilbreaker shows only the share of each band that was busy and the strongest level above the floor. It shows no chart, channel table or frequency list, and none appears in reports or exports. The raw sweep file stays in the run's evidence.

A quiet channel in one capture is **not proof of absence**. A sweep visits each frequency briefly, and short or rare transmissions can be missed. Choose Thorough, or fewer profiles, for intermittent devices.

## Nearby Bluetooth

**Investigate › Nearby Bluetooth** lists the devices that advertised during the scan. Each row has:

- a shortened address (`AC:23:3F:xx:xx:xx`) and whether the address is random;
- the advertised name, if any;
- the median and range of RSSI;
- the number of advertisements heard;
- an inferred category with its basis;
- company and service IDs as numbers only (for example `0x004C`).

Beacons (iBeacon, Eddystone) are marked. Their identifiers are not stored.

The device count is a lower-bound estimate. Many phones change their random address every few minutes, so one phone can appear as several devices.

What Veilbreaker does not do:

- keep a device history;
- follow a device between scans;
- alert on a particular device;
- read manufacturer data beyond its company ID.

## Reports, maps and exports

- **Survey maps** label each value as measured, calculated or estimated in the CSV, KML and GeoJSON exports. They can colour points by:
  - NOAA channels heard;
  - the busiest 2.4 GHz channel;
  - the busiest 902–928 MHz channel;
  - land-mobile band activity;
  - Bluetooth devices;
  - the strongest Bluetooth signal.
- **Survey reports** have a "Wireless survey" section with, per point:
  - the NOAA channels heard and their candidates;
  - the busiest channel of each profile;
  - the land-mobile band level;
  - Bluetooth counts and categories.

  The point-details table, the export's `comparison.csv` and visit comparisons show "Shown in the Wireless survey section" in place of the raw survey data.
- **Device names** are kept in the run's evidence, so you can see them in the app. Reports, the survey export's own files (`survey.json`, `comparison.csv`, the report), map exports, run and visit comparisons and the Bluetooth CSV leave them out. A survey export includes each point's run evidence. Where that evidence holds names, the export carries a shared copy (`<run>_evidence-shared.zip`) with the names removed from `metrics.json` and `report.json`, a fresh integrity manifest and a `SHARED-COPY.txt` note recording the original's SHA-256. The complete original stays in Veilbreaker; **History › Export test evidence** exports it when complete evidence is needed. An original that fails verification is left out of the survey export, with a note. To include them in one CSV export, tick **Include device names** before pressing **Export Bluetooth CSV…**.

## Limitations

- If Veilbreaker stops during a band survey, recovery keeps the band-survey sweep files as evidence but does not analyse them; repeat the survey.

- Levels are relative and uncalibrated, whichever receiver is used. Compare points only with the same receiver, antenna, gain and placement. The survey report names the receiver.
- The band survey does not decode or identify anything. The receiver's own spurs and strong nearby signals can show as activity.
- Channel grids are the published US plans.
- Passive Bluetooth scans miss devices that are connected and not advertising.
- Adapters and operating systems filter advertisements differently.
- RSSI is not a distance.
- An imported NOAA list ages as transmitters are added, moved and retuned.

See the field library articles **Surveying other wireless bands**, **NOAA Weather Radio** and **Bluetooth Low Energy advertising**.

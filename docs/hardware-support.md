# Hardware and external-tool support

Status as of 2026-12-25, Desktop 0.77.0rc1. Planned families, with what each needs, are in the [hardware roadmap](hardware-roadmap.md); the same list is in **Configuration › Hardware catalog**. This page separates three levels for every device or tool. Read them independently:

- **Implemented**: Veilbreaker contains code that talks to the device or tool and parses its output.
- **Test-covered**: automated tests exercise that code with synthetic or saved inputs. This says nothing about real devices.
- **Physically qualified**: the workflow, including failure handling, was run against real hardware and the result is recorded in `VERIFICATION.md`, a release note or a plan verification section.

"Implemented" never implies "qualified". A device family not listed here is unsupported. All acquisition is receive-only or read-only. Veilbreaker does not transmit RF, change device firmware or change modem configuration.

## Summary

| Device / tool | Implemented | Test-covered | Physically qualified | Evidence |
| --- | --- | --- | --- | --- |
| HackRF One via `hackrf_info` / `hackrf_sweep` | Discovery and receive-only sweeps of configured ranges; amplifier and antenna power off by default | Sweep parsing and summaries. Failure paths use fixture output from the upstream tool sources: no board, busy board, read failure, timeout, stalled transfer, empty or malformed capture (`test_hackrf_failures.py`) | **Partly.** Bounded 2400–2500 MHz captures only, one device, host tools 2024.02.1, board ID 5, unknown firmware naming | `VERIFICATION.md` "Real HackRF evidence" (runs `20260930-133427-8116dd`, `20260930-133735-bd3cba`) |
| Sierra Wireless / Semtech EM9190, EM9191, EM7690, EM929x (`sierra_em9`) | Read-only AT queries including `AT!GSTATUS?` and `AT!NRINFO?` | Parsing is exercised indirectly. Collector failure paths (missing final result code, port exceptions) are covered with a scripted serial port (`test_collector_failures.py`) | **No** | `VERIFICATION.md` "Not yet verified" |
| Quectel RM520N and compatible RM/RG 5G (`quectel_rm5xx`) | Read-only AT queries including `AT+QENG`, `AT+QNWINFO` and `AT+QCSQ` | As above | **No** | As above |
| Quectel EC2x/EG2x/EC9x/EM05 LTE (`quectel_lte`), SIMCom SIM82xx/SIM83xx (`simcom`), Telit LE910Cx (`telit`), Fibocom FM350 (`fibocom`), Cinterion/Thales PLS62/ELS62 (`cinterion`), u-blox SARA-R4/R5, LARA-R6 (`ublox`) | One read-only vendor serving-cell query each (`AT+QENG="servingcell"`, `AT+CPSI?`, `AT#RFSTS`, `AT+GTCCINFO?`, `AT^SMONI`, `AT+UCGED?`) plus the standard 3GPP queries. Values a manual does not define stay raw under a vendor key (Fibocom LTE RSRP index, Cinterion SINR, u-blox R5 RSRQ index). u-blox values only when the modem is already in UCGED mode 2; Veilbreaker does not change the mode | Parsers against examples from the vendors' AT manuals (`tests/fixtures/modems/`, `test_modem_vendors.py`); sources in [modem AT formats](qualification/modem-at-formats-2026-12-25.md) | **No** | As above |
| Other modems: SIMCom SIM7500/SIM7600, Telit FN980/FN990, Fibocom FM150/L850, Cinterion ELS61/EXS82 and unlisted (`generic_3gpp`) | Standard 3GPP AT queries (`+COPS`, `+CxREG`, `+CSQ`, `+CGDCONT`, `+CGPADDR`) | As above | **No** | As above |
| External modem or router (`json` adapter) | Runs an operator-configured command that returns JSON | Field mapping, prefixes, missing command, failure, timeout, invalid or non-object JSON (`test_json_adapter.py`) | Depends on the adapter | None recorded |
| Starlink terminal (`starlink_grpc` module or `grpcurl`) | Read-only telemetry; optional location only when enabled | State handling, both backends' failure paths, timeout, unrecognised or non-JSON responses (`test_starlink_collector.py`). An unrecognised status leaves registration unknown rather than offline | **No** | `VERIFICATION.md` "Not yet verified" |
| GPS receiver via `gpsd` | Position and fix-quality reads | Connection failure, no report within the timeout, TPV parsing (`test_collector_failures.py`) | **No** | ROADMAP Phase 3: "Real field accuracy and broader device qualification remain open" |
| USB GPS over NMEA 0183 serial (`gps.source = serial`) | Read-only GGA, RMC and GSA from any talker; never writes to the port; the port is skipped by modem auto-discovery ([GPS sources](gps.md)) | Checksums, no-fix sentences, talkers, units, open/read failures and timeout with a scripted port (`test_nmea.py`) | **No** | Acceptance protocol §14 GP-1…GP-4 |
| SoapySDR receivers via `soapy_power` (USRP B200/B210, LimeSDR, bladeRF, Airspy, SDRplay) | Discovery (`soapy_power --detect`) and receive-only sweeps; device string and one gain ([Spectrum receivers](receivers.md)) | Command lines, range and gain limits, tool lookup including radioconda, capture records (`test_receivers.py`, `test_receiver_naming.py`) | **No** | Acceptance protocol §14 RX-2…RX-4 |
| RTL-SDR via `rtl_power` | Discovery (`rtl_test -t`) and receive-only sweeps, 24–1766 MHz | As above | **No** | Acceptance protocol §14 RX-5 |
| Android phone with the Veilbreaker Companion (saved capture or live USB through ADB) | Versioned capture import, live USB sessions with on-phone pairing, survey-point capture | Extensive, using synthetic captures and mocked USB transport | **Partly.** Windows USB discovery verified against one connected Samsung (0.31.0rc2). A full survey capture and the failure cases are not qualified | `ROADMAP.md` 0.31.0rc2; `VERIFICATION.md` 0.39 and 0.41 entries |
| Host network tools (`ping`, `ip`, `iw`, `netsh`, DNS) | Linux and Windows collectors | Linux network failure notes; Windows `netsh`, NetTCPIP and `route.exe` parsing and failures (`test_windows_collectors.py`) | Windows hosts used in development. `netsh` parsing reads English field names; other languages leave Wi-Fi state unknown with a note. The `route.exe` fallback is language-independent | README "Current qualification limits" |
| Hi-Link HLK-LD2450 24 GHz radar (serial, 256000 baud) | Read-only decoding of the published target frame (3 targets: x, y, speed, resolution); live view, recording, interference symptoms, survey attachment. Never sends a command | Frame decoding from the manual's example, garbage and split reads, wrong end markers, capture integrity, unplug and port-in-use paths with fake transports (`test_radar_protocols.py`, `test_instrument_session.py`, `test_instruments_ui.py`) | **No** | [Radar and instruments guide](radar-and-instruments.md); acceptance protocol section 12 |
| Hi-Link HLK-LD6004 60 GHz radar (serial, 115200 baud) | Read-only decoding of target (0x0A04) and zone (0x0A0A) frames. **The format is community-documented, not published by Hi-Link**; point-cloud frames are counted, not decoded. Never sends a command | Synthetic frames built to the community format: checksums, oversize lengths, count mismatches, split reads (`test_radar_protocols.py`) | **No** | As above |
| JSON-lines instruments (serial or a local command) | Shows and records one JSON object per line; command stdin is closed | Oversize, blank, non-JSON and non-object lines; command end (`test_radar_protocols.py`, `test_instrument_session.py`) | Depends on the instrument | As above |
| HackRF One band survey (`hackrf_sweep`) | Receive-only sweeps of the selected wireless profiles, 5–250 kHz bins, calls of at most about 35 s and 1,000 sweeps with a timeout of three times the expected length (at most 120 s); amplifier and antenna power as in Configuration (off by default). Sweeps stay separate from the SDR report | Sweep counts, rate store, timeouts, splitting, corrupt rate store, missing HackRF, channel analysis with fixture CSVs (`test_band_survey.py`, `test_wireless_activity.py`) | **No.** No band-survey run on a real HackRF yet | [Wireless survey guide](wireless-survey.md); acceptance protocol section 13 |
| Bluetooth adapter on Windows (WinRT, through bleak 3.1.0) | Passive Bluetooth LE advertisement scan only: no scan requests, connections or pairing | Passive-only construction, refusal without fallback, platform data parsing, address shortening, export without names (`test_ble_scan.py`) with a stand-in library | **No** | As above |
| Bluetooth adapter on Linux (BlueZ over D-Bus, through bleak 3.1.0) | As above. Needs BlueZ 5.56 or later with experimental features (`bluetoothd --experimental`) and kernel 5.10 or later; otherwise the scan reports why and does not run | As above; a missing D-Bus/BlueZ service reports "the Bluetooth service (BlueZ over D-Bus) is not running or not reachable" (checked with the real library on a machine without an adapter) | **No** | As above |
| `iperf3` throughput server | Upload and download tests, only when requested | Fixture coverage | **No.** No external server qualification | `VERIFICATION.md` "Not yet verified" |

## Known limits that apply regardless of qualification

- Spectrum receiver levels (HackRF, SoapySDR, RTL-SDR) are relative dB, not calibrated dBm. A short energy sweep does not identify protocols or prove interference. A band-survey channel that is quiet in one capture is not proof that nothing transmits there.
- macOS does not support passive Bluetooth scanning, so Nearby Bluetooth is unavailable there.
- When a modem does not report a field, the value stays unknown. It is not inferred. Firmware variants may format responses differently from the documented examples the parsers were written against.
- When a phone reports no neighbours or no NR identity, that absence is recorded. It does not prove those signals are absent.
- Missing optional hardware never blocks offline analysis, saved-evidence review, reports or the Tools calculators.

## Qualification still required (ROADMAP Phase 2)

1. HackRF: unplug/replug, busy device, timeout, missing host tools, every offered preset range, longer sessions.
2. Each modem family that will be listed as supported: registration and signal coverage, port selection, unsupported fields, disconnect, timeout. Keep sanitized raw AT transcripts as regression fixtures.
3. Starlink: normal, degraded and unavailable states, and both backends.
4. Android: a complete survey capture, disconnect and recovery, multiple SIMs, permissions.
5. GPS (gpsd and NMEA serial): fix acquisition, loss of fix and accuracy reporting against a known position.
7. SoapySDR (B210 first) and RTL-SDR receivers: discovery, captures compared with the HackRF, a radio held by other software.
6. Radar modules (LD2450, LD6004): positions against measured distances and angles, wall and ceiling mounting, two devices together, unplug during recording, and the LD6004 format against the module's actual firmware.

Record each result in `VERIFICATION.md` with the device model, firmware or tool version, host OS and the evidence bundle ID, then update this table.

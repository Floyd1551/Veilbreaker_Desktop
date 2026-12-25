# Hardware roadmap

Date: 2026-12-25. This is the written form of Configuration › Hardware catalog (`src/veilbreaker/hardware_catalog.py`). A test keeps the two in step.

Statuses:
- **Field-qualified:** checked against the physical device in the field. No device has this status yet.
- **Fixture-tested:** commands and parsers tested against vendor-documented or recorded output only. Passing tests are not hardware validation.
- **Planned:** queued, with what the work needs.
- **Not planned:** with the reason.

Every interface is receive-only or read-only. Nothing in this list transmits, intercepts or changes a device's configuration.

## Queue

This is the order the owner's equipment and plans suggest. The owner has a HackRF and some cellular routers, and plans a USRP B210 for a private cellular deployment.

1. **Field checks with the owner's HackRF.** These cover the receiver sections, the band survey and the spectrum views, recorded on the 1.0 field acceptance worksheet.
2. **Cellular routers.** The owner has a Cradlepoint W1850, a Sierra Wireless AirLink (reported as AV50, model to confirm; the nearest models are the RV50, RV50X and RV55) and a third router still to identify. The work reads router status through local read-only pages or SNMP, with credentials entered for each session and never stored.
3. **USRP B210 field qualification.** Once the B210 arrives, sweep a known source with both the B210 and the HackRF and compare. While the B210 is serving the private network it cannot sweep, and readiness says so.
4. **Location.** u-blox F9P accuracy fields, then the Windows Location API.
5. **Spectrum analyzers.** Signal Hound, tinySA, RF Explorer and SCPI bench analyzers. These give calibrated levels, which the SDRs cannot.
6. **KrakenSDR bearings,** for locating interference sources, not people.
7. **Survey software imports.** Ekahau projects (and Sidekick data through them), iBwave exports and NetAlly AirCheck/EtherScope results, read as reference evidence.
8. **Modems without an authoritative manual.** SIMCom SIM7600, Telit FN9x0, Fibocom FM150/L850 and Cinterion ELS61/EXS82 need a manual or a real capture first.

## Spectrum receivers

| Family | Status | Interface | Note |
|---|---|---|---|
| HackRF One | Fixture-tested | hackrf_sweep (USB) | Fixture-tested, not physically qualified. The owner's receiver; field checks pending. |
| SoapySDR receivers: Ettus USRP B200/B210, LimeSDR, bladeRF, Airspy, SDRplay | Fixture-tested | soapy_power (USB) | Fixture-tested, not physically qualified. A radio in use by other software, such as a private network, cannot sweep. |
| RTL-SDR dongles | Fixture-tested | rtl_power (USB) | Fixture-tested, not physically qualified. 24–1766 MHz. |
| USRP B210 field qualification | Planned | soapy_power with driver=uhd | Needs the owner's B210: sweep a known source with the B210 and the HackRF, compare levels and record the result. |
| KrakenSDR | Planned | KrakenSDR DSP software (local network) | Reads bearings from its local software; for locating interference sources, not people. Needs a KrakenSDR and its data format. |
| Signal Hound | Planned | Signal Hound API / Spike | Needs a unit and its sweep API; would give calibrated dBm, unlike the uncalibrated SDRs. |
| tinySA | Planned | USB serial commands | Needs a unit to confirm the read-only scan commands and output format. |
| RF Explorer | Planned | USB serial protocol | Needs a unit to confirm the published sweep data format. |
| SCPI spectrum analyzers | Planned | SCPI over LAN or USB (Keysight, Rohde & Schwarz, Anritsu, Rigol, Siglent) | Needs one analyzer for the trace query and units; read-only queries only, never configuration writes. |
| Custom FPGA processing on the B210 | Not planned | UHD FPGA image | Veilbreaker uses the stock UHD image through SoapySDR; custom FPGA development is outside receive-only diagnostics. |

## Cellular modems

| Family | Status | Interface | Note |
|---|---|---|---|
| Generic 3GPP AT modems | Fixture-tested | AT serial | Fixture-tested, not physically qualified. |
| Sierra Wireless / Semtech EM9190, EM9191, EM7690, EM929x | Fixture-tested | AT serial | Fixture-tested, not physically qualified. |
| Quectel RM5xx / RG5xx 5G | Fixture-tested | AT serial | Fixture-tested, not physically qualified. LTE SINR coding to confirm on hardware. |
| Quectel EC2x / EG2x / EC9x / EM05 LTE | Fixture-tested | AT serial | Fixture-tested, not physically qualified. |
| SIMCom SIM82xx / SIM83xx 5G | Fixture-tested | AT serial | Fixture-tested, not physically qualified. |
| Telit LE910Cx | Fixture-tested | AT serial | Fixture-tested, not physically qualified. |
| Fibocom FM350 | Fixture-tested | AT serial | Fixture-tested, not physically qualified. LTE RSRP not defined by the manual. |
| Cinterion / Thales PLS62, ELS62 | Fixture-tested | AT serial | Fixture-tested, not physically qualified. |
| u-blox SARA-R4, SARA-R5, LARA-R6 | Fixture-tested | AT serial | Fixture-tested, not physically qualified. Values only when the modem is already in UCGED mode 2. |
| SIMCom SIM7500 / SIM7600 | Planned | AT serial | Generic 3GPP today. The manual gives no units for CPSI signal values; needs a real capture. |
| Telit FN980 / FN990 | Planned | AT serial | Generic 3GPP today. The AT manual is behind a Telit login; needs the manual or a capture. |
| Fibocom FM150 / L850-GL | Planned | AT serial | Generic 3GPP today. Needs a vendor AT manual. |
| Cinterion ELS61 / EXS82 | Planned | AT serial | Generic 3GPP today. Needs the vendor AT manual. |
| External modem or router adapter (JSON) | Fixture-tested | JSON command | Adapter-defined values. |

## Cellular routers

| Family | Status | Interface | Note |
|---|---|---|---|
| Cradlepoint W1850 | Planned | NetCloud OS local status API (read-only) | Owner has one. Outdoor 5G wideband adapter. Read WAN and modem signal status with a local login entered per session and never stored. |
| Sierra Wireless AirLink RV50 / RV50X / RV55 | Planned | ALEOS SNMP or status pages (read-only) | Owner has one, reported as AV50; confirm the model on its label. Read signal and WAN status; credentials entered per session and never stored. |
| Cellular routers | Planned | Router local status API or SNMP (read-only) | Other brands, including the owner's third router (model to confirm). Read-only status pages or SNMP; credentials entered per session and never stored. |

## Location

| Family | Status | Interface | Note |
|---|---|---|---|
| gpsd | Fixture-tested | gpsd JSON (TCP 2947) | Fixture-tested, not physically qualified. |
| USB GPS (NMEA 0183 serial) | Fixture-tested | Serial, read only | Fixture-tested, not physically qualified. The port is never written. |
| Android companion capture | Fixture-tested | Imported capture file | Fixture-tested, not physically qualified. |
| u-blox F9P | Planned | NMEA serial; UBX for accuracy fields | Works now as an NMEA GPS. Planned: read its reported accuracy (UBX NAV-PVT) without configuring the receiver. |
| Windows Location API | Planned | Windows.Devices.Geolocation | Needs Windows location permission handling; would give a position without a dedicated GPS. |

## Radar and instruments

| Family | Status | Interface | Note |
|---|---|---|---|
| HLK-LD2450 radar | Fixture-tested | Serial, read only | Fixture-tested, not physically qualified. |
| HLK-LD6004 radar | Fixture-tested | Serial, read only | Fixture-tested, not physically qualified. |
| JSON-lines instruments | Fixture-tested | Serial or command, read only | Fixture-tested, not physically qualified. |

## Satellite terminals

| Family | Status | Interface | Note |
|---|---|---|---|
| Starlink terminal | Fixture-tested | gRPC management endpoint (read only) | Fixture-tested, not physically qualified. |

## Wi-Fi and Bluetooth

| Family | Status | Interface | Note |
|---|---|---|---|
| Wi-Fi scan (Windows netsh, Linux nmcli) | Fixture-tested | Operating system scan | Fixture-tested, not physically qualified. |
| Bluetooth LE passive scan | Fixture-tested | bleak (operating system adapter) | Fixture-tested, not physically qualified. Listening only. |
| NetAlly AirCheck/EtherScope | Planned | Exported test results | Needs sample exports from the owner's units to read results as evidence; no device control. |
| Ekahau Sidekick | Planned | Ekahau survey data | Read through Ekahau project import; Veilbreaker does not drive the Sidekick directly. |
| Monitor-mode Wi-Fi capture | Not planned | Packet capture | Captures other people's traffic; Veilbreaker reads only what the operating system scan reports. |

## Survey software

| Family | Status | Interface | Note |
|---|---|---|---|
| Ekahau project import | Planned | Ekahau .esx project file | Needs sample projects; would import access points and survey points as reference evidence. |
| iBwave export import | Planned | iBwave exported reports or data | Needs a sample export; would import designed coverage as a reference to compare measurements against. |
| Cell-site simulators and interception | Not planned | — | Transmitting or intercepting is outside Veilbreaker: receive-only diagnostics. |

Modem formats and their sources are in [docs/qualification/modem-at-formats-2026-12-25.md](qualification/modem-at-formats-2026-12-25.md).

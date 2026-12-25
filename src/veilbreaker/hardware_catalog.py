"""Every hardware and software family Veilbreaker reads, and those queued for it.

Field-qualified: exercised against the physical device in the field.
Fixture-tested: parsers and commands tested against vendor-documented or recorded output only.
Planned: queued, with what the work needs. Not planned: with the reason.
docs/hardware-roadmap.md is the written form of this table; tests keep the two in step.
"""
from dataclasses import dataclass
from typing import List, Optional, Tuple

STATUSES = ("Field-qualified", "Fixture-tested", "Planned", "Not planned")
CATEGORIES = ("Spectrum receivers", "Cellular modems", "Cellular routers", "Location", "Radar and instruments",
              "Satellite terminals", "Wi-Fi and Bluetooth", "Survey software")


@dataclass(frozen=True)
class CatalogEntry:
    family: str
    category: str
    status: str
    interface: str
    note: str
    key: str = ""  # receiver type or driver id, where the family maps to one


_F, _P, _N = "Fixture-tested", "Planned", "Not planned"
_FIXTURE = "Fixture-tested, not physically qualified."

CATALOG: Tuple[CatalogEntry, ...] = (
    # Spectrum receivers
    CatalogEntry("HackRF One", "Spectrum receivers", _F, "hackrf_sweep (USB)", _FIXTURE + " The owner's receiver; field checks pending.", "hackrf"),
    CatalogEntry("SoapySDR receivers: Ettus USRP B200/B210, LimeSDR, bladeRF, Airspy, SDRplay", "Spectrum receivers", _F,
                 "soapy_power (USB)", _FIXTURE + " A radio in use by other software, such as a private network, cannot sweep.", "soapy_power"),
    CatalogEntry("RTL-SDR dongles", "Spectrum receivers", _F, "rtl_power (USB)", _FIXTURE + " 24–1766 MHz.", "rtl_power"),
    CatalogEntry("USRP B210 field qualification", "Spectrum receivers", _P, "soapy_power with driver=uhd",
                 "Needs the owner's B210: sweep a known source with the B210 and the HackRF, compare levels and record the result."),
    CatalogEntry("KrakenSDR", "Spectrum receivers", _P, "KrakenSDR DSP software (local network)",
                 "Reads bearings from its local software; for locating interference sources, not people. Needs a KrakenSDR and its data format."),
    CatalogEntry("Signal Hound", "Spectrum receivers", _P, "Signal Hound API / Spike",
                 "Needs a unit and its sweep API; would give calibrated dBm, unlike the uncalibrated SDRs."),
    CatalogEntry("tinySA", "Spectrum receivers", _P, "USB serial commands",
                 "Needs a unit to confirm the read-only scan commands and output format."),
    CatalogEntry("RF Explorer", "Spectrum receivers", _P, "USB serial protocol",
                 "Needs a unit to confirm the published sweep data format."),
    CatalogEntry("SCPI spectrum analyzers", "Spectrum receivers", _P, "SCPI over LAN or USB (Keysight, Rohde & Schwarz, Anritsu, Rigol, Siglent)",
                 "Needs one analyzer for the trace query and units; read-only queries only, never configuration writes."),
    CatalogEntry("Custom FPGA processing on the B210", "Spectrum receivers", _N, "UHD FPGA image",
                 "Veilbreaker uses the stock UHD image through SoapySDR; custom FPGA development is outside receive-only diagnostics."),
    # Cellular modems
    CatalogEntry("Generic 3GPP AT modems", "Cellular modems", _F, "AT serial", _FIXTURE, "generic_3gpp"),
    CatalogEntry("Sierra Wireless / Semtech EM9190, EM9191, EM7690, EM929x", "Cellular modems", _F, "AT serial", _FIXTURE, "sierra_em9"),
    CatalogEntry("Quectel RM5xx / RG5xx 5G", "Cellular modems", _F, "AT serial",
                 _FIXTURE + " LTE SINR coding to confirm on hardware.", "quectel_rm5xx"),
    CatalogEntry("Quectel EC2x / EG2x / EC9x / EM05 LTE", "Cellular modems", _F, "AT serial", _FIXTURE, "quectel_lte"),
    CatalogEntry("SIMCom SIM82xx / SIM83xx 5G", "Cellular modems", _F, "AT serial", _FIXTURE, "simcom"),
    CatalogEntry("Telit LE910Cx", "Cellular modems", _F, "AT serial", _FIXTURE, "telit"),
    CatalogEntry("Fibocom FM350", "Cellular modems", _F, "AT serial", _FIXTURE + " LTE RSRP not defined by the manual.", "fibocom"),
    CatalogEntry("Cinterion / Thales PLS62, ELS62", "Cellular modems", _F, "AT serial", _FIXTURE, "cinterion"),
    CatalogEntry("u-blox SARA-R4, SARA-R5, LARA-R6", "Cellular modems", _F, "AT serial",
                 _FIXTURE + " Values only when the modem is already in UCGED mode 2.", "ublox"),
    CatalogEntry("SIMCom SIM7500 / SIM7600", "Cellular modems", _P, "AT serial",
                 "Generic 3GPP today. The manual gives no units for CPSI signal values; needs a real capture."),
    CatalogEntry("Telit FN980 / FN990", "Cellular modems", _P, "AT serial",
                 "Generic 3GPP today. The AT manual is behind a Telit login; needs the manual or a capture."),
    CatalogEntry("Fibocom FM150 / L850-GL", "Cellular modems", _P, "AT serial", "Generic 3GPP today. Needs a vendor AT manual."),
    CatalogEntry("Cinterion ELS61 / EXS82", "Cellular modems", _P, "AT serial", "Generic 3GPP today. Needs the vendor AT manual."),
    CatalogEntry("External modem or router adapter (JSON)", "Cellular modems", _F, "JSON command", "Adapter-defined values.", "json"),
    # Cellular routers
    CatalogEntry("Cradlepoint W1850", "Cellular routers", _P, "NetCloud OS local status API (read-only)",
                 "Owner has one. Outdoor 5G wideband adapter. Read WAN and modem signal status with a local login entered per session and never stored."),
    CatalogEntry("Sierra Wireless AirLink RV50 / RV50X / RV55", "Cellular routers", _P, "ALEOS SNMP or status pages (read-only)",
                 "Owner has one, reported as AV50; confirm the model on its label. Read signal and WAN status; credentials entered per session and never stored."),
    CatalogEntry("Cellular routers", "Cellular routers", _P, "Router local status API or SNMP (read-only)",
                 "Other brands, including the owner's third router (model to confirm). Read-only status pages or SNMP; credentials entered per session and never stored."),
    # Location
    CatalogEntry("gpsd", "Location", _F, "gpsd JSON (TCP 2947)", _FIXTURE),
    CatalogEntry("USB GPS (NMEA 0183 serial)", "Location", _F, "Serial, read only", _FIXTURE + " The port is never written."),
    CatalogEntry("Android companion capture", "Location", _F, "Imported capture file", _FIXTURE),
    CatalogEntry("u-blox F9P", "Location", _P, "NMEA serial; UBX for accuracy fields",
                 "Works now as an NMEA GPS. Planned: read its reported accuracy (UBX NAV-PVT) without configuring the receiver."),
    CatalogEntry("Windows Location API", "Location", _P, "Windows.Devices.Geolocation",
                 "Needs Windows location permission handling; would give a position without a dedicated GPS."),
    # Radar and instruments
    CatalogEntry("HLK-LD2450 radar", "Radar and instruments", _F, "Serial, read only", _FIXTURE, "hlk_ld2450"),
    CatalogEntry("HLK-LD6004 radar", "Radar and instruments", _F, "Serial, read only", _FIXTURE, "hlk_ld6004"),
    CatalogEntry("JSON-lines instruments", "Radar and instruments", _F, "Serial or command, read only", _FIXTURE, "json_lines"),
    CatalogEntry("Starlink terminal", "Satellite terminals", _F, "gRPC management endpoint (read only)", _FIXTURE),
    # Wi-Fi and Bluetooth
    CatalogEntry("Wi-Fi scan (Windows netsh, Linux nmcli)", "Wi-Fi and Bluetooth", _F, "Operating system scan", _FIXTURE),
    CatalogEntry("Bluetooth LE passive scan", "Wi-Fi and Bluetooth", _F, "bleak (operating system adapter)", _FIXTURE + " Listening only."),
    CatalogEntry("NetAlly AirCheck/EtherScope", "Wi-Fi and Bluetooth", _P, "Exported test results",
                 "Needs sample exports from the owner's units to read results as evidence; no device control."),
    CatalogEntry("Ekahau Sidekick", "Wi-Fi and Bluetooth", _P, "Ekahau survey data",
                 "Read through Ekahau project import; Veilbreaker does not drive the Sidekick directly."),
    CatalogEntry("Monitor-mode Wi-Fi capture", "Wi-Fi and Bluetooth", _N, "Packet capture",
                 "Captures other people's traffic; Veilbreaker reads only what the operating system scan reports."),
    # Survey software
    CatalogEntry("Ekahau project import", "Survey software", _P, "Ekahau .esx project file",
                 "Needs sample projects; would import access points and survey points as reference evidence."),
    CatalogEntry("iBwave export import", "Survey software", _P, "iBwave exported reports or data",
                 "Needs a sample export; would import designed coverage as a reference to compare measurements against."),
    CatalogEntry("Cell-site simulators and interception", "Survey software", _N, "—",
                 "Transmitting or intercepting is outside Veilbreaker: receive-only diagnostics."),
)


def catalog_rows(category: Optional[str] = None) -> List[CatalogEntry]:
    return [entry for entry in CATALOG if category in (None, "", "All") or entry.category == category]

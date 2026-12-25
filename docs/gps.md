# GPS sources

Status as of 2026-12-25, Desktop 0.77.0rc1. Choose the source in **Configuration › GPS**. Positions carry their source, fix quality, satellite count and HDOP when the receiver reports them. A missing value stays unknown. A serial GPS position is labelled **measured**, or **estimated** when the receiver reports dead reckoning (GGA quality 6, RMC mode E). Manual-input and simulated positions (GGA quality 7 or 8, RMC mode M or S) are not recorded as positions.

| Source | What it reads | Settings |
|---|---|---|
| `auto` (default) | gpsd if it answers; otherwise the serial port if one is set | — |
| `gpsd` | gpsd's JSON reports on TCP 2947 | — |
| `serial` | NMEA 0183 sentences from a USB GPS: GGA, RMC and GSA from any talker (GP, GN, GL, GA, BD) | Port (for example `COM5` or `/dev/ttyACM0`) and baud (4800–115200; most USB receivers use 4800 or 9600) |
| `off` | Nothing | — |

The serial reader only listens. It never writes to the port, so it cannot change the receiver's configuration. A sentence with a missing or wrong checksum is ignored. When the receiver reports no fix, Veilbreaker records no position and does not reuse an older one. Speed is converted from knots to m/s.

A port set in **Configuration › GPS** is skipped when Veilbreaker looks for a cellular modem, whatever the GPS source, so the modem probe never sends AT commands to it. Ports are compared by the device they point at, so `/dev/serial/by-id/…` matches `/dev/ttyACM0`. A USB GPS that is unplugged or missing does not mark the run incomplete; its note says why there is no position.

A u-blox F9P works as an NMEA serial GPS today. Its accuracy fields (UBX) are queued in the [hardware catalog](hardware-roadmap.md). The Android Companion's location evidence is separate and is described in [android-capture-v1.md](android-capture-v1.md).

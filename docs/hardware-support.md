# Hardware and external-tool support

Status as of 2026-12-21, Desktop 0.77.0rc1. This page separates three levels for every device or tool. Read them independently:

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
| SIMCom, Telit, Fibocom, Cinterion/Thales, u-blox (`generic_3gpp`) | Standard 3GPP AT queries (`+COPS`, `+CxREG`, `+CSQ`, `+CGDCONT`, `+CGPADDR`) | As above | **No** | As above |
| External modem or router (`json` adapter) | Runs an operator-configured command that returns JSON | Field mapping, prefixes, missing command, failure, timeout, invalid or non-object JSON (`test_json_adapter.py`) | Depends on the adapter | None recorded |
| Starlink terminal (`starlink_grpc` module or `grpcurl`) | Read-only telemetry; optional location only when enabled | State handling, both backends' failure paths, timeout, unrecognised or non-JSON responses (`test_starlink_collector.py`). An unrecognised status leaves registration unknown rather than offline | **No** | `VERIFICATION.md` "Not yet verified" |
| GPS receiver via `gpsd` | Position and fix-quality reads | Connection failure, no report within the timeout, TPV parsing (`test_collector_failures.py`) | **No** | ROADMAP Phase 3: "Real field accuracy and broader device qualification remain open" |
| Android phone with the Veilbreaker Companion (saved capture or live USB through ADB) | Versioned capture import, live USB sessions with on-phone pairing, survey-point capture | Extensive, using synthetic captures and mocked USB transport | **Partly.** Windows USB discovery verified against one connected Samsung (0.31.0rc2). A full survey capture and the failure cases are not qualified | `ROADMAP.md` 0.31.0rc2; `VERIFICATION.md` 0.39 and 0.41 entries |
| Host network tools (`ping`, `ip`, `iw`, `netsh`, DNS) | Linux and Windows collectors | Linux network failure notes; Windows `netsh`, NetTCPIP and `route.exe` parsing and failures (`test_windows_collectors.py`) | Windows hosts used in development. `netsh` parsing reads English field names; other languages leave Wi-Fi state unknown with a note. The `route.exe` fallback is language-independent | README "Current qualification limits" |
| `iperf3` throughput server | Upload and download tests, only when requested | Fixture coverage | **No.** No external server qualification | `VERIFICATION.md` "Not yet verified" |

## Known limits that apply regardless of qualification

- HackRF levels are relative dB, not calibrated dBm. A short energy sweep does not identify protocols or prove interference.
- When a modem does not report a field, the value stays unknown. It is not inferred. Firmware variants may format responses differently from the documented examples the parsers were written against.
- When a phone reports no neighbours or no NR identity, that absence is recorded. It does not prove those signals are absent.
- Missing optional hardware never blocks offline analysis, saved-evidence review, reports or the Tools calculators.

## Qualification still required (ROADMAP Phase 2)

1. HackRF: unplug/replug, busy device, timeout, missing host tools, every offered preset range, longer sessions.
2. Each modem family that will be listed as supported: registration and signal coverage, port selection, unsupported fields, disconnect, timeout. Keep sanitized raw AT transcripts as regression fixtures.
3. Starlink: normal, degraded and unavailable states, and both backends.
4. Android: a complete survey capture, disconnect and recovery, multiple SIMs, permissions.
5. GPS: fix acquisition, loss of fix and accuracy reporting against a known position.

Record each result in `VERIFICATION.md` with the device model, firmware or tool version, host OS and the evidence bundle ID, then update this table.

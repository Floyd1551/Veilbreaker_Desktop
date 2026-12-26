# Field acceptance results — FA-2026-12-22-win11-agent-cli

Copy this file for each run and name the copy after the sheet ID (for example `FA-2026-12-28-win11-01.md`). Fill in what was observed, not what was expected; the expectation is in the [protocol](../field-acceptance-protocol-1.0.md), version 1. Result is one of Pass, Fail, Blocked, Not run or N/A. Leave a cell blank or write "unknown" rather than guessing.

Evidence files are in the owner's history folder `%USERPROFILE%\Veilbreaker-history\2026-12-22-agent-cli-884e041\` with `SHA256SUMS.txt`. Steps left blank were not run. Every step here was run from the command line; the desktop window was not opened, so the GUI parts of each expectation are unchecked.

## 0. Run identity

| Item | Recorded value |
|---|---|
| Sheet ID | FA-2026-12-22-win11-agent-cli (partial run: command-line steps with the CI build) |
| Tester | Claude (agent), remotely on the owner's PC with the owner's authorization |
| Dates | 2026-12-22 |
| Build version | 0.77.0rc1, source commit `884e041` (branch `claude/sleepy-maxwell-cb546k`) |
| Installer / archive file and SHA-256 | `Veilbreaker-0.77.0rc1-windows-amd64.zip` (portable, not installed), `63065840d7e1a9f1be88a85a9436d2b46e041c738d5f9eaf46b5defd7d0b7dec`, matches its `.sha256` file |
| CI run ID and source commit | CI run 51081910604, artifact Veilbreaker-Windows; commit `884e041` |
| build-manifest.json SHA-256 and checks | `2f8db8f43bd1ccd4c6110cef7cf55a5e507a0174ea3ad343f586681332b3586a` |
| Machine (OS, build, CPU, memory, disk free) | Windows 11 (same PC as FA-2026-12-22-win11-upgrade); Intel Wi-Fi 6 AX201 adapter, connected on 5 GHz channel 36 |
| Display resolution and scaling | Not used in these steps |
| How offline was enforced and confirmed | Not used; these steps were online |
| Phone model, Android version | Not used |
| Companion APK file and SHA-256; reported capture version | Not used |
| SDR model, serial, firmware, antenna | Not used |
| GPS source and model | Not used |
| Datasets (name, source, date, license, SHA-256) | None; a fresh scratch data folder was used, and the owner's data folder and installed program were not touched |
| Area name and bounds (W, S, E, N); site notes | Not used; site ID `agent-qual` |

## Steps

### 1. Installation lifecycle

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| IN-1 | | | | |
| IN-2 | Pass | `veilbreaker.exe --version` printed `veilbreaker 0.77.0rc1`; `selftest` printed `SELFTEST PASS`, exit 0. Run from the extracted portable archive, not an installation. | `build-manifest.json` |  |
| IN-3 | | | | |
| IN-4 | | | | |
| IN-5 | | | | |
| IN-6 | | | | |
| IN-7 | | | | |
| IN-8 | | | | |

### 2. Display and legibility

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| DS-1 | | | | |
| DS-2 | | | | |
| DS-3 | | | | |

### 3. Prepare a field area (online)

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| AP-1 | | | | |
| AP-2 | | | | |
| AP-3 | | | | |
| AP-4 | | | | |
| AP-5 | | | | |
| AP-6 | | | | |
| AP-7 | | | | |

### 4. Work offline

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| OF-1 | | | | |
| OF-2 | | | | |
| OF-3 | | | | |
| OF-4 | | | | |
| OF-5 | | | | |
| OF-6 | | | | |

### 5. Survey with real equipment

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| SV-1 | | | | |
| SV-2 | | | | |
| SV-3 | | | | |
| SV-4 | | | | |
| SV-5 | | | | |
| SV-6 | | | | |
| SV-7 | | | | |
| SV-8 | | | | |

### 6. Towers, cell references and line of sight

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| TL-1 | | | | |
| TL-2 | | | | |
| TL-3 | | | | |
| TL-4 | | | | |
| TL-5 | | | | |
| TL-6 | | | | |
| TL-7 | | | | |

### 7. Reports and portability

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| RP-1 | | | | |
| RP-2 | | | | |
| RP-3 | | | | |
| RP-4 | Not run | Partial: the run's evidence ZIP (not a survey export) verified with `veilbreaker verify`: "All 10 files match the SHA-256 manifest", exit 0. | `20261222-084753-b057c4_evidence.zip` |  |
| RP-5 | | | | |
| RP-6 | Not run | Partial, same run ZIP: one byte of `metrics.json` changed (8.8.8.8 → 9.8.8.8). `verify` reported `failed`, "Integrity mismatch: metrics.json", exit 1. (A first attempt changed nothing because the replaced text was not in the file; that copy verified, as it should.) | `tampered2.zip` |  |

### 8. Failure and recovery

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| FR-1 | | | | |
| FR-2 | | | | |
| FR-3 | | | | |
| FR-4 | | | | |
| FR-5 | | | | |
| FR-6 | | | | |
| FR-7 | | | | |
| FR-8 | | | | |

### 9. Toolbox and references (offline)

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| TB-1 | | | | |
| TB-2 | | | | |
| TB-3 | | | | |

### 10. Field capabilities

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| FC-1 | | | | |
| FC-2 | | | | |
| FC-3 | Not run | Partial, command line, location access granted only. `run --wifi-scan --path-trace`: 5 access points on 4 networks; busiest channel 11 (2.4 GHz) with 2; connected channel 36 shared or overlapped by 1 other; signal reported as quality %. The chart, table and the denied case were not checked. An earlier `netsh` read on the same PC the same day listed 1 network, consistent with the "most recent scan" note. | `run1.json`, `20261222-084753-b057c4_evidence.zip` |  |
| FC-4 | | | | |
| FC-5 | Not run | Partial, command line. 13 hops to 8.8.8.8, destination reached; hops 5–9 did not answer and have no address; 8 answering hops pinged 10 times each, all 0% loss (basis "reported"), averages 1–27 ms; loss at destination 0%. Headline: "No sustained loss on the 8 hops that answered, to 8.8.8.8. 5 hops did not answer the trace." The Path trace section was not viewed. | `run1.json`, `20261222-084753-b057c4_evidence.zip` | See note 1 |
| FC-6 | Not run | Partial, command line. With the target empty, `run --path-trace` completed (exit 3, collection partial), path_trace collector `no_data`, missing `path_trace_hops`, note "Set a public ping target in Configuration › Network to trace a path." Readiness was not checked. | `run2.json`, `20261222-084944-ae1460_evidence.zip` |  |
| FC-7 | | | | |
| FC-8 | | | | |

## Sign-off

| Item | Value |
|---|---|
| Pass / Fail / Blocked / Not run / N/A | / / / / |
| Open Fail and Blocked items | |
| Tester and date | |
| SHA-256 of this sheet (computed after sign-off, stored beside it) | |
| SHA-256 list of the evidence folder (file name) | |
| Owner decision and date | |

## Notes

1. With only Path trace selected, the report still says "Host/link inventory alone does not establish service health. Collect reachability, loss/latency…" and raises "Limited diagnostic coverage", although the trace measured loss and delay to the target. Whether path-trace results count as reachability evidence is a shared decision (evidence semantics) and is left to the owner.
2. The CI bundle's `THIRD-PARTY-NOTICES.txt` lists all 44 native libraries in `_internal/*.libs`, and `third-party-licenses/` holds the Qt LGPL/GPL, Python and pyserial texts.
3. **CI builds are not complete releases.** At the owner's request the CI `Setup-x64.exe` for `884e041` (SHA-256 `d4a5db008aec738f1452d686d642bf36f827c8f3edaf6a2ea0186eb0f53708af`, matching its `.sha256` file) was installed silently over the owner's 0.77.0rc1 install, without a backup. The installer exited 0 with no restart. Afterwards:
   - The installed `veilbreaker.exe` and `build-manifest.json` are byte-identical to the CI bundle.
   - `selftest` passes and `history` lists the existing runs.
   - The owner's eight own files in the program folder were kept.
   - The installer's clean-up removed all 425 files of `offline-data`. CI builds carry no offline data (`build_release.py` adds it only when the local map and dataset inputs exist), so the install now lacks:
     - the included CONUS basemap, which the survey map loads from the program folder;
     - the included cell reference and the included structures.

   With the owner's approval, the 12-20 local build's `offline-data` (107 files, 488 MB, one cell-reference snapshot, the CONUS basemap and the structure packs) was copied back into the install folder; all 107 SHA-256 values match the source. Both installers now replace `offline-data` only when the new build carries its own (`offline-data/manifest.json`); the Windows guard was checked with Inno Setup 6 on the owner's PC both ways.


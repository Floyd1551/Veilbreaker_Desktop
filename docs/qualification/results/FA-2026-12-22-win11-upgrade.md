# Field acceptance results — FA-2026-12-22-win11-upgrade

Evidence files are in the owner's history folder `%USERPROFILE%\Veilbreaker-history\2026-12-22-before-0.77.0rc1-install\`. Steps left blank were not run.

Copy this file for each run and name the copy after the sheet ID (for example `FA-2026-12-28-win11-01.md`). Fill in what was observed, not what was expected; the expectation is in the [protocol](../field-acceptance-protocol-1.0.md), version 1. Result is one of Pass, Fail, Blocked, Not run or N/A. Leave a cell blank or write "unknown" rather than guessing.

## 0. Run identity

| Item | Recorded value |
|---|---|
| Sheet ID | FA-2026-12-22-win11-upgrade (partial run: installation steps only) |
| Tester | Scripted remote session on the owner's PC, with the owner's authorization |
| Dates | 2026-12-22 (machine clock read 2026-12-21 local evening) |
| Build version | 0.77.0rc1 |
| Installer / archive file and SHA-256 | `Veilbreaker-0.77.0rc1-Setup-x64.exe`, `8e8fa466fa8753e790065856b66d923fd3133a92c57b78a39685a3e74a5d34b0` (matches its `.sha256` file) |
| CI run ID and source commit | Local build of 2026-12-20 from the owner's `main` checkout; commit unknown (manifest records none); the tree had one uncommitted documentation edit. Does not contain the development-branch fixes. |
| build-manifest.json SHA-256 and checks | `473054de217dba2b5fe38de125ce4e56fe48e1f2b6b67378bee48e3c285eb3dd`; `passed: true`; lists the app package as 0.10.0rc1 (see the version audit) |
| Machine (OS, build, CPU, memory, disk free) | Windows 11, 10.0.26300.10251; Intel64 Family 6 Model 140; 32 GB; about 227 GB free on C: |
| Display resolution and scaling | Not used in these steps |
| How offline was enforced and confirmed | Not used in these steps |
| Phone model, Android version | Not used |
| Companion APK file and SHA-256; reported capture version | Not used |
| SDR model, serial, firmware, antenna | Not used |
| GPS source and model | Not used |
| Datasets (name, source, date, license, SHA-256) | Bundled data in the build; not exercised |
| Area name and bounds (W, S, E, N); site notes | Not used |

## Steps

### 1. Installation lifecycle

| ID | Result | Observed (what happened, with values and their labels) | Evidence file(s) | Issue |
|---|---|---|---|---|
| IN-1 | | | | |
| IN-2 | Pass | `veilbreaker.exe --version` printed `veilbreaker 0.77.0rc1`; `selftest` printed `SELFTEST PASS`, exit 0. Installed `veilbreaker.exe` `d2596646…8c02`, `VeilbreakerDesktop.exe` `3e2ef883…dd69`. | `install-0.77.0rc1.log` |  |
| IN-3 | Not run | Partial, command line only; the desktop window was not opened. Before installing, the program folder (0.68.0rc1, 4,660 files, including the owner's saved evidence ZIPs and reports) was archived as a tar and the data folder (3.8 GB, 1,052 files) copied, both with SHA-256 lists; the data copy was checked against the live folder. Silent install exit 0, no restart. Afterwards every data file was byte-identical except `veilbreaker.db`, whose SQLite dump is identical to the copy (same 6 tables, 53 runs), so only file bytes changed on open. `history` lists the existing runs. `verify` on two existing bundles: `verified`; on the 2026-09-30 bundle: `unverified`, "Legacy bundle has no integrity manifest" (predates manifests). Remaining: open runs, surveys, field areas and packs in the window; check Settings. | `SHA256SUMS-data.txt`, `SHA256SUMS-program-files.txt`, `SHA256SUMS-program-tar.txt`, `program-0.68.0rc1.tar` |  |
| IN-4 | Fail | 332 files are in the install folder but not in the 0.77.0rc1 build. 6 are uninstallers (`unins000`–`unins002`); 8 are the owner's own exported files; 318 are bundled data packs from older builds: 6 cell-reference snapshots beside the current one, and 153 structure tiles. With 7 snapshots present, "Install included cell reference" fails ("must contain exactly one snapshot"); reproduced with the real installed data into a temporary folder. The owner's already-active reference is unaffected. Fixed in source on 2026-12-22 (the bundle index now selects its snapshot); an installer clean-up of `offline-data` is proposed to the owner. | `leftover-files-after-upgrade.txt`, `installed-files-after.txt`, `build-0.77.0rc1-files.txt` | development notes, 2026-12-22 |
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
| RP-4 | | | | |
| RP-5 | | | | |
| RP-6 | | | | |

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

## Sign-off

| Item | Value |
|---|---|
| Pass / Fail / Blocked / Not run / N/A | 1 / 1 / 0 / 54 / 0 |
| Open Fail and Blocked items | IN-4 (fixed in source; needs a new build to confirm) |
| Tester and date | Scripted remote session, 2026-12-22 |
| SHA-256 of this sheet (computed after sign-off, stored beside it) | |
| SHA-256 list of the evidence folder (file name) | |
| Owner decision and date | |

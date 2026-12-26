# Agent coordination and handoff log

Shared log for agents working on Veilbreaker Desktop (Codex, Claude). Add newest entries at the top. Record what was verified, not just what was changed. The project owner has final authority over scope, architecture and releases.

## 2026-12-26 — Claude: Veilbreaker Mobile 0.8.40-dev (branch `claude/sleepy-maxwell-cb546k`)

The Mobile update assigned by the owner (D-3). Version 0.8.40-dev, version code 49. Capture format and USB contract are unchanged.

- **Branding and notices.** The header said "OUTPOST RELAY", an organisation the owner does not have. It now reads "MOBILE · version" (`AppIdentity.kt`). Tapping the header, or **About and licences** at the end of Tools, shows the version, "Copyright © 2026 Jesse C. Floyd. All rights reserved.", the proprietary terms, the read-only statement, when the app makes network requests, and notices for the Kotlin standard library (Apache-2.0), OpenStreetMap tiles (ODbL), OpenCellID (CC BY-SA 4.0) and the AOSP-derived band table (Apache-2.0).
- **Test and private networks.** `PrivateNetworks.kt` ports Desktop's `plmn.py` exactly (MCC 001, MCC 999, CBRS shared HNI 315-010 with MNC 10 or 010). The cell inventory adds a "Network:" line and the cellular overview names the network beside MCC/MNC. The OpenCellID lookup explains and sends nothing for these networks, as Desktop's cell matching does.
- **Calculators.** Nine added, 38 → 47: great-circle distance, initial bearing, DMS to decimal degrees, antenna downtilt, receiver sensitivity, effective aperture, radome thickness, radome spacing and FMCW range resolution. Formulas, constants and input limits match `geo_tools`, `geodesy`, `radar_tools` and `rf_tools`; the expected test values are Desktop's own outputs for the same inputs. New categories Location and Radar.
- **Desktop compatibility.** `mobile_survey_metrics._SHARED_RECEIPT_VERSIONS` adds `0.8.40-dev`. I checked the diff: the changes end at MainActivity line 397 and `takeSnapshot` (line 486) and the capture code are untouched, so the receipt timing is the audited 0.8.39-dev timing. The metrics tests now accept 0.8.40-dev and use 0.8.41-dev as the unknown version.
- **Docs.** Mobile README (47 calculators; the reference count was wrong at 53, the library has 59 references and 10 guides), field-areas, release notes (names 0.8.40-dev), FEATURE_MATRIX, PROJECT_STATE and HANDOFF.

**Verification:** new Kotlin tests `DesktopParityCalculatorsTest` (6), `PrivateNetworksTest` (5) and `AppIdentityTest` (2). With stubs they failed: 11 failures. After the change, `gradle testDebugUnitTest assembleDebug` (Gradle 8.14.3, SDK 35, run in the cloud container) gave 330 tests in 93 suites, 0 failures, 0 errors, 0 skipped, and built `app-debug.apk`. Desktop `test_mobile_survey_metrics` and `test_mobile_observation_metrics` failed first and now pass. Full Desktop gate (`run_source_tests`, with the MPL commit): 1,670 tests in 192 modules, 0 failures, 1 skip. Debug APK SHA-256 from the container build: `942b22a7bdec4024724544fbbc3807e21b3221902e5c6857ac191a29d056b9c6`. The APK has not been installed on a phone; that is a field step.

## 2026-12-26 — Claude: FreeXL and SpatiaLite under MPL-1.1 (branch `claude/sleepy-maxwell-cb546k`)

The owner asked for the best licensing option, which closes the last open item of R-6. FreeXL and SpatiaLite (Windows only, inside the rasterio wheel) are offered under MPL-1.1, GPL-2.0+ or LGPL-2.1+. **MPL-1.1 is chosen.** Its copyleft covers only those libraries' own files, which ship unmodified. Unlike the GPL it puts no terms on Veilbreaker, and unlike LGPL 2.1 §6 it has no reverse-engineering clause.

- MPL 1.1 §3.2 and §3.6 require the source to stay available and the notice to say where. The notice now states the choice, that the libraries are unmodified, and both source locations. The written offer covers FreeXL and SpatiaLite and says "the versions this release bundles": the native versions were never actually listed in the file.
- `tools/archive_lgpl_sources.py` now requires `--freexl` and `--spatialite` and fetches their gaia-gis.it archives. Those are unchecked, because the site publishes no checksum.
- The MPL 1.1 text was already shipped for both (`third-party-licenses/native/`).
- Tests: `MplElectionTests` (notice statement, offer), `SourceArchiveTests` (URLs, required versions). They failed first and now pass, together with `test_legal`, `test_release_blockers` and `test_review_wave4` (OK).
- Recorded in the licensing record, PERMISSIONS and the review's wave 4 status. Removed from PROJECT_STATE's open items.

## 2026-12-26 — Claude: 1.0 review wave 4, documentation and release (branch `claude/sleepy-maxwell-cb546k`)

Every item from R-1 to R-10 in [the 1.0 review](../qualification/1.0-review-2026-12-25.md) is fixed. The version is still 0.77.0rc1. The checks are in `tests/test_review_wave4.py` (34 tests), which failed first: 29 failures and 12 errors. Its licence-section regex lacked multiline mode, so it could only match the first line of the file; it now uses `(?m)`.

- **R-1:** README rewritten. It covers the seven workspaces in bold and the shortcuts; Windows install with SmartScreen ("More info", "Run anyway") and uninstall through Settings › Apps › Installed apps; the portable ZIP; the Linux `.deb` and per-user archive, with their real file names and both uninstalls; data, privacy and upgrades; the CLI; development with the lock files; build and the draft tag release; qualification limits; and a Licence section. The 0.10–0.29 notes moved, unchanged apart from heading levels and link paths, to `docs/history/CHANGELOG.md`, which also indexes the old release notes.
- **R-2:** PROJECT_STATE, HANDOFF, FEATURE_MATRIX, CLAUDE, AGENTS and PERMISSIONS refreshed. They give the branch state, the counts (31 calculators, 3 inspectors, 1 planner, 56 articles, 91 records) and the owner decisions D-1 to D-5. The expired "2026-12-20 handoff task" lines are gone, and the HANDOFF product-direction section is kept word for word. Each says it is regenerated at the 1.0.0 commit. PROJECT_STATE points to this log for the test count rather than repeating a number that goes stale.
- **R-3:** the build manifest records `source` (commit, clean). The build stops if `pyproject.toml` and `__version__` differ, or if `VEILBREAKER_RELEASE_TAG` is not `v<version>`. CI also runs on `v*` tags; a `release` job (`contents: write`, only on tags) collects the installers, archives and `.deb` with `SHA256SUMS` and runs `gh release create --draft --verify-tag`. Artifacts are kept for 90 days. `requirements/lock-windows.txt` and `lock-linux.txt` (uv, Python 3.13, all four extras) replace `requirements-build-windows.txt`, and CI and `setup.ps1` install with `-c`. A pip dry run against the Linux lock resolved cleanly here; Windows is checked by CI.
- **R-4:** wireless-survey guide, SDR basics, the "SDR not found" article (all three receivers, with their real error messages) and the site checklist name receivers generically. The article review date is 2026-12-26 because the content changed; `test_field_library` accepts that date.
- **R-5:** protocol sections renumbered 0–14 with no gap, and every § reference updated. The index says 97 steps. Both results sheets link the protocol. `test_qualification_docs` now also checks the RAD steps.
- **R-6:** licensing record updated: items 2 and 3 are done, the closure includes bluetooth, and GEOS is covered by the written offer. **FreeXL/SpatiaLite licence option: owner decision, still open** (MPL-1.1 is the usual choice). The notices docstring names bluetooth.
- **R-7:** `tools/make_version_info.py` writes Windows version resources (company and copyright Jesse C. Floyd, product Veilbreaker, file and product version), and `Veilbreaker.spec` attaches them to both EXEs. `test-installer.ps1` checks ProductVersion, CompanyName and ProductName on the installed EXEs. The `.deb` has `usr/share/doc/veilbreaker-desktop/copyright` in Debian machine-readable form (`stage_deb`). The `.iss` already refused to build without `/DAppVersion` and already had a publisher and contact; there is no publisher URL because the repository is private.
- **R-8:** 18 old release notes and audits moved to `docs/history/` with `git mv`. Every link was repointed, and a new repository-wide test checks that each relative Markdown link resolves. The Mobile install guide names Investigate › Configure next run, and the Android README says 0.8.39-dev.
- **R-9:** `.gitignore` adds `venv/`, `.claude/settings.local.json`, `.idea/`, `.vscode/`, `*.log` and `installer/.validation.iss` (no tracked file matched). The workflow defaults to `permissions: contents: read`.
- **R-10:** `docs/release-notes-1.0.0.md` is a draft. It covers features, the compatible Mobile 0.8.39-dev, known limits (nothing field-qualified; cell references cover MCC 311 only until MCC 310 and 312–316 are staged, D-5), licence and download verification. The offline-data inputs are found by pattern (`offline_inputs`: newest `CONUS-overview-*.pmtiles` and `fcc-r_tower-*.zip` with a sidecar) instead of hard-coded dated names.

**Verification:** `test_review_wave4` and the related modules (build environment, qualification docs, legal, notices, release blockers, bundled installer data, field library): 119 tests OK, 1 skip. Full gate (`run_source_tests`, one process per module): 1,666 tests in 192 modules passed, 1 Windows-only skip. Wave 3 CI, run 51883291920 on `300623b`: Windows and Ubuntu passed. No build, install or hardware was run for this wave. CI run 52012774669 on `0490eae`: Windows and Ubuntu passed. Both installed against their lock files, and the Windows installer lifecycle test passed, including the new check of the EXE version resources. The release job was skipped, as expected for a branch push; it runs only on a `v*` tag and has not run yet. Android CI run 52012774686 passed.

**Next:** Veilbreaker Mobile update (D-3), then 1.0.0, a tag, install on the owner's PC, merge to main and the consistency review.

## 2026-12-26 — Claude: 1.0 review wave 3, GUI fixes (branch `claude/sleepy-maxwell-cb546k`)

Every item from G-1 to G-26 in [the 1.0 review](../qualification/1.0-review-2026-12-25.md) is fixed. Each fix has a test in `tests/test_review_wave3.py` that failed first.

**Results and evidence**
- **G-1:** Hypotheses shows "Heuristic score" as "75 / 100" with a tooltip saying it is not a probability, and readable severity and Supports/Contradicts labels (`display_labels.direction_label`).
- **G-4:** Verify evidence ZIP and Recover answer on the Evidence page in words, red for a failure (`evidence_ui.utility_summary`, `MainWindow.show_tool_result`). The raw text still goes to Configuration's output.
- **G-17:** Metrics columns are Measurement, Value, Unit and Sources (`survey_metrics.metric_title_unit`). The raw key is in the row tooltip, and the filter matches it. Three older tests that read the key from column 0 now read the tooltip; each says why.
- **G-21:** Map GPS evidence is off for the demo.
- **G-22:** the setup-card action panels are transparent, Bluetooth has its own icon, and Evidence says "run" throughout (Delete selected run, Delete saved run?, Run is referenced by…).

**Safety of edits and tasks**
- **G-2:** closing during a task asks first. No keeps the task running. `test_close_waits_for_usb_cleanup` now answers Yes.
- **G-3:** wireless survey values are part of the connection dirty check and save. Either save keeps the other's edits.
- **G-10:** while busy, Configuration stays browsable and its Cancel works. Only start and save buttons lock.

**Layout at 125%**
- **G-5, G-11:** the map window and the Cell reference dialog fit the screen and scroll (`widgets.fit_to_screen`, `widgets.scroll_body`). Map actions wrap.
- **G-6:** the sidebar footer hides below 700 px window height, so the seven workspaces never need a scroll bar.
- **G-7:** Run diagnostic and its companions sit above the setup card, so they stay near the top expanded or collapsed. The Run tooltip lists what runs.
- **G-8:** `tools/gui_screenshots.py --scale` sizes the window as Windows does, less taskbar and title bar: 1024×496 and 1093×534 logical.
- **G-25:** window size and last workspace are kept in `desktop-window.json` in the data folder and restored, fitted to the current screen. A damaged file is ignored.

**Navigation and naming**
- **G-9:** `map-catalog.json` moves into the data folder. The Outpost Relay copy is copied once and never moved or deleted (`map_catalog.catalog_path`). The Qt organisation name is gone, and the shortcut AppUserModelID is `Veilbreaker.Desktop`. The old pinning test in `test_legal` became a test that the old location is still migrated. **Note for the next install:** a pinned taskbar icon from an older build may appear as a separate entry, because the AppUserModelID changed.
- **G-12:** Ctrl+K finds Instruments, Wireless survey and every Investigate result section.
- **G-13, G-14:** primary buttons use dark icon variants (`<name>-dark.svg`, `ui_icons.set_button_icon`), and the wireless save button uses `#primary`.
- **G-15:** QAbstractSpinBox is styled, so decimal spin boxes match.
- **G-16:** two labels name the current places (Configuration › Spectrum receivers, Configuration › RF receiver).
- **G-18:** the page is titled Overview. Satellite and RF spectrum cards show recorded values or "No saved measurement". The duplicate Spectrum inspector button is gone.
- **G-19, G-24:** menus and Run have mnemonics. `test_gui_text_hygiene` lists these eight on purpose, and any other single & still fails. The spectrum ± buttons have accessible names. Help has Keyboard shortcuts, User guide, Third-party notices and Open data folder.
- **G-20:** Ctrl+F focuses the current page's search (Investigate, Evidence, Surveys, Tools). Other pages open Search Veilbreaker. One `test_gui_enhancements` expectation changed on purpose.
- **G-23:** the window title is "Veilbreaker Desktop" and the version.
- **G-26:** the survey builder shows the tests, site and scenario new points use, with Change in Investigate….

Screenshots: after images at 1280×720 and 1366×768 at 125%, and 1920×1080 at 100% (41 each), plus setup, survey builder and map at 1366×768 at 125%. They show Run near the top, no sidebar scroll bar, visible primary icons and the fitted map.

The wave 3 test base sets the stylesheet once and deletes each window after its test. Re-applying the stylesheet every test had repolished every leftover window, which made the module hang.

Gate: 1,632 tests OK, 1 Windows-only skip (exit 0). No hardware was used; these are source and offscreen GUI tests, not hardware validation.

## 2026-12-26 — Claude: 1.0 review wave 2, correctness fixes (branch `claude/sleepy-maxwell-cb546k`)

Every item from I-1 to I-21 in [the 1.0 review](../qualification/1.0-review-2026-12-25.md) is fixed; I-19 and I-20 were already done in wave 1. Each fix has a test in `tests/test_review_wave2.py` that failed first.

**Ping and network tests**
- **I-1:** the ping timeout grows with the count, `max(timeout, count × 2 + 4)` seconds.
- **I-7:** both platforms use one jitter estimator, the mean absolute difference of successive replies. Linux now reads reply times, not `mdev`. One `test_ping_parsing` expectation changed from 1.95 to 3.9 on purpose; its comment says why.
- **I-9:** a DNS answer in under 2 ms is treated as cached: success is recorded, latency is not, and a note says the resolver was not measured. `dns_test_basis` is `system_resolver`, and the DNS-002 text names it.
- **I-10:** path MTU pings at 64 bytes first and stops if that fails. Each size is retried once. IPv6 targets are skipped with a note.

**Data the run reports**
- **I-2:** configuration, metrics files and survey plans are read as `utf-8-sig`, so a byte-order mark is accepted.
- **I-3:** measured values win over an imported metrics file. A note lists the keys kept, and the summary lists the imported ones. `analyze` reports say every value was imported. `recent_metric_sets` leaves out `analysis-` runs as well as `android-` runs.
- **I-4:** wired and Wi-Fi-only runs are no longer asked for RSRP, RSRQ and SINR. Their coverage list is latency, loss, jitter and throughput.
- **I-11:** history records each run's evidence-manifest SHA-256 in a new additive table, `evidence_records`. `verify`, from the CLI and the GUI, fails a bundle whose manifest no longer matches that record. Shared copies and runs from other computers are reported as not compared.

**Hardware readers**
- **I-5:** SDR baselines compare receiver type, identity, gain and sample rate for SoapySDR and RTL-SDR. A context without `receiver_type` reads as HackRF, so older runs still match. A blank device string never qualifies. Runs without SDR captures neither count nor disqualify (`sdr_assessment.qualify_baseline`). Before/after spectrum comparison works for a named SoapySDR or RTL-SDR device and checks its gain.
- **I-6:** grpcurl runs with `-emit-defaults`, so a clean Starlink dish reports 0 rather than unknown.
- **I-8:** the Starlink terminal ID needs `starlink.collect_device_identifiers`. The README now says GPS is read by default when available, and how to turn it off.
- **I-12:** Quectel RM5xx LTE SINR is kept as `quectel_lte_sinr_raw`, and `lte_sinr` stays unknown until hardware settles the scale. The modem formats doc is updated.
- **I-13:** for rtl_power (`-1`, one sweep per call), the band survey counts the sweeps in the CSV and leaves the stored rate alone.
- **I-14:** a soapy_power bin width needs a sample rate of at least twice the bin width.
- **I-15:** the band survey records its receiver, and the survey report names it. CLI help no longer says "HackRF Pro".

**Surveys and notices**
- **I-16:** survey comparison withholds `rsrp`, `rsrq`, `sinr` and `rssi` deltas when the radio technology differs. 5G NSA counts as LTE, because the anchor is LTE.
- **I-17:** "settings match" is decided per point from the settings each step ran with. The creation snapshot is used only for older steps.
- **I-18:** a survey export failure, such as a damaged photo, is now a warning. The measurements stay saved, `evidence_zip` is empty, and the GUI shows `export_warning`.
- **I-21:** the notices cover the CONUS map (OpenStreetMap, ODbL), OpenCellID (CC BY-SA 4.0) and FCC ASR data, and print the Qt runtime version from `qVersion()`.

Gate: 1,574 tests OK, 1 Windows-only skip (exit 0). No hardware was used; these are source tests, not hardware validation.

CI for wave 1 commit `6576244` (run 51858605942) passed.

## 2026-12-25 — Claude: pre-1.0 review and wave 1 blocker fixes (branch `claude/sleepy-maxwell-cb546k`)

**The review.** Five read-only reviewers covered the GUI, surveys and data, the core engine and CLI, hardware readers and calculators, and docs, build and installer. The findings are in [the 1.0 review](../qualification/1.0-review-2026-12-25.md), in four fix waves, and each blocker was reproduced before fixing.

**Owner decisions, 2026-12-25:**
- **D-1:** personal-use release, so setup shows no licence page. `installer/LICENSE-AGREEMENT.txt` stays for the later release, after attorney review.
- **D-2:** the owner chose a contact address (`legal.CONTACT_EMAIL`). It is used in the LGPL written offer, the `.deb` maintainer field, the Inno `AppContact` and the About box.
- **D-3:** Veilbreaker Mobile is to be updated to match the desktop work. The owner assigned this, so `android-companion/` changes are now authorised.
- **D-4:** "live" means merging to main, and the repository stays private.
- **D-5:** the owner will stage OpenCellID MCC 310 and 312–316.

**Wave 1, all ten blockers fixed.** Each fix has a test in `tests/test_release_blockers.py` that failed first:
- **B-1:** unknown yes/no metrics stay unknown, so they no longer produce invented critical findings.
- **B-2:** when ping cannot run, reachability is unknown and a note says why. BusyBox ping output is now read.
- **B-3:** recovery skips any run recorded in history, including one in Trash, and a saved run marks its checkpoint complete.
- **B-4:** IMEI and serial lines in `ATI` are kept out of the identity text and raw evidence, unless identifiers are collected.
- **B-5:** Sierra `GSTATUS` states are read whole, and CEREG decides when it is present.
- **B-6:** a HackRF under SoapySDR gets `-G AMP=0,LNA=..,VGA=..`. With no device named, gain is capped at 51 dB.
- **B-7:** u-blox ports count as modems only when the description names a cellular part. GPS, NMEA, diagnostic and instrument ports are never probed.
- **B-8:** CSV and KML exports keep coordinates at 15 significant digits.
- **B-9:** builds ship a curated list of user guides (`USER_DOCS` in `tools/build_release.py`), not the whole docs tree. The owner's home path is gone from the repository docs. Hardware catalog notes are now neutral, and the owner's own equipment is in `docs/planning/OWNER_HARDWARE.md`, which is not shipped (this also covers I-20).
- **B-10:** no licence page in setup. The `.iss` fallback version is now an `#error` (R-7). The About box and agreement say "receive-only for radio", and that network tests send traffic only when chosen (I-19).

Next: wave 2 (core, survey and hardware correctness), wave 3 (GUI and layout at true 125%), wave 4 (README, root docs, release tooling), then the Veilbreaker Mobile update, version 1.0.0, CI, install and merge.

## 2026-12-25 — Claude: deferred review defects fixed (branch `claude/sleepy-maxwell-cb546k`)

The four minors deferred by the hardware-breadth review, each fixed with a test that failed first:
- **Unknown receiver type.** An unrecognised `sdr.receiver` (for example from a newer build) still runs as HackRF, but is now shown in Configuration › Spectrum receivers as "Unknown type 'foo' (using HackRF)" and written back unchanged. Choosing a receiver replaces it. Tests in `test_receivers`.
- **u-blox `<rat>`.** All three manuals (SARA-R4, SARA-R5, LARA-R6) list 2 2G, 3 3G, 4 4G, 5 unknown, 6 LTE Cat M1, 7 NB-IoT. The LTE layout is read only for 4, 6 and 7; for the others the driver names the technology and leaves values unknown. Recorded in the modem formats doc.
- **Quectel EC200/EG200.** No longer matched to the EC2x QENG driver (they have their own, uncited manual); they use generic 3GPP.
- **LGPL source archives.** The Qt version comes from the Qt runtime (`qVersion`), the Qt for Python version from PySide6, so a PySide-only patch release builds correct URLs (the download.qt.io listing shows `PySide6-6.8.0.2-src/pyside-setup-everywhere-src-6.8.0.tar.xz`). Qt and Qt for Python archives are checked against the `.sha256` published beside them; a mismatch stops the run. GEOS (no checksum published) and libiconv (GPG signature only) are recorded as not checked.

Also: the readiness tracker's test count and critical path are brought up to date (licensing decided; the agreement's attorney review remains).

Gate: 1,518 tests OK, 1 Windows-only skip.

CI run 51840976842 for `958e586` passed on Windows and Linux. Installed silently on the owner's PC: artifact SHA-256 `f165871239a7389329801f2b203264ad4fdbf336377717cbe810d9b978d55a1e`, installer `63e8b5815e1b49d41a60d10d56837afd30d339e4e1b55706498a33de340d208e` (matches its `.sha256`), exit 0. Offline data (107 files) and the 8 owner files match, `history` is identical, `selftest` PASS, map catalog in place. Records: `%LOCALAPPDATA%\Temp\vb-install-958e586\`.

Not available yet: OpenCellID exports for MCC 310 and 312–316 are not staged on the PC (only 311), so the release build with full cell data waits for them.

## 2026-12-25 — Claude: hardware breadth, generic receiver naming, licensing groundwork (branch `claude/sleepy-maxwell-cb546k`)

These are the owner's answers to the 1.0 roadmap on 2026-12-25, recorded as decisions:
- **Version:** stays 0.77.0rc1 until the software reaches 100% of the planned development cycle; then it becomes 1.0.0.
- **Merge:** into main at 1.0.0. A review of every file and document for consistency follows, so that the repository becomes the source of truth.
- **Testing:** the owner tests as equipment and time allow. They have a HackRF and some cellular routers, and will get a USRP B210 for a private cellular deployment.
- **Licensing:** proprietary, "All rights reserved". LGPL sources go out by archive plus a written offer. OpenCellID data ships as a separate CC BY-SA file with attribution. Qt WebEngine/Chromium notices ship. The licence agreement needs attorney review. **Copyright holder: Jesse C. Floyd** (owner, 2026-12-25). Outpost Relay is not a set-up business, so it no longer appears as publisher or maintainer.
- **Signing:** unsigned for personal use; Microsoft Artifact Signing once others install it.
- **Codex** has not been engaged since the work moved to Claude. No Codex handoff is pending.

Design: `docs/superpowers/specs/2026-12-25-hardware-breadth-design.md`. Plan: `docs/superpowers/plans/2026-12-25-hardware-breadth.md`.

Commits `403cd08`..HEAD:
- `403cd08`: findings show readable severity; empty Wi-Fi band and wireless profile pickers are hidden.
- `5376786`: receiver types `soapy_power` (SoapySDR: B200/B210, LimeSDR, bladeRF, Airspy, SDRplay) and `rtl_power` (RTL-SDR) beside HackRF. Everything goes through `make_receiver`. `.capture.json` records the receiver, tool and command.
- `9d9f629`: HackRF-only screens are renamed for the role. **Configuration › Spectrum receivers** holds receiver, tools folder, HackRF serial and device; the button reads **Discover receivers**. The band survey and readiness use generic text, and levels read "relative dB (uncalibrated receiver)".
- `34a8344`: private and test PLMNs (001, 999, 315-010) are labelled and are not matched against public references.
- `9ab6161`: USB GPS over NMEA 0183 serial (read-only), in a new **Configuration › GPS**. The GPS port is excluded from modem auto-discovery.
- `9ba47ab`: six vendor modem drivers (Quectel LTE, SIMCom SIM82xx/83xx, Telit LE910Cx, Fibocom FM350, Cinterion PLS62/ELS62, u-blox SARA-R4/R5/LARA-R6), parsed against examples from the vendors' manuals. Sources are in `docs/qualification/modem-at-formats-2026-12-25.md`.
- `075933f`: **Configuration › Hardware catalog** and `docs/hardware-roadmap.md`. It has 42 families: 22 fixture-tested, 17 planned (each with what it needs), 3 not planned (each with the reason), and none field-qualified. A test keeps the code and the document in step.
- `a89b19b`: licensing groundwork. THIRD-PARTY-NOTICES has an LGPL written offer and bundles Qt's 6.11 WebEngine licensing page, checksummed. `tools/archive_lgpl_sources.py` writes source archives outside the repository.
- Docs: `docs/receivers.md` and `docs/gps.md`. Protocol §14 RX-1…RX-6, GP-1…GP-4, PN-1 (97 steps; Sign-off is now §15). Hardware-support rows, FEATURE_MATRIX, README and the readiness tracker are updated. Two SDR library articles linked to the removed "HackRF" section; the gate caught it and they now link to Spectrum receivers.

Task 8b (after the owner named the holder):
- `src/veilbreaker/legal.py`: `copyright_line()` ("Copyright © 2026 Jesse C. Floyd. All rights reserved."), `about_text()`, `finish_html()`. Every exported HTML report (diagnostic, survey, cellular, SDR, area coverage, comparison, location) ends through `finish_html`, which adds one copyright footer; a test ties each `</body>` in those modules to a `finish_html` call.
- `LICENSE` (shipped as `LICENSE.txt` in the bundle) and `installer/LICENSE-AGREEMENT.txt`, marked **DRAFT — for attorney review**, UTF-8 with BOM so Inno Setup shows it correctly. Its third-party clause keeps the LGPL rights (replace, obtain source, reverse-engineer for debugging). Governing law is left for the attorney.
- Installer: `AppPublisher=Jesse C. Floyd`, `AppCopyright`, `LicenseFile`, so setup now shows the agreement page. The `.iss` stays ASCII ("(C)"); a test checks this. The deb maintainer is Jesse C. Floyd.
- **Help › About Veilbreaker** shows the version, the copyright line, the receive-only statement and where the third-party notices are.
- Not changed on purpose: `app.setOrganizationName("Outpost Relay")`. Qt stores the map-pack catalog under `%LOCALAPPDATA%\Outpost Relay\Veilbreaker\map-catalog.json` (present on the owner's PC); renaming would orphan it. A test pins this. Moving it needs a migration, which is for the 1.0.0 consistency review.
- Gate: 1,511 tests OK, 1 Windows-only skip.
- CI run 51835831502 for `9343d63` passed on Windows and Linux. Installed silently on the owner's PC: artifact SHA-256 `3b0d64f4ade52193e3ed22b33b79fa48338fd97e41110a89739c16cf6d44d549`, installer `ab4a9c954412716bd1e4444fbe21efbe2b653cae8d9715f922b47aa9f18a6022` (matches its `.sha256`), exit 0. Offline data (107 files) and the 8 owner files match their pre-install hashes, `history` is identical, `selftest` PASS, `LICENSE.txt` installed, and the map catalog under `Outpost Relay\Veilbreaker` is still in place. Records: `%LOCALAPPDATA%\Temp\vb-install-9343d63\`.

Routers (owner, 2026-12-25): a Cradlepoint W1850, a Sierra Wireless AirLink reported as "AV50" and a third still to identify. No AirLink AV50 is published; the nearest are the RV50, RV50X and RV55, so the catalog lists "Sierra Wireless AirLink RV50 / RV50X / RV55" with the model to confirm. The catalog has 44 families: 22 fixture-tested, 19 planned, 3 not planned.

Still open:
- Router support: the Sierra model from its label, and the third router's brand and model. Then a design for read-only router status (Cradlepoint local API, ALEOS SNMP).
- The licence agreement needs an attorney's review before anyone else installs the app.
- The owner's OpenCellID exports for MCC 310 and 312–316.

Verification: source gate 1,488 tests in 188 modules OK, 1 Windows-only skip (Linux container, 2026-12-25). CI run 51740543908 for `8e4b130` passed on windows-latest and ubuntu-24.04.

The screenshot check at 1280×720, 125%, showed the Hardware catalog table fitting only two families. It now shows one line per family, with the selected family's note below (`d746617`).

Final whole-branch review (fresh reviewer, most capable model): verdict "with fixes". Fixed in one pass, each with a test that failed first:
- The six vendor modem drivers set only `lte_*`/`nr_*`, so the RF findings (they read `rsrp`/`rsrq`/`sinr`/`band`) never fired for them. The drivers now share `core.apply_canonical_rf` with the RM5xx driver.
- The NMEA reader accepted dead-reckoning, manual and simulated positions as fixes. It now keeps `gps_fix_quality`, labels dead reckoning `gps_position_kind = estimated` with a note, and records no position for manual or simulated input.
- The GPS port is now excluded from modem discovery whatever the GPS source, compared by real path on POSIX and without case or the `\\.\` prefix on Windows.
- A missing USB GPS no longer marks every run partial; it is optional, like gpsd.
- A numeric `sdr.device` (an RTL-SDR index) crashed the window at startup. Text settings now load as text.
- The sweep source read "SDR · HackRF" for every receiver; it now reads "SDR · spectrum receiver" (the receiver is in `.capture.json`). Two doc claims were corrected, and a misplaced test cleanup was restored.
- Deferred minors: the unknown-receiver note is not shown; the u-blox parser does not check the RAT; the Quectel LTE pattern also matches EC200x; the LGPL tool derives the Qt version from PySide6.
Source gate after the fixes: 1,501 tests in 188 modules OK, 1 Windows-only skip.

CI run 51742543764 for `62eab9b` passed on windows-latest and ubuntu-24.04. Install on the owner's PC (2026-12-25, standing authorisation):
- The artifact Veilbreaker-Windows was installed silently over 0.77.0rc1. Artifact SHA-256 `a62d3e94f3c34bf513ee93bba9319817848dc61d1b9e7c07deb4c35fb9aba613`, matching GitHub's record. Installer `Veilbreaker-0.77.0rc1-Setup-x64.exe`, SHA-256 `ed0d70640b2db76071a6f022775db1d1c655232a48218b510d37b6a706418e0e`, matching its `.sha256`. Exit 0, no restart.
- Before installing: SHA-256 of `offline-data` (107 files, 510,655,306 bytes) and the 8 owner evidence ZIPs and reports, and `history`. After: every hash matches and `history` is identical, also after the app ran.
- `selftest` PASS. `modem drivers` lists the six vendor drivers, all "not physically qualified". `third-party-licenses/QtWebEngine/` and the written offer are present.
- The desktop app ran offscreen for 20 s without exiting, then was stopped.
- Not done: no capture, GPS or modem run on the PC; those are field acceptance §14. Records: `%LOCALAPPDATA%\Temp\vb-install-62eab9b\`.

`android-companion/` and shared contracts are untouched. **Not qualified with real hardware.** Every new receiver, GPS and modem path is fixture-tested only.

## 2026-12-23 — Claude: wireless survey (branch `claude/sleepy-maxwell-cb546k`)

Owner request: survey the other wireless technologies at a site (band activity, NOAA Weather Radio, passive Bluetooth LE). Receive-only; not a tool for following people. Design: `docs/superpowers/specs/2026-12-23-wireless-survey-design.md` (approved). Plan: `docs/superpowers/plans/2026-12-23-wireless-survey.md`.

Files declared for this work (additive edits only to shared files):
- New: `wireless_profiles.py`, `wireless_activity.py`, `band_survey.py`, `noaa_reference.py`, `noaa_reference_ui.py`, `ble_scan.py`, `wireless_survey_ui.py` and their tests.
- High-conflict, additive: `core.py` (`WirelessSurveyConfig`, `AppConfig.wireless`, `run(band_survey=, ble_scan=)`, CLI flags, `HackRFCollector.sweep_range(timeout_s=)`), `gui.py` (Wireless survey group, run cards, Configuration › Wireless survey, Offline data button), `survey.py` (`FLAGS` gains `band_survey`, `ble_scan`), `survey_metrics.py`, `survey_report.py`, `survey_flow_ui.py`, `readiness.py`.
- Data: `assets/us-band-plan.json` gains 10 band-level entries (433 MHz, Z-Wave, broadcast TV, ADS-B/UAT, land mobile); the plan file format is unchanged.
- Packaging: optional `bluetooth` extra (`bleak==3.1.0`, MIT) and its Windows dependencies.

`android-companion/` and shared contracts are untouched.

**Done.** Commits `3ce8ff6`..HEAD (10 tasks). What it adds:
- **Band survey** (`--band-survey`): receive-only `hackrf_sweep` over nine profiles (NOAA Weather Radio, 433 MHz, 902–928 MHz, 2.4 GHz, 5.8 GHz, FM, TV, ADS-B/UAT, land mobile); calculated busy % per channel against a per-sweep 20th-percentile floor; Quick/Standard/Thorough budgets (30/120/300 s) with a measured sweep-rate store (`wireless-sweep-rates.json`), 120 s per call. Land mobile is band-level only in the GUI, reports and exports; the raw CSV stays in the evidence.
- **NOAA reference**: operator-imported CSV in Configuration › Offline data, validated, hash-recorded, labelled operator-supplied; candidates (≤3, ≤150 km) are "candidate transmitter, not confirmed". No list is bundled.
- **Nearby Bluetooth** (`--ble-scan`): passive-only BLE scan through the optional `bluetooth` extra (`bleak==3.1.0`); refuses rather than falling back to active scanning; addresses shortened; names kept in run evidence, left out of reports and exports unless chosen for one CSV export; IDs as numbers only.
- GUI: Investigate › Wireless survey (Band activity, Nearby Bluetooth), run cards, Configuration › Wireless survey, readiness rows, six survey-map metrics, a survey-report section.
- Found and fixed on the way: survey steps carry the whole run metrics, so the survey report's point table, the export's `comparison.csv` and visit comparisons would have shown Bluetooth names and addresses; they now say "Shown in the Wireless survey section" for those keys.
- Library: three articles (56 in all; 91 discovery records). Guide `docs/wireless-survey.md`; protocol §13 WS-1…WS-10 (Sign-off is now §14; 86 steps); hardware-support rows.

Verification: source gate 1,409 tests OK after the review fixes and the shared evidence copy, 1 Windows-only skip (Linux container, 2026-12-23). Layout screenshots at 1280×720, 1366×768 and 1920×1080, 100% and 125%: no clipping. **Not qualified with real hardware** (no HackRF band survey or Bluetooth adapter run yet).

Final whole-branch review (fresh reviewer, most capable model): verdict "with fixes". Fixed in one pass, each with a test that failed first:
- `survey.json` in every survey export carried Bluetooth names and shortened addresses; it now carries "Shown in the Wireless survey section" for `ble_scan` and `band_survey`.
- Recovering an interrupted run analysed band-survey captures (land mobile included) as SDR sweeps with peak frequencies; recovery now keeps them as evidence and does not analyse them.
- The History run comparison printed device names and addresses; it now compares counts.
- Map exports labelled calculated and estimated values "measured"; each value now carries its kind (`survey_metrics.metric_kind`).
- Band-survey calls are now at most about 35 s and 1,000 sweeps, with 3× timeout headroom; captures are parsed only inside the swept range (`HackRFCollector.parse_sweep_csv(path, min_hz, max_hz)`), which keeps narrow-bin profiles small in memory.
- CI run 51456354427 failed in the Windows installer test (Setup exit 5): the winrt licence-text file names took installed paths past 260 characters. Copied licence names now drop the `<package>.dist-info` prefix.
CI run 51460460924 for `26a8158` passed on windows-latest and ubuntu-24.04 (artifact Veilbreaker-Windows, SHA-256 `54206886be327c5c4eadd549026338608eac450439827ebd6b456c4614e2b5de` as GitHub records it). Its installer carries licence texts for bleak and the nine winrt packages; the longest bundled path is 129 characters.
Install on the owner's PC (2026-12-24; the owner authorised installs over existing builds at any time): the CI Windows build of `e043818` (run 51519715410, which includes the shared evidence copy) was installed silently over 0.77.0rc1 from `8bf5735`.
  - Artifact SHA-256 `f8982eb5a7f6d5d9937625f3ec770a181652882ce677b794177fbd4fcd7f6575`, matching GitHub's record. Installer `Veilbreaker-0.77.0rc1-Setup-x64.exe`, SHA-256 `98b776c040ba731a7eb101e9aa91cc0d327d0e81e64e21dd9881c4144bce0798`, matching its `.sha256` file. Exit 0, no restart.
  - Before installing: SHA-256 lists of `offline-data` (107 files, 510,655,306 bytes) and the owner's 8 evidence ZIPs and reports, and `history`. After: all 115 hashes match and `history` is identical.
  - `selftest`: PASS. `run --help` lists `--band-survey` and `--ble-scan`; `third-party-licenses` has bleak and the nine winrt packages.
  - The desktop app ran offscreen for 20 s without exiting, then was stopped; `history` and the owner files were still identical.
  - Not done: no band survey or Bluetooth scan was run on the PC (that would add a run to the owner's history; it is field acceptance §13). Records: `%LOCALAPPDATA%\Temp\vb-preinstall-20261224\` and `%LOCALAPPDATA%\Temp\vb-install-e043818\`.
Owner asked for best practice on run evidence inside survey exports (2026-12-24): a survey export now carries a verified shared copy without Bluetooth names (`shared_evidence.copy_for_export`); the original ZIP is unchanged and History › Export test evidence still exports it complete. Deferred minors are listed in the ledger summary in the owner report.

For Codex: `survey_report.redact_metrics(metrics)` (built on `report_value`) is the redaction point for step or run metrics in any export or comparison; use it for new ones.

## 2026-12-23 — Claude: radar sensors and serial instruments (branch `claude/sleepy-maxwell-cb546k`)

- Owner request: "find some way to add in radar into veilbreaker as well. I'm working on a project that utilizes 24Ghz and 60Ghz HLK-LD2450 and HLK-LD6004." Owner answers: mounting is wall or ceiling; both modules can be connected together "to search for and avoid interference"; the owner's custom array and remote worker units are later work.
- Design `docs/superpowers/specs/2026-12-23-radar-and-instruments-design.md` (`c2d7192`, `f6be4d1`); plan `docs/superpowers/plans/2026-12-23-radar-and-instruments.md` (`1b29833`). Executed inline, task by task, with one whole-branch review at the end.
- Commits: decoders `74470bd`; read-only transports and reader threads `788e31a`; captures, summaries, symptoms and comparison `efbc053`; Configuration › Instruments `165f281`; radar view and device card `1158e6a`; Investigate section and interference strip `16b7b2e`, `1988d71`; survey attachment, report and export `e121068`; radome and range-resolution calculators and the "mmWave presence radar" article `419be78`; docs (this entry).
- **Rulings for Codex and the owner (shared shapes):**
  - `AppConfig.instruments`: a list of up to four `InstrumentConfig(name, model, port, baudrate, mounting, json_command)`. Additive and lenient: unknown models are dropped on load; a missing key reads as no instruments. Models: `hlk_ld2450`, `hlk_ld6004`, `json_lines`.
  - Investigate has a new group "Instruments" with the section "Radar and instruments"; Configuration › Connections gains "Instruments". `test_gui_finish` and `test_gui_enhancements` pinned the section lists; they were updated (still exact-list assertions).
  - Surveys gain `session['instrument_sources']`: records `{sha256, capture_id, models, status, frame_count, run_id, attached_utc}`. Copies are stored at `instrument-evidence/<survey stem>/<sha256>.json`; exports add `instrument-capture-<sha256>.json`. Additive; older surveys read as none attached. Android is unaffected.
  - Read-only stance: transports have no write method, serial opens exclusively for reading, a command's stdin is closed. Veilbreaker never configures a module.
  - The LD6004 format is community-documented (swherdman/HLK-LD6004); Hi-Link's manual V1.0 (2025-09) has no protocol. Labelled so in the UI, guide, article and hardware page.
  - Captures are self-contained JSON with raw bytes; loading re-decodes them and recomputes summaries, so an edited capture fails integrity validation. Limits: 30 min and 32 MiB per capture; 20 captures and 64 MiB per survey.
- A defect found by the per-task gate: clicking Finalize deleted its own button during the click, which crashed a later test module (exit 139). Fixed by deferring the action (`1988d71`).
- Layout: the section was checked offscreen at 1280×720, 1366×768 and 1920×1080, at 100% and 125%, with one and two fake-connected devices (wall and ceiling). Changes after review: short column headers with tooltips, three visible table rows, cards that sit side by side at 1366 px, thinned ring labels.
- Final whole-branch review (fresh reviewer): no Critical findings. Fixed in one pass, each with a test that failed first:
  - stopping a command instrument could hang the UI and orphan child processes (now its own process group, bounded stop);
  - the 32 MiB limit counted characters, not bytes (captures are now ASCII-only JSON with a 64 KiB reserve);
  - a NaN from an LD6004 made a genuine capture fail validation (non-finite numbers are now rejected frames);
  - metadata edits passed validation (loading now rebuilds the whole capture and compares; the guide states what only the survey SHA-256 can prove);
  - the spec's Summary, Open folder and frames-per-second strip were missing (added);
  - the list read every capture whole on the UI thread (it now reads a small header);
  - a journal write error left "Recording…" showing (recording now stops and says why).
  Deferred minors are listed in the ledger summary in the owner report.
- Gate: full isolated suite 1,288 tests, exit 0, 1 skip (the Windows-only skip). CI for `8244ffa` (before the review fixes) passed on windows-latest and ubuntu-24.04. CI for `02f584e` failed on Windows in one new test, which compared folder paths as strings (forward slashes from `QUrl`); fixed in `8bf5735`. CI run 51267929495 for `8bf5735` passed on both platforms (artifact Veilbreaker-Windows). Not hardware validation: no radar module has been connected yet.
- Install on the owner's PC (owner approved after auto mode stopped the first attempt): the CI Windows build of `8bf5735` (run 51267929495) was installed silently over 0.77.0rc1.
  - Installer: `Veilbreaker-0.77.0rc1-Setup-x64.exe`, SHA-256 `49b604b214e4e0402d1a596f795dc7865b16ff2f3f18714552f939d216ae4fec`, matching its `.sha256` file. Exit 0, no restart.
  - Before installing, SHA-256 lists were taken of `offline-data` (107 files, 510,655,306 bytes) and of the owner's 8 evidence ZIPs and reports in the program folder, and `history` was saved. After installing, all 115 hashes match and `history` is identical.
  - `selftest`: PASS. The manifest lists pyserial 3.5, and its Windows backend is in the executable's archive.
  - The desktop app was started with `QT_QPA_PLATFORM=offscreen` and stayed up for 20 s with no output. Its main window builds the Radar and instruments panel. It was then force-stopped, and `history` was still identical.
  - Not done: clicking through the section in the visible window, and Connect on a non-existent port in the installed build (that path is unit-tested). No serial adapter or radar module was checked. These are agent checks, not field acceptance.
  - Records on the owner's PC: `%LOCALAPPDATA%\Temp\vb-preinstall-20261223\` and `%LOCALAPPDATA%\Temp\vb-install-8bf5735\`.
- Docs: `docs/radar-and-instruments.md` (new); hardware-support, FEATURE_MATRIX (31 calculators, 53 references, 88 records from `build_registry()`), README (also corrected its stale article count from 42 to 53), readiness tracker row 7.

## 2026-12-23 — Claude: remaining 1.0 software work (branch `claude/sleepy-maxwell-cb546k`)

- Owner request: "Let's finish out the last 10% on software readiness. I'll do all the field validation following that." Scope taken from the open software items in `V1_FIELD_PLATFORM.md` (phase B first toolbox set, phase C observation details and references), FEATURE_MATRIX partial rows and licensing open item 1.
- Toolbox (`8698fb7`): distance and bearing, decimal degrees to DMS/DDM/UTM, DMS to decimal degrees, antenna downtilt and beam footprint. New `geo_tools.py`; the haversine function moved to `geodesy.py` and is re-exported from `cell_matching` (callers unchanged). UTM is tested against pyproj (under 1 mm at eight points including polar bands and zone exceptions). The registry test's pinned count moved from 29 to 33 tools.
- Observations (`f0a0f13`): optional dimensions, thickness, orientation and moisture, each `unknown`, `estimated` or `known`.
  - Ruling: this adds a `details` field to observation records in the survey journal, as phase C specifies. It is additive: records without it read as all unknown, and editing one without touching details makes no revision. Reports and the observations CSV gain columns. If the owner or Codex prefers another shape, the cost is a migration of the new field only.
  - The dialog's editor now scrolls under a minimum-height table; checked at 1280×720, 1366×768 and 1920×1080 at 100% and 125%.
- Field library (`d56cb74`): "Propagation: absorption, reflection, diffraction and scattering", "Multipath and fading", "Body, foliage and moisture losses". Each has observe / measure / assumptions / next test / in Veilbreaker / limitations / sources. Worked values were computed; the Weissberger coefficients and Lee's averaging guidance were checked against their sources. No material is given a universal loss.
- Terrain (`4a57aa4`): the area preview can scan every terrain pixel in the area at full resolution and cross-check holes against overlapping packs (16 packs, 50 million pixels, cancellable). Saved area profiles accept `sample_grid: "full"`. A 25-million-pixel NAD83 raster scanned in about 6 s here.
- Licensing item 1 (`263a0ca`): 32 upstream licence texts in `tools/third_party/native/` with `manifest.json` (source URL, SHA-256, date); `tools/fetch_native_licenses.py` refreshes them. The build copies them to `third-party-licenses/native/` and fails on a missing or altered text. Items 2–5 remain owner decisions.
- Docs: FEATURE_MATRIX (29 calculators, 52 references, 85 discovery records, computed with `build_registry()`), PROJECT_STATE, HANDOFF, ARCHITECTURE, the regional-pack, observation and planning-tool guides, and the readiness tracker.
- Verified: full isolated gate, 1,220 tests, exit 0, 1 skip (Windows-only). `docs/planning/PROGRESS_CHECKLIST.md` and `android-companion/` were not edited. No version change.
- CI run 51216677376 passed on windows-latest and ubuntu-24.04 for `61e4182`, including the installer lifecycle checks. The Windows installer packed 27 texts under `third-party-licenses/native/`.

## 2026-12-23 — Claude: offline reference depth and 1.0 tracking (branch `claude/sleepy-maxwell-cb546k`)

- Owner request: "Increase the depth of the offline references and let's get back on track to 1.0."
- Cell data (`6993b47`): the included cell reference holds only MCC 311 (145,127 cells), so serving cells under MCC 310, which AT&T and T-Mobile commonly use, show "not found". The release build now takes every `offline-input/<MCC>.csv` or `.csv.gz` with a `<MCC>.json` sidecar and merges them into one included reference. The manifest gains an additive `cell_inputs` list (file, MCC, SHA-256). A single export is imported exactly as before, and the install and verification path is unchanged. Tests: `tests/test_offline_cell_exports.py` (10). No new data was downloaded: OpenCellID exports need the owner's account token.
- Field library (`ff47906`): nine October articles deepened with worked examples, field tables, limitations and sources. New articles: "Serving-cell matching and the cell reference", "Terrain path assessment and line of sight", "Evidence integrity and verification". Worked channel values come from `cell_channel_tools`. Tests check that the matching and terrain statuses named in the articles exist in the code. The library now has 49 articles, about 22,600 words. The allowed `reviewed` dates in `test_field_library.py` gain `2026-12-23`.
- FEATURE_MATRIX: reference count corrected from 11 to 49 and discovery records from 40 to 78, computed with `build_registry()`. The cell-reference row notes the multi-export build.
- New `docs/qualification/1.0-readiness-2026-12-23.md` maps the eight 1.0 completion items to evidence, remaining steps and owner. It does not tick any box.
- Verified: full isolated gate, 1,181 tests, exit 0, 1 skip. `docs/planning/PROGRESS_CHECKLIST.md` was not edited.
- CI run 51206928950 passed on windows-latest and ubuntu-24.04 for `2bafcc4`, including the installer lifecycle checks.

## 2026-12-22 — Claude: real Windows output, third-party notices (branch `claude/sleepy-maxwell-cb546k`)

- Ran `netsh wlan show networks mode=bssid`, `tracert` and `ping` on the owner's Windows 11 PC (read-only commands) and fed the output to the Wi-Fi and path-trace collectors. Both parsed correctly. Two copy defects were fixed:
  - Wi-Fi: "1 access points on 1 networks" is now singular.
  - Path trace: "No sustained loss on 13 hops" counted 5 hops that never answered; it now counts the answering hops and states the silent ones.
- Anonymized copies of that output are fixtures: `netsh-win11-single.txt` and `tracert-win11-silent-hops.txt`, tested in `tests/test_real_windows_output.py`.
- Third-party notices are generated from the installed dependency closure, with a native-library inventory that stops the build on an unidentified library. The new tool is `tools/third_party_notices.py`, called by `tools/build_release.py`. Details and open owner items: [third-party licensing](../qualification/third-party-licensing-2026-12-22.md).
- The field-capabilities review minors (`c172bc6`) passed CI run 51006118310 on windows-latest and ubuntu-24.04.
- `884e041` passed CI run 51081910604 on both platforms; the Windows build wrote the notices and passed the completeness check. (`800d580` failed on Windows: CRLF checkout changed the licence-text hash, and a wrong assertion that `colorama` is bundled. Both fixed in `884e041`.)
- Ran the CI build of `884e041` from the command line on the owner's PC, with a scratch data folder; the owner's install and data were untouched. Results: [FA-2026-12-22-win11-agent-cli](../qualification/results/FA-2026-12-22-win11-agent-cli.md).
  - Self-test passed.
  - Nearby Wi-Fi and path trace worked on real hardware.
  - The evidence ZIP verified, and a one-byte change was detected.
  - A missing trace target is reported, not fatal.
  - Open owner decision: whether path-trace results count as reachability evidence. Today a path-trace-only run still says "Collect reachability, loss/latency".
- Installed the CI build of `884e041` over the owner's install at the owner's request. Self-test passes and history is intact. The installer cleared `offline-data`, and CI builds carry none, so the included basemap, cell reference and structures are missing until the 12-20 local build's `offline-data` is copied back. See note 3 of the results sheet.
  - Restored with the owner's approval: 107 files, all hashes matching.
  - Installers fixed. `installer/Veilbreaker.iss` and `installer/install-linux.sh` now clear `offline-data` only when the new build contains `offline-data/manifest.json`. A data-less build, such as a CI build, keeps the installed CONUS map, cell references and structures.
  - Tests: `tests/test_installer_bundled_data.py`. The ISCC `#if` was checked with Inno Setup 6 on the owner's PC.
  - `tools/test-installer.ps1` now checks both reinstall cases. CI run 51155138552 passed on windows-latest and ubuntu-24.04 for `8bf7af4`. CI run 51152494860, for `2e8f8e6`, failed only because the install test still expected deletion.

## 2026-12-22 — Claude: field capabilities (spectrum traces, Nearby Wi-Fi, path trace, map export)

Owner request: research comparable tools and add capabilities, "incredibly advanced but accessible to entry level and professionals". Spec [2026-12-22-field-capabilities-design](../superpowers/specs/2026-12-22-field-capabilities-design.md), plan [2026-12-22-field-capabilities](../superpowers/plans/2026-12-22-field-capabilities.md). Base `a3a087c` on `claude/sleepy-maxwell-cb546k`; not merged to `main`.

What was added (all optional, offline, no transmission beyond the existing ping-style probes):
- **Spectrum traces** (`spectrum_traces.py`, `spectrum.py`, Investigate › Spectrum): median, max hold, min hold and power-average traces; four markers with delta readout and next peak; occupancy threshold, gold occupancy strip and a plain summary. Values are dB relative.
- **Nearby Wi-Fi** (`wifi_scan.py`, `wifi_scan_ui.py`, `run --wifi-scan`): reads `netsh wlan show networks mode=bssid` or `nmcli`. Channel chart, AP table, finding WIFI-SCAN-001. Localized netsh and Windows 24H2 location refusals leave the scan unknown with a note.
- **Path trace** (`path_trace.py`, `path_trace_ui.py`, `run --path-trace`): `tracert -d` / `traceroute -n` to the public ping target, ten pings per hop, loss-onset classification, finding PATH-TRACE-001. The target is validated before any command runs.
- **Map export** (`map_export.py`, `map_ui.py`): **Export map data…** writes GeoJSON, KML or CSV with per-run measurements and provenance.
- Four Field library articles; acceptance steps FC-1 to FC-8 (protocol §10 and the results sheet; Sign-off is now §11).

Contracts: no change to capture/storage contracts, evidence semantics or `android-companion/`. Additive only: metric keys `wifi_scan`, `wifi_scan_ap_count`, `wifi_scan_busiest_channel_aps`, `wifi_scan_connected_channel_aps`, `path_trace`, `path_trace_hops`, `path_trace_loss_onset_hop`, `path_trace_destination_loss_pct`; survey step flags `wifi_scan` and `path_trace` (older sessions default them to false and still run); the GeoJSON export gains a `measurements` property. Two new result sections ("Nearby Wi-Fi", "Path trace") under Measurements; the pinned section count in `test_gui_finish` moved 11 → 13.

Verified here: full isolated gate, 157 modules / 1,131 tests, exit 0, one Windows-only skip, at `7418362`; CI run 50974775523 passed on windows-latest and ubuntu-24.04.

**Final review** (one independent reviewer over the whole branch) found two critical and eight important defects. All were fixed with tests that failed first (`tests/test_field_capabilities_review.py`):
- Path trace could say "No sustained loss" when per-hop loss was unknown. It now reports that loss could not be measured, and treats loss only at the last router of an unreached trace as inconclusive.
- On Windows, a hop dropping every echo could time out before ping finished. Hop pings now wait 1 s per reply with a 25 s limit. For non-English ping output from a finished run, loss is calculated from the echo replies and labelled "calculated".
- Destination loss is only recorded when the destination answered. The label is now "Loss at destination".
- Nearby Wi-Fi takes the connected channel from the scan itself (nmcli in-use row, or the connected BSSID on Windows). An unknown busiest-channel count is omitted instead of written as 0. Linux reads NetworkManager's cached list (`--rescan no`), so Veilbreaker never asks the adapter to scan.
- The survey next-point banner names the new collectors.
- Comparing a visit saved before these flags existed no longer marks every point "Test selections differ".
- The map export no longer labels mock or questionable fixes as measured. KML descriptions are HTML-escaped and characters that are invalid in XML are removed.
- The documentation claims about probes, rescans and locale handling were corrected.

After the fixes: 158 modules / 1,150 tests, exit 0, one Windows-only skip, at `6b7a989`; CI run 50981305477 passed on windows-latest and ubuntu-24.04.

**Review minors, fixed after the owner approved the rulings** (`tests/test_field_capabilities_followups.py`, each failing first):
- A timed-out command on Linux keeps its partial output (`core.run_command` decodes the bytes).
- Trace RTTs are read with any unit after the number, so Chinese and code-page-mangled tracert output still gives times.
- IPv6 zone IDs are limited to letters, digits, `_`, `.` and `-`.
- Corrected the spectrum threshold docstring.
- One marker per frequency bin.
- CSV has a `measurement_scope` column ("per run, not per point").
- The protocol's field capabilities are now §10, with Sign-off last as §11.
- An SSID containing "location" no longer triggers the permission note.
- The Metrics table points to the Nearby Wi-Fi and Path trace sections instead of a JSON cell.
- Cancelling after the trace skips the hop pings and says so.

Suite: 159 modules / 1,160 tests, exit 0, one Windows-only skip. 1280×720 screenshots of the Spectrum, Nearby Wi-Fi and Path trace sections were reviewed. **Not hardware-validated:** netsh, nmcli, tracert and traceroute outputs are fixtures; no real Wi-Fi adapter, network path, Google Earth or QGIS has been used. The FC steps are how to check that.

## 2026-12-22 — Claude: owner's install upgraded to 0.77.0rc1; upgrade defect fixed

With the owner's authorization, the installed 0.68.0rc1 on the owner's Windows PC was replaced with the owner's own local `0.77.0rc1` build. That build dates from 2026-12-20, was made from `main` with the commit unknown, and does not contain this branch's fixes.

Before installing, the program folder (including the owner's saved evidence ZIPs) was archived as a tar and the data folder copied, each with SHA-256 lists, in `%USERPROFILE%\Veilbreaker-history\2026-12-22-before-0.77.0rc1-install\`. That folder has a README. Old builds in `dist` are kept: the owner wants the program's history retained.

Results, recorded as a partial acceptance sheet ([FA-2026-12-22-win11-upgrade](../qualification/results/FA-2026-12-22-win11-upgrade.md)):
- IN-2 Pass (version and self-test).
- IN-3 not run: command-line checks only. Data was unchanged except SQLite file bytes; dumps were identical. Existing bundles verify.
- IN-4 Fail: 318 bundled-data files were left from older builds. Seven cell-reference snapshots made "Install included cell reference" fail ("exactly one snapshot"); reproduced with the real data.

Fixed in source (`deployment_data._bundled_snapshot`, four tests RED→GREEN, suite 147 modules / 1035 tests). The fix reaches the install only with a new build.

**Installer change, approved by the owner on 2026-12-22.**
- `installer/Veilbreaker.iss` deletes `{app}\offline-data` before copying (`[InstallDelete]`); `install-linux.sh` does the same for its recognised install folder. Other files in the program folder are untouched, and the `.deb` is unaffected.
- `tests/test_installer_bundled_data.py`: the Windows directive is checked here. The Linux script runs against a mock release (RED→GREEN), and a folder the script doesn't recognise is still refused.
- `tools/test-installer.ps1` (Windows CI) plants a stale snapshot and an operator file before its reinstall, then checks the snapshot is gone and the file kept.
- Suite: 148 modules, 1,038 tests.

## 2026-12-22 — Claude: 1.0 field acceptance worksheet (handoff task E)

**Active work declared:** base `91da779`. New files only: `docs/qualification/field-acceptance-protocol-1.0.md`, `field-acceptance-results-template.md`, `README.md` and `tests/test_qualification_docs.py`. The historical progress checklist is untouched.

The protocol has 56 steps in ten sections: installation lifecycle, display, area preparation, offline work, survey with real equipment, towers and LOS, reports and portability, failure and recovery, toolbox, sign-off. It follows the 1.0 checklist in `V1_FIELD_PLATFORM.md`. Every button and section name was checked against the source at this revision. The results sheet records observations only and is generated from the protocol's step IDs; a test fails if they drift apart (checked by removing a row).

No step was executed. Hardware execution is a separate qualification task.

The owner said on 2026-12-22 that the installed program may be replaced, and that the program's history is to be kept in case authorship is contested: old builds, manifests and records stay.

## 2026-12-22 — Claude: source, artifact and version audit (handoff task F, first pass)

**Active work declared:** base `9495c4e`. Owned file: new `docs/qualification/source-artifact-version-audit-2026-12-22.md`. Read-only otherwise: no version, installer, packaging-script or installed-program change; existing manifests and `dist` artifacts untouched.

Report: [source, artifact and version audit](../qualification/source-artifact-version-audit-2026-12-22.md). Main findings:
- Build manifests list `veilbreaker-desktop 0.10.0rc1` because of a stale editable install on the build PC.
- No manifest records the source commit or whether the tree was clean.
- `0.77.0rc1` names several different builds.
- The installed program is 0.68.0rc1.
- No release or tag exists, so CI artifacts expiring 2027-03-22 are the only off-machine copies.

Six delivery proposals await the owner. The 0.8.39 APK named in the handoff was not found in the owner's `dist`.

## 2026-12-22 — Claude: regional pack corruption and recovery (handoff task D)

**Active work declared:** branch `claude/sleepy-maxwell-cb546k`, base `dfda25a`. Files: `src/veilbreaker/regional_packs.py`, `regional_pack_download.py`, a two-line progress label in `regional_packs_ui.py`, their three test modules, `docs/regional-data-packs.md` and the matrix row. No schema, manifest, provider or navigation change.

Found and fixed with synthetic fixtures (each test failed first):

- A GeoTIFF truncated after its header was installed as an available, checksummed pack, and LOS later failed with a raw `RasterioIOError`. Terrain installs now read every raster block once; truncated or unreadable data is refused and existing packs are kept (`test_truncated_terrain_is_rejected_and_existing_pack_kept`, cancellable: `test_terrain_read_check_can_be_cancelled`).
- An early-closed HTTPS transfer looked complete, because `http.client` returns no more data rather than raising. It was caught only by the GeoJSON parser, with a misleading message. Downloads now compare received bytes with `Content-Length` (`test_early_close_is_reported_without_a_checksum`).
- Crash leftovers (`.staging-*`, `.download-*`) were never removed. Installs now reclaim those untouched for 24 hours (`test_install_reclaims_day_old_leftovers_only`).

Pinned existing behaviour: dropped connection and plain-HTTP or credentialed redirects leave packs unchanged; a corrupt manifest is isolated; same-size damage passes the size-only list status but fails `verify` and structure queries. The area coverage preview reads terrain without a hash check; it is a labelled preview.

Also fixed the handoff's release-debt item "setup omits the terrain extra": `setup.ps1` and the README Linux steps now install `.[desktop,build,terrain]`, as CI does; `test_documented_setup_installs_the_extras_ci_builds_with` compares them with the workflow. `docs/handoff/VALIDATION_AND_BUILD.md` notes the change; the HANDOFF snapshot is left as written.

Not covered: a real interrupted network, real USGS tiles, datum transformation (datum and units remain operator declarations checked for consistency, not transformed). Tests: isolated runner 146 modules, 1028 tests passed, 1 skipped (Windows-only), at `71965b9`.

## 2026-12-21 America/Chicago — Codex: owner-requested documentation commit

Owner requested committing the prepared shared handoff. Base `f4f1c68`; owned scope is the root handoff/instruction files, `docs/handoff/*`, the preserved Mobile directive, and README/agent-log indexes. Product source, datasets, binaries and Claude's unmerged candidate are excluded. The pre-existing `PROGRESS_CHECKLIST.md` suffix edit remains separate and unstaged. Verification for this delivery checks UTF-8, local document links, credentials, staged whitespace and exact documentation-only scope; the prior software test results remain tied to their recorded revisions.

## 2026-12-20 America/Chicago — Codex: shared engineering handoff

Created the root [HANDOFF](../../HANDOFF.md), [AGENTS](../../AGENTS.md), [PROJECT_STATE](../../PROJECT_STATE.md), [FEATURE_MATRIX](../../FEATURE_MATRIX.md), [PERMISSIONS](../../PERMISSIONS.md) and Claude entry pointer, with source-linked architecture, instructions, safe environment, validation/build and candidate-review documents in `docs/handoff`. Preserved the full owner-supplied [Mobile master directive](MOBILE_MASTER_DIRECTIVE.md). The existing entries below remain historical records; their UTC-authored dates differ from this local date.

Verified current main `f4f1c68` (Desktop 0.77.0rc1, production-identical to starting `9ce54e1`) and separately reviewed owner-supplied Claude `643b313`, eight unmerged commits beyond main. Fetched origin and fast-forwarded only to the already remote-main commit. Did not merge the candidate or change product source. The pre-existing local progress-checklist `SA34Ez` edit remains untouched.

Fresh checks: baseline 794 tests/129 isolated Python modules, current-main map module 26 tests, Android forced compilation/unit run 317 tests/90 suites, and isolated Claude candidate 831 tests/135 modules passed. Remote Desktop CI success checked for main and candidate. No installer/APK build, installation or physical hardware operation was performed for this handoff. Current installed Windows CLI is 0.68.0rc1 versus source/artifacts 0.77.0rc1.

Candidate review reproduced a partial-AT-response note inconsistency despite passing tests; baseline already parsed partial responses. See [CLAUDE_REVIEW](../handoff/CLAUDE_REVIEW.md) before shared core/GUI work. The handoff lists independent next-work lanes; they are recommendations, not product changes implemented by this task.

## Working conventions

- Desktop only. Do not change `android-companion/` or companion data contracts (`android-capture-v1`, mobile walk / survey capture imports) without an assigned task.
- Claude works on `claude/<topic>` branches; Codex has historically used `codex/<topic>`. Neither merges to `main` without the owner.
- Run tests from the repository root: `python -m unittest discover -s tests`. Fixtures use root-relative paths such as `examples/android-cellular-v1.json`; running from `tests/` produces false errors.
- Headless Linux needs the Qt runtime libraries listed in `.github/workflows/build.yml` plus `QT_QPA_PLATFORM=offscreen`.
- Some dialog-size tests depend on the system font. Ubuntu CI uses DejaVu Sans. See the open item below.

## 2026-12-21 (charts and library) — Claude: calculator charts and field library

**Control:** Claude is handing development back after the final branch review. The branch `claude/sleepy-maxwell-cb546k` remains unmerged.

The owner asked for visualizations on the calculators and deeper, broader references, so an operator rarely needs to leave the application while troubleshooting. Design: `docs/superpowers/specs/2026-12-21-calculator-charts-and-field-library-design.md`. Plan: `docs/superpowers/plans/2026-12-21-calculator-charts-and-field-library.md`. No collector, analysis, report, calculator output, saved file format, `android-companion/` file or version number changed.

What changed:

- **Calculator charts:** `calculator_charts.chart_data(snapshot)` turns a calculator result into chart data, or returns `None` for tools without a chart. Kinds: `curve` (a sweep produced by calling `field_tools.calculate` once per point, with the entered value marked), `steps` (EIRP and link-budget waterfall whose final value equals the calculator's output), `stack` (latency budget), `layout` (MTU/MSS) and `scale` (power and wavelength with ITU bands). `CalculatorChart` paints it. It sits in the calculator's scrollable output area beside the existing diagram and clears when an input changes. Every chart carries `NOTICE` ("Calculated from entered values · not a measurement") and an accessible description.
- **Field library:** `veilbreaker.references` holds 42 `Article` records in eight groups (`GROUPS`), split by module. The 11 original articles moved byte-for-byte; 31 are new, including 10 troubleshooting guides with Symptom, Checks, What it means, In Veilbreaker and Escalate sections. `cellular-bands-in-bundled-data` is generated from the bundled channel plan. `toolbox_reference.REFERENCES` is now derived from `ARTICLES`. `references.search(query)` requires every word to appear in the title, keywords or plain text (markup is ignored).
- **Links:** `references.links.parse_link(url)` accepts `veilbreaker://tool|reference|workspace|result|configuration/<name>` (percent-encoded) and external http(s). `ToolboxPage.open_link` routes them: articles and tools open in Tools; the rest go through `ToolboxPage.navigate_requested` to `MainWindow.navigate_to(kind, name)`. Invalid or unknown targets are ignored. Calculators show "Related references" from each article's `related_tools`.
- **Registry:** `tool_registry.CATEGORIES` gained Satellite & GNSS, SDR, Field procedures; reference categories follow the article group.
- **Readiness:** the HackRF connection row now says Discover HackRF is in Configuration › RF receiver, where the button is.

Content accuracy rules used, which later edits should keep:

- Every number in an article was recomputed. Every control label, metric, finding ID, threshold and CLI flag was checked against `src/` or the CLI's `--help`.
- Thresholds are labelled as Veilbreaker heuristics, not vendor or standard limits. Values an operator may rely on for safety or hardware limits say "recheck before operational use".
- Guides are receive-side and read-only. None tells the operator to transmit, change terminal or modem settings, or bypass controls.
- New articles carry "Reviewed 2026-12-21", Limitations and Sources. **Source URLs were not live-checked** (no network access to those sites from this environment). Link-check them before a release.

Tests: `tests/test_calculator_charts.py`, `tests/test_field_library.py`, `tests/test_field_library_content.py`, plus updates to `test_tool_registry`, `test_visual_toolbox`, `test_gui_finish` and `test_readiness`. The registry and toolbox tests now derive the reference count from `ARTICLES` instead of pinning 40 records. Full-suite and CI results are recorded at the end of this entry. Passing tests are not hardware validation.

Results:

- **Final review:** a fresh reviewer read `a303f13..4a99b7a`. No critical findings, one important: after Calculate the result text sat below the chart and was scrolled out of view (0 px visible at 1440×900). Fixed in `1990d1e` with `test_calculated_result_is_in_view_after_calculate`.
- **Windows scaling check** (owner's Windows 11 machine, separate worktree, real `windows` platform with the display's device pixel ratio set to 1.0 and 1.25; 1280×720, 1366×768 and 1920×1080; demo loaded; 38 views each): no clipped labels or buttons in any of 228 views. Two Tools defects, fixed in `60190c1`. In short windows the Tools page itself scrolls, so the result was still out of view; Calculate now scrolls every enclosing area to the result (`test_calculated_result_is_in_view_in_short_windows`). At 1024×576 logical an open calculator tab cut every tab label short; labels now stay whole and the bar scrolls, with themed arrows (`test_tab_labels_stay_whole_in_narrow_windows`, `test_style_themes_tab_scroll_buttons`). A re-run at `60190c1` showed the result 148–192 px in view and the chart fully in view after scrolling, in all six configurations.
- **Windows CI fonts:** Qt's offscreen platform finds no fonts on Windows unless `QT_QPA_FONTDIR` is set, and measured labels about twice their width; `test_pinned_tabs_fit_at_1280` had passed there only because labels were elided. `tools/build_release.run_source_tests` now sets the Windows Fonts folder when unset (`71f9bbc`; measured 766 px offscreen against 762 px on the `windows` platform). With real fonts, three laptop-height checks then failed at 906 px against 900 (all 146 modules run on the Windows machine, only those three failed). An empty preset status line took a row; it is now hidden while empty (`dfda25a`, `test_empty_preset_status_takes_no_space`).
- **Tests:** isolated runner at `dfda25a`: 146 modules, 1017 tests passed, 1 skipped (Windows-only). CI: `70483a0` and `1990d1e` passed on Windows and Ubuntu; `60190c1` and `71f9bbc` failed on Windows as described above; `dfda25a` passed on Windows and Ubuntu (run 50936999657), the first Windows run whose layout tests measure with real fonts.
- **Source links:** 9 of 84 article URLs were reachable and loaded (5 developer.android.com, 4 GitHub); the other 75, on 30 hosts, are blocked from this environment and remain unchecked. A read-only checker was given to the owner.

Open items: the minus sign in chart value labels is inconsistent (`−` in steps, `-` in totals). The styled header still does not elide. Overview has a duplicate Spectrum inspector. `gui.py` imports the private `evidence_ui._disclosure`. Selecting another search result does not scroll to the match. Two expanded original articles lack the "Reviewed 2026-12-21" stamp. Article keywords are not searched by Tools search or Ctrl+K. The `tcp_window_rate` curve can draw above its ceiling line. `open_link` returns True for unknown sections. The Keysight note numbers 5952-8255 and 5952-3706 should be rechecked.

## 2026-12-21 (GUI) — Claude: GUI navigation and finish overhaul

**Control:** Claude is handing development back after the final branch review. The branch remains unmerged.

The owner asked for the GUI to read as a professional engineering and field platform, with tools easier to find. Design: `docs/superpowers/specs/2026-12-21-gui-overhaul-design.md`. Plan: `docs/superpowers/plans/2026-12-21-gui-overhaul.md`. Commits are 35aa993 to the Task 6 commit. No collector, analysis, report, calculator output, saved file format, `android-companion/` file or version number changed.

What moved:

- **Investigate:** the 13 result tabs became a grouped section list: Assessment (Summary, Hypotheses, Findings, Next tests), Measurements (Metrics, Collection, Collection notes) and Radio and location (Spectrum, SDR report, Cellular, Location). The workflow guide is a flat "1 Configure › 2 Collect › 3 Analyze › 4 Preserve" strip. It no longer looks like buttons.
- **Configuration:** the nested Connections › Network/Cellular/Starlink/HackRF tabs are gone. One section list holds Connections (Network, Cellular, Starlink, HackRF), Receiver (RF receiver) and Field readiness (Readiness, Offline data). The save/reload bar shows only on connection sections. The network form moved here from Settings.
- **Settings:** shows the configuration file and data folder as read-only path fields, plus "Open data folder". The advanced JSON editor sits behind a collapsed disclosure.
- **Tools:** the nested Browse tools / Calculators / … tab layer is gone. One tab row holds seven pinned tabs (Browse, Calculators, Networking, Wi-Fi channels, Cellular channels, Signal guide, References & charts), followed by closable tool tabs. Cards are 260 px wide.
- **Overview:** a Quick access card links to field calculators, spectrum, cellular channels, readiness, offline data and evidence history. It only navigates and starts no job.
- **Shared finish:**
  - Themed menu bar, menus and scrollbars.
  - Left-aligned table headers.
  - Read-only path fields with full-path tooltips.
  - 28 px page margins.
  - Disclosure toggles no longer stretch full width.
- **Wording:** "in Settings" became "in Configuration" in readiness and follow-up messages. "Open settings" became "Edit connections".

New APIs:

- `section_nav.SectionNavigator`: a grouped list plus a stack. It mirrors the QTabWidget methods used here (`addTab`, `removeTab`, `count`, `widget`, `indexOf`, `tabText`, `currentIndex`, `currentWidget`, `setCurrentIndex`, `setCurrentWidget`, `currentChanged`), adds `add_group(title)`, and adds `show_section(title)`, which raises `ValueError` listing valid names. Group headings are not selectable and emit nothing.
- `MainWindow.show_result(name)` and `MainWindow.show_configuration(name)`: select a section by its displayed name. `show_configuration` also switches to Configuration.
- `gui.RESULT_GROUPS` and `gui.CONFIGURATION_GROUPS`: the section layout.
- `gui.path_field()` and `gui.set_path()`.
- `SectionNavigator.set_compact(bool)`: below the 1050 px sidebar breakpoint, `MainWindow.update_navigation` hides the side list and shows `section_picker`, a drop-down with the same groups, above the panel. This matches the compact workspace drop-down and stops Configuration clipping on Windows at 760 px.
- `toolbox_ui.PINNED_TAB_COUNT` (7). `ToolboxPage.tabs` is removed; use `workspace_tabs`.
- `OverviewWorkspace.quick_links`: a dict of the quick-access buttons, by title.
- `tools/gui_screenshots.py OUT W H [demo]`: renders every workspace and section offscreen.

Removed attributes: `settings_tabs`, `connection_host` and `connection_layout`.

Tests:

- New tests: `tests/test_section_nav.py` and `tests/test_gui_finish.py`.
- `test_overview_workspace.test_quick_links_open_their_targets` was added.
- The first CI run failed `test_ctrl_f_on_investigate_opens_metrics_filter` on Ubuntu. Under `xvfb` with no window manager, the window never becomes active, so `hasFocus()` stays false. The test now asserts `window.focusWidget() is metric_search`.
- The first full run failed `test_visual_toolbox`'s 900 px height guard at 922 px. There were two causes. First, `test_gui_finish` applied the app stylesheet and never restored it; its `tearDownClass` now restores it. Second, the new Tools margins added height under that stylesheet. Tools now has no bottom margin, and search sits 4 px above the tabs, giving 888 px against 874 px before the overhaul. `test_gui_finish.ToolsCompactTests.test_styled_tools_page_fits_laptop_height_after_calculation` checks this under the stylesheet. The headroom is only 12 px, so watch the Windows result of this check.
- Full-suite runtime: Qt re-polishes every live widget on each `QApplication.setStyleSheet` call, even when the sheet is unchanged (about 0.7 s per 1,000 widgets). Many GUI test modules only `close()` their windows, so widgets pile up over the run. In one process the suite reached about 3 GB, and the stylesheet calls dominated the runtime. `test_gui_finish` and `test_section_nav` now delete their windows and skip unchanged stylesheet calls, so they leave no widgets behind. The other GUI modules still leak; `test_gui` alone leaves about 27,000 widgets. A shared test base that deletes windows would shorten CI considerably. This needs an owner decision, because it touches many existing tests.
- Tests that selected tabs by index now select by name or panel identity and assert the same behaviour, in these modules: `test_gui_enhancements`, `test_spectrum`, `test_overview_workspace`, `test_visual_toolbox` and `test_command_palette`. None was deleted or loosened.

Verification:

- The full suite was run headless on Linux.
- The screenshots are offscreen renders at 1280×720 and 1440×900 with DejaVu fonts. They are not Windows display validation; check scaling and fonts on Windows before release.

Known minor items, not fixed:

- The styled table header ignores Qt's elide mode, so the longest Metrics header is cut at 1280 px.
- QLabel hyperlinks use the default dark-blue link colour, which has low contrast on charcoal. This predates the overhaul.

## 2026-12-21 (later) — Claude: INS-1, INS-2 and RF-3 fixed

**Control:** Claude is handing development back. Nothing is in progress. The branch remains unmerged.

The owner assigned the three task B defects. Each expected-failure marker was removed and the test now passes. Details are in `docs/rf-calculator-accuracy.md`, under "Fixes".

- **INS-1:** in `channel-bands.json`, Band 66 is now 66436–67335 and Band 67 is 67336–67535, following TS 36.101. Table version: 2026-12-21. This is shared reference data: cellular capture reports now list EARFCN 67336–67365 as a Band 67 candidate. Capture data itself is untouched.
- **INS-2:** the NR raster is computed in integer kHz.
- **RF-3:** return-loss mismatch loss uses `log1p`. To keep snapshots exported earlier attachable, `survey_calculations.LEGACY_OUTPUTS` accepts the exact earlier value for that one output. New tests cover both acceptance and continued rejection of any other value, and fail without the rule.

Not changed: calculator version numbers, the displayed formulas, the Android companion and band selection when the modem reports bands.

## 2026-12-21 (late) — Claude: task B calculator accuracy audit

**Control:** Claude is handing development back. Nothing is in progress and there is no uncommitted work. The branch remains unmerged.

Test-only first pass, as Codex's handoff scoped it. The results are in `docs/rf-calculator-accuracy.md`, section "December 21, 2026 follow-up audit". New independent reference checks went into `tests/test_rf_accuracy.py` (`RFReferenceAuditTests`), `tests/test_engineering_tools.py` (`EngineeringReferenceAuditTests`) and the new `tests/test_inspector_accuracy.py`. No calculator, registry or UI code changed.

Findings, each pinned by an expected-failure test that turns into a failure once fixed:

- **INS-1 (medium):** LTE EARFCN 67336–67365 is shown as Band 66 at 2200.0–2202.9 MHz. It belongs to Band 67 (738–758 MHz). The cause is the bundled channel table taken from AOSP `AccessNetworkUtils`. Fixing it changes shared reference data (`cell_visibility.channel_plan`), so it needs an assignment.
- **INS-2 (low):** entering NR 99999.96 MHz (ARFCN 3279165) is rejected because of a floating-point bound.
- **RF-3 (cosmetic):** the return-loss tool's mismatch loss loses precision at high return loss; the VSWR tool uses `log1p`.
- **RF-4, NET-1:** informational notes on input ranges.

Everything else matched its references.

## 2026-12-21 (night) — Claude: reconciliation with Codex's handoff

**Source:** the owner gave Claude Codex's `HANDOFF.md`, `PERMISSIONS.md`, `PROJECT_STATE.md` and `FEATURE_MATRIX.md` (prepared 2026-12-20). `PROJECT_STATE.md` confirms they sit uncommitted in Codex's Windows checkout. `AGENTS.md`, `CLAUDE.md`, `docs/handoff/*` (including `CLAUDE_REVIEW.md`) and `docs/planning/MOBILE_MASTER_DIRECTIVE.md` have not reached Claude and are not on GitHub. At the owner's instruction the four supplied documents were committed verbatim at the repository root (`7c07b25`). Their links to the missing files stay broken until those arrive. Nothing in `PERMISSIONS.md` changes Claude's lane. Claude has not built, installed, released, rewritten history or operated hardware.

**Codex's snapshot versus this branch.** Codex reviewed the candidate as eight commits ending `643b313`. Since then the branch has added the collector work in the evening entry above and the commits below. It is still unmerged. Codex's findings, by status:

| Codex finding | Status |
|---|---|
| AT timeout note contradicts accepted partial values (`+CSQ: 15,99` without OK → RSSI -83, note says unknown) | **Fixed, `1d0ca84`.** Rule: on a timeout, `ATSerialSession.command` keeps line-terminated output only. An unterminated last line is discarded (exposed as `last_fragment`) because it may be a value cut short: `+CSQ: 1` parsed as -111 dBm. Complete lines are parsed as before, and the note states how many were kept and quotes any discarded fragment. Codex's fixture is a regression test. The earlier test asserted on keys the parser never produces; it now checks `rssi` and `csq_rssi_code` |
| Raw-sweep copy errors silently skipped | Fixed earlier in the candidate (`1bd40e9`): recorded in `collector_notes.txt` |
| Phone-duration error contains mojibake | **Fixed, `bdc5a73`**, together with a second instance in phone-cell import notes. A repository test now rejects double-encoding markers in `src/` |
| Production-style dialog/font coverage incomplete | Partly: the spatial dialog and whole-window text checks use the production style. A broader resolution and scaling matrix remains open |
| Release, version and qualification debt | Not touched. No version, packaging or installer change |

**FEATURE_MATRIX.md rows to update if this branch merges.** The matrix describes `main` and the first eight commits only. Later commits change these rows:

- *Desktop Wi-Fi evidence:* "Windows text fallbacks have English-output assumptions" is now narrower. Non-English `netsh` output leaves Wi-Fi state unknown with a note instead of reporting "disconnected". `AP BSSID` is read.
- *Ping, DNS and active path tests:* Windows reachability requires an echo reply (`TTL=`) in any display language. ICMP-unreachable replies no longer count as reachable. Non-English loss is unknown.
- *Serial cellular modems:* AT timeout rule as above. The external JSON adapter now has tests, plus timeout and non-object notes.
- *Starlink:* UNKNOWN state no longer means "not registered" (no SAT-001). `starlink_state_basis` records reported versus inferred state.
- *HackRF:* "no boards" means absent; a busy or unreadable board is present with a note. Sweep timeouts are recorded in the capture JSON. Physical unplug/busy qualification remains open.
- *Unmerged Claude changes* section: the branch now extends past `643b313`. See `git log --oneline main..claude/sleepy-maxwell-cb546k`.

**Possible conflict:** Codex records an owner edit (`SA34Ez`) to the FSPL line of `docs/planning/PROGRESS_CHECKLIST.md` in its local checkout. This branch also edited that file in `643b313`. Whoever integrates should merge the two by hand.

**Ownership declaration (per Codex's handoff):** base `f4f1c68`. Claude's lane remains the files listed for the candidate plus `android_import.py` and `android_usb.py` (text only), and the new tests `test_starlink_collector.py`, `test_hackrf_failures.py`, `test_windows_collectors.py`, `test_json_adapter.py` and `test_ping_parsing.py`. No capture-contract, Mobile, version or release-script change. The owner then assigned **task B (independent calculator accuracy audit)** to Claude. Ownership: test modules only (`tests/test_rf_accuracy.py`, `tests/test_engineering_tools.py`, new `tests/test_inspector_accuracy.py`) plus an audit note appended to `docs/rf-calculator-accuracy.md`. No calculator, registry or GUI change in the first pass. Discrepancies are documented before any formula is changed.

## 2026-12-21 (evening) — Claude: collector honesty fixes after items 1–7

**Control:** Claude is handing development back. Nothing is in progress and there is no uncommitted work. The owner asked to keep the branch separate from `main` for now, so `claude/sleepy-maxwell-cb546k` **has not been merged**. Run `git log --oneline main..claude/sleepy-maxwell-cb546k` for the full list since `main` (`f4f1c68`).

**Delivered (one commit each)**

| Commit | Change | Files |
|---|---|---|
| `55e1c04` | Starlink: an unrecognised or stateless status no longer sets `satellite_registered=False`, which raised SAT-001 at CRITICAL. UNKNOWN state now gives `satellite_registered=None`. A grpcurl body without `state` is inferred CONNECTED only if it is recognisably a dish status. New `starlink_state_basis` key (`reported`, `reported_outage`, `inferred_no_outage`, `unrecognised`, `unavailable`). Timeouts name their limit | `core.py` |
| `9df59c3` | HackRF: "No HackRF boards found." gives `sdr_present=False` (it was unknown). A board that enumerates but cannot be opened or read stays present, with a note naming the failed call. The open failure was previously dropped. Sweep errors report the tool's failure lines rather than the progress log. A timeout is recorded in the capture JSON (`timed_out`) | `core.py` |
| `dd1ba87` | Removed the unused `render_console` | `core.py` |
| `1d8623c` | Windows: localized `netsh` output reported a connected non-English host as `wifi_connected=False`. Wi-Fi state now stays unknown with a note. `AP BSSID` is read. PowerShell and netsh timeouts name their limit; the route.exe fallback notes failures and a missing default route | `core.py` |
| `12a7293` | Windows ping: reachability requires an echo reply (`TTL=`). ping.exe counts "destination unreachable" replies as received and can exit 0. On non-English hosts, echo replies give the received count and calculated min/avg/max and jitter; the sent count and loss stay unknown | `core.py`, README, ROADMAP |
| `e842ac6` | JSON command adapter: first tests (`hardware-support.md` had wrongly listed it as covered). Timeout, stdout-on-failure and non-object JSON notes | `core.py`, `hardware-support.md` |

New tests: `test_starlink_collector.py`, `test_hackrf_failures.py`, `test_windows_collectors.py`, `test_json_adapter.py`, `test_ping_parsing.py`. The HackRF fixtures follow the upstream `hackrf_info.c` and `hackrf_sweep.c` sources. The netsh, route.exe and ping text (English, German, French) is representative. None of it is a capture from qualified hardware.

**Interfaces other agents should know about**

- `satellite_registered` can now be `None` (state unknown). Treat `None` as unknown, never as offline. `starlink_state_basis` says whether the state was reported or inferred.
- `HackRFCollector.info()` can return `{"sdr_present": False}` when the tools report no boards. With the tools missing or timing out, the metrics remain empty (presence unknown).
- HackRF `.capture.json` files gain `timed_out`.
- `WindowsWiFiCollector._parse_interfaces` returns `{}` when the English `State` field is absent.
- `PingResult.reachable` on Windows now means at least one echo reply. On non-English output `transmitted` is 0 and `loss_pct` is `None` (unknown).
- `render_console` no longer exists. Use `render_professional_console`.

**Verification**

- Local Linux container (Python 3.13.18, PySide6 6.11.2, offscreen Qt, one process) at `e842ac6`: 887 tests passed, 1 skipped. Coverage 83% overall (was 82%), `core.py` 71% (was 64%). By class: StarlinkCollector 82% (was 50%), HackRFCollector 84% (56%), JSONCommandAdapter 100%, WindowsNetworkCollector 100%, WindowsWiFiCollector 96%, SystemCollector 62% (5%).
- `12a7293` changes only `_parse_ping_output`. For it, `test_ping_parsing.py`, `test_core.py` and the built-in `selftest` were run, not the whole suite. CI covers it.
- CI run 50779028356 passed on Windows and Ubuntu for `1d8623c`. Later runs are recorded in GitHub Actions.
- No hardware was connected and no non-English Windows host was used. The fixes are checked against fixture text only.

**Recommended next work (not started)**

1. Tools workspace design question for the owner: the card grid and the Calculators tab offer two separate ways to choose the same calculator, inside nested scroll areas.
2. Low direct coverage remains: `ActiveNetworkCollector` 11%, `LinuxWiFiCollector` 18%, `ATSerialSession` 56%, and `list_serial_ports` and `doctor` 2% each.
3. Windows ping loss on non-English hosts could be calculated from the requested count. That was left out because a truncated output would understate replies.
4. Decisions still needed from the owner: splitting `core.py`, a shared theme module, estimated heat-map surfaces, physical hardware qualification sessions (see `docs/hardware-support.md`).
5. Reconcile Codex's handoff document with the interface changes above when it arrives.

## 2026-12-21 (handoff) — Claude: approved plan items 1–7 delivered

**Control (superseded by the entry above):** Claude handed development back. Branch `claude/sleepy-maxwell-cb546k` was 10 commits ahead of `main` (`f4f1c68`). CI run 50734232356 is green on both platforms for `643b313`; the later commits change documentation only. **The branch has not been merged.** It needs the owner's approval to fast-forward `main`.

**Delivered (one commit each)**

| Commit | Change | Files |
|---|---|---|
| `9e2ae19` | Survey placement controls scroll; the canvas and Save/Close stay visible on 720 px screens. The test now applies the production style | `survey_spatial_ui.py` |
| `605eb3e` | `SCORE_NOTICE` in text/HTML reports and the GUI. "Likely causes" renamed to "Ranked hypotheses"; HTML lists supporting and contradicting evidence. `report.json` unchanged | `core.py`, `gui.py` |
| `94c988b` | Modem matrix gains an additive `qualification` field and column; new `docs/hardware-support.md` | `core.py`, README |
| `1bd40e9` | Failure-path fixes: `run_command` OSError → 126; Linux network notes; gpsd socket closed and no-report note; AT commands without a final result are noted; raw sweep copy failures recorded in collector notes | `core.py` |
| `2dfa7a6` | `References && charts`; disabled primary border; sidebar widens only when the wordmark needs it | `toolbox_ui.py`, `gui.py` |
| `f59f6f4` | `WORKSPACES`, `MainWindow.show_workspace(name)` and `current_workspace()`. All literal page indices removed, with a source guard against new ones | `gui.py`, `command_palette.py`, `overview_ui.py`, `survey_ui.py` |
| `643b313` | Repaired cp1252 docs, added a UTF-8 guard, refreshed `PROGRESS_CHECKLIST.md` | docs |

**Interfaces other agents should know about**

- Navigate with `window.show_workspace("Tools")`, not `nav.setCurrentRow(5)`. `tests/test_workspace_navigation.py` fails on numeric indices.
- Command-palette workspace items now carry the workspace name rather than its index: `('workspace', 'Tools')`.
- `write_evidence_pack` may append to the `notes` list it receives, and it writes `collector_notes.txt` after copying raw files.
- `veilbreaker modem drivers --json` rows have a new `qualification` key. Existing keys and values are unchanged.
- New tests: `test_collector_failures.py`, `test_report_rendering.py`, `test_modem_matrix.py`, `test_gui_text_hygiene.py`, `test_workspace_navigation.py`, `test_repository_text.py`.

**Coverage after this work** (core.py classes): run_command 86%, CellularModemCollector 86%, GPSDCollector 93%, LinuxNetworkCollector 69%, ATSerialSession 56%, HackRFCollector 56%, StarlinkCollector 50%, SystemCollector 5%.

**Recommended next work (not started)**

1. Starlink and HackRF failure-path tests, in the same style as `test_collector_failures.py` (unreachable dish, missing `grpcurl`, busy or unplugged HackRF, partial sweeps). **Done in the evening entry.**
2. Tools workspace design question for the owner: the card grid and the Calculators tab offer two separate ways to choose the same calculator, inside nested scroll areas.
3. `render_console` in `core.py` has no callers (`render_professional_console` replaced it). Remove it after confirming nothing external imports it. **Done in the evening entry.**
4. Windows `SystemCollector` and the network/Wi-Fi collectors still have almost no tests, and their parsers assume English output (ROADMAP Phase 4 P2). **Done in the evening entry.**
5. Decisions still needed from the owner: splitting `core.py`, a shared theme module (123 literal colours), estimated heat-map surfaces, physical hardware qualification sessions.

## 2026-12-21 (later) — Claude: full audit and proposed plan

**Outcomes since the first entry**

- Branch CI run 50729132526 passed on both platforms, including Windows release checks, the Windows installer lifecycle and Debian install/remove. With the owner's approval, `main` was fast-forwarded to `f4f1c68`.
- Owner decisions: make the spatial dialog scrollable; keep the `codex/*` branches; Claude may update the planning documents.
- No Codex handoff document exists in the repository, the remote branches, Linear documents or shared artifacts. The newest Codex-era record is `docs/superpowers/plans/2026-12-20-saved-field-areas.md`.

**Coverage baseline** (full suite, coverage.py, Linux): 81% overall. `core.py` is at 58% (1,457 uncovered statements). The hardware-facing failure paths are largely untested: `ATSerialSession` 8%, `CellularModemCollector` 12%, `GPSDCollector` 11%, `SystemCollector` 5%, `LinuxNetworkCollector` 8%, `LinuxWiFiCollector` 17%, `ActiveNetworkCollector` 12%, `JSONCommandAdapter` 17%, `list_serial_ports` 2%, `StarlinkCollector` 50%, `HackRFCollector` 56%, `doctor` 1%. The modem parsers are covered indirectly: Quectel 69%, generic 3GPP 75%.

**Defects found**

1. Survey spatial dialog is 725 px tall with the real application stylesheet, above the 720 px target. Its test passes in CI only because it runs unstyled in its own process. It fails in a single-process run after `test_gui` applies `STYLE`.
2. `toolbox_ui.py:122`: tab label `'References & charts'`. Qt reads `&` as a mnemonic marker, so the tab shows "References _charts". It should be `&&`.
3. `gui.py` STYLE: `QPushButton#primary:disabled` keeps the bright teal border, so a disabled primary button looks active (Evidence → "Open selected run" with an empty history).
4. The sidebar wordmark is clipped to "VEILBREAKEI" in the fixed 210 px sidebar when the font is DejaVu Sans or Inter (typical Linux fonts).
5. Exported text and HTML reports (`render_professional_console`, `report_to_html`) show "Confidence: NN%" and a "Likely causes" table without stating that the scores are heuristic. The GUI and the engine docstring do state it. This conflicts with directive §8.
6. `veilbreaker modem drivers` and the GUI "Modem driver matrix" show Sierra/Quectel as "native/deep" and five vendors as "baseline", without stating that no modem has been physically qualified (ROADMAP Phase 2). This conflicts with directive §9.
7. `docs/ROADMAP.md` and `docs/superpowers/plans/2026-10-25-manual-survey-placement.md` contain Windows-1252 bytes and are not valid UTF-8.

**Regression risks**

- 22 hard-coded `nav.setCurrentRow(N)` page indices across `gui.py`, `command_palette.py` and others. Reordering or adding a workspace would silently misroute these actions.
- Dialog-size tests do not apply the production stylesheet, so they do not reflect real layouts.
- `core.py` is 5,455 lines and holds the engine, config, storage, every collector, the reports and the CLI. Concurrent edits from two agents are likely to conflict there.
- 123 distinct literal colours across 15 modules. There is no theme module, so palette drift is likely.

**Documentation drift**

- `docs/VERIFICATION.md` stops at 0.43.0rc1 (2026-10-26). Verification for later work is recorded only in individual plan files.
- `docs/planning/PROGRESS_CHECKLIST.md` was last updated 2026-10-28.
- There is no published hardware support matrix (ROADMAP Phase 2 item).

**Proposed plan: awaiting owner approval.** The order is by priority. Each item is a separate commit on a `claude/*` branch.

| # | Task | Files | Acceptance | Validation |
|---|---|---|---|---|
| 1 | Scrollable spatial dialog (approved) | `survey_spatial_ui.py`, `tests/test_survey_spatial_ui.py` | With `STYLE` applied, the dialog is ≤720 px with DejaVu and Inter fonts, every control stays reachable and the canvas keeps a usable minimum size | Test applies the real stylesheet; full suite |
| 2 | Heuristic-score statement in exported reports | `core.py` (two renderers), new test | Text and HTML reports state that scores rank hypotheses and are not calibrated probabilities. "Likely causes" becomes "Ranked hypotheses". JSON shape is unchanged | New renderer tests; full suite |
| 3 | Qualification status in the driver matrix, plus a hardware support document | `core.py` (driver matrix), `docs/hardware-support.md`, README link | Every driver/device row shows "implemented" separately from "physically qualified". The document lists HackRF, modems, Starlink, GPS and Android with their actual evidence | CLI output test; check against `VERIFICATION.md` |
| 4 | Failure-path tests for hardware collectors | new `tests/test_collector_failures.py`, `core.py` fixes only where a test exposes a defect | Missing tool, non-zero exit, timeout, refused connection, missing or permission-denied serial port and malformed output each produce an explicit outcome and note. None crashes or produces fabricated values | Synthetic fakes clearly labelled as such; core.py coverage is re-measured |
| 5 | GUI defects 2–4 | `toolbox_ui.py`, `gui.py` STYLE | No unintended mnemonic characters in any widget text; disabled primary buttons are visibly distinct; the wordmark fits at DejaVu and Inter metrics | Widget-text scan test; screenshots of the seven workspaces |
| 6 | Named navigation targets | `gui.py`, `command_palette.py`, other callers | No numeric page indices remain; behaviour is identical | Test that every navigation target lands on the named page |
| 7 | Documentation reconciliation | `PROGRESS_CHECKLIST.md`, `VERIFICATION.md` note, the two cp1252 files | Documents match the code and the verification history; all Markdown is valid UTF-8 | UTF-8 check over the tracked files |

**Not taken without coordination or a decision:** splitting `core.py` (architecture), a shared theme module (touches most UI files), estimated heat-map surfaces, any change to the Mobile capture contracts, physical hardware qualification, and release signing or publication.

## 2026-12-21 — Claude: initial repository assessment

**State found**

- Branch `claude/sleepy-maxwell-cb546k` created at `main` = `9ce54e1` (2026-12-20, "Save named field areas…"). Clean working tree, no uncommitted work.
- Version `0.77.0rc1` in both `pyproject.toml` and `src/veilbreaker/__init__.py`. PySide6 6.11.2 desktop, Python ≥3.11 (CI 3.13).
- No `AGENTS.md` or `CLAUDE.md` existed. Instructions live in `README.md`, `docs/ROADMAP.md`, `docs/planning/` and `docs/superpowers/{specs,plans}`.
- Remote `codex/*` branches (android-usb-input, cellular-band-visibility, cellular-report-pairing, guided-field-survey, phone-location-surveys, survey-phone-capture) date from 13–24 October. Each is 50 commits behind `main` and appears to be history that was folded into `main` by other means. No active Codex branch was found. **Do not delete them without the owner's confirmation.**
- Linear has only the four default onboarding issues (team "Floyd1551"). The working roadmap is `docs/ROADMAP.md` plus `docs/planning/PROGRESS_CHECKLIST.md`. The checklist was last updated 2026-10-28 and does not cover later work (command center, Ctrl+K search, mobile walk attachment, named field areas).

**Baseline tests (Linux container, Python 3.13.18, offscreen Qt)**

- 794 tests: 793 pass, 1 skipped, 1 failure (`test_survey_spatial_ui … test_floor_metric_selector_legend_and_selected_scan_details`, see open items). It passes when DejaVu Sans is the default font, which matches Ubuntu CI.

**CI finding: Windows desktop build red on `main` since at least 2026-11-25**

- Six consecutive "Build and verify desktop releases" runs failed on `windows-latest` (`237db24` through `9ce54e1`). Ubuntu passed each time. Android companion CI passes.
- Single cause in every run: `test_map_ui.MapUiTests.test_bundled_conus_map_is_default_when_no_saved_choice`. `map_pack.inspect_pack` intentionally stores `path.resolve()`. On the Windows runner the temp directory is the 8.3 short name `C:\Users\RUNNER~1\…`, which resolves to `C:\Users\runneradmin\…`, so the comparison with the unresolved test path fails.
- Because the failure stops `build_release.py` at source tests, no Windows release artifacts or installer were built or verified for those commits.

**Changes on this branch**

- `tests/test_map_ui.py`: compare against `pack.resolve()`. The product behavior (canonical stored path) is unchanged. The assertion is not weaker: it still requires the bundled pack to be the one loaded. Verified locally on Linux (26/26). **Windows confirmation requires the CI run for this branch.**
- `README.md`: corrected two stale statements. The build checks seven desktop pages, not five, and Linux is exercised in Ubuntu 24.04 CI. Physical Linux desktop and Wayland qualification are still stated as pending.

**Open items for the next agent**

1. Confirm the Windows CI job for this branch passes past source tests. If it does, the owner can merge to restore a green `main`.
2. Spatial dialog height margin: `SpatialDialog` reaches 725 px with the Inter font against the test's 720 px laptop limit (5 px headroom with DejaVu). Users with taller UI fonts may get a dialog taller than a 720 px screen. This needs a layout decision (scrollable detail panel or compacted controls), not a relaxed test.
3. `docs/planning/PROGRESS_CHECKLIST.md` should be brought up to date with the November–December features. This should be done by whoever owns the roadmap wording, so it was not edited here.
4. Decide whether to keep or prune the stale `codex/*` remote branches.

**Not verified**

- No hardware (HackRF, modem, Android, GPS, Starlink) was available. No packaged build (`tools/build_release.py`) was run in this container. Only the source unit tests were run.

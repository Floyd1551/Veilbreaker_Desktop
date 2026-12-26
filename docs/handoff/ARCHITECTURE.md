# Architecture and engineering invariants

Audit date: 2026-12-20. This is a source audit, not a new hardware qualification or a product implementation change. Read [HANDOFF](../../HANDOFF.md), [PROJECT_STATE](../../PROJECT_STATE.md), [FEATURE_MATRIX](../../FEATURE_MATRIX.md), and [validation/build notes](VALIDATION_AND_BUILD.md) with this document.

## 1. Baseline and authority

The checked-out baseline is local `main` at `f4f1c68`, Desktop/CLI `0.77.0rc1`. Its production source is identical to `9ce54e1`; the fast-forward to `f4f1c68` adds an agent assessment, README changes, and a canonical-path correction in a map test. Android source is `0.8.39-dev` / version code 48. Version numbers identify source/build intent, not proof of what is installed on a particular machine or phone. See [Python packaging](../../pyproject.toml), [Android build configuration](../../android-companion/app/build.gradle.kts), and [version](../../src/veilbreaker/__init__.py).

Source describes implemented behavior. Dated verification reports describe what was exercised at that date. Specifications record approved direction but do not prove implementation. Historical roadmap text is often behind source. The user's current instructions and the shared root handoff documents govern product decisions; this document's suggested subsystem ownership is an engineering recommendation.

Claude's fetched branch `origin/claude/sleepy-maxwell-cb546k` at `643b313` has eight additional, unmerged commits after `f4f1c68`. They propose named workspace navigation, report score explanations, modem qualification labels, collector error visibility, survey-dialog scrolling, UI/text repairs, and tests. They do not change storage schemas or the Android source. Those proposals are **not baseline functionality**. No regression has been demonstrated by this read-only architecture audit. Review and validate that branch before merging; do not infer that the user's concern about regressions identifies a particular faulty commit.

## 2. Runtime and dependency map

| Area | Actual implementation | Principal boundaries |
| --- | --- | --- |
| Desktop and CLI | Python >=3.11; native Qt Widgets through PySide6 6.11.2 | `src/veilbreaker`; same collectors, reasoning, persistence and exports for both front ends |
| Core dependency | `pyserial` 3.5 | Read-only AT serial collection; optional external JSON adapters |
| Optional terrain | `rasterio` 1.4.4, `pyproj` 3.7.2 | Local GeoTIFF reading, declared CRS/datum/units, geodesic sampling |
| Packaging | PyInstaller 6.22.0; repository Windows/Linux packaging scripts | Frozen CLI worker and GUI; installer data payloads are separate from source |
| Desktop map | Vendored MapLibre/PMTiles JavaScript, local styles/fonts/sprites; QtWebEngine and QtWebChannel when available | Capability-addressed loopback server; native fallback; no essential hosted map API |
| Persistence | Python SQLite, JSON journals/sidecars, files and ZIP | No remote database/server required for Desktop operation |
| Android | Kotlin 2.0.21, Android Gradle plugin 8.7.3; Java/Kotlin target 17; min Android 10/API29, target/compile35 | Native programmatic Views and Canvas; not a Compose/web application |
| Android tests | JUnit 4.13.2, `org.json` test dependency | Pure model/serialization/storage tests plus separate physical-device checks |

[Python dependency pins](../../pyproject.toml), [Android plugin versions](../../android-companion/build.gradle.kts), [Android manifest](../../android-companion/app/src/main/AndroidManifest.xml). External host tools include ADB, `hackrf_info`/`hackrf_sweep`, `iperf3`, platform network utilities, and optional Starlink/JSON commands. Their availability is not guaranteed by installing Python packages.

The source layout is a single Python package with many focused modules, a separate `android-companion` Gradle project, `tests`, `tools`, `installer`, and `docs`. Large offline datasets, local build output, `test-artifacts`, and user evidence are not interchangeable with the tracked application source. Consult the root documents for the exact current Git status and packaging inventory.

## 3. Desktop execution and UI boundaries

`veilbreaker` starts [cli.py](../../src/veilbreaker/cli.py); `veilbreaker-desktop` starts [gui.py](../../src/veilbreaker/gui.py). The CLI dispatches normal work to [core.py](../../src/veilbreaker/core.py), or private worker/smoke modes to their corresponding modules. The GUI starts an isolated worker process for a diagnostic or other long task, using source `python -m veilbreaker --desktop-job` or the frozen CLI sibling. [jobs.py](../../src/veilbreaker/jobs.py) receives JSON requests, owns one `VeilbreakerApplication`, returns a JSON response, and closes the application/store in `finally`.

The parent owns the QProcess, temporary request/result directory, cancellation marker, and progress display. Request files can contain ephemeral phone connection material and are removed by the worker after reading. Do not log or export those requests. Process isolation keeps acquisition and most expensive work out of the Qt event loop; it is not a guarantee that every library operation is currently isolated.

Small asynchronous dialogs use [background_dialog.py](../../src/veilbreaker/background_dialog.py), with QObject-owned slots, a QThread worker, cooperative cancellation and deferred closure. A historical native crash arose from callback/object lifetime during phone-pairing cleanup. Preserve ownership and shutdown guarantees; see [0.35.0rc2 diagnosis](../history/release-0.35.0rc2.md). Anonymous callbacks are not a safe substitute for the tested QObject-slot lifecycle in that workflow.

Actual top-level navigation is **Overview, Investigate, Evidence, Surveys, Configuration, Tools, Settings**. `MainWindow` owns the sidebar, compact navigation, page stack, task state and common actions. At narrow widths the sidebar gives way to a compact selector. Pages are placed in scroll areas. Ctrl+K opens the local command palette; Ctrl+F focuses contextual search. Baseline navigation still has numeric page references; Claude's proposed named-navigation refactor is unmerged.

| UI responsibility | Source entry points |
| --- | --- |
| Saved-evidence Overview | [overview_ui.py](../../src/veilbreaker/overview_ui.py) |
| Diagnostic setup, result tabs, workspace clearing, common action coordination | [gui.py](../../src/veilbreaker/gui.py) |
| Evidence listing, search/filter/paging/context actions | [evidence_ui.py](../../src/veilbreaker/evidence_ui.py) |
| Survey landing, builder, lifecycle and guided field progression | [survey_ui.py](../../src/veilbreaker/survey_ui.py), [survey_flow_ui.py](../../src/veilbreaker/survey_flow_ui.py) |
| Map/floor placement | [survey_spatial_ui.py](../../src/veilbreaker/survey_spatial_ui.py), [map_ui.py](../../src/veilbreaker/map_ui.py) |
| Normal hardware and collection configuration | [hardware_settings.py](../../src/veilbreaker/hardware_settings.py), [settings_form.py](../../src/veilbreaker/settings_form.py) |
| Searchable calculators/references and multiple open tool tabs | [toolbox_ui.py](../../src/veilbreaker/toolbox_ui.py), [tool_registry.py](../../src/veilbreaker/tool_registry.py), [tool_workspace_ui.py](../../src/veilbreaker/tool_workspace_ui.py) |
| Region/data readiness and saved field areas | [regional_packs_ui.py](../../src/veilbreaker/regional_packs_ui.py), [field_areas.py](../../src/veilbreaker/field_areas.py) |
| In-application offline report viewing | [report_viewer.py](../../src/veilbreaker/report_viewer.py) |

Overview cards show **recorded evidence**, with run/time/source context; they are not a live hardware-control/status service. Preserve this distinction when applying the supplied Command Center mockups. Attractive charts must not invent active sensors, live sessions, APs, radio identities or throughput.

### Design requirements retained from user direction

The [field workstation direction](../planning/FIELD_WORKSTATION_DIRECTION.md) records the supplied visual concept and ordered development direction: evolve the existing PySide6 application, retain the left navigation and working CLI/evidence/survey/report flows, use navy/charcoal and cyan with restrained borders, and favor evidence clarity over effects. The later supplied dashboards reinforce compact metric cards, charts, readable technical hierarchy and consistent icons/branding; mockup sample data is not product evidence.

Configuration concerns hardware, collectors, targets, adapters and readiness. Settings concerns application behavior/storage/logging/appearance/advanced options. Evidence owns verification, interrupted-capture recovery, history, comparisons and report management. Do not duplicate these pages or move evidence operations back into hardware configuration.

Reusable controls, word wrapping, flowing action rows, accessible names, schematic captions and narrow-screen behavior are required. Approved targets include approximately 1280×720, 1366×768 and 1920×1080, Windows 100%/125% scaling, and no horizontal scrolling on normal pages. A screenshot at one size does not qualify the full matrix. Keep calculations/reference data/visualization/UI separate, even where legacy code does not yet achieve that separation.

## 4. Collection, reasoning and report model

```text
Configuration + selected collectors
    -> bounded collection + raw source files + acquisition/provenance records
    -> normalization + scenario profile + site baseline/confirmed cases
    -> findings + ranked hypotheses + next supported tests
    -> SQLite run + report family + checksummed evidence ZIP
    -> Evidence/Survey/Map views (read preserved records; do not recollect on open)
```

[VeilbreakerApplication](../../src/veilbreaker/core.py) orchestrates passive host/link/Wi-Fi and optional GPSD, serial cellular, Starlink and configured command adapters. Explicit active work includes ping/DNS, directional throughput, guided supported follow-up and receive-only HackRF sweeping. A configured enabled collector may also be selected by configuration; do not assume a false one-shot flag always disables a configured collector. Readiness checks describe prerequisites, not a successful acquisition or usable service.

[acquisition.py](../../src/veilbreaker/acquisition.py) records collector identity, start/duration, required/optional state, terminal outcome, produced metric keys, missing measurements, notes and metric source/override order. Missing data, a valid zero measurement, an unavailable optional device and a failed required capture are different states. Acquisition completeness, diagnostic health and evidence quality are separate dimensions.

Core types are `Evidence`, `Finding`, `Hypothesis`, `NextTest`, and `DiagnosticReport`. A finding separates observation, interpretation and recommendation, with evidence keys. A hypothesis retains supporting and contradicting evidence, quality-weighted contributions and a ranking score. Scenario profiles currently include field validation, cellular FWA, private APN, real-time voice, remote telemetry and satellite WAN. [core.py](../../src/veilbreaker/core.py) contains the recovered normalizer/engine and the professional engine extensions; [capture_reasoning.py](../../src/veilbreaker/capture_reasoning.py) adds capture pattern explanations.

Scores are heuristic rankings, **not calibrated probabilities or proof of cause**. Host-only evidence can correctly produce insufficient evidence. Do not raise health merely because collection finished. Baselines and confirmed cases provide contextual evidence, not automatic ground truth for all sites, radios or configurations. A good RF signal is not itself proof of good connectivity; a poor throughput result does not by itself identify congestion or interference.

Phone evidence is source-labelled and assessed through [receiver_assessment.py](../../src/veilbreaker/receiver_assessment.py), [cellular_report.py](../../src/veilbreaker/cellular_report.py), and [android_capture.py](../../src/veilbreaker/android_capture.py). Grouping uses subscription, RAT and reported cell identity, with freshness/cached-sample qualifications. Phone LTE/NR observations are not silently substituted into unrelated desktop/modem metrics or averaged into a desktop score. Unknown OEM fields stay unknown. Neighbors are reference observations, not established serving cells.

SDR processing spans [sdr_assessment.py](../../src/veilbreaker/sdr_assessment.py), [rf_workflow.py](../../src/veilbreaker/rf_workflow.py), [sdr_report.py](../../src/veilbreaker/sdr_report.py), and [bandplan.py](../../src/veilbreaker/bandplan.py). Reports include spectrum, time/frequency waterfall, band context and qualified before/after comparisons. Receiver, range, bin width and gain/power settings must be compatible before comparison. Relative uncalibrated power and energy in a frequency range do not identify a transmitter, demodulate traffic or prove a carrier/cell association. General U.S. band/carrier/direction references are not a current local license or serving-carrier determination.

### Persistence and evidence contracts

The [data-root resolver](../../src/veilbreaker/paths.py) honors `VEILBREAKER_DATA_DIR`, then an existing legacy `~/.veilbreaker` installation, otherwise `%LOCALAPPDATA%\Veilbreaker` on Windows or `$XDG_DATA_HOME/veilbreaker` / `~/.local/share/veilbreaker` on Linux. `AppConfig.data_dir` can select an explicit root. Preserve legacy-path compatibility; do not migrate user data as an incidental refactor.

`VeilbreakerStore` uses SQLite WAL with `runs`, `cases`, `case_events`, `trash_entries`, `meta`, and the `active_runs` view. Runs retain original metrics/report JSON and artifact path; confirmed cases have audited events. Other subsystems own their own JSON sidecars or SQLite stores rather than extending the main schema arbitrarily.

`write_evidence_pack` stores metrics/report JSON, console text, HTML, collector notes, collection metadata and available raw source files under `artifacts/<run_id>`, with ZIP under `reports`. Conditional products include `android-capture.json`, cellular/location reports, location CSV, SDR summaries/report/band CSV and raw sweeps. Final report rewrites incorporate derived capture findings consistently before manifest creation.

[evidence.py](../../src/veilbreaker/evidence.py) writes a schema-versioned SHA-256 file manifest with application/run metadata, and verifies bounded archives without extraction. Verification rejects duplicate/unexpected/path-like entries and manifest mismatches. Legacy archives without a manifest are unverified rather than retroactively trusted. Checksums establish file consistency, **not authenticity, collector identity, or chain-of-custody proof**. Preserve original evidence and receipt-time/source claims; they are not cryptographically attested physical measurements.

[recovery.py](../../src/veilbreaker/recovery.py) maintains atomic, fsynced checkpoints and reconstructs explicitly interrupted evidence only after the producer is no longer active. Recovery does not contact hardware or resume acquisition automatically. [library.py](../../src/veilbreaker/library.py) uses trash tombstones and dependency guards; deleting a GUI item is not permission to destroy original referenced evidence. Restore must validate identity/metadata, not simply resurrect any same-named file.

[report_viewer.py](../../src/veilbreaker/report_viewer.py) uses `QTextBrowser` with a bounded local-directory/ZIP reader, embedded-image support and external-resource restrictions. Opening a report does not verify its evidence ZIP or trigger downloads. HTML remains a portable output, with text/JSON/CSV and ZIP as applicable. This source audit did not find a general Desktop PDF report renderer; Android has dedicated PDF export. Do not claim complete browser HTML support from QTextBrowser.

## 5. Survey model and spatial integrity

[survey.py](../../src/veilbreaker/survey.py) manages journals under `surveys`, unique run IDs, local settings snapshots, the test queue, lifecycle, auditing, locking, summaries and umbrella exports. The queue is **1–20 tests**, executed sequentially; it is not twenty concurrent hardware acquisitions. Manual progression lets an operator move between points. Collection state (running/paused/partial/interrupted/complete) is distinct from user lifecycle (open/completed).

The OS-held survey lock protects journal edits on Windows and POSIX. Atomic JSON replacement prevents partial writes. Resuming skips attempted/completed evidence instead of rerunning it; opening/reopening a survey alone must not acquire data. Templates retain planned test selections/labels, not historical measurements, credentials or settings secrets. Settings snapshots needed for resumption stay local and are excluded from exported visit templates/evidence as designed.

Existing diagnostics can be linked into a survey without recollection. Linked runs preserve source site/scenario and remain original evidence; a survey may not take ownership of and delete shared source runs. Completed surveys require deliberate reopening before mutation. Trash/restore, attached mobile archives and point edits must use shared lifecycle/lock/dependency helpers rather than direct JSON or SQL edits.

[survey_spatial.py](../../src/veilbreaker/survey_spatial.py) owns a separate schema-versioned spatial sidecar and history. Operator map coordinates, normalized floor-plan coordinates and captured GPS are distinct position sources. Manual placement must **never overwrite or become GPS evidence**. Floors have independent IDs/coordinate systems, copied owned image assets, hashes and scale calibration; reopening/export must not depend on the operator's original image path. Current defensive limits include 20 floors and 40 placements; these are implementation bounds, not a user requirement to remain permanent.

Operator environmental observations/photos and calculation attachments have separate schemas and provenance: [survey_observations.py](../../src/veilbreaker/survey_observations.py), [survey_calculations.py](../../src/veilbreaker/survey_calculations.py). A concrete obstruction entered by an operator does not become a sensor-detected object; an engineering calculation does not become measured signal data.

Spatial metrics are extracted read-only by [survey_metrics.py](../../src/veilbreaker/survey_metrics.py), [survey_live_cellular.py](../../src/veilbreaker/survey_live_cellular.py), [mobile_survey_metrics.py](../../src/veilbreaker/mobile_survey_metrics.py), and [mobile_walk_import.py](../../src/veilbreaker/mobile_walk_import.py). Point details/legends/filtering retain run, source, timestamp, cell/RAT and position provenance. Live phone summaries use distinct fresh uncached samples and explicit group context; data from differing cells/subscriptions is not a single coverage measurement. Per-cell filtering is present in current geographic and floor-plan UI even where a checklist remains behind.

Mobile metric-to-fix association is deliberately conservative: only audited reported envelope versions, valid non-mock qualified phone fixes, eligible registered cells, bounded ages and a close monotonic-time relationship are admitted. Unknown or incompatible timestamps withhold mapped metrics. A nearby receiver fix is not the transmitter position. The current shared-receipt version list and timing limits are in `mobile_survey_metrics.py`; extending supported versions requires validating the actual serializer/timestamp convention, not adding a version string merely to make a point appear.

Survey export includes report/summary products, comparison CSV, original evidence bundles and survey-owned attachments/assets with integrity metadata. A broken attachment must surface as unavailable/corrupt, not silently become a valid empty measurement. Repeat-visit comparison requires compatible selections/settings/scenario and unambiguous point labels; missing values remain unknown.

**Measured points come before estimated surfaces.** Complete guarded heat-map interpolation remains unfinished. Future interpolation must explicitly say estimated, enforce source/RAT/band/channel/floor/distance/density compatibility, and retain sample evidence. It must not invent AP, cell, DAS antenna or physical tower identity.

## 6. Maps, data packs, cells, structures, terrain and LOS

### Map transport

[map_ui.py](../../src/veilbreaker/map_ui.py), [map_web.py](../../src/veilbreaker/map_web.py), [map_server.py](../../src/veilbreaker/map_server.py), [map_pack.py](../../src/veilbreaker/map_pack.py) and [map_sources.py](../../src/veilbreaker/map_sources.py) separate display, validated source models, the local server and PMTiles access. The server binds `127.0.0.1` on an allocated port, serves an unguessable capability path, bounds range responses and validates selected file identity. QtWebEngine restricts navigation and resource requests to that owned service and allowed data/blob resources. Preserve cancellation/server shutdown, host/origin/path checks and stable-file checks; do not change this to arbitrary local-file/Internet loading for convenience.

Bundled JS, styles, fonts and sprites have upstream licenses/integrity metadata. A selected PMTiles archive supplies offline geographic context; it is neither terrain elevation nor tower data. The downloaded CONUS overview is a basemap, not proof of detailed street/imagery coverage at every zoom. Geographic overlays distinguish qualified GPS, questionable/unlocated evidence and operator placement, including antimeridian considerations where supported.

### Cell reference versus physical structure

[cell_reference.py](../../src/veilbreaker/cell_reference.py) imports OpenCellID-layout data into a local indexed SQLite reference. [cell_matching.py](../../src/veilbreaker/cell_matching.py) matches registered LTE/NR observations using reported full identity fields and preserves ambiguity/conflicts/missing identity. PCI alone is not a globally unique cell key. Operator/carrier labels are reported/reference context, not proof of a current allocation.

OpenCellID positions are estimated reference locations. FCC ASR records in [fcc_asr.py](../../src/veilbreaker/fcc_asr.py) and [nearby_structures.py](../../src/veilbreaker/nearby_structures.py) describe separately sourced registered physical structures. A nearby registered structure is not automatically the serving cell; ASR omits many small cells/buildings/other unregistered sites. Bearing/distance or a line drawn to an estimated cell does not resolve those uncertainties.

The provided MCC311 country export has user-confirmed OpenCellID origin. It is **not all CONUS cellular infrastructure** and does not cover every U.S. MCC/operator. Preserve source/license/attribution in derived databases, packs, installer manifests and exports. Optional large offline payloads are managed separately from the tracked source.

### Regional packs and saved areas

[regional_packs.py](../../src/veilbreaker/regional_packs.py), [regional_packs_ui.py](../../src/veilbreaker/regional_packs_ui.py) and provider/coverage modules implement staged validated pack installation, metadata/source/date/license/hash/extents, explicit download/import, cancellation and readiness. Terrain uses local GeoTIFF; structures use bounded Point GeoJSON/reference metadata. USGS TNM catalog suggestions and FCC ASR CONUS tiling exist in current source. Earlier guides saying FCC ingestion is entirely future work are stale.

Area coverage, file integrity, suggested source products and sparse terrain sampling answer different questions. An enclosing extent does not demonstrate every point has terrain, a tower match, imagery or a valid radio measurement. Coarse/standard/dense area checks are sparse samples, not exhaustive coverage certification. The full-resolution scan reads every terrain pixel whose centre lies in the area and reports no-data holes not filled by an overlapping pack; it still says nothing about terrain accuracy, structures, imagery or radio coverage.

The latest [field_areas.py](../../src/veilbreaker/field_areas.py) stores named exact bounds/options/readiness snapshots in a separate revisioned `field-areas.sqlite3`. It checks stale revisions and snapshot limits. Missing-storage reads do not create a database. A saved checked timestamp is a dated observation; changes to bounds, options or local data can invalidate it. See [field-areas contract](../field-areas.md).

### Terrain and LOS

[terrain_raster.py](../../src/veilbreaker/terrain_raster.py) reads validated **local** GeoTIFFs with network access disabled in GDAL/PROJ and remote/VSI sources rejected. Require declared CRS, vertical units and compatible datum. Sampling is geodesic, nearest-cell, with bounded path/sample count and stable hashes. Multi-tile selection retains contributing sources, resolves valid overlaps conservatively and leaves gaps/nodata missing; do not interpolate missing terrain to make a complete path.

[terrain_profile.py](../../src/veilbreaker/terrain_profile.py) calculates effective-Earth curvature and optional Fresnel requirements from a sampled profile and **operator-entered** endpoint heights/frequency/refraction assumptions. [path_assessment_ui.py](../../src/veilbreaker/path_assessment_ui.py) presents and exports those assumptions, endpoint/reference uncertainty, pack provenance, file hashes and contributing samples.

The result is geometric **sampled-terrain clearance**, not confirmed optical/radio LOS or a prediction of throughput. Bare-earth data omits buildings, foliage, indoor floors and many obstructions. A no-obstruction result must retain that qualification; a missing profile cannot mean clear. Do not silently use an estimated cell's ground elevation or a registry structure height as a known radio antenna height.

### Imagery and optional online resources

[imagery_provider.py](../../src/veilbreaker/imagery_provider.py) explicitly fetches bounded USGS NAIP imagery from allowlisted HTTPS endpoints. [survey_imagery.py](../../src/veilbreaker/survey_imagery.py) validates projection/bounds/source/date, copies assets into survey ownership and creates portable report context. NAIP is aerial imagery and may not have a specific image date; do not call it a current satellite measurement. Report viewing itself does not contact that provider.

Offline-first is compatible with **explicit optional online actions**. Provider availability, account limits, provenance, licenses, timeouts and cancellation remain visible. Network tests, downloads, online maps and OpenCellID lookups must not be represented as functioning offline.

## 7. Android/mobile and Desktop interoperation

The original companion has evolved into the unified Veilbreaker Mobile source tree while keeping package ID `com.veilbreaker.companion` and USB protocol compatibility. See [unification notes](../android-mobile-unification.md) and [Android manifest](../../android-companion/app/src/main/AndroidManifest.xml). Renaming the package or app data directories would be a migration, not a branding-only change.

Native workspaces include live cellular, Wi-Fi and GPS; capture/diagnostic/evidence views; survey/report flows; walk tests; local tools/references/guides; planning models; and optional online cell/map resources. [MainActivity.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/MainActivity.kt) coordinates the app; focused model/UI/storage classes implement features. Preserve logical model/UI separation and lifecycle cleanup when polishing screens.

| Mobile boundary | Actual behavior and contract |
| --- | --- |
| [CellularSnapshot.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/CellularSnapshot.kt), [LiveCellWorkspace.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/LiveCellWorkspace.kt) | Public Android telephony APIs, selected subscription, registered/neighbor cells, RAT/identity, available LTE/NR and legacy metrics, age/receipt information, trends and change log. Exposure depends on Android, OEM, permissions and modem reporting. |
| [WifiSnapshotActivity.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/WifiSnapshotActivity.kt), [LiveWifiSummary.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/LiveWifiSummary.kt) | Connected-network details and permitted scan results/channel charts. Scan requests can be throttled/rejected and cached data is identified; these are not unrestricted monitor-mode packet captures. |
| [LiveGpsWorkspace.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/LiveGpsWorkspace.kt), [GnssSkyModel.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/GnssSkyModel.kt) | Location age/accuracy/provider plus GNSS satellite-in-view/used/signal/sky information exposed by Android; callbacks registered/unregistered with view lifetime. |
| [MobileSurveyStore.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/MobileSurveyStore.kt), [MobileSurveyTransactions.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/MobileSurveyTransactions.kt) | Owned survey/capture metadata, locked updates, integrity-aware persistence/export; do not rewrite embedded captured facts to fit a display. |
| [WalkTestActivity.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/WalkTestActivity.kt), [WalkSessionStore.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/WalkSessionStore.kt) | Bounded checkpointed walk/drive-style observations, per-sample cellular/Wi-Fi/location outcomes and review; capture time and freshness remain separate from receiver fix time. |
| [PlanningModels.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/PlanningModels.kt), [PlanningDrafts.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/PlanningDrafts.kt) | Wi-Fi AP planning, FWA placement/tuning and topology planning calculations/drafts. Schematic/model results are not a calibrated propagation simulation or verified physical network topology. |
| [OnlineTileRepository.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/OnlineTileRepository.kt) | Optional OpenStreetMap viewport tiles with bounded cache/request lifecycle and provider-aware caching. This is not permission to bulk-download OSM for offline packs. |
| [OpenCellLookup.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/OpenCellLookup.kt), [OpenCellApiKeyVault.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/OpenCellApiKeyVault.kt) | Explicit full-identity lookup, estimated candidate labels/retrieval time, Android Keystore-backed encrypted device-local API key. Never commit, export or reproduce the user's key. |
| [UsbHardwareWorkspace.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/UsbHardwareWorkspace.kt) | Read-only USB descriptor inventory, including a HackRF-family candidate label. Does not request/open/control the peripheral or capture SDR data. |

The wish to expose everything a modem decodes is a product aspiration constrained by public APIs; the current app does **not** provide raw proprietary baseband/diagnostic access, arbitrary band locking, hidden modem control or guaranteed complete carrier-aggregation inventory. Faster UI updates cannot force Android to produce fresher cell/Wi-Fi data. Preserve timestamps and the distinction between new readings and repeated cached values.

### USB collection protocol

Desktop [android_usb.py](../../src/veilbreaker/android_usb.py) discovers explicitly USB-connected authorized ADB devices, forwards an allocated local port to phone `127.0.0.1:8765`, and performs phone-approved pairing. [LoopbackEndpoint.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/LoopbackEndpoint.kt), [UsbPairing.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/UsbPairing.kt), [UsbConnection.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/UsbConnection.kt), and [UsbSession.kt](../../android-companion/app/src/main/java/com/veilbreaker/companion/UsbSession.kt) bound requests, approval lifetime and foreground sessions. There is **no Wi-Fi listener** in this approved workflow.

Each capture is 5–300 seconds, with start/sample/status/stop and terminal partial/cancelled/failed states; disconnect retains usable partial evidence and removes forwarding. An explicitly approved reusable survey connection can run sequential bounded sessions; it does not authorize indefinite background collection. The current implementation samples via the USB session loop on a different cadence from the native live monitors. Keep the selected device, input capabilities and phone arming/approval visible.

Desktop imports are strict bounded, versioned JSON readers. [mobile_survey_import.py](../../src/veilbreaker/mobile_survey_import.py), [mobile_survey_library.py](../../src/veilbreaker/mobile_survey_library.py) and [mobile_walk_import.py](../../src/veilbreaker/mobile_walk_import.py) retain verified owned receipts and prevent stale selection/replacement races using hashes and identifiers. Current source uses generated Android package version in new captures; an already-built 0.8.39 APK historically emitted `0.8.30-dev`. This compatibility exception is explicitly documented in `mobile_survey_metrics.py`, not proof that any arbitrary 0.8.30 receipt is authentic.

## 8. Hardware qualification: demonstrated versus available code

Historical records are below; no hardware was operated for this documentation assignment. The connected-device state, installed firmware/app versions and present physical environment were not revalidated.

| Integration | Evidence available | Limits/open qualification |
| --- | --- | --- |
| Windows host/network/Wi-Fi | Sep30 native passive collection returned 32 host/link/Wi-Fi metrics; documented frozen CLI/GUI/installer checks | Other locales/adapters/clean consumer machines remain separate qualification; passive link presence is not WAN service health |
| HackRF receive-only | Sep30 physical 2400–2500MHz sweep: 1MHz bins, three sweeps, LNA16/VGA20, amplifier and antenna power off; 300 recorded samples. Tool/board naming caveats retained | Not calibrated RF, full-band, busy-device, long-duration, all firmware/OS combinations, transmit or firmware qualification. Later comparison reused saved captures; one later discovery found no board |
| Android USB phone | User-confirmed completed diagnostic after the Windows deferred-cleanup fix, plus native pairing-cycle regression checks | Not a universal Samsung/Android/OEM qualification; SIM1 was the user's requested validation subscription. Disconnect/long field/OS-version matrix still matters |
| Serial cellular | Sierra/Semtech, Quectel and generic 3GPP parsers/commands plus JSON adapter exist | No independently verified physical modem model/firmware qualification in available repository records; listed driver is not certified hardware |
| Starlink | Structured/generic command collection, parsing and reasoning implemented | Physical terminal/model/firmware/network qualification not established by available records |
| GPS/GNSS | GPSD desktop adapter; Android location and satellite APIs implemented | No particular USB GNSS receiver/antenna or clear-sky satellite accuracy campaign qualified here; earlier requested satellite check was skipped |
| Mobile USB hub/SDR/LAN peripherals | Descriptor visibility implemented | No direct SDR engine/peripheral driver just because a descriptor is visible; Android network APIs may reflect the active LAN interface but do not establish USB device control |
| Wilson scanner | User stated ownership and future availability | Exact model/interface/protocol unavailable; no implemented qualified adapter can be claimed |
| Linux | Later documented Ubuntu source/frozen/map/installer CI checks | CI software rendering is not physical Linux HackRF/modem/GNSS qualification, Wayland coverage or all-distribution support |

Sources: [historical verification](../history/VERIFICATION.md), [0.35.0rc2 connection crash/fix](../history/release-0.35.0rc2.md), [approved USB design](../superpowers/specs/2026-10-13-android-usb-input-design.md). The early sections of VERIFICATION predate later Linux CI qualification; read its dated later entries rather than repeating the initial pending status. Fresh software test results belong in [VALIDATION_AND_BUILD](VALIDATION_AND_BUILD.md).

## 9. Debt and unresolved engineering limits

* Large orchestration files remain shared hotspots: baseline `core.py` about 5,455 lines, `gui.py` 1,911, `regional_packs_ui.py` 1,029, `survey_ui.py` 852, `survey_spatial_ui.py` 553 and Android `MainActivity.kt` 667. These sizes are observed debt, not justification for a broad rewrite while shipping unrelated work.
* State spans the main SQLite database, revisioned area storage, JSON journals, sidecars, owned assets and ZIP receipts. Existing locks, atomic writers, dependency checks and validation must be used consistently; there is no single cross-filesystem transaction that makes arbitrary direct edits safe.
* Baseline serial AT collection can feed a partial timed-out response to a driver parser without an explicit timeout/completeness note. Claude's proposed branch adds a note saying fields remain unknown, but still retains the partial response in the parse map; the message and actual acceptance rule need review. This is not a newly demonstrated branch regression, because baseline already parses partial responses.
* Baseline `write_evidence_pack` silently ignores some raw-sweep copy failures. Claude proposes surfacing notes; audit collection/evidence completeness and manifest expectations together before merging that change.
* There is a visible mojibake string in baseline `android_usb.py`'s invalid-duration error. Text/encoding repairs should preserve authoritative documents and data rather than bulk-rewriting files without inspection.
* Historical roadmap/checklist/status prose is not fully synchronized. The checklist was already user-modified at audit start and must not be overwritten. A source implementation, test fixture, CI result and field validation are separate completion dimensions.
* GUI narrow-window/scaling coverage, full interactive phone/device lifecycle checks, clean-machine installers, production signing/update policy and field accuracy remain release work. Do not turn absence of a detected device into a successful qualification badge.
* Geographic maps, bare-earth profiles, aerial imagery, estimated cells and registered structures have independent dates/coverage/uncertainty. Joining them visually does not establish a physical radio path or calibrated heat map.
* Full resource/versioned equipment libraries, comprehensive propagation models, guarded interpolated heat maps, richer operator explanations/correlations and some planned tools remain incremental work. Consult FEATURE_MATRIX rather than assuming the original lists of 50 tools/references are fully implemented.

## 10. Recommended ownership for parallel agents

This is a coordination recommendation, not a new product requirement. Assign one owner to a subsystem at a time, agree exact files before edits, and integration-test at boundaries. Root instructions and user-owned work take precedence.

| Independent work lane | Good owned scope | Coordinate before touching |
| --- | --- | --- |
| Offline tools/reference content | One focused calculator/model plus sources, unit tests, diagrams/reference article | `tool_registry.py`, `toolbox_ui.py`, shared categories, persistence/export schema |
| Pure reasoning tests/audit | Reproducible fixtures and documented failure cases for one domain; no hardware needed | `core.py`, normalizer keys, scoring thresholds, phone assessment contracts |
| Terrain/provider validation | Pack/source/license validation, incomplete/nodata/overlap fixtures, documentation | Shared regional-pack UI, field-area snapshots, map readiness/schema |
| Mobile-focused polish | One native workspace and its pure view model, preserving capture serialization | MainActivity, app version, shared styles/navigation, USB and capture models |
| Packaging/qualification | Reproducible builds, artifact checks and isolated installer matrix | Release versions, installed-user app/data, optional large dataset manifests |
| Documentation reconciliation | Source-linked completed/pending/physically-qualified distinctions | User-modified checklist, approved specifications, permissions/product direction |

High-conflict files are `core.py`, `gui.py`, `survey.py`, `survey_ui.py`, `survey_spatial_ui.py`, `regional_packs_ui.py`, `toolbox_ui.py`, the tool registry, version/build definitions, Android `MainActivity.kt`, and shared capture/survey formats. Do not have both agents independently edit these or run package/install processes concurrently. Claude's unmerged branch already touches several of them; reconcile its branch before assigning overlapping product work.

### Invariants another agent must preserve

1. Evolve existing working Desktop/CLI/Mobile capabilities; do not independently redefine the product or replace the stack.
2. Keep measured, operator-entered, reference, calculated, inferred and estimated information distinct in storage, reports and UI.
3. Preserve original evidence, source/freshness/identity context, missing-versus-zero semantics, partial outcomes and truthful quality limitations.
4. Keep manual/floor placement separate from GPS; keep floors separate; retain owned portable assets and original run links.
5. Keep the phone USB workflow explicitly selected, authorized, phone-approved, bounded and foreground; no independent Wi-Fi listener or hidden background expansion.
6. Do not infer a serving tower from a nearby structure/PCI/reference point, or RF transmitter identity from a power plot.
7. Keep heuristic reasoning explainable; do not present scores as probabilities or declare physical LOS from sampled bare-earth clearance.
8. Keep essential tools/references and preserved reports usable offline; make optional online requests explicit and retain attribution/provenance.
9. Keep public API/OEM/hardware limitations visible, and distinguish source tests from actual physical validation.
10. Preserve compatibility and lifecycle/locking/verification contracts; schema and semantics changes require coordinated migration/review rather than independent agent decisions.

Further authority/permissions and active-work details are maintained in the root handoff documents, not inferred from this architecture recommendation.

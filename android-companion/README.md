# Veilbreaker Mobile 1.0.0

Android 10/API 29 or newer. Public LTE/NR and, when reported, GSM/WCDMA/TD-SCDMA/CDMA cell snapshots and bounded foreground USB sessions, with explicit SIM selection and user permissions. Optional phone location capture; no raw modem feed. Desktop analysis currently accepts only LTE/NR serving cells; legacy cells remain reference evidence.

The unified app retains the companion's application ID and USB capture
contract, and includes a standalone read-only Wi-Fi view based on capabilities in
the recovered Veilbreaker Mobile project. The Wi-Fi view reads connected-network
details and cached nearby observations when Android exposes them; it does not
start a scan, export Wi-Fi data, or send Wi-Fi observations to Desktop. Stop a
USB session before opening it. See [the consolidation plan](../docs/android-mobile-unification.md)
for remaining migration and reporting work.

Home, Analyze, Survey, Tools and Projects stay inside the same foreground
workspace. Tools offers 47 searchable offline engineering calculators, two
additional two-way converters, 59 reference entries and 10 field guides.
The nine calculators added in 0.8.40-dev use the same formulas as Veilbreaker
Desktop: great-circle distance and initial bearing, DMS to decimal degrees,
antenna downtilt, receiver sensitivity, antenna effective aperture, radar
radome thickness and spacing, and FMCW range resolution.
Calculator input drafts are retained while switching tools or filtering during
the current app session; they are not saved as measurement evidence and do not
survive an app restart.
Calculated worksheets can be copied with inputs, results and limitations.
Selected calculators include schematic diagrams and a calculated input/output
worksheet. Reference entries provide illustrated channel examples and quick
tables where applicable; guides have workflow figures and decision-cue tables.
Every reference and guide also includes additional topic-specific field context,
examples or worksheets, limitations, and source attribution. Reference search
includes this expanded offline content.
All illustrations and tabulated examples are offline reference material, not
captured or calibrated measurements.
The Planning tab includes an idealized Wi-Fi AP count and geometry schematic, a
candidate FWA bearing and free-space path estimate with a manual trial comparison,
and an interactive operator-drawn network topology. These are
initial planning aids, not a site-specific coverage prediction, measured line of
sight, or network discovery. Wi-Fi and FWA planning inputs can be explicitly
saved and loaded on the phone. The interactive topology supports one explicitly
saved operator sketch, with confirmation before replacing or deleting the draft;
tuning comparisons remain session-only. Entered and calculated values are not
saved as measurement evidence.
FWA comparisons can include explicitly selected past cellular observations and
show original values and provenance; incompatible known cell contexts suppress
cellular deltas.

Tools also offers an optional, user-initiated OpenCellID lookup. Enter an
OpenCellID account key and a cell's radio, MCC, MNC, LAC/TAC and cell ID. A user
can explicitly select a complete registered identity from the last saved capture
to fill the form; selection does not perform a lookup. The
app sends those identifiers and the key over HTTPS only when Look up is pressed.
The provider receives the network IP address. You can explicitly save a key on
the phone using Android Keystore-backed encryption or use it for one lookup;
no GPS coordinates or measurements are sent. OpenCellID results are community-derived
cell-position estimates, not verified tower or serving-antenna locations; missing
results do not imply an absence of service. OpenCellID account terms, request
limits, and CC BY-SA 4.0 attribution apply. No credential is bundled.
Test and private networks (MCC 001, MCC 999 and the CBRS shared HNI 315-010)
are named in the cell views, and the app sends no lookup for them, because
public databases do not list them. Desktop applies the same rules.
After a successful lookup, the operator can explicitly send the candidate
coordinates to FWA planning after confirming replacement of the candidate-site
fields. Explicitly saved FWA inputs retain the candidate's source, identity,
retrieval time and reported sample/range metadata; editing either candidate
coordinate removes that attribution. Older drafts have no retained source.

The Cellular workspace offers capture readiness, a direct capture action and a
shortcut to review the latest saved capture. The live monitor also offers a
separate snapshot action; taking a snapshot stops the transient live monitor.
While visible, the live cellular monitor requests an update every five seconds;
Android may rate-limit requests or return cached data. The Overview Wi-Fi card checks
current system connection information every three seconds without starting a
Wi-Fi scan; its sample age is not exposed. The Live GPS control starts an
explicit foreground-only GPS and GNSS satellite view, stops when hidden, and
does not save its readings as evidence.
Expandable offline explanations for RSRP, RSRQ and SINR include field-use notes,
limitations and source information.
Capturing replaces the latest phone
capture, so export earlier evidence when needed. Overview offers a direct input-configuration
shortcut; SIM selection follows the subscription identity when the list changes. The optional network test sends one bounded HTTPS request to the
operator's chosen URL over an explicitly selected Android network; a short
download is an estimate, not a sustained capacity test. Upload, jitter and
packet loss are not measured. The app can group up to 20 explicitly added
captures into a phone-only survey and export that survey as JSON; a new capture
can also be collected and added directly from an open survey, with cancellation
and partial results clearly indicated. Desktop can attach an exported mobile
survey to an open Desktop survey while retaining the original source and point
provenance. Migration from the older Mobile application is not yet supported.
Survey → Walk / drive test records a separate foreground walk journal with up to
1,000 samples and a 30-minute session limit. The phone screen stays awake while
recording; leaving the screen stops the walk and saves an interrupted checkpoint.
Cellular responses, GPS fixes, and Wi-Fi scan results have separate timestamps or
ages; sharing a sample does not prove that the readings were taken at the same
position. Optional scan requests are rate-limited and Android may reject or
throttle them; the results read may still be cached. Review provides a sample
selector and a coordinate-only plot of distinct, recent, non-mock fixes, not a heat map.
Sessions are stored locally and may be exported as JSON, finalized after an
interruption, or deleted after confirmation. In Desktop, an open survey can attach
the exported walk JSON as a separate, hash-verified source; the map shows recorded
locations without assigning radio readings to them. It cannot yet be attached to
a Mobile survey, and no interpolated coverage surface is implied.
The offline 2.4 GHz channel explorer lets operators adjust two nominal 20 MHz
channels in Tools and in the channel-overlap reference. Its diagram illustrates
channel intervals; it does not measure interference or determine authorization.
Reports can export the most recent phone capture as PDF or JSON. A survey's
dashboard presents its saved points together and can export an HTML report;
export the survey JSON separately to preserve the original captures.
Survey JSON and HTML exports retain a private, integrity-checked snapshot while
the system document picker is open. After a screen recreation, Veilbreaker can
finish the selected export or offer retry/discard; an interrupted destination
write may be incomplete, so check the file before retrying. The original survey
is unchanged. Abandoned private snapshots are bounded and are cleaned up when
a later export is prepared after seven days.
The same snapshot and retry protection applies to JSON and PDF exports of the
latest or an archived capture. A pending export shows its captured ID when available.
Survey dashboards reopen after screen recreation using the saved survey; an
already prepared export keeps its original snapshot.
For capture JSON/PDF, a small private recovery record can offer the staged export
again after a cold restart. It does not store the chosen destination. If the app
was interrupted while writing, check the destination before retrying.
Reports also provides a separate explicit archive of up to 20 phone-capture copies.
Archived copies can be reviewed in-app, exported as PDF or JSON, and deleted after
confirmation without changing the latest capture or survey copies. The archive is
app-private local storage, not a backup; export important evidence separately.
An open survey can add an archived capture as a separate point. Attachment checks
the archive and survey again together and respects the survey's duplicate and
20-point limits; it does not replace the latest phone capture.
An open survey can also remove an individual point after confirmation. Removal
deletes the survey's copy and its observation; that copy may be the only one if
the capture was not archived or exported. Independent copies are unchanged.

The cellular view shows gauges for captured serving-cell measurements and a
trend only when there are multiple distinct modem-receipt timestamps for the same
identified cell; timestamps do not guarantee fresh physical measurements. Wi-Fi cards show current connection information and nearby cached results,
including sample age when available. A per-band chart groups up to 500 cached
observations by their reported primary frequency; it does not trigger a scan or
infer channel width or utilization. The GPS view can show an explicitly started
foreground fix and locations from the last saved capture. It can overlay points on
a user-supplied, north-up Plate Carrée image with operator-entered WGS84 bounds;
an explicitly enabled OpenStreetMap street basemap is also available when online.
Tile requests disclose the approximate map area to the map provider; this is not
a downloadable offline map. The image workflow does not validate its bounds or
support Web Mercator images. Images with rotated or mirrored EXIF orientation are rejected. The
image and display do not modify recorded evidence. USB sessions must be stopped
before opening the GPS or Wi-Fi views.

[Setup and USB workflow](../docs/android-companion-install.md).

USB collection requires current platform-tools, an authorized USB debugging connection, explicit on-phone connection approval using a matching six-digit code (no token entry). The endpoint binds only to 127.0.0.1. Sessions last 5–300 seconds with requests at least five seconds apart. Foreground exit, stop, timeout and permission/SIM loss end collection. Completed observations remain locally exportable; cached sample ages are retained.

Build using JDK 17, Android SDK 35 and Gradle 8.9: `gradle testDebugUnitTest assembleDebug`. AGP 8.7.3/Kotlin 2.0.21 are pinned. The Android companion workflow builds the debug APK and validates both snapshot and session fixtures with Desktop's importer. No Gradle wrapper or stable release signing yet.

Physical Samsung qualification for this build, detailed legacy-radio fields and production signing remain future work. A passing build does not establish device compatibility. A different Android signing key can prevent an in-place upgrade; export saved captures before uninstalling an older app.

Readable previews now include connected/registered cells, neighbors and all observed band labels, with channel-derived candidates kept separate. See [cellular visibility release notes](../docs/history/release-0.39.0rc1.md).

Diagnose provides a selected-SIM public connection snapshot and a read-only network
interface inventory. A USB peripheral view lists Android-reported descriptors and
identifies a possible HackRF by USB ID; detection does not mean SDR capture is
supported. No USB peripheral is opened or controlled. Ethernet is visible only
when Android supports the adapter and exposes a network.

Reports can browse the latest captured serving and neighboring cells, filtered by
role or search, with timestamps, modem-reported and derived bands distinguished.
The inventory summarizes the visible role groups; unregistered reports are
possible neighbors rather than confirmed neighbor identities. It offers the same offline
cellular measurement explanations as the live monitor.
Its signal fields are shown separately and stack at narrow widths or large font sizes.
Wi-Fi inspection filters and sorts previously cached results without starting a
new scan; the frequency chart is not affected by the list filters. Recognized
advertised security modes have a readable label alongside the raw capabilities;
unrecognized or incomplete data is marked unknown, not treated as open. These
labels are not a security assessment or verification of the active connection.

Diagnose → Cellular includes an explicitly started, foreground-only live monitor.
Android may return cached samples; each response shows its modem age at receipt.
The monitor also shows time since the response and clears transient details when
monitoring stops; this elapsed time is not a new modem measurement.
The view stops after five minutes, when leaving the screen, on SIM changes, or
when other collection begins. It never saves evidence. Survey point review shows
recorded metrics and location provenance individually without averaging them.
A capture requested with location but without a usable fix is marked partial.

Within the live cellular monitor, **Start cell change log** begins a separate,
optional in-memory timeline for the selected SIM. It retains at most 50 changes
between complete, recent Android-reported LTE/NR identities; ambiguous, stale,
cached, incomplete and out-of-order responses break or pause comparison. The
display identifies response receipt time and whether Android reported a primary
role. A reported identity change does not establish a physical tower change, an
exact transition time or the cause. Stopping the monitor clears the timeline.

The foreground GPS view includes a north-up GNSS sky plot using reported
satellite azimuth and elevation. Filled and outlined markers distinguish
satellites used and not used in the last fix. The plot is hidden when status is
stale or usable angles are unavailable. It adds no location permission, does
not infer receiver accuracy from satellite signal levels, and does not save
readings.

The live cellular monitor includes a short foreground-only trend for distinct,
recent samples of one fully identified LTE/NR serving cell. It clears on ambiguity,
cell changes, gaps or stop; it is not saved. The live monitor also shows compact
numeric signal cards when one serving cell is unambiguous, with unavailable metrics
and sample age explicitly labeled. Cached Wi-Fi cards show Android-reported
channel width and advertised security capabilities when available, not a security
audit. Mobile survey points support separately labeled operator observations.
Standalone cellular and GPS captures wait up to 30 seconds for a requested GPS fix;
cell response and location times are distinct, and missing location is partial.

The survey screen keeps primary point actions visible, with completion, export,
and deletion under More survey actions. GPS map controls are grouped around the
map; operator-supplied image settings are available on demand.

A PNG with no EXIF orientation metadata can be used when the operator supplies
a north-up image; declared rotated, mirrored or undefined orientations remain
unsupported. The app does not verify image orientation or geographic bounds.

## Release signing

Release builds are signed with a key kept outside the repository, on the build
PC, in `%USERPROFILE%\.veilbreaker-signing\` (`~/.veilbreaker-signing/` elsewhere).
Beside the key, `signing.properties` holds four entries: `storeFile` (a path,
relative to that folder or absolute; use forward slashes), `storePassword`,
`keyAlias` and `keyPassword`. Set `VEILBREAKER_SIGNING_PROPERTIES` to use a
properties file somewhere else. A file missing any entry stops the build and
names what is missing. Without a file, `gradle assembleRelease` gives an
unsigned `app-release-unsigned.apk`, as in CI.

Back up the `.veilbreaker-signing` folder offline. Android installs an update
only when it is signed with the same key, so losing the key means no later
version can install over 1.0.0; the app would have to be uninstalled, which
deletes its data. Neither the key nor the properties file is ever committed
(`.gitignore` covers `*.p12`, `*.jks`, `*.keystore` and `signing.properties`).

A development or debug build is signed with a different key, so it cannot
install over 1.0.0, nor 1.0.0 over it. See "Upgrading to Mobile 1.0.0" in
[the consolidation plan](../docs/android-mobile-unification.md).

## About and licences

Tap the Veilbreaker name in the header, or use **About and licences** at the end
of the Tools page, for the version, copyright and third-party notices.
Copyright © 2026 Jesse C. Floyd. All rights reserved. Veilbreaker Mobile is
proprietary software, licensed on the same terms as Veilbreaker Desktop. The APK
contains the Kotlin standard library (Apache License 2.0); the online street map
shows © OpenStreetMap contributors (ODbL), and OpenCellID results are CC BY-SA 4.0.

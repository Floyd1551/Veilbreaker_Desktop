"""Field procedures: method, checklists and glossary.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'Field procedures'

ARTICLES = (
    Article('evidence-first-field-method', 'Evidence-first field method', GROUP, '2026-12-21', '''<h2>Evidence-first field method</h2>
<p><b>Reviewed 2026-12-21.</b> Capture what is happening before changing anything, change one variable at a time, and keep the record verifiable.</p>
<h3>The method</h3>
<ol><li><b>Baseline first.</b> Before touching equipment, run a diagnostic and save it. The first state is lost once you move an antenna or reboot a device.</li>
<li><b>Change one variable.</b> Move, re-aim, swap or reconfigure one thing, then measure again. If two things change together you cannot tell which one mattered.</li>
<li><b>Repeat.</b> Radio and network measurements vary from moment to moment. Repeat each condition, ideally three or more times, at the same position and orientation before calling a difference real.</li>
<li><b>Record the conditions.</b> Site, point, antenna height and orientation, receiver settings, equipment, time (UTC) and anything unusual. A measurement without its conditions cannot be compared later.</li>
<li><b>Label the kind of value.</b> <i>Measured</i> (observed by an instrument), <i>calculated</i> (arithmetic from inputs), <i>estimated</i> (a model with assumptions) and <i>inferred</i> (a conclusion from evidence). Do not present an inference as a measurement.</li>
<li><b>Keep negative and missing results.</b> A failed or empty test is evidence. Missing means not observed, never zero.</li></ol>
<h3>In Veilbreaker</h3>
<ul><li>Investigate: <b>Run diagnostic</b> saves every run to history and builds an evidence pack; <b>Save evidence ZIP…</b> copies it where you choose. <a href="veilbreaker://result/Collection">Collection</a> shows which collectors were requested, their outcome and missing measurements.</li>
<li><a href="veilbreaker://workspace/Evidence">Evidence</a>: search saved runs by site, note, run ID, scenario or UTC date; <b>Open selected run</b>, <b>View report</b>. Under <b>More run actions</b>: <b>Export selected evidence…</b>, <b>Compare to previous</b> (the preceding saved run at the same site and scenario), <b>Add to survey…</b>.</li>
<li>Under <b>Evidence utilities</b>: <b>Verify evidence ZIP…</b>, <b>Recover interrupted captures</b>, <b>Trash / restore</b> and <b>Confirmed cases…</b>.</li>
<li>CLI: <code>veilbreaker run --active --note "antenna raised 1 m"</code> records a note with the run; <code>veilbreaker compare &lt;before&gt; &lt;after&gt;</code> compares two saved runs without treating missing values as zero; <code>veilbreaker verify &lt;bundle&gt;</code> checks an evidence ZIP; <code>veilbreaker history</code> and <code>veilbreaker baseline</code> list runs and baseline metrics; <code>veilbreaker case add --run &lt;run_id&gt; --cause "…"</code> records a confirmed cause.</li></ul>
<h3>What the evidence ZIP proves</h3>
<p>Each pack contains the report, metrics, collector notes and an <code>evidence-manifest.json</code> listing the size and SHA-256 hash of every file. Verification shows whether files have changed since the manifest was written. It does not authenticate who made the bundle or prove the measurements were correct.</p>
<p><b>Limitations:</b> Repetition reduces but does not remove chance differences; conditions outside your control (load, weather, other users) can still change between runs. A comparison delta describes change, not improvement. Integrity hashes detect alteration only.</p>
<p><b>Sources:</b> <a href="https://www.itl.nist.gov/div898/handbook/">NIST/SEMATECH e-Handbook of Statistical Methods</a>; <a href="https://doi.org/10.6028/NIST.FIPS.180-4">NIST FIPS 180-4, Secure Hash Standard (SHA-256)</a>.</p>''',
            related_tools=(),
            keywords=('evidence', 'method', 'baseline', 'one variable', 'repeat', 'compare', 'evidence ZIP', 'SHA-256', 'manifest', 'verify', 'case', 'notes')),
    Article('site-survey-checklist', 'Site survey checklist', GROUP, '2026-12-21', '''<h2>Site survey checklist</h2>
<p><b>Reviewed 2026-12-21.</b> A repeatable survey using the Veilbreaker <a href="veilbreaker://workspace/Surveys">Surveys</a> workspace: Prepare → Check → Capture → Review.</p>
<h3>Before leaving</h3>
<ul><li>Set targets and hardware in <a href="veilbreaker://workspace/Configuration">Configuration</a> (Network, Cellular, Starlink, HackRF) and save.</li>
<li><a href="veilbreaker://configuration/Readiness">Configuration › Readiness</a>: <b>Check readiness</b>. "Available" does not mean connected.</li>
<li><a href="veilbreaker://configuration/Offline%20data">Configuration › Offline data</a>: prepare <b>Regional terrain and structure packs…</b> for the area.</li>
<li>Charge batteries and estimate runtime with the <a href="veilbreaker://tool/battery_runtime">battery runtime</a> tool. Pack antennas, cables, adapters, tape measure and a compass.</li></ul>
<h3>Plan the survey</h3>
<ol><li>On Investigate, choose site, scenario and collectors; the survey uses them.</li>
<li>Surveys › <b>New survey</b>: name it, enter a point label, set <b>Copies</b> for repeats and press <b>Add selected tests</b> (up to 20 tests).</li>
<li>Keep <b>Pause between tests (manual progression)</b> on to move between points; reuse plans with <b>Save queue as template…</b> / <b>Load template…</b>.</li>
<li><b>Save survey</b>. Use the same point labels on later visits: baseline comparison matches points by exact label.</li></ol>
<h3>At each point</h3>
<ol><li>Stand at the point and fix antenna height and orientation.</li>
<li><b>Check next point readiness</b>.</li>
<li><b>Capture next point and pause</b> (or <b>Capture next point with phone…</b> to add phone cellular and location inputs).</li>
<li>Record what you see in <b>Operator observations…</b> (<b>Add observation</b>, <b>Attach photo…</b>), and add <b>Selected point notes</b> then <b>Save selected point notes</b>.</li>
<li>Place indoor points with <b>Place points / floor plans…</b>; manually placed points are operator positions, not GPS fixes.</li>
<li><b>Review latest attempted point</b> before moving on; repeat if the result looks inconsistent.</li></ol>
<h3>Before leaving site</h3>
<ul><li>Check every planned point has run; failed and unrun points stay identified.</li>
<li><b>Survey map</b> and <b>View survey report / save HTML…</b>.</li>
<li><b>Compare this visit with a baseline…</b> and <b>Trends across visits…</b> for repeat sites.</li>
<li><b>Export survey and all available evidence…</b>, then <b>Complete survey</b>.</li></ul>
<p>CLI equivalents: <code>veilbreaker survey --plan &lt;plan.json&gt; --name &lt;name&gt;</code>, <code>--resume</code>, <code>--export</code>, <code>--trend</code>, <code>--list</code>. See also the <a href="veilbreaker://reference/evidence-first-field-method">Evidence-first field method</a>.</p>
<p><b>Limitations:</b> A survey describes the conditions at the time and positions measured. Different equipment, antenna placement or settings between visits reduce comparability. Interpolated heat maps estimate between measured points; they are not measurements. Survey only where you have permission.</p>
<p><b>Sources:</b> <a href="https://developer.android.com/reference/android/net/wifi/WifiInfo">Android Wi-Fi connection information</a>; <a href="https://developer.android.com/reference/android/telephony/CellSignalStrengthLte">Android LTE measurement API</a>; <a href="https://gpsd.gitlab.io/gpsd/gpsd_json.html">gpsd JSON protocol (fix and DOP fields)</a>.</p>''',
            related_tools=('battery_runtime', 'fresnel', 'link_budget'),
            keywords=('survey', 'site survey', 'checklist', 'points', 'visit', 'baseline', 'observations', 'photos', 'floor plan', 'export', 'report')),
    Article('glossary-of-units-and-abbreviations', 'Glossary of units and abbreviations', GROUP, '2026-12-21', '''<h2>Glossary of units and abbreviations</h2>
<p><b>Reviewed 2026-12-21.</b> Terms used across Veilbreaker. Keep units with every number.</p>
<h3>RF and radio</h3>
<table border="1" cellpadding="6"><tr><th>Term</th><th>Meaning</th></tr>
<tr><td>dB</td><td>Ratio on a log scale: 10 log10(P2/P1). +3 dB ≈ double power, +10 dB = ten times.</td></tr>
<tr><td>dBm</td><td>Power relative to 1 mW. 0 dBm = 1 mW; 30 dBm = 1 W. See <a href="veilbreaker://tool/power_dbm">dBm conversion</a>.</td></tr>
<tr><td>dBi / dBd</td><td>Antenna gain relative to an isotropic radiator / a half-wave dipole. 0 dBd ≈ 2.15 dBi.</td></tr>
<tr><td>EIRP</td><td>Effective isotropic radiated power: transmitter power − feed loss + antenna gain (dBi) in a given direction. ERP uses a dipole reference (ERP ≈ EIRP − 2.15 dB). See <a href="veilbreaker://tool/eirp">EIRP</a>.</td></tr>
<tr><td>FSPL</td><td>Free-space path loss: idealized loss between isotropic antennas with no obstruction.</td></tr>
<tr><td>Fresnel zone</td><td>Ellipsoid around the direct path that should be kept clear for line-of-sight links.</td></tr>
<tr><td>RSSI</td><td>Received signal strength indication; its bandwidth and meaning depend on technology and device.</td></tr>
<tr><td>RSRP / RSRQ</td><td>LTE reference-signal received power / quality; NR uses SS-RSRP / SS-RSRQ.</td></tr>
<tr><td>SINR / SNR</td><td>Signal to interference plus noise / signal to noise, in dB.</td></tr>
<tr><td>Noise figure (NF)</td><td>How much a device degrades signal-to-noise ratio, in dB.</td></tr>
<tr><td>VSWR / return loss</td><td>Two expressions of impedance mismatch at a port.</td></tr>
<tr><td>PCI</td><td>Physical cell identity: LTE 0–503, NR 0–1007. Reused; not globally unique.</td></tr>
<tr><td>EARFCN / NR-ARFCN</td><td>Channel numbers for LTE / NR frequencies.</td></tr>
<tr><td>SSID / BSSID</td><td>Wi-Fi network name / the MAC address identifying one access-point radio interface.</td></tr>
<tr><td>SDR, LNA, VGA</td><td>Software-defined radio; low-noise amplifier; variable-gain amplifier (HackRF gain stages).</td></tr>
<tr><td>DAS</td><td>Distributed antenna system.</td></tr></table>
<h3>Networking</h3>
<table border="1" cellpadding="6"><tr><th>Term</th><th>Meaning</th></tr>
<tr><td>MTU</td><td>Largest IP packet a link carries (bytes). Path MTU is the smallest along a route.</td></tr>
<tr><td>MSS</td><td>Largest TCP payload per segment; MTU minus IP and TCP headers. See <a href="veilbreaker://tool/mtu_mss">MTU / TCP MSS</a>.</td></tr>
<tr><td>RTT</td><td>Round-trip time.</td></tr>
<tr><td>Jitter / PDV</td><td>Packet delay variation; several definitions exist.</td></tr>
<tr><td>BDP</td><td>Bandwidth-delay product: data in flight needed to fill a path.</td></tr>
<tr><td>CIDR</td><td>Prefix notation such as 192.0.2.0/24.</td></tr>
<tr><td>DHCP / DNS / NTP</td><td>Address assignment / name resolution / time synchronization.</td></tr>
<tr><td>APN</td><td>Access point name: selects a cellular data network.</td></tr>
<tr><td>FWA</td><td>Fixed wireless access.</td></tr></table>
<h3>Location and power</h3>
<table border="1" cellpadding="6"><tr><th>Term</th><th>Meaning</th></tr>
<tr><td>GNSS</td><td>Global navigation satellite systems (GPS, Galileo, GLONASS, BeiDou).</td></tr>
<tr><td>HDOP</td><td>Horizontal dilution of precision: a unitless factor for how satellite geometry magnifies range error into horizontal position error. Lower is better. It is not an accuracy in metres.</td></tr>
<tr><td>UTC</td><td>Coordinated Universal Time; Veilbreaker timestamps use it.</td></tr>
<tr><td>Wh / Ah</td><td>Energy (watt-hours) / charge (amp-hours); Wh = Ah × V.</td></tr>
<tr><td>PoE, PSE, PD</td><td>Power over Ethernet; power sourcing equipment; powered device.</td></tr>
<tr><td>APC / UPC</td><td>Angled / ultra physical contact fiber connector polish.</td></tr></table>
<p><b>Limitations:</b> Short definitions only; measurement definitions differ between technologies, standards versions and devices. See <a href="veilbreaker://reference/rf-power-and-decibels">RF power and decibels</a> and <a href="veilbreaker://reference/wireless-measurements-rssi-rsrp-rsrq-and-sinr">Wireless measurements</a> for detail.</p>
<p><b>Sources:</b> <a href="https://www.itu.int/rec/R-REC-P.525/en">ITU-R P.525</a>; <a href="https://developer.android.com/reference/android/telephony/CellSignalStrengthLte">Android LTE measurement API</a>; <a href="https://www.rfc-editor.org/rfc/rfc1191">RFC 1191</a>; <a href="https://gpsd.gitlab.io/gpsd/gpsd_json.html">gpsd JSON protocol</a>.</p>''',
            related_tools=('power_dbm', 'eirp', 'mtu_mss', 'tcp_bdp', 'battery_runtime'),
            keywords=('glossary', 'units', 'abbreviations', 'dB', 'dBm', 'dBi', 'EIRP', 'RSRP', 'RSRQ', 'SINR', 'MTU', 'MSS', 'HDOP', 'PCI', 'ARFCN', 'BSSID')),
    Article('exporting-survey-maps-to-google-earth-and-qgis', 'Exporting survey maps to Google Earth and QGIS', GROUP, '2026-12-22', '''<h2>Exporting survey maps to Google Earth and QGIS</h2>
<p><b>Reviewed 2026-12-22.</b> How to take survey points out of Veilbreaker with Surveys › map › Export map data…, and what each file can and cannot claim.</p>
<h3>Which format for which tool</h3>
<ul><li><b>KML</b> opens in Google Earth. Each point is a placemark whose description lists the position source and every measurement with its source. When a metric is selected on the map, the placemarks are coloured with the same scale.</li>
<li><b>CSV</b> opens in a spreadsheet, or in QGIS as a delimited-text layer (X field <code>longitude</code>, Y field <code>latitude</code>, EPSG:4326). Each metric has a value column and a source column; an empty cell means not measured, never zero.</li>
<li><b>GeoJSON</b> opens in QGIS and most web maps directly and keeps every location field Veilbreaker stores, plus a <code>measurements</code> object per point.</li></ul>
<p>Only the points currently visible on the map are exported, so set the run filter and the questionable-fix option first.</p>
<h3>Measured and operator-placed positions</h3>
<p>A <b>GPS fix</b> is a measured position with its own accuracy. An <b>operator placement</b> is where someone said the scan happened; it is operator-confirmed, not measured. Every format keeps that distinction in <code>position_source</code> and <code>position_kind</code>, and KML puts "Operator placement — not a GPS fix" first in the description.</p>
<h3>Measurements are per run</h3>
<p>Values such as RSRP or latency are summaries of a whole run. Every point from the same run carries the same values; they do not describe each fix separately.</p>
<h3>Interpolation and heat maps</h3>
<p>GIS tools can draw smooth surfaces between points. Those surfaces are estimates. If you make one, label it as estimated, state the method, and keep the measured points visible on top.</p>
<h3>Coordinates</h3>
<p>All formats use WGS 84 (EPSG:4326). GeoJSON and KML write longitude before latitude; the CSV has separate named columns. Check the axis order when importing into other tools.</p>
<p><b>Limitations:</b> Exports contain locations; treat them as sensitive and share them deliberately. Text cells that begin with characters a spreadsheet treats as a formula are prefixed with an apostrophe. Colours in KML are a visual aid and carry no more precision than the values listed beside them.</p>
<p><b>Sources:</b> <a href="https://www.ogc.org/standard/kml/">OGC KML 2.2 standard</a>; <a href="https://www.rfc-editor.org/rfc/rfc7946">RFC 7946, The GeoJSON Format</a>; <a href="https://docs.qgis.org/latest/en/docs/user_manual/managing_data_source/opening_data.html">QGIS User Manual, opening data</a>; <a href="https://owasp.org/www-community/attacks/CSV_Injection">OWASP, CSV injection</a>.</p>''',
            related_tools=(),
            keywords=('KML', 'Google Earth', 'QGIS', 'GeoJSON', 'CSV', 'GIS', 'export', 'map', 'WGS 84', 'heat map')),
)

"""Cellular: channels, measurements, bands and troubleshooting.

Original offline field notes. Links give optional primary-source background.
"""
from html import escape

from ..cell_visibility import channel_plan
from .article import Article

GROUP = 'Cellular'


def _bundled_bands_body():
    """Rendered from the bundled channel table so the article never drifts from the data."""
    plan = channel_plan()

    def table(radio, prefix, heading):
        rows = ''.join(f"<tr><td>{prefix}{row['band']}</td><td>{row['min']}–{row['max']}</td></tr>"
                       for row in sorted(plan['ranges'], key=lambda item: (item['band'], item['min']))
                       if row['radio'] == radio)
        return (f'<h3>{heading}</h3><table border="1" cellpadding="6">'
                f'<tr><th>Band</th><th>Channel range</th></tr>{rows}</table>')

    source = escape(plan['source'])
    return (
        '<h2>Cellular bands in bundled data</h2>'
        f'<p><b>Reviewed 2026-12-21.</b> Bundled band-candidate table version {escape(plan["version"])}. '
        'This page is generated from the same table the Cellular channel inspector and the cellular '
        'reports use, so it always matches the installed data.</p>'
        f'<p>{escape(plan["notice"])}</p>'
        '<p>Use it to see which bands a reported channel number could belong to. Overlapping ranges mean '
        'more than one band is possible; a band the modem or phone reports directly takes precedence. '
        'Convert a channel to a downlink frequency with the '
        '<a href="veilbreaker://tool/cell_channel">Cellular channel inspector</a>, and see '
        '<a href="veilbreaker://reference/cellular-channel-numbering">Cellular channel numbering</a> for the '
        'raster formulas.</p>'
        + table('LTE', 'B', 'LTE bands (EARFCN, downlink)')
        + table('NR', 'n', 'NR bands (NR-ARFCN)')
        + '<p><b>Limitations:</b> Channel ranges only. Band edges, permitted bandwidths and regional '
        'allocations change; this table does not identify a carrier, a cell or what is licensed where you '
        'are (recheck before operational use).</p>'
        f'<p><b>Sources:</b> <a href="{source}">Android Open Source Project, AccessNetworkUtils</a> '
        '(bundled copy; the table records the source file SHA-256); '
        '<a href="https://www.etsi.org/deliver/etsi_ts/136100_136199/136101/18.06.00_60/ts_136101v180600p.pdf">'
        'ETSI TS 136 101, LTE EARFCN</a>.</p>')


ARTICLES = (
    Article('cellular-channel-numbering', 'Cellular channel numbering', GROUP, '2026-10-30', '''<h2>LTE EARFCN and NR ARFCN</h2>
<p>Channel numbers label radio-frequency positions; they do not identify an operator, serving cell, tower or antenna. A phone may report a band directly. Treat a band inferred from channel range as a candidate, especially where NR bands overlap.</p>
<table border="1" cellpadding="6"><tr><th>NR-ARFCN range</th><th>Global raster frequency (MHz)</th><th>Step</th></tr>
<tr><td>0–599999</td><td>N × 0.005</td><td>5 kHz</td></tr>
<tr><td>600000–2016666</td><td>3000 + (N − 600000) × 0.015</td><td>15 kHz</td></tr>
<tr><td>2016667–3279165</td><td>24250.08 + (N − 2016667) × 0.06</td><td>60 kHz</td></tr></table>
<p>This is the NR <b>global</b> frequency raster. A band-specific channel raster, permitted bandwidth, device capabilities and current regional rules still need checking. LTE EARFCN uses a band-specific downlink or uplink base frequency and offset. The inspector calculates <b>downlink</b> center frequency for selected U.S.-relevant LTE bands using 0.1 MHz steps from their documented band base and offset. It leaves unsupported bands and LTE uplink unresolved.</p>
<p>Bundled band-candidate table version: 2026-12-21, derived from the Android Open Source Project, with the LTE Band 66/67 boundary corrected to 3GPP TS 36.101 (Band 66 ends at EARFCN 67335). See the Cellular channel inspector for the actual bundled version.</p>
<p>References: <a href="https://www.etsi.org/deliver/etsi_ts/138100_138199/138104/16.09.00_60/ts_138104v160900p.pdf">ETSI TS 138 104, global NR raster</a>; <a href="https://www.etsi.org/deliver/etsi_ts/136100_136199/136101/18.06.00_60/ts_136101v180600p.pdf">ETSI TS 136 101, LTE EARFCN</a>; <a href="https://android.googlesource.com/platform/frameworks/base/+/master/telephony/java/android/telephony/AccessNetworkUtils.java">AOSP channel ranges</a>; <a href="https://android.googlesource.com/platform/frameworks/base/+/master/telephony/java/android/telephony/AccessNetworkConstants.java">AOSP LTE offsets</a>. Standards and regulatory material should be rechecked before operational decisions.</p>''',
            related_tools=('cell_channel',), keywords=('EARFCN', 'NR-ARFCN', 'raster')),
    Article('wireless-measurements-rssi-rsrp-rsrq-and-sinr', 'Wireless measurements: RSSI, RSRP, RSRQ and SINR', GROUP, '2026-10-30', '''<h2>What the measurements tell you</h2>
<table border="1" cellpadding="6"><tr><th>Measurement</th><th>Interpretation</th></tr>
<tr><td>RSSI</td><td>Received power indication; its bandwidth and content depend on the technology and receiver.</td></tr>
<tr><td>RSRP / SS-RSRP</td><td>Power of specified cellular reference signals. Keep LTE and NR measurement definitions distinct.</td></tr>
<tr><td>RSRQ / SS-RSRQ</td><td>Reference-signal quality relative to received power, under the relevant radio definition.</td></tr>
<tr><td>SINR</td><td>Signal relative to interference plus noise. A strong signal can still have poor SINR.</td></tr></table>
<p>No single universal threshold proves reliable service. Read signal quality together with loss, latency, throughput, bandwidth, radio technology and application requirements. Missing values mean not exposed, not zero.</p>
<p><b>Try:</b> repeat at the same position and orientation; compare signal power and quality before changing equipment.</p>
<p>Reference: <a href="https://developer.android.com/reference/android/telephony/CellSignalStrengthLte">Android LTE measurement API</a>, <a href="https://developer.android.com/reference/android/telephony/CellSignalStrengthNr">Android NR measurement API</a>.</p>
<h3>LTE RSRP reporting range</h3>
<p>3GPP TS 36.133 maps reported LTE RSRP to −140 to −44 dBm in 1 dB steps (recheck before operational use). The end values are open: the lowest report means below −140 dBm and the highest means −44 dBm or above. This is a reporting scale, not a coverage threshold. Check a value outside it against the device documentation before using it.</p>
<h3>SINR is modem-specific</h3>
<p>The SINR a modem reports is computed by its vendor firmware. Vendors differ in which signals, receive chains and averaging they use, so the same radio conditions can give different SINR on different devices. Compare SINR only on the same device/modem (same model and firmware), at the same position. NR defines SS-SINR and CSI-SINR measurements (3GPP TS 38.215), but reported values still depend on the device.</p>
<p>In Veilbreaker, native drivers read SINR from vendor commands (Sierra EM9: <code>AT!GSTATUS?</code> and <code>AT!NRINFO?</code>; Quectel RM5xx / RG5xx: <code>AT+QENG="servingcell"</code> and <code>AT+QCSQ</code>); the Generic 3GPP driver reports no SINR. Android input shows LTE RSSNR as reported and NR SS-SINR and CSI-SINR separately.</p>
<p><b>Sources for these sections:</b> <a href="https://www.3gpp.org/DynaReport/36133.htm">3GPP TS 36.133, RSRP measurement report mapping</a>; <a href="https://www.3gpp.org/DynaReport/38215.htm">3GPP TS 38.215, NR measurements</a>.</p>''',
            related_tools=('signal_guide',), keywords=('signal quality',)),
    Article('troubleshooting-cellular-strong-signal-but-slow', 'Troubleshooting: cellular strong signal but slow', GROUP, '2026-12-21', '''<h2>Cellular: strong signal but slow</h2>
<p><b>Reviewed 2026-12-21.</b> Receive-side diagnosis for LTE and NR modems, routers and phones that show good signal power but poor throughput or high latency.</p>
<h3>Symptom</h3>
<p>Full bars or a strong RSRP, yet downloads are slow or latency is high. RSRP is reference-signal power only; it says nothing about interference, load or the path behind the radio.</p>
<h3>Checks</h3>
<ol>
<li>Read RSRP, RSRQ and SINR together for the same serving cell at the same time. Record radio (LTE or NR), band and channel.</li>
<li>Repeat at the same position and orientation.</li>
<li>Compare gateway latency and loss with a remote target, then run throughput to a known server. Record the target and direction.</li>
<li>Repeat at a quieter time of day from the same position.</li>
<li>Compare another device position and note whether the serving cell or band changes.</li>
<li>Rule out the local side: test from a wired client on the router; check any VPN, tunnel or private-APN route and its MTU.</li>
<li>Check the subscription: data allowance, deprioritization or shaping, and that the APN is the intended one.</li>
</ol>
<h3>What it means</h3>
<table border="1" cellpadding="6"><tr><th>Result</th><th>Points toward</th></tr>
<tr><td>Strong RSRP, low SINR</td><td>Interference or overlap from other cells. More received power does not fix it; position and serving cell matter more.</td></tr>
<tr><td>Strong RSRP, low RSRQ</td><td>RSRQ compares reference-signal power with total received power (RSSI), which includes traffic, neighbour cells and noise. Low RSRQ with strong RSRP suggests load or interference rather than weak coverage.</td></tr>
<tr><td>Good RF, slow only at busy times</td><td>Cell load and scheduling: a carrier matter.</td></tr>
<tr><td>Good RF at all times, still slow</td><td>Beyond the radio: plan policy, APN or core routing, tunnel MTU, test server or local network.</td></tr>
<tr><td>Gateway fine, remote targets poor</td><td>Upstream path rather than the local hop.</td></tr></table>
<p>In NR non-standalone (NSA) operation the device keeps an LTE anchor; LTE and NR readings describe different carriers and must not be mixed.</p>
<h3>In Veilbreaker</h3>
<ul>
<li><a href="veilbreaker://configuration/Cellular">Configuration › Cellular</a>: set <b>Serial port</b>, <b>Modem driver</b> and <b>Collection backend</b>, then <b>Save connection settings</b>.</li>
<li>Investigate: choose the <b>Cellular / fixed wireless</b> scenario, select the <b>Cellular</b>, <b>Ping + DNS</b> and optionally <b>Throughput</b> collectors, press <b>Check selected test readiness</b>, then <b>Run diagnostic</b>. CLI: <code>veilbreaker run --cellular --active --throughput --scenario cellular_fwa</code>. Throughput generates traffic to the configured iperf3 server.</li>
<li><a href="veilbreaker://result/Findings">Findings</a> may show <b>Strong signal but poor radio quality</b>. In <a href="veilbreaker://result/Metrics">Metrics</a>, filter for <code>rsrp</code>, <code>sinr</code>, <code>lte_</code> or <code>nr_</code>. The plain rsrp/rsrq/sinr values are the LTE anchor for NSA and the NR serving cell for SA.</li>
<li>The <b>Generic 3GPP</b> driver reports +CSQ RSSI only. RSRP, RSRQ and SINR need a native driver (Sierra EM9, Quectel RM5xx / RG5xx) or an External JSON adapter.</li>
<li>Tools › <a href="veilbreaker://tool/signal_guide">Signal guide</a>: enter the values and press <b>Interpret entered metrics</b>. <a href="veilbreaker://tool/cell_channel">Cellular channels</a> gives band candidates for an EARFCN or NR-ARFCN.</li>
<li>One-shot modem read: <code>veilbreaker modem status</code>. Before/after: <code>veilbreaker history</code>, then <code>veilbreaker compare BEFORE AFTER</code>.</li>
<li>Phone evidence: <b>Attach Android input…</b>, then <a href="veilbreaker://result/Cellular">Investigate › Cellular</a> lists serving-cell values and <b>Registered-cell changes</b>.</li>
</ul>
<h3>Escalate</h3>
<p>Radio load, interference or coverage belongs to the <b>carrier</b>; private-APN, tunnel or routing problems to the <b>network owner</b>; modem or antenna faults to the <b>equipment vendor</b>. Follow your organisation's escalation process. Attach the saved evidence ZIP (<b>Save evidence ZIP…</b>), a readiness snapshot, timestamps, serving cell, band and channel, RSRP/RSRQ/SINR readings, and the steps already tried.</p>
<p><b>Limitations:</b> Veilbreaker's diagnostic thresholds are field heuristics, not standards, and no single threshold proves service. SINR is computed differently by each modem vendor. See <a href="veilbreaker://reference/wireless-measurements-rssi-rsrp-rsrq-and-sinr">Wireless measurements</a>.</p>
<p><b>Sources:</b> <a href="https://www.3gpp.org/DynaReport/36214.htm">3GPP TS 36.214, LTE physical-layer measurements (RSRP, RSRQ, RSSI)</a>; <a href="https://www.3gpp.org/DynaReport/38215.htm">3GPP TS 38.215, NR physical-layer measurements</a>; <a href="https://developer.android.com/reference/android/telephony/CellSignalStrengthLte">Android CellSignalStrengthLte</a>.</p>''',
            related_tools=('signal_guide', 'cell_channel'),
            keywords=('RSRP', 'RSRQ', 'SINR', 'slow', 'throughput', 'congestion', 'interference', 'load', 'LTE', 'NR', '5G', 'modem')),
    Article('troubleshooting-cellular-no-service', 'Troubleshooting: cellular no service', GROUP, '2026-12-21', '''<h2>Cellular: no service</h2>
<p><b>Reviewed 2026-12-21.</b> Separates SIM, network registration and packet-data (APN) failures using read-only modem queries.</p>
<h3>Symptom</h3>
<p>The modem or router shows no service, “searching”, emergency-only, or registered but no data. These stages fail for different reasons and belong to different owners.</p>
<h3>Checks</h3>
<ol>
<li><b>SIM:</b> inserted, seated and in the slot or eSIM profile the device is using. Read the SIM state (3GPP <code>AT+CPIN?</code>): <code>READY</code> or a lock such as <code>SIM PIN</code> or <code>SIM PUK</code>.</li>
<li><b>Antennas:</b> all cellular antenna leads connected to the correct ports and undamaged.</li>
<li><b>Registration:</b> read the registration status (<code>AT+CEREG?</code> for LTE, <code>AT+C5GREG?</code> for 5G, plus <code>AT+CGREG?</code> and <code>AT+CREG?</code>).</li>
<li><b>Operator and technology:</b> the selected network (<code>AT+COPS?</code>) is the expected one, including when roaming.</li>
<li><b>APN:</b> compare the defined PDP contexts (<code>AT+CGDCONT?</code>) with the APN the carrier or network owner provisioned, and check for an assigned address (<code>AT+CGPADDR</code>).</li>
<li><b>Coverage:</b> compare a phone on the same carrier at the same spot, and repeat in a known-good location if practical.</li>
<li><b>Account:</b> plan active, SIM activated, device allowed on the network.</li>
</ol>
<h3>What it means</h3>
<table border="1" cellpadding="6"><tr><th>Result</th><th>Indicates</th></tr>
<tr><td>SIM not <code>READY</code></td><td>Service cannot start. A PIN or PUK lock, missing SIM or wrong slot/profile. Veilbreaker does not enter PINs.</td></tr>
<tr><td>Registration 0 (not registered, not searching)</td><td>The modem is not trying to register: radio disabled or modem configuration. Check the device's own management interface.</td></tr>
<tr><td>Registration 2 (searching)</td><td>No usable cell found yet: coverage, antennas, or bands/technology the device cannot use.</td></tr>
<tr><td>Registration 3 (denied)</td><td>The network rejected the device: SIM provisioning, account or roaming. Carrier matter.</td></tr>
<tr><td>Registration 1 (home) or 5 (roaming), no address</td><td>Radio and registration work; the data session fails. Usually APN, PDP profile or entitlement.</td></tr>
<tr><td>Registered with an address, still no traffic</td><td>Beyond attach: routing, DNS or firewall. See <a href="veilbreaker://reference/networking-dhcp-dns-mtu-and-test-sequence">Networking: DHCP, DNS, MTU and test sequence</a>.</td></tr></table>
<h3>In Veilbreaker</h3>
<ul>
<li>One-shot read-only query: <code>veilbreaker modem status</code>. It sends query-only AT commands; it never changes the APN, bands, technology or firmware.</li>
<li>Full run: Investigate, scenario <b>Cellular / fixed wireless</b> or <b>Private APN</b>, collectors <b>Cellular</b> and <b>Ping + DNS</b>, then <b>Run diagnostic</b> (<code>veilbreaker run --cellular --active</code>).</li>
<li><a href="veilbreaker://result/Findings">Findings</a>: <b>SIM not ready</b>, <b>Modem not registered</b> or <b>Packet-data attach/APN failure</b>.</li>
<li><a href="veilbreaker://result/Metrics">Metrics</a>: <code>sim_state</code>, <code>registration_state</code> (registered, searching, denied, not_registered), <code>registration_eps_code</code>, <code>registration_5g_code</code>, <code>operator_name</code>, <code>apn</code>, <code>pdp_contexts</code>, <code>modem_ip_addresses</code>. A missing value means not exposed, not failed.</li>
<li>If the modem itself is not found, see <a href="veilbreaker://reference/troubleshooting-cellular-modem-not-detected">Troubleshooting: cellular modem not detected</a>.</li>
<li><a href="veilbreaker://tool/cell_channel">Cellular channels</a> checks which band a reported channel number belongs to.</li>
</ul>
<h3>Escalate</h3>
<p>Denied registration, SIM activation, APN provisioning and coverage belong to the <b>carrier</b> (or the <b>network owner</b> for a private network or private APN); a modem that will not read a good SIM belongs to the <b>equipment vendor</b>. Follow your organisation's escalation process. Attach the saved evidence ZIP, a readiness snapshot, the <code>veilbreaker modem status</code> output, location and time, and the steps already tried. Do not send IMEI or ICCID values unless your process requires them.</p>
<p><b>Limitations:</b> Registration codes are a snapshot. Modems differ in which registration commands they answer, and firmware may format responses differently. A registered state does not prove usable data service.</p>
<p><b>Sources:</b> <a href="https://www.3gpp.org/DynaReport/27007.htm">3GPP TS 27.007, AT command set (+CPIN, +CREG, +CGREG, +CEREG, +C5GREG, +COPS, +CGDCONT, +CGPADDR)</a>.</p>''',
            related_tools=('cell_channel',),
            keywords=('no service', 'SIM', 'PIN', 'APN', 'registration', 'denied', 'searching', 'CPIN', 'CEREG', 'COPS', 'PDP', 'attach')),
    Article('troubleshooting-cellular-modem-not-detected', 'Troubleshooting: cellular modem not detected', GROUP, '2026-12-21', '''<h2>Cellular: modem not detected</h2>
<p><b>Reviewed 2026-12-21.</b> For USB or M.2 cellular modems that Veilbreaker reads over a serial AT port.</p>
<h3>Symptom</h3>
<p>The Cellular collector finds no modem, the readiness check reports a problem, or <code>veilbreaker modem probe</code> cannot identify a device.</p>
<h3>Checks</h3>
<ol>
<li>Power and connection: modem powered, module seated, USB cable and adapter sound. Try another USB port.</li>
<li>Operating system: does the device appear at all? On Windows, Device Manager (ports, modems, network adapters). On Linux, <code>lsusb</code> and the kernel log. Windows may need the modem vendor's driver package before AT ports appear.</li>
<li>List ports without opening them: <code>veilbreaker modem list</code>. The LIKELY column shows ports identified as modem or WWAN ports.</li>
<li>Port selection: in Configuration › Cellular, a blank or <code>auto</code> serial port uses automatic discovery, which probes only likely modem ports. Enter the AT port explicitly (for example <code>COM5</code> or <code>/dev/ttyUSB2</code>) if discovery misses it.</li>
<li>Port access: another program (a vendor connection manager or a Linux modem manager) may hold the port. On Linux your user may need membership of the group that owns the serial device (commonly <code>dialout</code>).</li>
<li>Identify: <code>veilbreaker modem probe --port PORT</code>. If identity fails on a port you trust, <code>--scan-all-ports</code> explicitly allows probing ports not identified as modem ports.</li>
<li>Driver match: <code>veilbreaker modem drivers</code> shows Veilbreaker's built-in modem compatibility matrix (not operating-system drivers). Force one with <code>--driver</code> if automatic selection is wrong.</li>
<li>No AT port: some modems run a USB mode that exposes only a network interface. Changing that mode is a vendor-tool task; Veilbreaker does not change USB composition. A router-integrated modem can be read through an External JSON adapter instead.</li>
</ol>
<h3>What it means</h3>
<table border="1" cellpadding="6"><tr><th>Result</th><th>Indicates</th></tr>
<tr><td>Not visible to the operating system</td><td>Hardware, cabling, power or host driver: fix before Veilbreaker can help.</td></tr>
<tr><td>Visible but no port listed as likely</td><td>Unrecognised identifiers or no AT port; set the port explicitly or check the USB mode.</td></tr>
<tr><td>Port listed but probe fails</td><td>Wrong port (diagnostic or GNSS port), port in use, permissions, or a firmware that answers differently.</td></tr>
<tr><td>Probe succeeds, fields missing</td><td>Generic or partial driver support: missing values mean not exposed.</td></tr></table>
<h3>In Veilbreaker</h3>
<ul>
<li><a href="veilbreaker://configuration/Readiness">Configuration › Readiness</a>: <b>Check readiness</b> (same as <code>veilbreaker doctor</code>), <b>List serial ports</b>, <b>Modem driver matrix</b> and <b>Check selected diagnostic prerequisites</b>. The selected-test check never opens a port, so <b>Modem connection</b> stays <i>Untested</i> by design.</li>
<li><code>veilbreaker doctor</code> reports serial support, likely modem ports, and an AT probe only when cellular collection is enabled in the configuration.</li>
<li><a href="veilbreaker://configuration/Cellular">Configuration › Cellular</a>: <b>Serial port</b>, <b>Modem driver</b> (Automatic, Generic 3GPP, Sierra EM9, Quectel RM5xx / RG5xx) and <b>Collection backend</b> (Automatic, Serial AT, External JSON adapter). Baud rate and adapter commands are in Settings › Advanced configuration (JSON).</li>
<li>Once identified: <code>veilbreaker modem status</code>, then see <a href="veilbreaker://reference/troubleshooting-cellular-no-service">Troubleshooting: cellular no service</a>.</li>
</ul>
<h3>Escalate</h3>
<p>Hardware, firmware and USB-mode problems belong to the <b>equipment vendor</b> (modem or router maker); host driver or permission changes to your <b>IT or system administrator</b>. Follow your organisation's escalation process. Attach the saved evidence ZIP if a run exists, a readiness snapshot, <code>veilbreaker doctor</code> and <code>veilbreaker modem list</code> output, the modem model and firmware if known, and the steps already tried.</p>
<p><b>Limitations:</b> No listed modem family has been qualified on physical hardware; firmware variants may omit or format fields differently. Veilbreaker issues query-only AT commands and does not install drivers or change modem settings.</p>
<p><b>Sources:</b> <a href="https://www.3gpp.org/DynaReport/27007.htm">3GPP TS 27.007, AT command set for user equipment</a>; <a href="https://pyserial.readthedocs.io/en/latest/">pySerial documentation</a>.</p>''',
            related_tools=(),
            keywords=('modem', 'not detected', 'serial port', 'COM port', 'ttyUSB', 'ttyACM', 'driver', 'USB', 'AT port', 'probe', 'pyserial', 'ModemManager')),
    Article('cellular-bands-in-bundled-data', 'Cellular bands in bundled data', GROUP, '2026-12-21',
            _bundled_bands_body(),
            related_tools=('cell_channel',),
            keywords=('band', 'EARFCN', 'NR-ARFCN', 'channel range', 'band candidates', 'LTE', 'NR', '5G')),
)

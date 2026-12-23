"""Satellite and GNSS: Starlink terminals and positioning.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'Satellite and GNSS'

ARTICLES = (
    Article('starlink-terminal-basics', 'Starlink terminal basics', GROUP, '2026-12-21', '''<h2>Starlink terminal basics</h2>
<p><b>Reviewed 2026-12-21.</b> What Veilbreaker reads from a Starlink user terminal, and how to read it.</p>
<p>Veilbreaker treats the terminal as a read-only diagnostic sensor. It requests status from the terminal's local management service over gRPC. It never reboots, stows or reconfigures the terminal. The default endpoint is <code>192.168.100.1</code>, port 9200. Set host, port and backend in <a href="veilbreaker://configuration/Starlink">Configuration › Starlink</a>. <b>Automatic</b> prefers the Python <code>starlink_grpc</code> module (starlink-grpc-tools) and can fall back to an external <code>grpcurl</code>. Packaged builds use a separately installed grpcurl.</p>
<h3>Fields Veilbreaker reads</h3>
<table border="1" cellpadding="6"><tr><th>Terminal field</th><th>Veilbreaker metric</th><th>Note</th></tr>
<tr><td>state</td><td>starlink_state</td><td>CONNECTED, or a state such as SEARCHING, NO_SATS, OBSTRUCTED, NO_SCHEDULE, NO_DOWNLINK, NO_PINGS or THERMAL_SHUTDOWN. If newer firmware omits it, grpcurl collection infers CONNECTED from the absence of an outage; starlink_state_basis then reads inferred_no_outage.</td></tr>
<tr><td>pop_ping_latency_ms</td><td>starlink_pop_ping_latency_ms</td><td>Terminal-reported round trip to the Starlink point of presence (PoP). This is not end-to-end internet latency.</td></tr>
<tr><td>pop_ping_drop_rate</td><td>starlink_pop_ping_drop_rate, satellite_packet_loss_pct</td><td>A fraction; Veilbreaker also shows it × 100 as a percentage.</td></tr>
<tr><td>fraction_obstructed, currently_obstructed</td><td>starlink_fraction_obstructed, satellite_obstructed_pct, starlink_currently_obstructed</td><td>The terminal's own obstruction estimate and whether it is obstructed when read.</td></tr>
<tr><td>Average prolonged obstruction duration and interval</td><td>starlink_obstruction_duration_s, starlink_obstruction_interval_s</td><td>As reported.</td></tr>
<tr><td>Downlink and uplink throughput</td><td>starlink_downlink_mbps_instant, starlink_uplink_mbps_instant</td><td>Traffic carried at that instant, not capacity.</td></tr>
<tr><td>Alerts</td><td>starlink_active_alerts, starlink_active_alert_count</td><td>Alert names as the terminal reports them.</td></tr>
<tr><td>Boresight azimuth and elevation; SNR above noise floor</td><td>starlink_boresight_azimuth_deg, starlink_boresight_elevation_deg, starlink_snr_above_noise_floor</td><td>As reported.</td></tr>
<tr><td>GPS ready, enabled, satellites</td><td>starlink_gps_ready, starlink_gps_enabled, starlink_gps_sats</td><td>The terminal's own GNSS status.</td></tr>
<tr><td>ID, hardware and software version, uptime, seconds to first nonempty slot</td><td>starlink_terminal_id, starlink_hardware_version, starlink_software_version, starlink_uptime_s, starlink_seconds_to_next_slot</td><td>Identity and context.</td></tr>
<tr><td>Location (opt-in)</td><td>starlink_lat, starlink_lon, starlink_alt_m</td><td>Off by default. Location can be sensitive; it is enabled only through <code>collect_location</code> in Settings › Advanced configuration (JSON).</td></tr></table>
<p>An UNKNOWN state is recorded as unknown, not as offline. A field the terminal does not return stays absent; it is never filled with zero.</p>
<h3>Reading the values</h3>
<p>Obstruction and drop matter most when they line up in time with the symptom. Veilbreaker raises triage findings when obstruction reaches 0.1% (notice), 1% (warning) or 5% (critical), and when the terminal reports that it is currently obstructed. These are Veilbreaker's triage levels, not Starlink specifications. PoP latency describes the Starlink access path only. Compare it with the end-to-end ping from <b>Ping + DNS</b>, and use the <a href="veilbreaker://tool/latency_budget">latency budget</a> calculator to split delay along the path.</p>
<p><b>Collect:</b> in Investigate, choose the <b>Satellite WAN</b> scenario and select <b>Starlink</b> plus <b>Ping + DNS</b>. CLI: <code>veilbreaker starlink doctor</code> (backend and TCP reachability), <code>veilbreaker starlink status --json</code>, <code>veilbreaker run --starlink --active --scenario satellite_wan</code>. See also <a href="veilbreaker://reference/troubleshooting-starlink-obstructed-or-dropping">Starlink obstructed or dropping</a> and <a href="veilbreaker://reference/troubleshooting-starlink-high-latency">Starlink high latency</a>.</p>
<p><b>Limitations:</b> All values are self-reported by the terminal. Field names and meanings can change with terminal firmware. A reachable port proves TCP reachability only, not that the device is a Starlink terminal. Veilbreaker's Starlink collector has not yet been qualified against a live terminal. This article lists no Starlink hardware specifications; use Starlink's own documentation for those.</p>
<p><b>Sources:</b> <a href="https://github.com/sparky8512/starlink-grpc-tools">starlink-grpc-tools (status field definitions)</a>; <a href="https://github.com/fullstorydev/grpcurl">grpcurl</a>; <a href="https://www.starlink.com/support">Starlink support</a>.</p>''',
            related_tools=('latency_budget',),
            keywords=('Starlink', 'dish', 'terminal', 'obstruction', 'PoP', 'gRPC', 'grpcurl', 'starlink_grpc', '192.168.100.1', '9200', 'alerts')),
    Article('troubleshooting-starlink-obstructed-or-dropping', 'Troubleshooting: Starlink obstructed or dropping', GROUP, '2026-12-21', '''<h2>Starlink obstructed or dropping</h2>
<p><b>Reviewed 2026-12-21.</b> A receive-side, read-only guide for brief outages, frozen calls or repeated reconnects on a Starlink link.</p>
<h3>Symptom</h3>
<p>Short dropouts, stalled video or voice, or the terminal is not CONNECTED. Local Wi-Fi or Ethernet may look healthy throughout.</p>
<h3>Checks</h3>
<ol>
<li>Confirm that telemetry is reachable. Run <code>veilbreaker starlink doctor</code> or check readiness with Starlink selected.</li>
<li>Read <b>starlink_state</b>. Is it CONNECTED, or a state such as SEARCHING, NO_SATS, OBSTRUCTED, NO_SCHEDULE, NO_DOWNLINK, NO_PINGS or THERMAL_SHUTDOWN?</li>
<li>Read <b>starlink_currently_obstructed</b> and the obstruction percentage (satellite_obstructed_pct).</li>
<li>Look at the sky view from the terminal: trees, buildings, roof edges, masts, parked vehicles and temporary structures. Use the Starlink app's obstruction check.</li>
<li>Read the PoP ping drop percentage (satellite_packet_loss_pct). Repeat the run during the symptom to see whether drops coincide with obstruction.</li>
<li>Read the active alerts. Then inspect the cable, connectors, power supply and mounting without changing terminal settings.</li>
<li>Change one thing at a time, such as placement, then repeat the same run and compare it with the earlier one.</li>
</ol>
<h3>What it means</h3>
<table border="1" cellpadding="6"><tr><th>Result</th><th>Indicates</th></tr>
<tr><td>No backend, or endpoint unreachable</td><td>A collection or local-path problem. It does not show a terminal fault.</td></tr>
<tr><td>SEARCHING, NO_SATS, OBSTRUCTED or NO_SCHEDULE</td><td>Consistent with sky-visibility or acquisition trouble (finding STARLINK-001).</td></tr>
<tr><td>NO_DOWNLINK or NO_PINGS</td><td>The terminal is up but is not sustaining the Starlink path (STARLINK-002).</td></tr>
<tr><td>THERMAL_SHUTDOWN, or alerts naming thermal, motor, mast, power, water or Ethernet</td><td>A terminal, installation or environment condition (STARLINK-003, STARLINK-030).</td></tr>
<tr><td>Currently obstructed, or obstruction ≥ 0.1% together with drops</td><td>Supports obstruction as the cause. Causality is shown only when drops fall after a clearer sky view.</td></tr>
<tr><td>CONNECTED, obstruction below 0.1% and low PoP drop, but end-to-end loss is high</td><td>The loss is probably downstream of the Starlink access path. Check the local network, router, VPN or route.</td></tr></table>
<p>No single obstruction or drop value proves that service is good or bad. The 0.1%, 1% and 5% levels are Veilbreaker triage levels, not Starlink limits.</p>
<h3>In Veilbreaker</h3>
<ul>
<li><a href="veilbreaker://configuration/Starlink">Configuration › Starlink</a>: Terminal host, Management port and Collection backend. Press <b>Save connection settings</b>.</li>
<li>Investigate: choose the <b>Satellite WAN</b> scenario, select <b>Starlink</b> and <b>Ping + DNS</b>, press <b>Check selected test readiness</b>, then <b>Run diagnostic</b>.</li>
<li>Review <a href="veilbreaker://result/Findings">Findings</a> (STARLINK-0xx), <a href="veilbreaker://result/Metrics">Metrics</a> (filter <code>starlink_</code>) and <a href="veilbreaker://result/Collection%20notes">Collection notes</a> for backend errors.</li>
<li>Compare repeat runs in <a href="veilbreaker://workspace/Evidence">Evidence</a> (<b>Compare to previous</b>), or with <code>veilbreaker compare BEFORE AFTER</code>.</li>
<li>CLI: <code>veilbreaker starlink status --json</code>; <code>veilbreaker run --starlink --active --scenario satellite_wan</code>.</li>
</ul>
<h3>Escalate</h3>
<p>Escalate to <b>Starlink support</b> when the terminal reports a non-CONNECTED state, terminal alerts, or persistent PoP drop with a clear sky view. The network owner handles faults beyond the terminal. Follow your organisation's escalation process. Attach the saved evidence ZIP (<b>Save evidence ZIP…</b>), the readiness snapshot, the <code>starlink status --json</code> output, notes on the sky view and placement, and the steps already tried, with times.</p>
<p><b>Limitations:</b> Telemetry is a self-reported snapshot from the terminal. A single read can miss a brief outage. Veilbreaker cannot see the sky, and it has not yet been qualified against a live terminal.</p>
<p><b>Sources:</b> <a href="https://www.starlink.com/support">Starlink support</a>; <a href="https://github.com/sparky8512/starlink-grpc-tools">starlink-grpc-tools (status field definitions)</a>.</p>''',
            related_tools=('latency_budget',),
            keywords=('Starlink', 'obstruction', 'obstructed', 'dropouts', 'drop', 'outage', 'sky view', 'alerts', 'troubleshooting')),
    Article('troubleshooting-starlink-high-latency', 'Troubleshooting: Starlink high latency', GROUP, '2026-12-21', '''<h2>Starlink high latency</h2>
<p><b>Reviewed 2026-12-21.</b> Find where along the path the delay builds up before you blame the satellite link.</p>
<h3>Symptom</h3>
<p>Slow page loads, laggy remote sessions, or voice and video with delay or jitter, while the terminal reports CONNECTED.</p>
<h3>Checks</h3>
<ol>
<li>Run <b>Starlink</b> and <b>Ping + DNS</b> together. Ping + DNS pings the default gateway and the public ping target, and times a DNS lookup.</li>
<li>Compare the delays along the path: gateway latency (gateway_latency_ms), Starlink PoP latency (starlink_pop_ping_latency_ms) and end-to-end latency (latency_ms).</li>
<li>If PoP latency is high, check state, obstruction, PoP drop and alerts in the same run, then repeat over time.</li>
<li>If gateway latency is already high, the delay is local: Wi-Fi, a switch or the router.</li>
<li>Repeat the ping while a throughput test runs. Latency that rises only under load points to queueing.</li>
<li>If a VPN or SD-WAN is in use, compare a test target inside the tunnel with one outside it.</li>
<li>Compare with the site baseline. A change from normal for that site is stronger evidence than any fixed number.</li>
</ol>
<h3>What it means</h3>
<table border="1" cellpadding="6"><tr><th>Result</th><th>Indicates</th></tr>
<tr><td>High gateway latency</td><td>A local network problem, before Starlink.</td></tr>
<tr><td>PoP latency ≥ 250 ms</td><td>Delay inside the Starlink access path. Veilbreaker raises finding STARLINK-020.</td></tr>
<tr><td>PoP latency ≤ 100 ms with clean obstruction, but end-to-end latency ≥ 180 ms and ≥ 2.5 × PoP</td><td>Most of the delay is downstream: internet route, VPN, corporate ingress or the application (STARLINK-X01).</td></tr>
<tr><td>Latency rises only under load</td><td>Queueing (bufferbloat) somewhere on the path, not propagation.</td></tr>
<tr><td>Latency normal but single-flow TCP slow</td><td>Possibly limited by the TCP window. Check with the <a href="veilbreaker://tool/tcp_window_rate">TCP window rate</a> calculator.</td></tr>
<tr><td>PoP latency or drop well above the site baseline</td><td>A change in the access path at this site.</td></tr></table>
<p>The 100 ms, 180 ms, 250 ms and 2.5× values are Veilbreaker's heuristics. They are not Starlink specifications, and no single latency value proves that service is good or bad. A single TCP flow cannot exceed window ÷ RTT (calculated), so higher RTT lowers the ceiling for a fixed window. Use the <a href="veilbreaker://tool/latency_budget">latency budget</a> calculator to check what the application can tolerate.</p>
<h3>In Veilbreaker</h3>
<ul>
<li>Investigate: choose the <b>Satellite WAN</b> scenario, which uses more tolerant latency and jitter thresholds. Select <b>Starlink</b>, <b>Ping + DNS</b> and, optionally, <b>Throughput</b>, then press <b>Run diagnostic</b>.</li>
<li>Set the targets in <a href="veilbreaker://configuration/Network">Configuration › Network</a> (Ping target, Throughput server).</li>
<li>Review <a href="veilbreaker://result/Findings">Findings</a>, <a href="veilbreaker://result/Hypotheses">Hypotheses</a> and <a href="veilbreaker://result/Metrics">Metrics</a>.</li>
<li>For staged checks toward intermediate targets, use the CLI. (<b>Guided follow-up</b> runs them only when they rank among the top next tests.) The command is <code>veilbreaker test path --target HOST</code>.</li>
<li>CLI: <code>veilbreaker run --starlink --active --scenario satellite_wan</code>; <code>veilbreaker baseline --site SITE --scenario satellite_wan</code>.</li>
</ul>
<h3>Escalate</h3>
<p>If PoP latency or drop is high with a clear sky and no local fault, escalate to <b>Starlink support</b>. If the delay builds downstream of the PoP, escalate to the network owner (VPN, corporate WAN or application owner). Follow your organisation's escalation process. Attach the saved evidence ZIP, the readiness snapshot, repeat runs at several times of day, the baseline output and the steps already tried.</p>
<p><b>Limitations:</b> PoP latency is reported by the terminal; ping latency is measured from this computer. ICMP can be deprioritised and may not match application traffic. One run is a snapshot. Veilbreaker's Starlink collector has not yet been qualified against a live terminal.</p>
<p><b>Sources:</b> <a href="https://www.rfc-editor.org/rfc/rfc6349">RFC 6349 (TCP throughput testing)</a>; <a href="https://www.rfc-editor.org/rfc/rfc7323">RFC 7323 (TCP window scaling)</a>; <a href="https://www.rfc-editor.org/rfc/rfc7567">RFC 7567 (queue management and bufferbloat)</a>; <a href="https://github.com/sparky8512/starlink-grpc-tools">starlink-grpc-tools</a>; <a href="https://www.starlink.com/support">Starlink support</a>.</p>''',
            related_tools=('latency_budget', 'tcp_window_rate'),
            keywords=('Starlink', 'latency', 'PoP', 'RTT', 'jitter', 'bufferbloat', 'queueing', 'VPN', 'troubleshooting')),
    Article('gnss-basics-for-surveys', 'GNSS basics for surveys', GROUP, '2026-12-21', '''<h2>GNSS basics for surveys</h2>
<p><b>Reviewed 2026-12-21.</b> What a position fix can and cannot tell you, and how Veilbreaker records location.</p>
<p>GPS L1 is centred at <b>1575.42 MHz</b> (recheck before operational use). The specified minimum received L1 C/A power at the ground is −158.5 dBW, which is −128.5 dBm (recheck before operational use). That is below the thermal noise in the signal's bandwidth (see the <a href="veilbreaker://tool/noise">noise</a> calculator). Receivers recover it through processing gain. As a result, roofs, walls, foliage and vehicle bodies degrade reception easily.</p>
<table border="1" cellpadding="6"><tr><th>Term</th><th>Meaning</th></tr>
<tr><td>No fix / 2D fix / 3D fix</td><td>A <b>3D fix</b> solves latitude, longitude, altitude and receiver clock, which needs at least four satellites. A 2D fix assumes or holds altitude. gpsd reports these as mode 1, 2 and 3.</td></tr>
<tr><td>DOP, <b>HDOP</b></td><td>Dilution of precision is a geometry multiplier. Clustered satellites give a high DOP; well-spread satellites give a low one. HDOP applies to horizontal position. It is a ratio, not metres: position error is roughly DOP × range error.</td></tr>
<tr><td><b>Multipath</b></td><td>Signals reflected from buildings, metal roofs, vehicles or water reach the antenna alongside or instead of the direct signal. This biases ranges. Typical signs are position jumps or drift near walls and in street canyons.</td></tr>
<tr><td>Reported accuracy</td><td>An estimate from the receiver. Android reports horizontal accuracy as a 68% confidence radius. Other receivers may use other confidence levels.</td></tr></table>
<p><b>Field practice:</b> give the receiver an open sky view and wait for a 3D fix. Avoid standing against walls or metal. Record the reported accuracy with every point. Treat points taken indoors as approximate.</p>
<h3>How Veilbreaker uses location</h3>
<ul>
<li><b>Phone captures</b> (Android Companion, saved or live USB) carry location with source, provider, fix time, horizontal accuracy, fix age and a mock flag. <a href="veilbreaker://result/Location">Investigate › Location</a> lists each observation. A fix is <b>qualified</b> when its age is ≤10 s, its horizontal accuracy is ≤25 m and it is not marked mock. The first qualified fix represents the capture; Veilbreaker never averages positions. Coordinates identify the receiver, not a cell tower. Use <b>Map GPS evidence</b> to plot them. Each run's evidence includes <code>location.csv</code>.</li>
<li><b>gpsd</b>: if gpsd is listening on 127.0.0.1:2947, each run reads one position report. It records gps_fix (true for mode ≥ 2), gps_mode, latitude, longitude, altitude, speed, track and the error estimates gps_epx_m, gps_epy_m and gps_epv_m. These appear in <a href="veilbreaker://result/Metrics">Metrics</a>. HDOP and satellite counts are not read from gpsd. A missing GPS does not make a run partial.</li>
<li><b>Starlink</b>: the terminal's GPS status (ready, enabled, satellites) is read with its telemetry. Its coordinates are collected only if you opt in through Advanced JSON.</li>
</ul>
<p><b>Limitations:</b> Veilbreaker does not compute HDOP or verify accuracy against a known point. Receiver accuracy estimates are not guarantees. Veilbreaker's GPS support through gpsd has not yet been qualified in the field. Floor-plan points are not GNSS fixes.</p>
<p><b>Sources:</b> <a href="https://www.gps.gov/technical/icwg/">IS-GPS-200 interface specification (GPS.gov)</a>; <a href="https://www.gps.gov/systems/gps/performance/accuracy/">GPS.gov, GPS accuracy</a>; <a href="https://gpsd.gitlab.io/gpsd/gpsd_json.html">gpsd JSON protocol (TPV mode, error estimates)</a>; <a href="https://developer.android.com/reference/android/location/Location">Android Location (accuracy definition)</a>.</p>''',
            related_tools=('noise', 'coordinates', 'dms_to_decimal', 'distance_bearing'),
            keywords=('GNSS', 'GPS', 'L1', '1575.42', 'HDOP', 'DOP', 'multipath', 'fix', '3D fix', 'gpsd', 'accuracy', 'location')),
)

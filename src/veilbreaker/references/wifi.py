"""Wi-Fi: channels, standards, surveys and troubleshooting.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'Wi-Fi'

ARTICLES = (
    Article('survey-coverage-ap-identity-and-das', 'Survey coverage, AP identity and DAS', GROUP, '2026-12-23', '''<h2>What a coverage map can claim</h2>
<p><b>Reviewed 2026-12-23.</b> What a survey point records, what a heat map adds between points, and when two surveys can be compared.</p>
<p>A measurement map can show signal strength without knowing an AP identity. It then describes the connection observed at each point, which may change transmitter while you walk.</p>
<p>For transmitter-specific coverage, retain a stable Wi-Fi BSSID or full cellular identity. An SSID is a network name, and a PCI alone is not a globally unique cell identifier. A DAS can use a shared cell identity across multiple remote antennas; that does not reveal which remote served the phone.</p>
<h3>Identifiers</h3>
<table border="1" cellpadding="6"><tr><th>Identifier</th><th>Identifies</th><th>Does not identify</th></tr>
<tr><td>SSID</td><td>A Wi-Fi network name</td><td>An access point; many APs and bands share one SSID</td></tr>
<tr><td>BSSID</td><td>One radio interface on one AP (usually per band, sometimes per SSID)</td><td>The physical AP when it runs several BSSIDs</td></tr>
<tr><td>PCI</td><td>A cell locally, among neighbours (0–503 LTE, 0–1007 NR)</td><td>A unique cell; PCIs are reused across a network</td></tr>
<tr><td>MCC, MNC, TAC and cell ID together</td><td>A cell in the operator's network</td><td>Where its antenna is; see <a href="veilbreaker://reference/serving-cell-matching-and-the-cell-reference">serving-cell matching</a></td></tr></table>
<h3>Collecting comparable points</h3>
<ul><li>Use the same device model, holding position and orientation for every point you intend to compare.</li>
<li>Pause briefly at each point: phones report signal values that may be seconds old.</li>
<li>Note doors, floors and crowds; they change readings between visits.</li></ul>
<p><b>Measured points</b> show actual observations. A smoothed heat map estimates between them by interpolation: the colour between two points is calculated, not measured, and it is least reliable where points are sparse or a wall lies between them. Keep floors, visits, metrics, bands and incompatible acquisition settings separate. A missing sample must not appear as weak signal. Compare surveys only when they used the same device, band and metric.</p>
<p>Manually placed points are operator observations, not GPS fixes. Floor-plan coordinates have no geographic meaning without explicit registration.</p>
<p><b>Limitations:</b> A phone or laptop reports what its own radio received, with its own antenna and calibration; another device at the same spot can read several dB differently. A coverage map does not show capacity or interference.</p>
<p><b>Sources:</b> <a href="https://developer.android.com/reference/android/net/wifi/WifiInfo">Android Wi-Fi connection information</a>; <a href="https://developer.android.com/reference/android/telephony/CellIdentityLte">Android LTE cell identity</a>.</p>''',
            related_tools=('wifi_channels',), keywords=('heat map', 'BSSID', 'coverage map')),
    Article('wi-fi-channels-and-widths', 'Wi-Fi channels and widths', GROUP, '2026-12-21', '''<h2>Wi-Fi channels and widths</h2>
<p><b>Reviewed 2026-12-21.</b> Channel geometry for field planning in a U.S.-focused view, matching the Wi-Fi channel inspector.</p>
<table border="1" cellpadding="6"><tr><th>Band</th><th>20 MHz center (MHz)</th><th>Inspector channels</th><th>Notes</th></tr>
<tr><td>2.4 GHz</td><td>2407 + 5 × n</td><td>1–11</td><td>Channels are 5 MHz apart, so only 1, 6 and 11 do not overlap in a 1–11 plan.</td></tr>
<tr><td>5 GHz</td><td>5000 + 5 × n</td><td>36–64, 100–144, 149–165</td><td>52–64 and 100–144 require DFS in the U.S.</td></tr>
<tr><td>6 GHz</td><td>5950 + 5 × n</td><td>1–233, every 4th</td><td>U.S. band 5925–7125 MHz. Channel 1 = 5955 MHz; channel 233 = 7115 MHz.</td></tr></table>
<p>Regulatory values (recheck before operational use). Other regions allow different channels; many permit 2.4 GHz channels 12–13, and the EU 6 GHz allocation is 5945–6425 MHz.</p>
<h3>Widths</h3>
<p>Wider channels bond adjacent 20 MHz channels (40, 80, 160 MHz; 320 MHz in 802.11be, 6 GHz only). One 20 MHz <b>primary channel</b> carries beacons and management traffic. Wider channels raise peak rate but leave fewer non-overlapping channels, and spreading the same power over twice the bandwidth admits twice the noise power (about 3 dB less SNR). In 2.4 GHz a 40 MHz channel overlaps two of the three 1/6/11 channels.</p>
<h3>Overlap and sharing</h3>
<p>Devices on the <b>same</b> channel decode each other and take turns, so they share airtime. <b>Partially overlapping</b> channels (for example 1 and 3) cannot coordinate and act as interference. In 2.4 GHz, plan on 1, 6 and 11 rather than in-between channels.</p>
<h3>DFS</h3>
<p>On DFS channels an access point must check for radar before transmitting and must leave the channel if radar is detected. Clients follow the AP, so a radar event can look like a brief outage or an unexpected channel change.</p>
<h3>6 GHz discovery</h3>
<p>The <b>preferred scanning channels</b> (PSCs) are 6 GHz channels 5, 21, 37 … 229: every fourth 20 MHz channel, one per 80 MHz block (recheck before operational use). Clients may scan only PSCs, or learn of a 6 GHz AP from its 2.4 or 5 GHz radio (Reduced Neighbor Report). Standard-power 6 GHz operation in the U.S. requires automated frequency coordination (AFC); low-power indoor operation does not.</p>
<h3>In Veilbreaker</h3>
<p>Tools › <a href="veilbreaker://tool/wifi_channels">Wi-Fi channels</a>: choose a band and two channels to see each 20 MHz center, center separation and nominal overlap. For example, channels 1 and 6 are 25 MHz apart with no nominal overlap; 1 and 3 are 10 MHz apart with 10 MHz overlap. It does not show bonded widths, scan the air or check regulatory status.</p>
<p><b>Limitations:</b> Nominal 20 MHz footprints only. Real emissions spill beyond the nominal edges, and availability depends on regulatory domain, DFS/AFC, operating class, equipment and the current rules.</p>
<p><b>Sources:</b> <a href="https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-E/section-15.407">47 CFR 15.407 (U-NII bands, DFS)</a>; <a href="https://docs.fcc.gov/public/attachments/FCC-20-51A1.pdf">FCC 20-51, 6 GHz unlicensed use (5925–7125 MHz, AFC)</a>; <a href="https://eur-lex.europa.eu/eli/dec_impl/2021/1067/oj">Commission Implementing Decision (EU) 2021/1067, 5945–6425 MHz</a>; <a href="https://www.ieee802.org/11/">IEEE 802.11 Working Group</a>.</p>''',
            related_tools=('wifi_channels',),
            keywords=('Wi-Fi', 'channel', '2.4 GHz', '5 GHz', '6 GHz', 'DFS', 'PSC', 'preferred scanning channels', 'channel width', '40 MHz', '80 MHz', '160 MHz', 'overlap', 'U-NII')),
    Article('wi-fi-generations-and-standards', 'Wi-Fi generations and standards', GROUP, '2026-12-21', '''<h2>Wi-Fi generations and standards</h2>
<p><b>Reviewed 2026-12-21.</b> Maps marketing generation names to IEEE amendments and the features that matter in the field.</p>
<table border="1" cellpadding="6"><tr><th>Name</th><th>IEEE amendment</th><th>PHY label</th><th>Bands</th><th>Field-relevant additions</th></tr>
<tr><td>Wi-Fi 4</td><td>802.11n</td><td>HT</td><td>2.4, 5 GHz</td><td>MIMO spatial streams; 40 MHz channels.</td></tr>
<tr><td>Wi-Fi 5</td><td>802.11ac</td><td>VHT</td><td>5 GHz</td><td>80 and 160 MHz channels; 256-QAM; downlink multi-user MIMO.</td></tr>
<tr><td>Wi-Fi 6</td><td>802.11ax</td><td>HE</td><td>2.4, 5 GHz</td><td>OFDMA; 1024-QAM; uplink and downlink multi-user MIMO; BSS colouring; target wake time.</td></tr>
<tr><td>Wi-Fi 6E</td><td>802.11ax</td><td>HE</td><td>adds 6 GHz</td><td>Same amendment as Wi-Fi 6, extended to 6 GHz.</td></tr>
<tr><td>Wi-Fi 7</td><td>802.11be</td><td>EHT</td><td>2.4, 5, 6 GHz</td><td>320 MHz channels (6 GHz); 4096-QAM; multi-link operation (MLO).</td></tr></table>
<p>Generation names are Wi-Fi Alliance labels for the IEEE amendments. Feature support is optional or staged in many products: check the datasheet of the actual AP and client (recheck before operational use).</p>
<h3>What decides the link</h3>
<ul>
<li>A link uses the highest generation <b>both</b> ends support. A Wi-Fi 6E client on a Wi-Fi 5 AP connects as 802.11ac.</li>
<li>Wi-Fi 6E and later need both ends to support 6 GHz and the local rules to permit it.</li>
<li>Channel width, spatial streams, modulation and signal quality together set the PHY rate. The client and AP may each limit any of these.</li>
<li>One older or distant client uses more airtime per byte, which slows everyone sharing the channel.</li>
</ul>
<h3>Reading the label</h3>
<p>Operating-system tools name the PHY in use. Windows <code>netsh wlan show interfaces</code> reports a <b>Radio type</b> such as 802.11ax. Linux <code>iw dev &lt;interface&gt; link</code> shows the bit rate with MCS details (for example VHT-MCS or HE-MCS). A higher generation label alone does not mean higher throughput at that moment.</p>
<h3>In Veilbreaker</h3>
<ul>
<li>On Windows, each diagnostic run stores <code>wifi_radio_type</code>, <code>wifi_channel</code>, receive and transmit rates and signal quality percent. On Linux it stores SSID, frequency, RSSI in dBm and receive and transmit bit rates. Read them in <a href="veilbreaker://result/Metrics">Investigate › Metrics</a> (filter <code>wifi_</code>) or with <code>veilbreaker platform-info</code>.</li>
<li><a href="veilbreaker://tool/wifi_channels">Wi-Fi channels</a> compares 20 MHz channel footprints. See <a href="veilbreaker://reference/wi-fi-channels-and-widths">Wi-Fi channels and widths</a>.</li>
</ul>
<p><b>Limitations:</b> Headline rates are best-case aggregate PHY rates across all spatial streams; they are not field throughput, and this card does not quote them. Optional features, firmware and regulatory domain vary by product and region.</p>
<p><b>Sources:</b> <a href="https://www.ieee802.org/11/Reports/802.11_Timelines.htm">IEEE 802.11 official timelines</a>; <a href="https://www.ieee802.org/11/">IEEE 802.11 Working Group</a>; <a href="https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-E/section-15.407">47 CFR 15.407</a>.</p>''',
            related_tools=('wifi_channels',),
            keywords=('Wi-Fi 4', 'Wi-Fi 5', 'Wi-Fi 6', 'Wi-Fi 6E', 'Wi-Fi 7', '802.11n', '802.11ac', '802.11ax', '802.11be', 'HT', 'VHT', 'HE', 'EHT', 'OFDMA', 'MLO', 'radio type')),
    Article('troubleshooting-wi-fi-connected-but-slow', 'Troubleshooting: Wi-Fi connected but slow', GROUP, '2026-12-21', '''<h2>Wi-Fi: connected but slow</h2>
<p><b>Reviewed 2026-12-21.</b> Separates the radio link, shared airtime and the network beyond the access point.</p>
<h3>Symptom</h3>
<p>The client is associated and has an address, but pages load slowly, transfers are slow or calls break up.</p>
<h3>Checks</h3>
<ol>
<li>Is it Wi-Fi? Run the same test from a wired client on the same network, or from the same laptop on Ethernet.</li>
<li>Signal and link: note RSSI (dBm), band, channel and the receive and transmit link rate. Repeat nearer the AP.</li>
<li>Generation and width: check the radio type and channel width actually negotiated, not the AP's maximum.</li>
<li>Gateway first: compare latency and loss to the gateway with a remote target and DNS resolution.</li>
<li>Airtime: look for many networks on the same or partially overlapping channels; in 2.4 GHz prefer 1, 6 or 11.</li>
<li>Retries and utilisation from the AP or controller, if available.</li>
<li>Single-stream limit: if latency is high, check whether one TCP stream is window-limited.</li>
</ol>
<h3>What it means</h3>
<table border="1" cellpadding="6"><tr><th>Result</th><th>Points toward</th></tr>
<tr><td>Wired is also slow</td><td>Not Wi-Fi: uplink, WAN, DNS or server.</td></tr>
<tr><td>Weak RSSI, low link rate</td><td>Distance, obstructions or antenna geometry: the link falls back to slower, more robust rates.</td></tr>
<tr><td>Good RSSI, low throughput, high retries or utilisation</td><td>Interference or contention: many devices or neighbouring networks share the channel.</td></tr>
<tr><td>Good link, gateway latency high or erratic</td><td>Airtime contention or AP load; compare at quieter times.</td></tr>
<tr><td>Gateway fine, remote poor</td><td>Beyond the AP: WAN, ISP or remote server.</td></tr>
<tr><td>Throughput ≈ window ÷ RTT</td><td>The TCP window, not the radio, sets the ceiling.</td></tr></table>
<p>Link rate is the PHY signalling rate; application throughput is always lower because of protocol overhead and shared airtime.</p>
<h3>In Veilbreaker</h3>
<ul>
<li>Every diagnostic run includes the passive Wi-Fi collector: Linux reads <code>iw</code> (SSID, frequency, RSSI, bit rates); Windows reads <code>netsh</code> (SSID, BSSID, radio type, channel, rates, signal quality percent). Windows quality percent is not calibrated RSSI.</li>
<li>Investigate: select <b>Ping + DNS</b> and, if a server is configured, <b>Throughput</b>; <b>Run diagnostic</b> (<code>veilbreaker run --active --throughput</code>). Findings may show <b>Weak Wi-Fi client signal</b> or <b>Weak Wi-Fi signal indication</b>.</li>
<li><b>High Wi-Fi retry rate</b> and <b>High Wi-Fi channel utilization</b> appear only when those values are supplied in imported metrics (<b>Import metrics…</b> or <code>veilbreaker analyze FILE</code>).</li>
<li><a href="veilbreaker://result/Next%20tests">Next tests</a> may prepare a wired comparison; switching interfaces remains manual.</li>
<li>Tools: <a href="veilbreaker://tool/wifi_channels">Wi-Fi channels</a> for overlap; <a href="veilbreaker://tool/tcp_window_rate">TCP window rate</a> for the window ÷ RTT ceiling.</li>
</ul>
<h3>Escalate</h3>
<p>AP placement, channel plan and controller settings belong to the <b>network owner</b>; WAN faults to the <b>ISP or carrier</b>; client adapter or driver faults to the <b>equipment vendor</b>. Follow your organisation's escalation process. Attach the saved evidence ZIP, a readiness snapshot, wired versus Wi-Fi results, RSSI, channel and link rate, and the steps already tried.</p>
<p><b>Limitations:</b> Veilbreaker does not scan neighbouring networks or measure airtime natively. One run is a snapshot; Wi-Fi performance changes with load and movement.</p>
<p><b>Sources:</b> <a href="https://www.rfc-editor.org/rfc/rfc6349">RFC 6349, TCP throughput testing</a>; <a href="https://developer.android.com/reference/android/net/wifi/WifiInfo">Android WifiInfo (RSSI, link speed)</a>; <a href="https://www.ieee802.org/11/">IEEE 802.11 Working Group</a>.</p>''',
            related_tools=('wifi_channels', 'tcp_window_rate'),
            keywords=('Wi-Fi', 'slow', 'throughput', 'RSSI', 'link rate', 'bit rate', 'retries', 'congestion', 'channel utilization', 'airtime', 'TCP window', 'latency')),
    Article('troubleshooting-wi-fi-drops-and-roaming', 'Troubleshooting: Wi-Fi drops and roaming', GROUP, '2026-12-21', '''<h2>Wi-Fi: drops and roaming</h2>
<p><b>Reviewed 2026-12-21.</b> Tells a true disconnect from a roam between access points, and records which AP served the client.</p>
<h3>Symptom</h3>
<p>Calls cut out, sessions reset or the client briefly loses connection, often while moving or at particular spots.</p>
<h3>Checks</h3>
<ol>
<li>Scope: one client or many; one area or everywhere; one time of day or constant.</li>
<li>Record the BSSID, channel and RSSI before and after each event. An SSID is a network name; the BSSID identifies the AP radio.</li>
<li>BSSID changed: a roam. Check the RSSI at which the client left the old AP and the overlap between neighbouring APs.</li>
<li>BSSID unchanged but connection lost: a disconnect. Check signal at that spot, a channel change on the AP and the client's power-saving settings.</li>
<li>Channel changed on the same AP: check whether it is a DFS channel.</li>
<li>Consistency across APs: same SSID, security, and band settings on every AP.</li>
<li>After a roam: the address, gateway and DNS still work; a roam into another subnet or VLAN changes addressing.</li>
</ol>
<h3>What it means</h3>
<table border="1" cellpadding="6"><tr><th>Result</th><th>Points toward</th></tr>
<tr><td>Client stays on a weak AP while a stronger one is nearby</td><td>“Sticky” client roaming behaviour, or AP power and placement.</td></tr>
<tr><td>Drops at roam points only</td><td>Slow re-authentication or mismatched settings between APs; fast BSS transition (802.11r) support on both sides is a network-owner question.</td></tr>
<tr><td>Many clients drop together, AP channel changes</td><td>Possible DFS radar event or AP reboot.</td></tr>
<tr><td>Same BSSID, drops at one spot</td><td>Coverage gap or interference at that location.</td></tr>
<tr><td>Wi-Fi stays up, address or DNS fails after roam</td><td>Network configuration, not radio.</td></tr></table>
<h3>In Veilbreaker</h3>
<ul>
<li>On Windows each diagnostic run stores <code>wifi_bssid</code>, <code>wifi_channel</code> and signal quality from <code>netsh</code>. On Linux the run stores SSID, frequency and RSSI but <b>not</b> the BSSID; read it from the “Connected to” line of <code>iw dev &lt;interface&gt; link</code> and add it to the run note.</li>
<li>Run before and after moving, then <code>veilbreaker history</code> and <code>veilbreaker compare BEFORE AFTER</code>: on Windows a roam shows as a changed <code>wifi_bssid</code>; on Linux only a changed <code>wifi_freq_mhz</code> or RSSI may hint at one. Missing values are reported as not collected, not zero.</li>
<li>Surveys: <b>Attach mobile walk…</b> keeps the phone's cached Wi-Fi scan results (SSID, BSSID, frequency, RSSI) with each sample. These list APs the phone saw, not the one it was connected to, and their timestamps are independent of location. Veilbreaker preserves them but does not derive roam events; review the walk JSON included by <b>Export survey and all available evidence…</b>. Android throttles app scans, so results can be stale.</li>
<li>See <a href="veilbreaker://reference/survey-coverage-ap-identity-and-das">Survey coverage, AP identity and DAS</a> and <a href="veilbreaker://tool/wifi_channels">Wi-Fi channels</a>.</li>
</ul>
<h3>Escalate</h3>
<p>Roaming thresholds, AP power, channel plan and controller logs belong to the <b>network owner</b>; client roaming or driver behaviour to the <b>equipment vendor</b>. Follow your organisation's escalation process. Attach the saved evidence ZIP or survey export, a readiness snapshot, the times, places and BSSIDs before and after each drop, and the steps already tried.</p>
<p><b>Limitations:</b> Runs are snapshots and can miss short drops. Scan lists are cached and not proof of association. The AP or controller event log is the authoritative roam record.</p>
<p><b>Sources:</b> <a href="https://developer.android.com/develop/connectivity/wifi/wifi-scan">Android Wi-Fi scanning and throttling</a>; <a href="https://developer.android.com/reference/android/net/wifi/WifiInfo">Android WifiInfo (BSSID)</a>; <a href="https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-E/section-15.407">47 CFR 15.407 (DFS)</a>.</p>''',
            related_tools=('wifi_channels',),
            keywords=('Wi-Fi', 'drops', 'disconnect', 'roaming', 'BSSID', 'sticky client', 'DFS', 'handoff', 'access point', 'walk', 'survey')),
    Article('nearby-wi-fi-scan-reading-channel-congestion', 'Nearby Wi-Fi scan: reading channel congestion', GROUP, '2026-12-22', '''<h2>Nearby Wi-Fi scan: reading channel congestion</h2>
<p><b>Reviewed 2026-12-22.</b> How to read Investigate › Nearby Wi-Fi after a run with the Nearby Wi-Fi collector selected.</p>
<h3>In one line</h3>
<p>The scan lists every access point your adapter heard and counts how many share or overlap each channel. Fewer neighbours on your channel usually means more airtime for you.</p>
<h3>Where the data comes from</h3>
<p>Access points announce themselves in beacons several times a second. The operating system keeps a list of what the adapter heard: <code>netsh wlan show networks mode=bssid</code> on Windows and <code>nmcli device wifi list</code> on Linux. Veilbreaker reads that list. It sends nothing and does not join any network. Both systems return their most recent scan, which may be a few seconds or minutes old; Veilbreaker does not ask the adapter to scan.</p>
<h3>Reading the results</h3>
<ul><li><b>Network</b> is the SSID; a hidden network is shown as "(hidden network)" and counted once per BSSID.</li>
<li><b>BSSID</b> identifies one radio on one access point. One access point usually has a BSSID per band and per network name.</li>
<li><b>Signal quality %</b> is the driver's own quality figure. It is not dBm, and different adapters map it differently, so compare values from the same adapter only.</li>
<li><b>Band source</b> says whether the band was reported or inferred. Channel numbers 1, 5, 9, 13 and 149–177 exist in more than one band, so without a reported band they are placed only when the radio type rules out 6 GHz; otherwise the band is "Not reported" and the access point is left off the chart.</li></ul>
<h3>Same channel versus overlapping channel</h3>
<p>Access points on the <b>same</b> channel hear each other and take turns, so they share airtime. In 2.4 GHz, channels are 5 MHz apart, so channels less than five numbers apart <b>overlap</b> and interfere without coordinating. The chart shows both: solid bars for access points on the channel and a lighter stack for overlapping neighbours. Plan 2.4 GHz on 1, 6 and 11.</p>
<h3>What to try next</h3>
<p>If your channel is shared by many others, try the quietest of 1, 6 and 11, or move the connection to 5 GHz or 6 GHz. Re-scan from where people actually work; congestion changes from room to room.</p>
<p><b>Limitations:</b> A beacon count is not a measurement of airtime or utilisation: one busy neighbour can matter more than ten idle ones. Channel width is not reported by the scan, so footprints are nominal 20 MHz. Windows 11 24H2 and later need location permission for scan results; without it the list stays empty and Veilbreaker reports that the networks are unknown. Localized netsh output is not parsed.</p>
<p><b>Sources:</b> <a href="https://learn.microsoft.com/en-us/windows/win32/nativewifi/wi-fi-access-location-changes">Microsoft, Changes to API behavior for Wi-Fi access and location</a>; <a href="https://networkmanager.dev/docs/api/latest/nmcli.html">NetworkManager, nmcli reference</a>; <a href="https://www.ieee802.org/11/">IEEE 802.11 Working Group</a>.</p>''',
            related_tools=('wifi_channels',), keywords=('scan', 'BSSID', 'congestion', 'site survey', 'neighbor', 'channel overlap', 'SSID')),
)

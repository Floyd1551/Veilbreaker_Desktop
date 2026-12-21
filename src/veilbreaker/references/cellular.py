"""Cellular: channels, measurements, bands and troubleshooting.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'Cellular'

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
<p>Reference: <a href="https://developer.android.com/reference/android/telephony/CellSignalStrengthLte">Android LTE measurement API</a>, <a href="https://developer.android.com/reference/android/telephony/CellSignalStrengthNr">Android NR measurement API</a>.</p>''',
            related_tools=('signal_guide',), keywords=('signal quality',)),
)

"""Networking: addressing, MTU, throughput and troubleshooting.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'Networking'

ARTICLES = (
    Article('ipv4-cidr-and-ipv6-address-charts', 'IPv4 CIDR and IPv6 address charts', GROUP, '2026-10-30', '''<h2>Address planning</h2>
<table border="1" cellpadding="6"><tr><th>IPv4 prefix</th><th>Total addresses</th><th>Conventional host count</th></tr>
<tr><td>/24</td><td>256</td><td>254</td></tr><tr><td>/25</td><td>128</td><td>126</td></tr><tr><td>/26</td><td>64</td><td>62</td></tr><tr><td>/27</td><td>32</td><td>30</td></tr><tr><td>/28</td><td>16</td><td>14</td></tr><tr><td>/29</td><td>8</td><td>6</td></tr><tr><td>/30</td><td>4</td><td>2</td></tr><tr><td>/31</td><td>2</td><td>2 on point-to-point links</td></tr><tr><td>/32</td><td>1</td><td>Single-address route</td></tr></table>
<p>IPv6 addresses are 128 bits; a /64 contains 2^64 addresses. IPv6 has no broadcast address. An address count is not a claim that every address can be assigned under a particular deployment policy.</p>
<p>The subnet inspector accepts an interface address and normalizes its network. It does not discover hosts, validate leases or prove reachability.</p>
<p>References: <a href="https://www.rfc-editor.org/rfc/rfc4632">RFC 4632</a>, <a href="https://www.rfc-editor.org/rfc/rfc3021">RFC 3021</a>, <a href="https://www.rfc-editor.org/rfc/rfc4291">RFC 4291</a>.</p>''',
            related_tools=('subnet',), keywords=('prefix', 'subnet mask', 'host count')),
    Article('networking-dhcp-dns-mtu-and-test-sequence', 'Networking: DHCP, DNS, MTU and test sequence', GROUP, '2026-10-30', '''<h2>Separate radio quality from network service</h2>
<table border="1" cellpadding="6"><tr><th>Stage</th><th>Useful check</th></tr>
<tr><td>Link</td><td>Association, interface state, radio quality and negotiation.</td></tr><tr><td>Addressing</td><td>Address, prefix, default route and lease; DHCP failure is not automatically an RF fault.</td></tr><tr><td>Local path</td><td>Gateway reachability and loss; a blocked ICMP response alone does not prove failure.</td></tr><tr><td>Names</td><td>DNS resolution compared with direct-IP access.</td></tr><tr><td>Application path</td><td>Relevant service, authentication, latency and throughput under representative load.</td></tr></table>
<p>MTU limits an IP packet on a link. Path MTU is constrained along the route. TCP MSS describes TCP payload and depends on IP/TCP headers; encapsulation and options change the budget. Do not assume every path has a 1500-byte MTU or every packet has minimum headers.</p>
<p>Record test target and direction: a nearby server and a remote internet server answer different questions.</p>
<p>References: <a href="https://www.rfc-editor.org/rfc/rfc2131">DHCP</a>, <a href="https://www.rfc-editor.org/rfc/rfc1034">DNS</a>, <a href="https://www.rfc-editor.org/rfc/rfc1191">Path MTU discovery</a>.</p>''',
            related_tools=('mtu_mss', 'subnet'), keywords=('gateway', 'path MTU', 'MSS')),
    Article('ethernet-frame-mtu-and-wire-time', 'Ethernet frame, MTU and wire time', GROUP, '2026-10-30', '''<h2>Ethernet frame, MTU and wire time</h2>
<p>This example uses conventional untagged Ethernet II with a full 1500-byte IP packet. Each quantity describes a different boundary.</p>
<table border="1" cellpadding="6"><tr><th>Quantity</th><th>Bytes</th><th>Includes</th></tr><tr><td>IP MTU</td><td>1500</td><td>IP header and payload</td></tr><tr><td>MAC frame</td><td>1518</td><td>14-byte Ethernet header, IP packet, 4-byte FCS</td></tr><tr><td>Wire occupancy</td><td>1538</td><td>MAC frame plus 8-byte preamble/SFD and 12-byte interframe gap</td></tr></table>
<p>At 1 Gbit/s, this example occupies 12.304 microseconds of wire time: 1538 × 8 / 1,000,000,000 seconds. The interframe gap is idle time, not frame data. VLAN tags, padding, jumbo frames and other encapsulation alter sizes. Path MTU is not guaranteed to equal local MTU.</p>
<p><b>Limitations:</b> Nominal rate and occupancy exclude propagation, switching, queueing, coding and packet loss. This example is not an application-throughput guarantee.</p>
<p>Sources: <a href="https://www.rfc-editor.org/rfc/rfc894">RFC 894 (1984)</a>; <a href="https://www.rfc-editor.org/rfc/rfc6349">RFC 6349 (2011)</a>. Reference checked 2026-10-30.</p>''',
            related_tools=('serialization_delay', 'mtu_mss'), keywords=('interframe gap', 'preamble', 'frame size')),
    Article('tcp-throughput-window-bdp-and-loss', 'TCP throughput: window, BDP and loss', GROUP, '2026-12-21', '''<h2>TCP throughput: window, BDP and loss</h2>
<p><b>Reviewed 2026-12-21.</b> Planning arithmetic for one TCP connection. Every figure here is a calculated ceiling, not measured throughput.</p>
<p>Three separate limits cap a single TCP connection: the bottleneck path rate, the in-flight window divided by round-trip time (RTT), and the congestion response to packet loss. The smallest limit usually dominates; measured throughput is often lower still.</p>
<table border="1" cellpadding="6"><tr><th>Limit</th><th>Formula</th><th>Example at RTT 40 ms</th></tr>
<tr><td>Bandwidth-delay product (BDP)</td><td>rate × RTT ÷ 8 (bytes)</td><td>100 Mbit/s → 500,000 bytes must be in flight</td></tr>
<tr><td>Window limit</td><td>window × 8 ÷ RTT</td><td>65,535-byte window → ≈ 13.1 Mbit/s, whatever the link rate</td></tr>
<tr><td>Loss limit (Mathis)</td><td>(MSS ÷ RTT) × (1.22 ÷ √p)</td><td>MSS 1460 bytes: p = 0.0001 → ≈ 35.6 Mbit/s; p = 0.01 → ≈ 3.6 Mbit/s</td></tr></table>
<h3>Window and BDP</h3>
<p>The BDP is the amount of data that must be unacknowledged in flight to keep the path busy. The effective window is the smallest of the receiver's advertised window, the sender's congestion window and the sender's buffer. If it is smaller than the BDP, throughput cannot exceed window ÷ RTT. 65,535 bytes is the largest window without the TCP window-scale option; with window scaling (RFC 7323) the window can reach about 1 GiB.</p>
<h3>Loss: the Mathis approximation</h3>
<p>Mathis, Semke, Mahdavi and Ott (1997) showed that for Reno-style congestion avoidance with random, infrequent loss, rate ≈ (MSS/RTT)·(1.22/√p), where p is the packet loss probability. The constant 1.22 ≈ √(3/2) assumes every segment is acknowledged; with delayed ACKs (one ACK per two segments) it is about 0.87. Halving RTT doubles the ceiling; loss must fall to a quarter to double it. A small loss rate on a long path therefore matters: at 40 ms RTT and 0.01% loss the estimate is about 35.6 Mbit/s even on a gigabit link.</p>
<h3>Field use</h3>
<ul><li>Measure RTT and loss on the same path first (Investigate, <b>Ping + DNS</b> collector), then compute the BDP with the <a href="veilbreaker://tool/tcp_bdp">TCP bandwidth-delay product</a> tool.</li>
<li>Enter the effective window, RTT and path rate in the <a href="veilbreaker://tool/tcp_window_rate">TCP window throughput ceiling</a> tool. It computes window × 8 ÷ RTT and the smaller of that and the path rate; it does <b>not</b> include the loss term, so apply the Mathis estimate by hand.</li>
<li>Get MSS from the <a href="veilbreaker://tool/mtu_mss">MTU / TCP MSS</a> tool; tunnels and encapsulation reduce it.</li>
<li>Test each direction separately. Veilbreaker's <b>Throughput</b> collector runs iperf3 forward and then reverse (<code>-R</code>) to the configured server.</li>
<li>If one stream stays well below the path rate while several parallel streams (iperf3 <code>-P</code>) together go higher, that suggests a per-flow window or loss limit rather than link capacity. It is an inference, not proof.</li></ul>
<p><b>Limitations:</b> The Mathis model is an approximation for long bulk transfers in steady congestion avoidance; it ignores retransmission timeouts, slow start and bursty loss, which lower real throughput. Modern congestion control such as CUBIC (RFC 9438) or BBR responds to loss differently. Ping (ICMP) loss can differ from the loss TCP experiences. CPU, disk, application behavior, shaping and middleboxes can also limit throughput. See also <a href="veilbreaker://reference/latency-jitter-and-packet-loss">Latency, jitter and packet loss</a>.</p>
<p><b>Sources:</b> <a href="https://doi.org/10.1145/263932.264023">Mathis et al., The Macroscopic Behavior of the TCP Congestion Avoidance Algorithm, ACM SIGCOMM CCR 27(3), 1997</a>; <a href="https://www.rfc-editor.org/rfc/rfc3649">RFC 3649, HighSpeed TCP (standard TCP response function)</a>; <a href="https://www.rfc-editor.org/rfc/rfc7323">RFC 7323, TCP window scale</a>; <a href="https://www.rfc-editor.org/rfc/rfc6349">RFC 6349, TCP throughput testing</a>; <a href="https://www.rfc-editor.org/rfc/rfc9438">RFC 9438, CUBIC</a>.</p>''',
            related_tools=('tcp_window_rate', 'tcp_bdp', 'mtu_mss'),
            keywords=('TCP', 'throughput', 'window', 'BDP', 'bandwidth-delay product', 'RTT', 'packet loss', 'Mathis', 'MSS', 'window scaling', 'iperf3')),
    Article('latency-jitter-and-packet-loss', 'Latency, jitter and packet loss', GROUP, '2026-12-21', '''<h2>Latency, jitter and packet loss</h2>
<p><b>Reviewed 2026-12-21.</b> How to read delay, delay variation and loss, and what Veilbreaker's figures mean.</p>
<h3>Latency</h3>
<p>Ping measures round-trip time (RTT), which includes both directions and the far host's response time. One-way delay needs synchronized clocks at both ends; RTT is not necessarily twice the one-way delay because the two directions can take different paths and queues.</p>
<table border="1" cellpadding="6"><tr><th>Component</th><th>Driven by</th><th>Example</th></tr>
<tr><td>Propagation</td><td>Distance and medium</td><td>About 5 µs per km of fiber, one way</td></tr>
<tr><td>Serialization</td><td>Packet size ÷ link rate</td><td>1500 bytes at 10 Mbit/s = 1.2 ms; at 1 Gbit/s = 12 µs</td></tr>
<tr><td>Queueing</td><td>Load and buffer size</td><td>Varies from zero to large; the usual source of jitter</td></tr>
<tr><td>Processing</td><td>Devices along the path</td><td>Equipment-specific</td></tr></table>
<p>Use the <a href="veilbreaker://tool/latency_budget">One-way latency budget</a> and <a href="veilbreaker://tool/serialization_delay">Packet serialization delay</a> tools for calculated estimates; they are not measurements.</p>
<h3>Jitter</h3>
<p>"Jitter" is used loosely for packet delay variation, and the definitions differ. IPDV (RFC 3393) is the difference in delay between consecutive packets; PDV is each packet's delay relative to the minimum delay; RTP's interarrival jitter (RFC 3550) is a smoothed running estimate. RFC 5481 compares these forms. Numbers produced by different definitions or tools cannot be compared directly.</p>
<p>In Veilbreaker, <code>jitter_ms</code> comes from ping. On Linux it is the <code>mdev</code> spread that ping reports; on Windows it is the mean absolute difference between successive reply times. These are different statistics, so compare runs from the same platform.</p>
<h3>Percentiles, not just averages</h3>
<p>An average hides the tail that users feel. Report the median, 95th percentile, 99th percentile and maximum, together with the sample count. A percentile needs enough samples: eight pings cannot estimate a 95th or 99th percentile, and a 99th percentile needs well over 100 samples to mean anything.</p>
<h3>Packet loss</h3>
<p>Loss rate = lost ÷ sent. Always record how many were sent: with 8 probes each lost reply is 12.5 percentage points. Note whether losses come in bursts or are spread out. Routers may rate-limit ICMP replies they generate, so loss shown at an intermediate hop that does not continue to later hops is often not loss of forwarded traffic.</p>
<h3>In Veilbreaker</h3>
<ul><li>The <b>Ping + DNS</b> collector pings the default gateway 5 times and the configured ping target 8 times, recording gateway latency, end-to-end latency, packet loss and jitter. Read them in <a href="veilbreaker://result/Metrics">Metrics</a> and <a href="veilbreaker://result/Findings">Findings</a>.</li>
<li>A healthy gateway with high end-to-end latency points beyond the local network; high latency already at the gateway points to the local link, modem or radio scheduling.</li>
<li><code>veilbreaker test path --target &lt;host&gt;</code> (repeatable) runs staged latency and loss checks to the gateway, each given target and the public ping target.</li>
<li>Measure idle and again under load (for example with the <b>Throughput</b> collector) to see queueing delay.</li></ul>
<p><b>Limitations:</b> ICMP may be prioritized or rate-limited differently from application traffic. Short ping runs give coarse loss and no reliable tail statistics. A latency, jitter or loss figure does not by itself prove that an application will or will not work; check the application's own requirements.</p>
<p><b>Sources:</b> <a href="https://www.rfc-editor.org/rfc/rfc2681">RFC 2681, round-trip delay metric</a>; <a href="https://www.rfc-editor.org/rfc/rfc3393">RFC 3393, IPDV</a>; <a href="https://www.rfc-editor.org/rfc/rfc5481">RFC 5481, packet delay variation applicability</a>; <a href="https://www.rfc-editor.org/rfc/rfc3550">RFC 3550, RTP</a>; <a href="https://www.rfc-editor.org/rfc/rfc7680">RFC 7680, one-way loss metric</a>.</p>''',
            related_tools=('latency_budget', 'serialization_delay'),
            keywords=('latency', 'RTT', 'jitter', 'packet delay variation', 'PDV', 'IPDV', 'percentile', 'packet loss', 'ping', 'queueing', 'bufferbloat')),
    Article('troubleshooting-network-layer-by-layer', 'Troubleshooting: network layer by layer', GROUP, '2026-12-21', '''<h2>Troubleshooting: network layer by layer</h2>
<p><b>Reviewed 2026-12-21.</b> Work from the cable or radio upward; each layer depends on the one below it.</p>
<h3>Symptom</h3>
<p>No connectivity, or partial connectivity: some sites load and others do not, names fail, small requests work but large transfers or secure pages stall, or speed is far below expectation.</p>
<h3>Checks</h3>
<ol><li><b>Link:</b> cable seated or Wi-Fi/modem associated; interface state is up; link speed as expected.</li>
<li><b>Addressing:</b> an IPv4 and/or IPv6 address is present with the expected prefix.</li>
<li><b>Default route and gateway:</b> a default route exists and the gateway is inside the local subnet.</li>
<li><b>Gateway reachability:</b> ping the gateway; note loss and latency.</li>
<li><b>Beyond the gateway by IP:</b> ping a known public IP address.</li>
<li><b>DNS:</b> resolve a name and compare with direct-IP access.</li>
<li><b>MTU:</b> check interface MTU, then path MTU to the affected destination.</li>
<li><b>Application and throughput:</b> test the actual service and run iperf3 in both directions to a known server.</li></ol>
<h3>What it means</h3>
<ul><li>Interface down or no association: a physical, radio or power fault; nothing above it can work.</li>
<li>An IPv4 address in 169.254.0.0/16 is a link-local address: no DHCP lease was obtained. A wrong prefix or gateway outside the subnet points to configuration; check it in the <a href="veilbreaker://tool/subnet">IPv4 / IPv6 subnet inspector</a>.</li>
<li>No default route: traffic has nowhere to go beyond the local subnet.</li>
<li>Gateway unreachable: the fault is at or before the local gateway (VLAN, addressing, cabling, router or modem handoff). Some gateways ignore ping, so a lack of reply alone is not proof.</li>
<li>Gateway reachable, public IP not: the fault is upstream (router WAN side, carrier, satellite link, firewall).</li>
<li>Public IP works, names fail or are slow: DNS resolver or its path.</li>
<li>Small packets work, large transfers stall: suspect MTU, tunnel overhead or blocked ICMP needed for path MTU discovery.</li>
<li>All of the above pass but service is slow: look at loss, RTT, window limits and the server; see <a href="veilbreaker://reference/tcp-throughput-window-bdp-and-loss">TCP throughput</a>.</li></ul>
<h3>In Veilbreaker</h3>
<ul><li><code>veilbreaker platform-info</code> shows native collector output without active tests: default-route interface, gateway, interface state, MTU and IPv4/IPv6 presence (link speed on Windows).</li>
<li><a href="veilbreaker://configuration/Network">Configuration › Network</a>: set <b>Ping target</b>, <b>DNS test host</b>, <b>Throughput server (optional)</b> and <b>Throughput port</b>, then <b>Save connection settings</b>.</li>
<li>On Investigate select <b>Ping + DNS</b> (and <b>Throughput</b> if a server is set), press <b>Check selected test readiness</b>, then <b>Run diagnostic</b>. Readiness confirms the ping executable and targets are configured; it does not test reachability.</li>
<li>Read <a href="veilbreaker://result/Findings">Findings</a>, <a href="veilbreaker://result/Metrics">Metrics</a> and <a href="veilbreaker://result/Collection%20notes">Collection notes</a> (for example "No default route reported").</li>
<li>CLI: <code>veilbreaker run --active</code>; <code>veilbreaker test path --target &lt;IP&gt;</code> (repeatable) for staged gateway, target and public checks; <code>veilbreaker test pmtu &lt;target&gt;</code> searches don't-fragment ping payloads from 1200 to 1472 bytes on Linux or Windows and reports an estimated IPv4 path MTU (payload + 28 bytes).</li>
<li>Use the <a href="veilbreaker://tool/mtu_mss">MTU / TCP MSS</a> tool to see what tunnel overhead leaves for TCP.</li></ul>
<h3>Escalate</h3>
<p>Local link, VLAN, DHCP, DNS servers and firewall belong to the <b>network owner</b>. A reachable gateway with no path beyond it usually belongs to the <b>ISP</b> or carrier (or Starlink support for a Starlink link). A failed device or port belongs to the equipment vendor. Follow your organisation's escalation process. Attach the saved evidence ZIP (<b>Save evidence ZIP…</b>), the readiness snapshot from <a href="veilbreaker://configuration/Readiness">Configuration › Readiness</a>, the targets used, and the steps already tried with their UTC times and results.</p>
<p><b>Limitations:</b> Ping and DNS checks test specific targets only; a filtered ICMP reply or one slow resolver does not prove a general outage. The path MTU test reports nothing useful when ICMP is blocked along the path. Passing every check does not prove an application will work.</p>
<p><b>Sources:</b> <a href="https://www.rfc-editor.org/rfc/rfc1122">RFC 1122, host requirements</a>; <a href="https://www.rfc-editor.org/rfc/rfc2131">RFC 2131, DHCP</a>; <a href="https://www.rfc-editor.org/rfc/rfc3927">RFC 3927, IPv4 link-local addresses</a>; <a href="https://www.rfc-editor.org/rfc/rfc1191">RFC 1191, path MTU discovery</a>; <a href="https://www.rfc-editor.org/rfc/rfc1034">RFC 1034, DNS</a>.</p>''',
            related_tools=('subnet', 'mtu_mss', 'tcp_window_rate'),
            keywords=('troubleshooting', 'no internet', 'link', 'DHCP', 'gateway', 'default route', 'DNS', 'MTU', 'path MTU', 'ping', 'iperf3', '169.254')),
    Article('common-ports-for-field-diagnostics', 'Common ports for field diagnostics', GROUP, '2026-12-21', '''<h2>Common ports for field diagnostics</h2>
<p><b>Reviewed 2026-12-21.</b> Port numbers that field tests commonly depend on. A port number is a convention: a listener on a port is not proof of which service is running.</p>
<table border="1" cellpadding="6"><tr><th>Port</th><th>Transport</th><th>Service</th><th>Field note</th></tr>
<tr><td>22</td><td>TCP</td><td>SSH</td><td>Remote management of equipment.</td></tr>
<tr><td>53</td><td>UDP and TCP</td><td>DNS</td><td>TCP is used for large responses; blocking it can break some lookups.</td></tr>
<tr><td>67 / 68</td><td>UDP</td><td>DHCP: 67 server, 68 client</td><td>A second, unintended DHCP server on a segment can hand out wrong addresses or gateways.</td></tr>
<tr><td>80</td><td>TCP</td><td>HTTP</td><td>Captive portals and plain web pages.</td></tr>
<tr><td>123</td><td>UDP</td><td>NTP</td><td>A wrong clock can make certificate checks fail and timestamps disagree.</td></tr>
<tr><td>161 / 162</td><td>UDP</td><td>SNMP: 161 agent, 162 notifications</td><td>Device monitoring.</td></tr>
<tr><td>443</td><td>TCP; UDP for HTTP/3</td><td>HTTPS</td><td>HTTP/3 runs over QUIC on UDP; where UDP 443 is blocked, clients normally fall back to HTTP/2 or HTTP/1.1 over TCP.</td></tr>
<tr><td>546 / 547</td><td>UDP</td><td>DHCPv6: 546 client, 547 server/relay</td><td>IPv6 address and option assignment.</td></tr>
<tr><td>853</td><td>TCP</td><td>DNS over TLS</td><td>Encrypted DNS may bypass the local resolver.</td></tr>
<tr><td>5201</td><td>TCP (UDP with <code>-u</code>)</td><td>iperf3 default</td><td>Software default, changeable with <code>-p</code>. Veilbreaker's default <b>Throughput port</b>.</td></tr>
<tr><td>9200</td><td>TCP</td><td>Starlink dish local management (gRPC)</td><td>Veilbreaker's default Starlink endpoint is 192.168.100.1:9200. It sends read-only status requests only.</td></tr></table>
<p><b>Ranges (IANA):</b> 0–1023 system ports, 1024–49151 user ports, 49152–65535 dynamic or private ports. Ping uses ICMP, which has no ports; a firewall can allow TCP/UDP traffic while blocking ICMP, or the reverse.</p>
<h3>Using the table</h3>
<ul><li>Confirm the transport as well as the number: DNS on TCP 53 and UDP 53 are separate firewall rules.</li>
<li>When one service fails and others work, compare it against the same port from another network before blaming the radio link.</li>
<li>In Veilbreaker, change the iperf3 port in <a href="veilbreaker://configuration/Network">Configuration › Network</a> and the Starlink <b>Terminal host</b> and <b>Management port</b> in <a href="veilbreaker://configuration/Starlink">Configuration › Starlink</a>. <code>veilbreaker starlink doctor</code> checks the Starlink backend and local management reachability.</li></ul>
<p><b>Limitations:</b> Registered assignments describe convention, not what a particular device runs; vendors may use other ports, and the same number may be used by unrelated software. Recheck vendor documentation before configuring firewalls (recheck before operational use). Only test ports on networks you are authorized to diagnose.</p>
<p><b>Sources:</b> <a href="https://www.iana.org/assignments/service-names-port-numbers/service-names-port-numbers.xhtml">IANA Service Name and Transport Protocol Port Number Registry</a>; <a href="https://www.rfc-editor.org/rfc/rfc6335">RFC 6335, port ranges</a>; <a href="https://www.rfc-editor.org/rfc/rfc1035">RFC 1035, DNS</a>; <a href="https://www.rfc-editor.org/rfc/rfc7766">RFC 7766, DNS over TCP</a>; <a href="https://www.rfc-editor.org/rfc/rfc2131">RFC 2131, DHCP</a>; <a href="https://www.rfc-editor.org/rfc/rfc5905">RFC 5905, NTPv4</a>; <a href="https://www.rfc-editor.org/rfc/rfc9110">RFC 9110, HTTP semantics</a>; <a href="https://www.rfc-editor.org/rfc/rfc9114">RFC 9114, HTTP/3</a>; <a href="https://www.rfc-editor.org/rfc/rfc8415">RFC 8415, DHCPv6</a>; <a href="https://www.rfc-editor.org/rfc/rfc7858">RFC 7858, DNS over TLS</a>; <a href="https://software.es.net/iperf/invoking.html">iperf3 documentation</a>.</p>''',
            related_tools=('subnet',),
            keywords=('port', 'TCP', 'UDP', 'DNS 53', 'DHCP 67 68', 'NTP 123', 'HTTPS 443', 'iperf3 5201', 'Starlink 9200', 'firewall', 'IANA')),
    Article('path-trace-finding-where-loss-begins', 'Path trace: finding where loss begins', GROUP, '2026-12-22', '''<h2>Path trace: finding where loss begins</h2>
<p><b>Reviewed 2026-12-22.</b> How to read Investigate › Path trace after a run with the Path trace collector selected.</p>
<h3>In one line</h3>
<p>Loss that starts at one hop and continues all the way to the destination points at that hop or the link into it. Loss that appears at one router and disappears again further on is that router ignoring probes, not lost traffic.</p>
<h3>How the trace works</h3>
<p>Every IP packet carries a hop limit (TTL). <code>tracert</code> on Windows and <code>traceroute</code> on Linux send probes (ICMP echo on Windows, UDP by default on Linux) with a hop limit of 1, 2, 3 and so on; each router that drops a probe for running out of hops sends back an ICMP "time exceeded" message, which reveals its address. Veilbreaker runs the trace once (at most 20 hops, without name lookups), then sends ten echo requests to each router that answered, in parallel, to measure loss and delay per hop. This is the same idea as MTR and PingPlotter, compressed into one short window.</p>
<h3>Reading the table</h3>
<ul><li><b>Loss that persists:</b> if hop 5 shows 30% and every later hop, including the destination, shows about 30% or more, the problem is at hop 5 or on the link between hops 4 and 5. Those rows are tinted amber.</li>
<li><b>Loss at one router only:</b> if hop 5 shows 60% but hops 6 onward are clean, hop 5 is rate-limiting its own replies. Traffic passing through it is fine. The Loss % cell says "probe replies limited".</li>
<li><b>No reply (hidden hop):</b> some routers never answer probes. That is unknown, not 0% and not 100%.</li>
<li><b>Hop 1</b> is your own gateway. Loss that starts there is the local link: Wi-Fi, cable, or the router itself.</li></ul>
<h3>Why routers answer slowly</h3>
<p>Routers forward traffic in hardware but answer probes in software, at low priority and often rate-limited. A high or jittery delay at one hop that does not carry on to later hops is that router's control plane being busy, not your traffic waiting. The return path can also differ from the outbound path (asymmetric routing), so a hop's delay can include a different route back.</p>
<h3>What to send to a provider</h3>
<p>Export the evidence: the trace rows, the time of day, the target, and an application-level result (throughput or a ping to the destination) that shows the loss is real. Name the first hop where loss starts and persists, and say whether it repeats at different times.</p>
<p><b>Limitations:</b> One trace is a short sample; intermittent loss can be missed, so repeat it at different times. ICMP deprioritisation means per-hop loss is only meaningful when it continues to the destination. Some networks filter traceroute probes entirely, so a trace that does not reach the destination does not prove the destination is down. The trace is sent toward the configured public ping target, and each router that answers it then receives ten echo requests. On Windows, when ping prints its summary in another language, loss is calculated from the echo replies counted and labelled as calculated; if ping cannot finish, the loss for that hop stays unknown and the summary says where loss begins is unknown.</p>
<p><b>Sources:</b> <a href="https://www.rfc-editor.org/rfc/rfc1393">RFC 1393, Traceroute Using an IP Option</a>; <a href="https://www.rfc-editor.org/rfc/rfc792">RFC 792, Internet Control Message Protocol</a>; <a href="https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/tracert">Microsoft, tracert command reference</a>; <a href="https://www.bitwizard.nl/mtr/">MTR project</a>.</p>''',
            related_tools=('subnet',),
            keywords=('traceroute', 'tracert', 'MTR', 'hop', 'packet loss', 'TTL', 'ICMP', 'deprioritise', 'PingPlotter')),
)

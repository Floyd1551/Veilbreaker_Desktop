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
)

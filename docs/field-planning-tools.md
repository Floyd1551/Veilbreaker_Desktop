# Offline field planning tools

The Tools workspace includes four additional calculators. Search by **MTU**, **BDP**,
**fiber**, or **PoE**, then open the matching card. Results can be copied or saved as a
text or JSON calculation snapshot. They use operator-entered specifications and are
marked **calculated estimate**; no diagnostic capture or survey measurement is created.

| Tool | Inputs | Result and use |
| --- | --- | --- |
| MTU / TCP MSS | Link MTU, IP and TCP header bytes, outer encapsulation bytes | Effective IP MTU and TCP payload limit. Enter 20 bytes for a basic IPv4 header or 40 for a basic IPv6 header; account for options and tunnel overhead explicitly. This does not discover path MTU. |
| TCP bandwidth-delay product | Target rate in Mbit/s and round-trip time in ms | In-flight bytes and MiB needed to fill the path at those assumptions. This is not a throughput prediction. |
| Fiber optical power budget | Minimum TX power, receiver sensitivity, length, attenuation, connector and splice losses, reserve | Estimated path loss, receiver power and margin after reserve. Negative margin flags a planning shortfall. Confirm actual components, wavelength and installed link separately. |
| PoE source power budget | Total PSE supply, existing commitments, planned device demand, unallocated reserve | Source headroom after the planned device and count of further equal-demand devices that fit. This does not establish per-port class or delivered PD power through cable. |

Fiber and PoE results include labeled native schematic flows highlighting the main
power and margin values. The text snapshot contains the complete inputs, outputs and
assumptions. Both diagrams are explicitly labeled as entered specifications, not
measured equipment.

## Geographic and antenna calculators

Search by **bearing**, **coordinates**, **UTM**, **DMS** or **downtilt**.

| Tool | Inputs | Result and use |
| --- | --- | --- |
| Distance and bearing | Two latitude/longitude positions | Great-circle distance and the true bearing each way, on the same mean-Earth sphere that cell and structure distances use. Bearings are true, not magnetic: apply local declination before using a compass. |
| Coordinates: decimal degrees to DMS, DDM and UTM | Latitude and longitude | Degrees-minutes-seconds, degrees-decimal-minutes and UTM zone, band, easting and northing on WGS 84, including the Norway and Svalbard zone exceptions. Outside 80° S to 84° N, UTM is not given. |
| Coordinates: DMS to decimal degrees | Degrees, minutes, seconds and hemisphere (1 or −1) | Signed decimal degrees. |
| Antenna downtilt and beam footprint | Antenna and target heights, ground difference, distance, vertical beamwidth | Tilt that aims the beam centre at the target and where the −3 dB beam edges reach level ground. Flat-earth geometry; real patterns and terrain differ. |

Positions are taken as WGS 84; NAD 83 coordinates in CONUS differ by about 1–2 m.

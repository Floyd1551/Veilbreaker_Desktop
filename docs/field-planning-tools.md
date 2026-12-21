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

## December 21, 2026 development expansion

Development increment, 2026-12-21, branch `codex/field-planning-tools-dec21`, based on published handoff `90a4e7a`. This adds six calculators and five reference pages to the existing offline Tools workspace. It does not update the installed application or claim a new packaged release.

## Using the workbench

Choose **Tools**, search for a subject, then open its card. Calculators and references open in independent tabs. Enter the relevant specifications and choose **Calculate**. A schematic, numerical results, inputs, method and limitations describe the same calculation. Editing an input clears the previous result and schematic.

| Calculator | Useful field question | Important distinction |
| --- | --- | --- |
| RF passive loss stack | How much of the input power reaches this particular cable/splitter/attenuator route? | Enter each route's specified loss once. A splitter's full insertion loss may already include power division. |
| SNR and SINR margin | How does aggregate interference affect margin above an entered SINR requirement? | Add noise/interference in linear power, using the same reference point, bandwidth and time basis. |
| One-way Doppler shift | What signed frequency offset follows from relative radial motion? | Positive speed is closing; negative is receding. This is a first-order one-way model. |
| Far-field power density | How does directional EIRP spread with distance, under a plane-wave far-field assumption? | The inverse-square schematic is a calculation, not a measured RF map, near-field model or compliance check. |
| Cable propagation delay | How long does a signal take to travel along a specified medium? | Velocity factor is a fraction of vacuum light speed. Transit time is distinct from serialization, queueing and measured RTT. |
| Optical attenuator window | Can a fixed added attenuation avoid receiver overload while preserving weak-signal reserve? | Use worst-case transmitter/path bounds and both receiver limits. A negative headroom explicitly means no feasible interval. |

For an optical example, transmitter −6 to +2 dBm and existing path loss 2–6 dB give receive extremes −12 to 0 dBm. With sensitivity −20 dBm, maximum input −3 dBm and 3 dB reserve, an ideal added attenuation of 3–5 dB satisfies both bounds. Component tolerance must fit inside that interval. More attenuation is not automatically better.

## Preserve and apply results

- **Copy result with inputs** retains numerical outputs, units, method and limitations.
- **Save result** supports the existing text and version-1 JSON snapshots.
- **Save preset** stores operator-entered inputs. Reloading a preset clears the prior result and requires a new calculation; full numeric precision is retained.
- Attach a saved JSON calculation through the survey's existing calculation-attachment workflow. Recalculation validates its metadata and values. The original run's measurements remain separate and unchanged.
- An old saved FSPL/link-budget snapshot remains supported. These new tool IDs require a build that includes this increment; they do not become live evidence or change the capture schema.

## New offline reading

The five pages cover passive loss/splitter planning, SNR/interference/noise, Doppler/far-field density, propagation versus serialization, and optical receiver windows. Each includes a worked example, table, schematic, assumptions, practical next checks, related tools, source information and a checked date. No page needs a remote image or script. Source hyperlinks are optional background and may open the external browser when explicitly selected.

The source catalog now contains **31 numeric calculators**, three inspectors, one Wi-Fi planner and **16 reference pages**, for **51 discovery records**. Mobile's separate catalog is unchanged.

## Methods and limitations

The optical receiver limits and specifications remain operator inputs; [Cisco's CWDM SFP data sheet](https://www.cisco.com/c/en/us/products/collateral/interfaces-modules/cwdm-transceiver-modules/product_data_sheet09186a00801a557c.pdf) illustrates separate sensitivity and maximum-input requirements. Passive loss guidance cites [Mini-Circuits AN-10-006](https://www.minicircuits.com/appdoc/AN10-006.html). Noise-power addition references [Analog Devices](https://www.analog.com/en/resources/technical-articles/redefining-role-of-adcs-in-wireless.html).

Doppler uses the [NASA nonrelativistic relationship](https://imagine.gsfc.nasa.gov/features/yba/M31_velocity/spectrum/doppler_more.html). Propagation uses exact vacuum light speed 299792458 m/s and an entered velocity factor. Electric field uses vacuum impedance 376.730313412 ohms from [2022 CODATA, Table XXXIII](https://physics.nist.gov/cuu/pdf/RevModPhys.97.025002.pdf); that impedance is not an exact defining constant. Density follows the free-space relationship discussed in [NIOSH's wireless tutorial](https://archive.cdc.gov/www_cdc_gov/niosh/mining/content/emergencymanagementandresponse/commtracking/advcommtrackingtutorialb.html). [Fluke's propagation-delay note](https://de.flukenetworks.com/knowledge-base/dtx-cableanalyzer/propagation-delay) explains cable delay and velocity factor.

Every result is a **calculated estimate**. Sources, numerical checks and source UI rendering do not qualify a particular modem, installed RF path, optical link, antenna, terrain path or propagation environment.

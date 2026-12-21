# Calculator charts and offline field library — design

Date: 2026-12-21 · Owner approval: approved in conversation ("That sounds right, run with it") · Branch: `claude/sleepy-maxwell-cb546k`

## Intent

An operator working in the field should get from a symptom ("throughput is low but signal is strong", "Starlink keeps dropping", "the SDR is not found") to what to check and what the numbers mean, without leaving Veilbreaker Desktop. Two parts:

1. **Calculator charts.** Calculators show their result as a picture where a picture helps, especially how the answer moves as one input changes.
2. **Field library.** The built-in references grow from 11 short notes into a grouped, searchable library of about 30–40 topics, with symptom-led troubleshooting guides that link to the calculators and workspaces.

## Goals

- Every calculator where a chart adds understanding gets one (list below).
- Charts are computed from the same calculation code the calculator uses, so a chart can never disagree with the displayed result.
- The library is grouped, searchable across full text, and cross-linked: topic → calculator/workspace, calculator → related topics.
- Troubleshooting guides follow one pattern: symptom → ordered checks → what each result means → which Veilbreaker tool or test to run → when to stop and escalate.
- Everything works offline. External source links stay optional ("links require internet").

## Non-goals

- No live redraw while typing (see Decisions).
- No new collectors, measurements or analysis. No changes to reports, saved evidence, `android-companion/`, shared data contracts or the version number.
- No new third-party dependencies: charts are drawn with Qt (`QPainter`), as the existing diagrams are.
- No online content fetching or auto-updating references.

## Anti-goals (failure even if it works)

- A chart that looks like a measurement. Every chart says it is calculated from entered values.
- Reference content that is wrong, invented or unsourced. A shorter, correct library beats a longer, unreliable one.
- Content about transmitting, jamming, interception, bypassing controls or interfering with others. Troubleshooting is receive-side and diagnostic only, consistent with the operating directive.
- Text that hides uncertainty. Thresholds and "typical" values are labelled as planning guidance, not pass/fail truth.

## Constraints

- PySide6/Python architecture and the charcoal-and-teal palette (`gui.STYLE` colours). Keep the workspaces as they are; this work lives in Tools.
- Existing tests are not weakened. Existing reference titles, their review stamps (`2026-10-30`), sources and "Limitations" text stay; existing reference value tests keep passing.
- Measured, calculated, estimated, inferred and operator-entered information stay distinct.
- This environment cannot reach standards sites, so source links cannot be re-verified live here. Content is limited to well-established facts that can be stated confidently. Values from standards or datasheets are labelled "recheck before operational use", as the existing notes do.

## Approaches considered

1. **Charts: one chart module fed by the calculation functions (chosen).** A pure `chart_data(snapshot)` builds series by re-running `field_tools.calculate` across a sweep of one input, then a single painter widget renders a few chart kinds. Consistent by construction and easy to test without a display.
   - *Alternative:* hand-coded formulas per chart. Rejected: duplicates the maths and can drift from the calculator.
   - *Alternative:* a plotting library (matplotlib/pyqtgraph). Rejected: new heavy dependency, packaging cost on Windows, different look.
2. **Library: structured articles in Python modules (chosen).** A `references` package with one module per group, each article a small record (slug, title, group, reviewed date, HTML body, related tools, related articles, keywords). Python modules package with the existing build without new data-file rules.
   - *Alternative:* Markdown/JSON data files. Rejected for now: needs packaging rules and a parser, and adds no value over typed records.
3. **Content drafting:** agents draft groups in parallel under strict accuracy rules; Claude reviews every article before it lands. (Owner allowed agents.)

## Decisions

### Calculator charts

- **When charts update (Claude's call):** charts redraw each time Calculate succeeds and clear when inputs change, exactly as results do today. Reason: the app's rule is that a shown result corresponds to an explicit Calculate (loaded presets require a new Calculate). Live redraw would show results nobody asked for.
- **Placement:** below the existing diagrams, above the result text. Existing `RFDiagram` and `EngineeringDiagram` stay unchanged (tests depend on them); the chart supplements them.
- **Labelling:** every chart carries "Calculated from entered values · not a measurement". Axes are labelled with units. The entered point is marked and annotated with the calculator's own output value.
- **Accessibility:** the chart widget has an accessible name and an accessible description summarising the marked value, like the existing diagrams.
- **Chart per calculator:**

| Calculator | Chart |
|---|---|
| Power dBm→mW/W, mW→dBm/W, W→dBm/mW | Log-scale power ladder (dBm and W side by side, common reference marks) with the entered value marked |
| Wavelength | Frequency band strip (ITU bands, log scale) with the point marked; full-, half- and quarter-wave lengths annotated |
| Free-space path loss | Loss against distance (log distance), entered point marked, "+6 dB per doubling" annotated |
| EIRP | Waterfall: TX power → +antenna gain → −feed loss → EIRP |
| Link budget / fade margin | Waterfall: TX power, gains, losses, received level, against the receiver sensitivity line; margin shown as a bar (shortfall in amber) |
| Thermal noise floor | Noise floor against bandwidth (log), with the noise-figure offset line, point marked |
| Cable / feed loss | Loss against length, point marked |
| Return loss / VSWR and VSWR → return loss | Reflected power (%) against VSWR curve, point marked |
| Linear polarization mismatch | Relative power against angle (0–90°), point marked |
| MTU / TCP MSS | Packet layout bar: encapsulation, IP header, TCP header, payload (MSS) to scale within MTU |
| TCP bandwidth-delay product | Required window against RTT for the entered bandwidth, point marked |
| TCP window throughput ceiling | Throughput ceiling against RTT for the entered window, capped by path rate, point marked |
| One-way latency budget | Stacked bar of the five components with total |
| Others (Fresnel, curvature, cascade NF, aperture, receiver sensitivity, serialization delay, fiber, PoE, battery) | Keep their existing diagrams; no new chart |

- **Step charts (Claude's call):** waterfalls and layout bars (EIRP, link budget, MTU/MSS, latency budget) rebuild their intermediate steps from the snapshot's inputs in the chart module. Calculator outputs and saved text/JSON are unchanged. For each, a test asserts that the chart's final value equals the calculator's own output.
- **Sweep rules:** sweep ranges are derived from the entered value (for example 1/10× to 10× on log axes, clamped to each field's valid range). Points where the calculation raises are skipped, not plotted as zero.

### Field library

- **Groups and topics** (about 30–40; titles may be adjusted while writing):
  - *RF fundamentals:* RF power and decibels (existing, expanded); frequency, wavelength and band names; antennas (gain, dBi/dBd, beamwidth, polarization); coax cables and connectors; VSWR, return loss and matching; RF thermal noise and receiver noise figure (existing); propagation: Fresnel, obstacles and materials (existing); path loss and fade margin; finding interference and noise sources (receive-side).
  - *Cellular:* cellular channel numbering (existing); wireless measurements (existing, expanded with reporting ranges); cellular bands in the bundled U.S. data (rendered from the bundled band data, not new facts); troubleshooting: strong signal but slow, no service or registration, unstable or frequent cell changes, modem not detected.
  - *Wi-Fi:* channels and widths (2.4/5/6 GHz); generations and standards; survey coverage, AP identity and DAS (existing); troubleshooting: connected but slow, drops and roaming, DFS channel changes.
  - *Satellite and GNSS:* Starlink terminal basics (field of view, obstructions, power, what Veilbreaker reads); Starlink troubleshooting (obstructed, high latency, outages); GNSS basics for surveys (fix types, accuracy, multipath).
  - *SDR:* SDR basics (sample rate, bandwidth, gain stages, overload, DC spike and spurs); HackRF One receive limits as used here; reading a spectrum display (resolution, noise floor, median vs maximum traces); troubleshooting: device not found, overload, nothing visible.
  - *Networking:* IPv4 CIDR and IPv6 charts (existing); DHCP, DNS, MTU and test sequence (existing); Ethernet frame, MTU and wire time (existing); TCP throughput (window, BDP, loss); latency, jitter and loss; a layer-by-layer troubleshooting ladder; common ports and services used in field diagnostics.
  - *Power and fiber:* PoE power (existing); fiber optics loss and power budget (existing); fiber connectors and inspection; field power (batteries, Wh, inverters, runtime).
  - *Field procedures:* evidence-first field method (change one variable, repeat, record); site survey checklist; glossary of units and abbreviations.
- **Article format:** title; group; "Reviewed 2026-12-21" (existing articles keep their 2026-10-30 stamp and add the new one if expanded); body sections; **Try** / checks; **Limitations**; **Sources** (named primary sources: 3GPP/ETSI, IETF RFCs, IEEE, ITU-R, FCC, manufacturer documentation). Troubleshooting guides use the symptom → checks → meaning → tool → escalate pattern.
- **Cross-links:** inside article HTML, `veilbreaker://tool/<calculator key or inspector id>` and `veilbreaker://reference/<slug>` open the calculator tab or article inside the app; `https://` links open externally. Unknown internal links are a test failure.
- **Links beyond Tools (Claude's call):** guides also link to the rest of the app: `veilbreaker://workspace/<name>`, `veilbreaker://result/<Investigate section>` and `veilbreaker://configuration/<section>`. They route through the existing `MainWindow.show_workspace`, `show_result` and `show_configuration`, from both the pinned library viewer and opened article tabs. CLI commands (for example `veilbreaker modem drivers`) appear as text, not links. Every internal link must resolve to a real workspace, section, tool or article; tests enforce this.
- **Escalation wording (Claude's call):** guides end with who owns the fault (carrier, Starlink support, equipment vendor, network owner) and "follow your organisation's escalation process". They also say what to attach: the saved evidence ZIP, the readiness snapshot and the steps already tried. No organisation-specific process is assumed; the owner can supply one later.
- **Calculator → library:** each calculator shows a "Related references" line listing articles whose `related_tools` include it.
- **UI:** the pinned "References && charts" tab keeps its name and position. Its search box and drop-down become a search box above a grouped topic list (group headings, like the section lists) beside the article viewer. Search matches full text; selecting a result scrolls the viewer to the first match.
- **Search everywhere:** each article is a registry record so the Tools search and the command palette (Ctrl+K) find it. Categories become RF, Cellular, Wi-Fi, Satellite & GNSS, SDR, Networking, Fiber & Power, Field procedures, plus the existing all-references filter.
- **Compatibility:** `toolbox_reference.REFERENCES` remains a `(title, body)` tuple derived from the new package, so existing callers and tests keep working.

### Accuracy process

- Each drafted article lists its factual claims' sources. Numbers come only from well-established standards or manufacturer documentation, or are derived from formulas already in the app.
- Claude reviews every article: removes anything uncertain, checks numbers against formulas in the codebase where possible, and checks tone (no transmit/interference guidance).
- Tests pin key values per new article, as existing reference tests do, plus structural checks: every article has a reviewed date, Limitations, at least one source, and resolvable internal links.

## Left to the builder

- Exact sweep ranges, tick choices and chart sizes, within the rules above.
- The internal structure of the chart module and painter.
- Exact article titles, order within groups, and which existing articles to expand versus split.
- Whether the topic list reuses `SectionNavigator` or a dedicated list widget.
- Test file organisation.

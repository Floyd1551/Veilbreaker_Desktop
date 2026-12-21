> Preserved owner-supplied directive, recovered for the shared engineering handoff on 2026-12-20.
> Original attachment: `Pasted text.txt`, SHA-256 `624f0fca24785f103d4b34d2e9dafe1aa4e4d883c31dd2792767bd81ac5b2dd0`.
> The original text follows unchanged in wording. Its 0.8.13 baseline is historical; current source is 0.8.39-dev.
> Proposed navigation/research phases are proposals with their stated review requirements, not implemented-feature claims.
> Later owner instructions and the current documentation-only assignment retain their own scope.

# VEILBREAKER MOBILE
## Master Research, UX Redesign & 1.0 Development Directive

**Project:** Veilbreaker Mobile  
**Current baseline:** v0.8.13 DEV  
**Target:** Production-quality v1.0  
**Platform:** Android, with existing Veilbreaker Desktop integration  
**Development approach:** Research-driven, incremental, modular, offline-first where practical

---

# 1. PROJECT VISION

Veilbreaker Mobile is intended to become a comprehensive, professional-grade connectivity engineering platform.

The objective is not to build another basic network analyzer, cellular monitor, or Wi-Fi scanner.

The objective is to unify capabilities normally distributed across numerous specialized applications into a cohesive, technically accurate, exceptionally usable platform.

Veilbreaker should ultimately provide tools for:

- Cellular networking: LTE, 5G NSA, 5G SA, and future technologies.
- Wi-Fi diagnostics, analysis, and surveying.
- LAN and WAN diagnostics.
- Fixed Wireless Access (FWA).
- Satellite networking and connectivity.
- Radio frequency (RF) engineering.
- Antenna systems and link-budget calculations.
- Network discovery and troubleshooting.
- Geographical site surveying and coverage mapping.
- Bluetooth and supported USB peripherals.
- External RF instrumentation and software-defined radios.
- Network performance testing.
- Engineering calculators.
- Technical references, diagrams, and standards.
- Project documentation and professional reporting.
- Desktop integration and data synchronization.

The application should serve multiple skill levels:

**Beginner:** Understand connectivity and learn basic networking concepts.

**Technician:** Diagnose faults, evaluate signal quality, perform surveys, and validate installations.

**Engineer:** Inspect advanced telemetry, compare measurements, perform calculations, analyze infrastructure, and generate technical evidence.

**Specialist:** Conduct advanced RF, cellular, wireless, and multi-technology investigations.

The same underlying data must support all these users without requiring separate applications.

### Core Product Philosophy

**Observe → Analyze → Diagnose → Survey → Document → Improve**

Every major feature should contribute to this workflow.

The distinguishing advantage of Veilbreaker must be the integration of measurement, interpretation, troubleshooting, engineering reference material, and actionable analysis.

Technical depth must never come at the expense of usability.

---

# 2. CURRENT APPLICATION ASSESSMENT

The current v0.8.13 mobile interface has functional foundations but requires substantial UX refinement.

The supplied screenshots demonstrate working implementations of:

- Cellular telemetry and capture.
- LTE measurement parsing.
- RSRP, RSRQ, and SINR reporting.
- Cell identifiers, PCI, TAC, EARFCN, and band identification.
- Cellular signal history.
- Android network interface discovery.
- Wi-Fi connection information.
- Cached Wi-Fi environment observations.
- Basic HTTPS network testing.
- USB peripheral enumeration.
- Desktop connectivity.
- Survey management.
- Local measurement storage.

These existing capabilities must be preserved.

### Observed UX Problems

1. Important functions are fragmented across multiple screens.
2. Cellular capture requires users to configure inputs elsewhere before proceeding.
3. Disabled buttons provide insufficient guidance.
4. Engineering information is frequently presented as dense text.
5. Visualizations are limited and inconsistently integrated.
6. Similar actions have different presentation patterns.
7. Device connection and capture workflows are not sufficiently guided.
8. Network diagnostic tools lack contextual actions.
9. Significant unused screen space exists in several areas.
10. Surveys lack a sufficiently developed project-oriented workflow.
11. Technical references are not meaningfully connected to measurements.
12. The overall interface feels more like a development utility than a finished engineering product.

Do not mistake these UX limitations for deficiencies in the underlying measurement engine.

**Preserve functional code and correct telemetry while improving the experience surrounding them.**

---

# 3. REQUIRED UX RESEARCH

Before implementing major changes, review established human-computer interaction principles.

Research and apply:

### Nielsen's Usability Heuristics

Emphasize:

- Visibility of system status.
- Match between the system and real-world concepts.
- User control and freedom.
- Consistency and established conventions.
- Error prevention.
- Recognition rather than recall.
- Flexibility and efficiency.
- Minimalist presentation.
- Actionable error recovery.
- Contextual help.

### Progressive Disclosure

Do not display every technical measurement simultaneously.

Design three levels of information:

**Level 1: Overview**

Important measurements, connection status, and immediate interpretation.

**Level 2: Analysis**

Signal history, trends, comparisons, charts, and diagnostic relationships.

**Level 3: Engineering Details**

Raw identifiers, technical metadata, timestamps, source information, complete measurement tables, and exportable evidence.

Advanced functionality must remain easily accessible.

### Shneiderman's Information Visualization Principles

Apply:

- Overview first.
- Zoom and filter.
- Details on demand.
- Relationship discovery.
- History and comparison.
- Extraction of useful information.

### Android and Material Design

Evaluate current Android design recommendations for:

- Bottom navigation.
- Responsive layouts.
- Component sizing.
- Accessibility.
- Dark and light themes.
- Gesture behavior.
- Navigation consistency.
- Visual hierarchy.
- Motion and transitions.
- Error and loading states.

Use established design patterns where practical, while maintaining Veilbreaker's distinctive identity.

### Field-Use Requirements

The interface must support practical outdoor and industrial usage.

Prioritize:

- Readability in sunlight.
- High-contrast displays.
- Large, reliable touch targets.
- One-handed interaction.
- Quick access to common diagnostics.
- Minimal unnecessary navigation.
- Clear recording status.
- Offline visibility.
- Device battery awareness.
- Graceful permission handling.
- Reliable recovery from interruptions.
- Accessible controls and screen-reader support.

---

# 4. COMPETITOR APPLICATION RESEARCH

Use authorized access to the connected Android device to inspect installed networking applications.

I have supplied screenshots from several relevant applications. Additional screenshots and references may be supplied.

Do not restrict the investigation to the screenshots.

Inspect accessible application screens, workflows, settings, help resources, measurement views, and supported exports.

## A. Network Analyzer

Examine its real-time dashboard.

Observed features include:

- Multiple SIM/network measurement cards.
- Signal-strength gauges.
- Wi-Fi status visualization.
- Latency monitoring.
- Throughput visualization.
- Map preview.
- Speed testing.
- Ping.
- Web testing.
- Traceroute.
- Quick diagnostic shortcuts.

Determine how Veilbreaker could improve this concept with customizable dashboards, more informative metric cards, clearer measurement provenance, and efficient navigation.

Do not blindly reproduce its semicircular gauges.

Evaluate whether a given measurement is better communicated through a numerical card, gauge, chart, table, or status indicator.

## B. Net Analyzer

Study its structured network information display.

Observed information includes:

- Connection type.
- IPv4 and IPv6 addresses.
- External addresses.
- Subnet masks.
- Default gateways.
- DNS servers.
- Proxy configuration.
- Interface and connection states.

Investigate how Veilbreaker could make displayed values actionable.

Examples:

Selecting a default gateway could offer relevant connectivity tests.

Selecting a DNS server could initiate DNS diagnostics.

Selecting an interface could reveal associated routes, addresses, and configuration metadata.

## C. LTE Discovery

Examine:

- Cellular discovery.
- Signal reporting.
- Band and channel identification.
- PCI, TAC, and cell identifiers.
- Neighbor observations.
- Network location estimates.
- GPS information.
- LTE logging.
- Radio refresh behavior.

Pay particular attention to unavailable values, inconsistent band identification, and measurement freshness.

Do not assume that displayed values are technically correct without verification.

## D. Network Survey

This is a high-priority technical reference.

Inspect:

- Dual-SIM selection.
- Serving-cell details.
- LTE and NR information.
- Signal-quality measurements.
- Historical RSRP graphs.
- Serving-cell-change events.
- Neighbor-cell tables.
- GNSS information.
- Bluetooth observations.
- Cellular calculators.
- PLMN lookup.
- OUI lookup.
- Watchlists.
- MQTT connectivity.
- gRPC connections.
- Analytics integrations.
- Local logging and exports.

Study its data-acquisition and normalization methods through publicly available documentation and appropriately licensed source code.

Reference repository:

https://github.com/christianrowlands/android-network-survey

Determine which architectural approaches would benefit Veilbreaker.

Verify licenses and dependencies before reusing code.

## E. G-MoN Pro

Investigate:

- RF measurements.
- Cellular monitoring.
- Serving and neighboring cells.
- Signal visualization.
- Multi-SIM support.
- Field logging.
- CSV/KML exports.
- Mapping.
- Device-specific limitations.

Identify strengths in field data collection and engineering presentation.

## F. NetMonster

Inspect its cellular measurement model and interpretation methods.

Particular areas of interest include:

- LTE/NR technology identification.
- Serving-cell information.
- Band and channel parsing.
- Carrier aggregation interpretation.
- Data normalization.
- Device compatibility.
- Handling incomplete Android telemetry.

Reference repository:

https://github.com/mroczis/netmonster-core

Verify current availability, licensing, API compatibility, and dependencies.

## G. WiFiman

Examine:

- Network discovery.
- Wireless analysis.
- Performance testing.
- Device visualization.
- Diagnostic navigation.
- Visual polish.
- User guidance.

Use it as a UX benchmark without assuming that all its technical capabilities can be reproduced through unrestricted Android APIs.

## Competitor Investigation Requirements

For each application, document:

1. Available capabilities.
2. Navigation structure.
3. Important screens and interactions.
4. Data acquisition methods when verifiable.
5. Displayed metrics and units.
6. Refresh and caching behavior.
7. Export capabilities.
8. Offline functionality.
9. Android API dependencies.
10. Useful engineering workflows.
11. Usability strengths.
12. Usability weaknesses.
13. Features worth implementing in Veilbreaker.
14. Technical feasibility.
15. Licensing and compatibility concerns.

### Important Research Boundary

Use permitted UI inspection, documented APIs, source repositories, and authorized exports.

Do not bypass application security, access protected private data, or copy proprietary code or visual assets.

Distinguish observed behavior from verified implementation details.

---

# 5. PROPOSED INFORMATION ARCHITECTURE

Evaluate restructuring Veilbreaker around five primary destinations.

This is a proposed direction, not a mandate to discard working navigation code without evaluation.

## HOME

The main connectivity dashboard.

Display:

- Current connection status.
- Cellular information for available SIMs.
- Connected Wi-Fi.
- Relevant LAN/WAN details.
- Recent measurements.
- Test results.
- Active survey or recording.
- GPS status when enabled.
- Connected equipment.
- Quick diagnostics.
- Recent projects.

Support customizable cards and user-defined layouts.

Each card should open its corresponding detailed workspace.

## ANALYZE

The primary diagnostic workspace.

Provide organized modules for:

- Cellular.
- Wi-Fi.
- LAN.
- WAN.
- Network performance.
- FWA.
- Satellite connectivity.
- RF instrumentation.
- Supported attached devices.

Avoid forcing users through unrelated setup screens.

Provide discovery, configuration, monitoring, testing, and interpretation within coherent workflows.

## SURVEY

Dedicated field-collection workspace.

Support:

- New survey creation.
- Site selection.
- Survey types.
- Location capture.
- Measurement recording.
- Real-time graphs.
- Observation markers.
- Field notes.
- Maps.
- Coverage visualizations.
- Saved session review.
- Offline operation.
- Data export.

## TOOLS

The engineering toolbox and knowledge system.

Include:

- RF calculators.
- Cellular calculators.
- Wi-Fi calculators.
- IP and subnet calculators.
- Fiber and Ethernet references.
- Antenna references.
- Frequency/channel tables.
- Networking standards.
- Troubleshooting guides.
- Educational diagrams.
- Protocol references.
- Relevant test utilities.

Organize tools by discipline and purpose.

Support searching, favorites, and contextual launching from measurements.

## PROJECTS

Long-term management of field work.

Include:

- Sites.
- Surveys.
- Saved captures.
- Measurement histories.
- Maps.
- Equipment records.
- Attachments.
- Comparison sessions.
- Reports.
- Exports.
- Synchronization status.

A project should provide context for multiple visits and different networking technologies.

---

# 6. DESIGN SYSTEM REQUIREMENTS

Develop a reusable Veilbreaker design system.

Preserve the established dark navy, cyan, and teal brand identity while significantly improving polish.

Support light and dark themes.

Create reusable components including:

- Connectivity cards.
- Metric cards.
- Compact engineering gauges.
- Sparkline charts.
- Interactive time-series graphs.
- Signal quality indicators.
- Measurement freshness labels.
- Technology badges.
- Multi-SIM selectors.
- Serving-cell information grids.
- Neighbor-cell tables.
- Event timelines.
- Expandable technical details.
- Interface information panels.
- Diagnostic action menus.
- Survey controls.
- Recording indicators.
- Map overlays.
- Permission states.
- Loading, error, and empty states.
- Equipment connection panels.
- Engineering reference panels.

Create a consistent typography, spacing, iconography, color, and component hierarchy.

### Visual Hierarchy

Make the most important information immediately visible.

For cellular measurements, the initial view might prioritize:

- Carrier and selected SIM.
- Connection technology.
- Serving-cell context.
- RSRP.
- RSRQ.
- SINR.
- Band.
- Current measurement freshness.

Secondary information should be available through expansion or drill-down.

Do not conceal important engineering data solely for visual simplicity.

### Signal Visualization

Use meaningful, configurable ranges and explicit units.

Do not classify every signal using a single universal quality scale.

RSRP, RSRQ, SINR, RSSI, and other measurements require independent interpretation.

Status colors must never replace actual numerical values.

---

# 7. TELEMETRY AND MEASUREMENT ARCHITECTURE

Measurement integrity is a non-negotiable requirement.

Design a standardized observation model capable of supporting multiple connectivity technologies.

Recommended fields:

- Observation ID.
- Project/survey ID.
- Technology.
- Network transport.
- Measurement type.
- Value.
- Unit.
- Data source.
- Observation timestamp.
- Receipt timestamp.
- Sample age.
- Freshness state.
- Serving/neighbor/unknown role.
- SIM or subscription identifier, when appropriate.
- Network identifiers.
- Band and channel information.
- Device identity where permitted.
- GNSS coordinates when authorized.
- Location accuracy.
- Measurement provenance.
- Confidence or uncertainty metadata where applicable.

Distinguish:

- Direct measurements.
- Operating-system-reported values.
- External-instrument measurements.
- Derived values.
- Estimated values.
- Cached observations.
- Unavailable information.

### Android Telemetry Constraints

Investigate current Android restrictions affecting:

- TelephonyManager.
- CellInfo and CellSignalStrength.
- SubscriptionManager.
- NetworkCapabilities.
- LinkProperties.
- WifiManager.
- Location services.
- USB host APIs.
- Bluetooth APIs.
- Background collection.
- Permissions.
- Scan throttling.

Do not label every API response as a newly measured observation.

Handle stale modem timestamps.

Do not fabricate unsupported fields.

Do not confuse Android 5G display overrides with independently verified NR measurements.

Keep network interface validation and capability states distinct.

Preserve existing accurate parsing behavior.

### Cellular Analysis Features

Investigate implementing:

- SIM-specific monitoring.
- Serving-cell details.
- Neighbor-cell inspection.
- LTE/NR technology reporting.
- Carrier aggregation where verifiably available.
- RSRP, RSRQ, SINR, RSSI.
- Band/channel/frequency interpretation.
- PCI, TAC, cell identifiers.
- Time-series charts.
- Cell-change events.
- Measurement comparison.
- Event markers.
- Survey evidence capture.

Interactive charts should allow users to inspect individual points and events.

Avoid overlapping annotations and misleading interpolations between sparse samples.

---

# 8. NETWORK DIAGNOSTICS

Develop task-oriented diagnostics across relevant interfaces.

Potential capabilities include:

- Ping.
- DNS lookup.
- Traceroute.
- HTTP/HTTPS testing.
- TLS certificate inspection.
- Gateway reachability.
- Network interface inspection.
- Local device discovery.
- Service discovery.
- TCP connectivity testing.
- Throughput measurements.
- Latency analysis.
- Jitter and packet loss where measurement methods support them.
- IPv4/IPv6 analysis.
- MTU-related diagnostics.
- Route inspection.
- Exportable test results.

Distinguish between tests performed locally and tests requiring external services.

Ensure that active tests have explicit start/cancel controls.

Avoid assuming that a negotiated connection rate represents throughput.

Where appropriate, integrate trusted built-in test profiles while allowing configurable endpoints.

Do not silently send measurements or traffic to third-party services.

---

# 9. GEOGRAPHIC MAPPING AND SURVEYS

Veilbreaker must support meaningful mapping capabilities.

Full offline functionality is not required for every feature.

Investigate:

- MapLibre.
- Mapbox.
- OpenStreetMap-compatible providers.
- Commercial satellite imagery providers.
- Appropriate terrain/elevation datasets.
- Offline map regions.
- Provider licensing and caching restrictions.

Recommend an interchangeable map-provider architecture.

### Mapping Capabilities

Design for:

- Street maps.
- Satellite imagery.
- Terrain and elevation.
- Survey routes.
- Cellular observation markers.
- Wi-Fi survey markers.
- Signal-quality heatmaps.
- Equipment locations.
- Site boundaries.
- Coverage comparisons.
- Point-to-point RF planning.
- Antenna direction overlays.
- Distance and bearing calculations.

Clearly distinguish:

1. Device GNSS location.
2. User-supplied site coordinates.
3. Network-derived locations.
4. Estimated tower locations.
5. Verified infrastructure locations.

Do not present estimated site information as verified.

Do not assume satellite imagery is available offline without a licensed caching mechanism.

### Offline Mapping

Support legitimate predownloaded map regions where licensing permits.

When connected map layers are unavailable, preserve saved measurements, coordinates, and usable local map data.

---

# 10. ENGINEERING REFERENCES AND VISUAL LEARNING

The technical reference system should be a core product capability.

Every important tool or measurement should link to relevant explanations and reference material.

Examples:

Selecting RSRP should offer an explanation, appropriate interpretation guidance, typical causes of degradation, and relevant diagnostics.

Selecting an EARFCN should link to its supported band/frequency conversion reference.

Selecting an IP address should provide useful network and subnet calculations.

Selecting a satellite-related metric should lead to its corresponding technical explanation.

### Reference Coverage

Plan an extensible library spanning:

- RF fundamentals.
- Radio propagation.
- Antennas.
- Coaxial cables and connectors.
- Link budgets.
- Cellular architecture.
- LTE/NR identifiers.
- Cellular bands and channel numbering.
- Wi-Fi standards.
- Wireless channels.
- Modulation and coding.
- Interference.
- Fiber optics.
- Ethernet.
- Switching.
- Routing.
- TCP/IP.
- IPv4/IPv6.
- DNS.
- DHCP.
- WAN technologies.
- FWA.
- Satellite communications.
- Site surveys.
- Network testing.
- Field troubleshooting.

### Reference Presentation Standard

Each relevant reference should provide:

- Plain-language explanation.
- Technical definition.
- Visual diagram or illustration where useful.
- Verified reference tables.
- Practical examples.
- Engineering interpretation.
- Related calculators.
- Troubleshooting guidance.
- Standards or source references.
- Offline availability status.

Avoid creating hundreds of shallow placeholder tools.

Prioritize technical accuracy, meaningful implementation, and reuse of underlying calculation libraries.

---

# 11. OFFLINE-FIRST / CONNECTED-ENHANCED STRATEGY

Veilbreaker is intended for field use.

Critical capture and troubleshooting functionality should continue operating without internet access whenever technically possible.

### Offline-Critical Capabilities

- Locally available Android telemetry.
- Survey capture.
- Local measurement history.
- Saved observations.
- Engineering calculators.
- Downloaded reference material.
- Previously saved projects.
- Local report generation.
- Supported LAN diagnostics.
- Cached or licensed offline maps.

### Connected Enhancements

- Satellite imagery.
- External mapping layers.
- Tower database enrichment.
- External device metadata.
- Updated reference datasets.
- Remote collaboration.
- Cloud synchronization.
- Provider APIs.
- Online diagnostics.
- Additional geographical and terrain information.

Design graceful transitions between connected and disconnected states.

Do not lose measurements because connectivity disappears.

Use local-first persistence with explicit synchronization states and recovery behavior.

---

# 12. DESKTOP AND HARDWARE INTEGRATION

Preserve Veilbreaker Desktop compatibility.

Inspect the existing communication protocol and identify opportunities to improve:

- Pairing.
- Discovery.
- Connection status.
- Reconnection.
- Data synchronization.
- Survey transfer.
- Device identity.
- Error reporting.
- Session termination.

USB functionality should progress beyond simple device enumeration when practical.

Investigate future support for:

- USB Ethernet interfaces.
- External GNSS receivers.
- Supported SDR hardware.
- Compatible RF instruments.
- Other relevant field equipment.

Do not claim instrument integration until hardware access, drivers, permissions, and measurement workflows have been validated.

Keep experimental hardware integrations modular.

---

# 13. DEVELOPMENT PRIORITIES

Use the following classifications:

**P0 — Required for 1.0**

Essential user workflows, measurement integrity, stability, navigation, core diagnostics, survey recording, data persistence, and reliable reporting.

**P1 — Important Enhancements**

Additional visualizations, customizable dashboards, richer references, advanced geographical analysis, and expanded integration.

**P2 — Advanced / Future Releases**

Sophisticated propagation modeling, specialized external hardware, extensive provider integrations, automation, and advanced multi-site analytics.

Avoid allowing P2 features to delay a reliable v1.0 release.

---

# 14. IMPLEMENTATION ROADMAP

## Phase 1 — Discovery and Audit

Inspect the entire existing mobile codebase.

Identify:

- Architectural structure.
- Existing features.
- Shared components.
- Navigation design.
- Measurement pipelines.
- Persistent storage.
- Desktop integration.
- Current technical debt.
- Known limitations.
- Testing infrastructure.

Perform the competitor application analysis.

Document the resulting feature gaps.

**Deliverable:** Comprehensive research and current-state assessment.

## Phase 2 — UX and Architecture Specification

Produce:

- Updated navigation structure.
- Screen inventory.
- User journey maps.
- Wireframe descriptions.
- Component specifications.
- Design tokens.
- Measurement schema recommendations.
- Architecture changes.
- Migration considerations.
- Prioritized backlog.

Preserve existing functional capabilities.

**Deliverable:** Veilbreaker Mobile 1.0 Design Specification.

## Phase 3 — First Vertical Slice

Recommend Cellular as the first fully redesigned experience.

Implement only after the design and migration approach are reviewed.

The first slice should demonstrate:

1. SIM selection.
2. Cellular status.
3. Serving-cell details.
4. Signal metrics.
5. Interactive history.
6. Neighbor-cell information.
7. Measurement provenance.
8. Recording.
9. Saved observations.
10. Contextual engineering references.

Build reusable components rather than hard-coded screen-specific implementations.

**Deliverable:** Validated cellular workflow demonstrating the new design language.

## Phase 4 — Core Experience Expansion

Apply proven components and workflows across:

- Home.
- Wi-Fi.
- Network diagnostics.
- LAN/WAN.
- Surveys.
- Projects.
- Tools.
- Reports.

## Phase 5 — Maps, References, and Integrations

Expand:

- Mapping.
- Offline regions.
- Connected imagery.
- Engineering reference library.
- Contextual calculators.
- Desktop workflows.
- Supported hardware interfaces.

## Phase 6 — Release Validation

Conduct comprehensive testing before 1.0.

---

# 15. QUALITY AND ACCEPTANCE CRITERIA

Establish measurable targets.

### Usability

- Core functions discoverable without documentation.
- Common diagnostic tools reachable within approximately three actions.
- Survey capture available through a short, guided workflow.
- Missing configuration explained clearly.
- Consistent interaction patterns.
- Readable engineering data.
- No unnecessary duplication of settings.

### Measurement Integrity

- Every saved observation includes a source.
- Observation and receipt timestamps remain distinguishable.
- Stale readings are identifiable.
- Missing data is never fabricated.
- Measurements retain correct units.
- Derived values are marked accordingly.

### Field Reliability

- Offline captures remain available.
- Interrupted sessions recover appropriately.
- Network loss does not corrupt saved evidence.
- Permissions fail gracefully.
- Unsupported hardware does not crash the application.
- Data export is reliable.

### Performance

Measure application startup, chart performance, memory use, battery impact, and navigation responsiveness on real hardware.

Use appropriate Android profiling and benchmarking tools.

### Accessibility

Evaluate:

- Contrast.
- Touch-target sizing.
- Font scaling.
- Screen-reader labels.
- Color-independent status information.
- Outdoor readability.

### Regression Protection

Existing telemetry, working capture behavior, and desktop connectivity must not be broken without a documented and tested migration.

---

# 16. REQUIRED RESEARCH OUTPUT

Before implementing broad changes, produce the following deliverables.

### A. Current-State Audit

Inventory the existing application's functionality, code architecture, storage, telemetry, and user workflows.

### B. Screen-by-Screen UX Assessment

Document problems, evidence, severity, and recommended improvements.

### C. Competitor Comparison Matrix

Use these columns:

| Reference Application | Observed Capability | Engineering Value | Proposed Veilbreaker Implementation | Feasibility | Offline Requirement | Priority | Verification Status |

Separate observed features from assumptions.

### D. Proposed Information Architecture

Show the recommended navigation hierarchy and relationships between major workspaces.

### E. Design System Proposal

Define reusable visual and interactive components.

### F. Technical Architecture Assessment

Document required changes to measurement acquisition, normalization, storage, synchronization, and mapping.

### G. Development Backlog

Produce actionable implementation tasks with dependencies, priorities, and testable acceptance criteria.

### H. Risks and Limitations

Identify Android restrictions, hardware limitations, licensing concerns, third-party dependencies, and unresolved questions.

### I. First Implementation Proposal

Identify the smallest useful vertical slice that proves the proposed design, architecture, and workflow improvements.

### J. Release Roadmap

Create a realistic sequence of implementation milestones from the current development version to 1.0.

---

# 17. EXECUTION RULES

1. Inspect the current repository before recommending replacement architecture.
2. Preserve working technical functionality.
3. Do not conduct a wholesale redesign without a documented migration plan.
4. Use the connected Android device for authorized testing and screenshots.
5. Inspect installed reference applications where accessible.
6. Consult public documentation and appropriately licensed source code.
7. Verify all significant technical claims.
8. Distinguish verified behavior from assumptions.
9. Document Android platform limitations.
10. Avoid proprietary code or asset copying.
11. Prefer modular, maintainable implementations.
12. Keep critical field workflows usable offline.
13. Never fabricate measurements or represent cached observations as fresh.
14. Build around practical user tasks, not merely technical feature categories.
15. Provide actionable findings rather than generic design advice.
16. Ensure every recommended change contributes to a coherent product architecture.
17. Do not remove or regress existing capabilities solely for visual simplification.
18. Do not start destructive changes or large-scale implementation during the reconnaissance phase.

# 18. IMMEDIATE INSTRUCTIONS

Begin with Phase 1.

Inspect the Veilbreaker Mobile repository, document its existing architecture, and review the connected Android implementation.

Use the supplied Veilbreaker and competitor screenshots as initial evidence, and compare them against actual application behavior where accessible.

Research the recommended UX principles and publicly documented technical implementations.

Produce the complete current-state assessment, competitor matrix, proposed architecture, design-system direction, and prioritized development backlog.

Identify the five most significant improvements that would materially change the user experience.

Recommend the first vertical slice and explain why it should be implemented before other modules.

**Stop after presenting the research deliverables and proposed implementation plan for review. Do not begin major code changes until that plan has been approved.**

## Final Product Objective

Build Veilbreaker into a unified connectivity engineering environment that combines the capabilities of multiple specialized tools while surpassing them in integration, usability, technical transparency, educational value, field readiness, and diagnostic workflows.

Veilbreaker should not simply tell users what their network is doing.

**It should help them understand why, determine what matters, and decide what to do next.**
# Field capabilities from comparable tools — design

2026-12-22. Approved by the owner in conversation ("Sounds good to me").

## Intent

Operators should not need a second application in the field. Research of comparable categories found four capabilities common there and absent here:
- Wi-Fi site-survey apps: NetSpot, Hamina, Ekahau.
- Cellular drive-test tools: G-NetTrack Pro, TEMS.
- Path tracers: PingPlotter, MTR.
- Terrain planners: SPLAT!, Radio Mobile.
- SDR spectrum tools: SDRangel, QSpectrumAnalyzer.
- Field network testers: WLAN Pi.

The owner's bar: **"incredibly advanced but accessible to entry level and professionals."**

## Goals

1. **Spectrum traces** on saved HackRF sweeps:
   - Max-hold, min-hold and average traces across a run's sweeps, beside the existing chart.
   - Markers with peak find.
   - Band occupancy above an operator-set threshold.
   - All of it relative and uncalibrated: no dBm claims.
2. **Nearby Wi-Fi scan:** a receive-only diagnostic using the operating system's own scan (Windows `netsh wlan show networks mode=bssid`, Linux `nmcli`).
   - Network name, access point, channel, band and signal for each network in range.
   - Per-channel congestion and overlap.
   - Findings, such as "12 access points share channel 6".
   - Usable as a survey metric.
3. **Path trace:** a diagnostic that traces the route several times over a short window, using the OS `tracert`/`traceroute` with bounded probes.
   - Per-hop loss and latency.
   - A finding that says where loss begins, with the caveat that routers often deprioritise replies to these probes.
4. **Map export** of a survey: KML for Google Earth; GeoJSON and CSV for QGIS. Includes points with their measured values and observations. Line-of-sight paths are not stored with surveys, so they stay in the path assessment report (ruling recorded in the plan). Every value keeps its measured, estimated or unknown label.

## Accessibility for entry level and professionals

Each feature leads with a plain-language summary that an entry-level operator can act on: what was seen, what it likely means, what to try next. The full numbers sit beside or below it for professionals: per-hop tables, raw values, trace controls. The disclosure patterns already in the application are reused. Each feature gets a short field-library article. Terms are explained where they appear.

## Non-goals

- Terrain path-loss models (Longley-Rice/ITM) and coverage maps. These are a later, separate project, with validation against published results.
- Calibrated spectrum power.
- Transmission of any kind beyond the bounded probes that existing diagnostics already send.
- Monitor-mode capture and packet decoding.
- LLDP/CDP. Passive listening needs raw-socket privileges.

## Anti-goals

The work fails, even if it runs, in any of these cases:
- it presents a relative spectrum level as dBm, or presents occupancy as proof of interference or of a carrier's identity;
- it reports a hop's ICMP loss as definite path loss without the caveat;
- it turns a missing value into zero;
- it fabricates positions for points without GPS evidence in the export;
- it breaks the existing evidence formats.

## Constraints

- PySide6 and Python, charcoal/teal style, seven workspaces.
- Offline-first.
- Collector outputs are retained as evidence.
- Existing schemas stay readable; new fields are additive.
- Windows and Linux.
- Every feature is tested against recorded OS output fixtures. Real-hardware qualification is separate (the field acceptance protocol).

## Approaches

The order and scope were proposed and accepted as one design. Alternatives considered:
- **One large "advanced tools" release.** Rejected: harder to verify, and conflicts are more likely in `core.py` and `gui.py`.
- **Starting with the terrain model.** Deferred: the largest item, needing model validation first.

The chosen approach is four separate increments, in the order above. Each is committed and tested before the next.

## Left to the builder

Exact widget layout within the existing pages, metric key names (following existing naming), threshold defaults (stated in the UI), and the probe counts and timeouts within the bounds above.

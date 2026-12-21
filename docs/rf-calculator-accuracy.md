# RF calculator accuracy audit

October 25, 2026. Scope: all 11 selectable calculators (three power conversion directions and eight other tools). Software verification, not calibration against field instruments.

## References and independent checks

- [NIST SI defining constants](https://www.nist.gov/pml/special-publication-330/sp-330-section-2): exact vacuum light speed 299792458 m/s and Boltzmann constant 1.380649e-23 J/K.
- [ITU-R P.525-5](https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.525-5-202411-I!!PDF-E.pdf): free-space attenuation. Tests use the alternative MHz/km logarithmic form with 32.44778322188338 dB constant. The familiar 32.4 engineering approximation differs by about 0.048 dB; that rounding difference is not a defect.
- [ITU-R P.526-16](https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.526-16-202511-I!!PDF-E.pdf): Fresnel geometry. Tests additionally check endpoint symmetry, maximum radius at midpoint, inverse square-root frequency scaling and square-root distance scaling.
- [Analog Devices noise-figure analysis](https://www.analog.com/en/resources/technical-articles/system-noisefigure-analysis-for-modern-radio-receivers.html): equivalent receiver noise temperature and the 290 K noise-figure reference. Tests include non-290 K source temperature, zero receiver noise figure, 1 Hz reference noise and bandwidth doubling.
- Power conversion: independently tabulated decade anchors and round trips through watts/milliwatts.
- EIRP and link budget: independent linear power multiplication/division checks dB arithmetic, plus zero/positive/negative margin cases.
- Earth bulge: independent exact spherical midpoint sagitta comparisons at 1, 10 and 100 km, for geometric and 4/3 effective radius. A relative tolerance of 6 parts per million covers the small-angle approximation over the supported range; this is mathematical approximation error, not terrain accuracy.
- Cable loss: zero-loss conservation, decade power ratios and cascaded feed sections.

Numeric reference tests generally use 8–11 decimal places or relative tolerance appropriate to the rounded reference. Such precision verifies arithmetic; it does not imply comparable real-world prediction accuracy.

## Input and result coverage

Every registered field is checked for missing values, nonnumeric types, booleans, NaN, infinities and out-of-range values. Documented endpoints are exercised with compatible path geometry. Path endpoints and out-of-path positions are rejected separately. All default outputs must be finite and JSON serializable; snapshots must be independent of subsequent input mutation.

Every calculator is exercised through the UI and compared with its calculation snapshot. Copy and JSON export must preserve that snapshot. Checks cover stale-result invalidation, search preserving unchanged-tool inputs, empty search results, text exports, save cancellation, I/O failure and extension-free filenames.

## Applicability limits retained

- Free-space calculations require far-field conditions. A nonnegative result alone does not validate the antenna-dependent far-field distance.
- Fresnel uses the standard paraxial radius approximation. The audit identified that unusual low-frequency/short-path combinations could silently give large geometric errors. The calculator now compares with exact first-ellipsoid geometry and warns in the UI and exported limitations when the radius differs by more than 1%. This threshold is a software warning policy, not an ITU certification criterion. The terrain profile engine still uses its documented approximation; this new applicability warning applies to the standalone calculator.
- Curvature uses a spherical small-angle model. A 4/3 factor is an assumption, not measured atmospheric refraction.
- Thermal noise uses the classical kTB model and equivalent noise bandwidth. It is not a measurement of interference and is not a quantum-noise model.
- Extremely large cable losses can underflow the delivered-power percentage to floating-point zero; the logarithmic loss remains available. No measurement precision is implied.
- Source data, cable specifications, antenna pattern, terrain resolution and receiver sensitivity remain operator responsibilities. The audit does not validate a particular installation or promise service availability.

## Execution

`python -m unittest discover -s tests -p test_rf*.py` runs the expanded RF group, including pre-existing RF workflow tests. `python -m unittest discover -s tests` runs the complete application suite. Test results for this audit are recorded in the commit's verification note below.

Final verification: **291 application tests passed**, including **31 RF-group tests**. Added 15 test methods, with parameterized checks covering all 11 calculators and 28 input-field occurrences. The six-page desktop smoke passed. Independent review identified the Fresnel applicability issue and confirmed the warning fix; no other actionable calculation defects were found. No hardware calibration or installer rebuild was performed.

## December 21, 2026 follow-up audit (Claude, task B)

Scope: the calculators, inspectors and planner added after the October audit. These are four RF tools (VSWR, effective aperture, polarization mismatch and receiver sensitivity), four network tools (serialization delay, TCP window ceiling, latency budget and battery runtime), plus MTU/MSS, the NR-ARFCN and LTE EARFCN inspector, the subnet inspector, the signal interpreter's input ranges and the Wi-Fi channel planner. Software verification only. No calculator, registry or UI code was changed. Discrepancies are recorded here first, as the shared handoff requires.

### References used

- VSWR and return loss: the standard table in Keysight application note 5952-3706 (1.5:1, 2:1 and 3:1 rows), plus the VSWR and return-loss tools checked as inverses.
- Effective aperture: λ²/4π at 1 GHz, and agreement with the Friis/FSPL form for three links. The aperture result and the FSPL result must give the same received power.
- Polarization: cos² anchors at 30°, 45° and 60°.
- Receiver sensitivity and noise: kT₀ = −173.975 dBm/Hz at 290 K, and a 50 K source with Te = 290 (F − 1).
- Cascaded noise figure: a lossy first stage, where an attenuator's NF equals its loss.
- Ethernet: classic maximum frame rates for 64- and 1518-byte frames at 100 Mbit/s and 1 Gbit/s (1,488,095 and 8,127 frame/s), with 20 bytes of preamble and inter-frame gap.
- TCP: 64 KiB window at 40 ms = 13.107 Mbit/s (the RFC 6349 window form), and a window equal to the BDP fills the path.
- NR: the 3GPP TS 38.104 table 5.4.2.1-1 global raster, including both segment boundaries and the top channel 3279165.
- LTE: TS 36.101 tables 5.5-1 and 5.7.3-1, cross-checked against srsRAN_4G `lib/src/phy/common/phy_common.c` (an independent open-source stack) and AOSP `AccessNetworkConstants.java`. srsRAN agrees with the bundled base frequency and EARFCN offset for 17 of the 19 supported bands; it does not list Bands 53 and 85. The per-band downlink upper edges were transcribed for this audit, and every band except 66 falls inside them.
- Signal ranges: 3GPP reporting ranges (TS 36.133 and TS 38.133) must be accepted by the interpreter.
- Subnets: RFC 3021 /31, /32 and conventional IPv4 examples, and an IPv6 /64.
- Wi-Fi: IEEE 802.11 channel-center formulas for 2.4, 5 and 6 GHz.

### Findings

| ID | Tool | Finding | Severity | Test |
|---|---|---|---|---|
| INS-1 | LTE EARFCN inspector | EARFCN 67336–67365 is reported as **Band 66 at 2200.0–2202.9 MHz**, above the 2110–2200 MHz Band 66 downlink. TS 36.101, srsRAN and AOSP's own `AccessNetworkConstants` table (66436–67335) place 67336–67535 in Band 67 (738–758 MHz, carrier aggregation only). The bundled range comes from AOSP `AccessNetworkUtils`, whose EARFCN-to-band lookup folds 67336–67365 into Band 66. The reverse conversion also accepts 2200.0–2202.9 MHz. | Medium: a wrong frequency and band label for 30 channels | **Fixed.** `test_inspector_accuracy.LTEEarfcnTests.test_band_66_ends_at_earfcn_67335` |
| INS-2 | NR-ARFCN inspector | The top raster frequency, 99999.96 MHz (NR-ARFCN 3279165), is rejected when entered. The bound check compares with the floating-point value 99999.95999999999. The forward conversion is correct. | Low: one boundary input | **Fixed.** `NRRasterTests.test_top_of_raster_frequency_is_accepted` |
| RF-3 | Return loss / VSWR | Mismatch loss is computed as −10 log10(1 − \|Γ\|²), which cancels at high return loss. The relative error is about 5×10⁻⁹ at 80 dB and 2×10⁻⁵ at 120 dB, so the 8-significant-digit display shows wrong trailing digits. The VSWR tool already uses `log1p`. The absolute error is negligible (below 10⁻¹⁵ dB). | Cosmetic | **Fixed.** `RFReferenceAuditTests.test_return_loss_mismatch_keeps_precision_for_excellent_match` |
| RF-4 | VSWR and return loss | Input ranges do not cover each other: VSWR accepts up to 10000:1 (return loss 0.0017 dB), while return loss accepts no less than 0.01 dB (about 1737:1). | Informational | Round-trip test restricted to the shared range |
| NET-1 | TCP window ceiling | The window field accepts up to 2³² − 1 bytes. A single TCP connection's window cannot exceed 65535 × 2¹⁴ = 1,073,725,440 bytes (RFC 7323). The label says "effective in-flight window", so this is recorded, not treated as a defect. | Informational | `test_window_field_admits_values_beyond_tcp_window_scaling` |

Everything else matched its reference within the stated tolerance: the four RF tools, the four network tools, MTU/MSS (IPv4, IPv6, PPPoE, TCP timestamps), the NR raster away from its top, all other LTE bands, signal ranges, subnets and Wi-Fi centers.

The expected-failure tests kept the suite green while recording each defect. When a defect is fixed, Python reports an "unexpected success", which fails the run until the marker is removed.

### Fixes (December 21, 2026, assigned by the owner)

INS-1, INS-2 and RF-3 were fixed and their expected-failure markers removed. RF-4 and NET-1 remain informational.

- **INS-1:** in the bundled table `assets/cellular/channel-bands.json`, Band 66 now ends at EARFCN 67335 and Band 67 starts at 67336, matching TS 36.101, srsRAN and AOSP `AccessNetworkConstants`. The table version changed from 2026-10-22 to 2026-12-21 because the data now departs from AOSP `AccessNetworkUtils`. The table is shared with capture interpretation: a captured EARFCN of 67336–67365 is now a Band 67 candidate, no longer Band 66. A band that the modem reported still takes precedence. Candidates are derived when a cellular report is built and are not stored in capture data, so no capture data changes. A report built again shows the corrected candidate, and a report exported earlier keeps what it showed.
- **INS-2:** `nr_arfcn_to_mhz` computes in whole kHz and divides once, so every raster point is the nearest float to its exact value (99999.96, 24249.99). The forward results are unchanged apart from removing representation error.
- **RF-3:** the return-loss tool computes mismatch loss as −10·log1p(−|Γ|²)/ln 10, as the VSWR tool does. The formula shown to the operator is mathematically the same and is unchanged. Version-1 survey snapshots exported before the fix recorded the earlier result, which differs beyond the 1×10⁻¹² comparison tolerance from about 50 dB return loss. `survey_calculations.validate_snapshot` accepts exactly that earlier value for this one output (`LEGACY_OUTPUTS`), and any other value is still rejected. Calculations already attached to surveys are stored as saved and are not changed.

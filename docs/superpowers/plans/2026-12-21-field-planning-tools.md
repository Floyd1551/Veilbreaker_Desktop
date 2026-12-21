# Field Planning Tools Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Deliver six useful offline field calculators, corresponding schematics and five practical reference pages through the existing Tools workbench.

**Architecture:** Add one pure calculator catalog and dispatcher alongside the RF/engineering catalogs, one reference-content module, and a native diagram widget driven by saved calculation snapshots. Extend existing dispatch/search/UI entry points rather than rebuilding Tools. Existing snapshot, preset and survey-attachment contracts remain version 1.

**Tech Stack:** Python >=3.11, existing PySide6 Widgets/Canvas, unittest; no new dependency.

**Spec:** Approved field-workstation direction in `docs/planning/FIELD_WORKSTATION_DIRECTION.md` and searchable-tools framework in `docs/superpowers/specs/2026-10-26-searchable-tools-framework-design.md`. This is an incremental batch of the requested RF/network/fiber tools and reference content, under the owner's instruction to continue additional feature sets.

## Global constraints

- Base `90a4e7a`, branch `codex/field-planning-tools-dec21`, isolated sibling checkout `Veilbreaker-Field-Tools`.
- No changes to core collectors, GUI navigation, Android, shared band tables, existing calculator formulas, versions or release scripts. Claude's candidate and calculator audit remain separate.
- Preserve measured/operator/reference/calculated/inferred/estimated distinctions. These tools always return `kind: calculated estimate`, with method and limitations.
- Use existing `Tool`/`Field` definitions, snapshot formatting, preset validation and survey calculation validation; all numeric inputs/outputs must be finite.
- No automatic network/hardware operations. Sources are optional links; content, diagrams, calculations and exports work offline.
- Preserve the original checkout's unowned progress-checklist suffix edit. Do not merge either branch to main under this increment.

## Review focus

1. Adding dBm powers directly is wrong: sum noise/interference in linear power using stable logarithmic arithmetic.
2. Signed radial velocity must retain approach/recession meaning, and Doppler is one-way, not radar's doubled shift.
3. Optical transmitter/path bounds may be reversed or no attenuator may satisfy both overload and weak-signal limits; reject reversed bounds and explicitly explain infeasible results.
4. Schematics must never claim observed propagation/terrain; show exact input-derived values without clipping at laptop/narrow widths.
5. New tools must remain usable through search, independent tabs, presets, saved snapshots and portable survey attachments; old snapshots still validate unchanged.

## Task 1: Pure planning catalog and numerical validation

**Owner:** calculator implementer. **Files:** new `src/veilbreaker/planning_tools.py`, `tests/test_planning_tools.py`. Root owns shared catalog dispatch.

**Interface:** `TOOLS: tuple[Tool, ...]`, `REGISTRY: dict[str, Tool]`, `calculate(tool_id, inputs) -> dict`. Same keys as existing snapshots: `tool_id, version=1, title, kind, inputs, input_labels, outputs, method, limitations`, optional `result_notes`. Invalid/missing/nonfinite/bool/out-of-range values raise `ValueError`.

| ID | Fields | Numeric outputs / contract |
| --- | --- | --- |
| `rf_loss_stack` | `cable`, `connectors`, `splitters`, `attenuators`, `other`: each 0–300 dB | `Total passive loss (dB)`, `Power delivered (%)`, `Linear loss ratio` |
| `sinr_margin` | `signal`, `noise`, `interference`: −300–100 dBm; `required_sinr`: −50–100 dB | `Combined interference and noise (dBm)`, `SNR (dB)`, `SINR (dB)`, `Margin above required SINR (dB)` |
| `doppler_shift` | `frequency`: .001–1e6 MHz; `radial_speed`: −10000–10000 m/s, positive closing | `One-way Doppler shift (Hz)`, `Fractional shift (ppm)`, `Received frequency (MHz)` |
| `power_density` | `eirp`: −300–100 dBm; `distance`: .001–1e9 m | `Power density (W/m²)`, `Power density (mW/cm²)`, `Plane-wave electric field (V/m)` |
| `propagation_delay` | `length`: 0–1e7 m; `velocity_factor`: .01–1 fraction of c | `Propagation speed (m/s)`, `One-way propagation delay (µs)`, `Propagation-only two-way delay (µs)`, `Delay per metre (ns/m)` |
| `optical_attenuator` | `tx_min`, `tx_max`, `rx_sensitivity`, `rx_max`: −100–50 dBm; `loss_min`, `loss_max`: 0–200 dB; `reserve`: 0–100 dB | `Weakest receive power (dBm)`, `Strongest receive power (dBm)`, `Minimum attenuation to avoid overload (dB)`, `Maximum attenuation preserving reserve (dB)`, `Attenuator window headroom (dB)` |

Constants: exact c=299792458 m/s; vacuum impedance 376.730313412 ohms (2022 CODATA, not exact). Use one-way nonrelativistic Doppler `f*v/c`. Power density is far-field directional EIRP/(4πr²), RMS electric field sqrt(Z0*S); no exposure/LOS guarantee. Optical weakest=`tx_min-loss_max`, strongest=`tx_max-loss_min`; minimum attenuation=max(0,strongest-rx_max), maximum=weakest-rx_sensitivity-reserve. Report an infeasible interval, never silently choose a negative component. No material loss/vendor data is invented.

- [x] Write tests for independent examples, conversions, boundary/invalid types, reversed optical bounds, infeasible intervals, Doppler signs, logarithmic power addition, snapshot detachment and finite JSON serialization at all limits.
- [x] Run tests to observe missing-module/feature failure, implement only this module, and rerun to pass; record commands/results.

## Task 2: Offline field reference pages

**Owner:** reference implementer. **Files:** new `src/veilbreaker/planning_references.py`, `tests/test_planning_references.py`. Root owns append into the existing reference catalog.

**Interface:** `REFERENCES` tuple of `(title, HTML body)`, compatible with `toolbox_reference.REFERENCES`.

Five pages: RF passive loss stacks/splitters; RF SNR/interference/noise; RF Doppler/far-field density; networking propagation versus serialization; fiber receiver windows/attenuators. Each has an explanation, worked example, useful table, text schematic, assumptions, operator next steps, source link and checked date. Original text; no remote images/scripts or copied proprietary tables.

- [x] First test count/unique titles, required meaningful sections/tables/units/source/date and absence of remote-image dependencies.
- [x] Implement pages and verify full-text search suitability; keep static references independent of Qt and calculation state.

## Task 3: Snapshot-driven schematics

**Owner:** visualization implementer. **Files:** new `src/veilbreaker/planning_diagrams.py`, `tests/test_planning_diagrams.py`. Root owns adding the widget to the host.

**Interface:** `diagram_data(snapshot) -> dict | None`, `PlanningDiagram(QWidget).set_snapshot(snapshot)`. Support only the six IDs above, without importing catalog calculation logic. Geometry/data retain exact numeric snapshot facts. Layout fits width 220 and 900 without horizontal overflow, minimum height approximately 190. Expose accessible name/description and clearly label schematic/calculated status.

- [x] Test independent snapshot inputs/outputs first: total loss chain, SINR shortfall, signed motion, inverse-square relative trend, cable transit and optical feasible/infeasible windows.
- [x] Implement responsive diagrams; test real QPainter rendering, bounds and missing/cleared state.

## Task 4: Workbench integration and verification

**Owner:** root. **Files:** `field_tools.py`, `tool_registry.py`, `toolbox_reference.py`, `rf_tools_ui.py`; new `tests/test_planning_workbench_ui.py`; existing exact inventory tests as needed.

- [x] Write failing tests for six searchable category routes and five references, independent tab inputs, schematic visibility and stale-result clearing, preset reopen, export, survey-attachment validation and old snapshots.
- [x] Integrate pure catalog dispatch; categories RF except `propagation_delay` Networking and `optical_attenuator` Fiber & Power; append reference pages and host the diagram.
- [x] Update exact inventory assertions to 31 calculators + 3 inspectors + 1 planner + 16 references = 51 discovery records, retaining all prior identity checks.
- [x] Run new/focused tests, existing tools/search/preset/attachment/map compatibility tests, full isolated suite, and capture source UI at 1280×720, 1366×768, 1920×1080 and 125% scaling.
- [x] Obtain independent final code review; fix material findings. Record limits and verification in the plan plus current-state/matrix/agent log.
- [x] Commit only owned files on the feature branch. Leave main, Claude's branch and the original unowned edit untouched.

## Completion evidence

All four task groups delivered. Final isolated source gate: 846 tests across 133 modules, zero failures/skips. Source UI: 48 viewport cases at scale factors 1 and 1.25 plus optical-reference rendering, with no horizontal scrolling. Independent final code review passed. Local artifacts: `test-artifacts/field-planning-source-tests.log`, `field-planning-ui-{1,1.25}/report.json`, and `planning-diagrams-review.png`.

Test-driven integration also exposed six-significant-digit preset reload rounding; the host now restores saved numeric values without that loss. Optical schematics use saved canonical headroom so rounded endpoint labels cannot hide a real shortfall. Original field-planning guide content is retained before the dated expansion. No physical hardware, native DPI/accessibility or installer qualification is claimed; no main/Claude branch merge was performed.

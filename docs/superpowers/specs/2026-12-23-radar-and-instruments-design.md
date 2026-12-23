# Radar sensors and external instruments: design

Date: 2026-12-23. Owner request (Jesse Floyd): "Before installing the next build, find some way to add in radar into veilbreaker as well. I'm working on a project that utilizes 24Ghz and 60Ghz HLK-LD2450 and HLK-LD6004. However, there are probably other engineering tools out there that we could interface with. I just don't have them or have access to them." The owner approved the design below ("Sounds good") on 2026-12-23.

## Intent

The owner builds a product on Hi-Link mmWave presence radars. Veilbreaker becomes their bench and installation instrument for it. They should be able to:

- plug a module into a USB serial adapter and see what it reports, live;
- record a session as tamper-evident evidence and attach it to a survey;
- size a radome or cover correctly.

The connection is generic, so that a later instrument that emits JSON lines can be recorded without new code.

## Goals

1. Decode the HLK-LD2450 and HLK-LD6004 serial output, live and read-only.
2. Show a live top-down view, a target table and link health in a new Investigate section.
3. Record captures (raw bytes plus decoded frames) with integrity checks, then summarize them and attach them to a survey.
4. Add two calculators (radome thickness/spacing, FMCW range resolution) and one library article.
5. Provide a generic "JSON lines" instrument connection over serial or an external command.

## Non-goals

- Configuring the modules:
  - no baud, zone, sensitivity or mode commands;
  - no firmware or OTA;
  - no enabling of the LD6004 point cloud.
  Hi-Link's own tools do this.
- People counting, fall detection, tracking analytics or presence inference beyond what the module reports.
- Other radar models. The decoder interface allows them later.
- A command-line recorder.

## Anti-goals (a failure even if it works)

- **Veilbreaker writes to the device.** The serial port is opened and only read. No byte is ever written. A test enforces this with a transport that fails on write. This is the same read-only stance as the modem and Starlink connections. The module transmits radio on its own once powered; Veilbreaker neither starts nor configures that.
- **Reported values presented as measured truth, or units and directions invented.**
  - Values are labelled *sensor-reported*.
  - The LD6004 format is labelled as community-documented: Hi-Link's manual (V1.0, 2025-09) publishes no data format.
  - The LD6004 doppler value is a raw index, not m/s.
  - The LD2450 manual does not say which speed sign means approaching. Veilbreaker shows the sign and says the direction is not defined.
- **The interface freezes,** or a stuck or unplugged device breaks it.

## Protocol facts (sources in the article and the decoder docstrings)

### HLK-LD2450

Source: [Hi-Link manual](https://www.elemon.com.ar/images/productos/hojas-de-datos/radar-modulos/hlk-ld2450.pdf), section 6.

- Serial link: 256000 baud, 8N1, about 10 frames per second, streams without commands.
- Frame: `AA FF 03 00`, then three 8-byte target slots, then `55 CC` (30 bytes).
- Each slot is four little-endian 16-bit values: x, y, speed and resolution.
- For x, y and speed:
  - if the top bit is 1, the value is +(v − 0x8000);
  - if the top bit is 0, the value is −v.
- Units: x and y in mm, speed in cm/s.
- Resolution is unsigned, in mm: the size of one distance gate.
- An all-zero slot means no target.
- The manual's example `0E 03 B1 86 10 00 40 01` decodes to x −782 mm, y 1713 mm, speed −16 cm/s and resolution 320 mm. The manual itself says 360; 0x0140 is 320. Tests pin 320.

### HLK-LD6004

Sources: [swherdman/HLK-LD6004](https://github.com/swherdman/HLK-LD6004) and [its monitor script](https://gist.github.com/swherdman/fdac674642f39afc50415daad07511e2), corroborated by the [ESPHome component](https://github.com/davidcoulson/esphome-hlk-ld6004).

- Serial link: 115200 8N1, streams on boot.
- TinyFrame layout: `SOF 0x01`, then ID (u16, big-endian), LEN (u16, BE) and TYPE (u16, BE), then HEAD_CKSUM, then LEN data bytes (little-endian fields), then DATA_CKSUM.
- Both checksums are `(~xor(bytes)) & 0xFF`. HEAD_CKSUM covers bytes 0–6.
- A frame with LEN 0 is 9 bytes; its data checksum is 0xFF by the same formula.
- Reject frames with LEN > 1024.
- Type 0x0A04 (targets): u32 count n, then n × 20 bytes: x, y, z (float32, metres), doppler (int32, raw index) and id (int32, meaning undefined).
- Type 0x0A0A (presence): four u32 values, one per zone; non-zero means occupied.
- Other types (0x0100 boot, 0x0A08 point cloud, ACKs) are counted by type and not decoded.

### Both modules

- Detection range is about 6 m. The LD2450 field of view is about ±60° horizontal per its manual; the LD6004's is ±60° horizontal and vertical.
- Axis orientation depends on mounting. Veilbreaker plots the reported x (left/right) against y (forward) and says so.

## Approaches considered

1. **Live panel plus capture files plus survey attachment, all inside the app (chosen).**
   - Read-only serial reader thread, pure decoders and a self-contained JSON capture file.
   - Captures attach to surveys the way Mobile walk sessions already do.
   - Fits the existing evidence model and works offline.
2. **External bridge only.** Users run a separate script that converts radar output to JSON for the existing adapter mechanism. Rejected: no live view, and the user has to write code.
3. **Radar as a diagnostic run option** that collects N seconds during an investigation run. Rejected for now: radar is a continuous bench activity, not a one-shot metric. Run reports can still reference attached captures through surveys.

## Design

### Configuration

- New `instrument` section in the app configuration: `model`, `port`, `baudrate`, `json_command`.
  - `model` is one of `hlk_ld2450`, `hlk_ld6004` or `json_lines`.
  - `baudrate` of 0 means the model default.
  - `json_command` is the argument list for JSON lines over a command. When it is set and the model is `json_lines`, the command is used instead of the port.
- Configuration → Connections gets an **Instrument** section with model, serial port, baud rate (0 = default) and a guidance line. The command is set only in Advanced JSON, as for the cellular adapter.
- This is an additive change to `AppConfig` in `core.py`, which is a high-conflict file. It is recorded in the coordination log.

### Investigate → new group "Instruments", section "Radar and instruments"

| Part | Contents |
| --- | --- |
| Header line | Model, port and baud from configuration, with a link-style button to Configuration. |
| Buttons | **Connect** / **Disconnect**, **Record** / **Stop recording**. Record is enabled only while connected. |
| Notice | "Sensor-reported values. Veilbreaker only listens; it never sends anything to the device." For the LD6004, add "Data format is community-documented, not published by Hi-Link." |
| Health line | Frames per second, frames received, rejected frames and bytes discarded, time since the last frame. After 3 s with no valid frame: "No valid frames: check wiring, power and baud rate". |
| Radar view (radar models) | A custom painted top-down widget. Sensor at the bottom centre; 1 m range rings to 6 m; ±60° lines; up to three targets as numbered dots with 3-second trails. Equal metre scale on both axes. Axes labelled x and y (sensor-reported). |
| Target table | Target, x m, y m, z m (LD6004 only), distance m, angle °, speed. Speed is in cm/s with "(sign: direction not defined by manual)" for the LD2450, and "doppler index (raw)" for the LD6004. For the LD6004, a presence line: Zone 1–4 occupied/empty. |
| JSON lines view | A table of field → latest value for the most recent object, plus objects received and lines rejected. |
| Recent captures | Time, model, duration, frames, status. **Show summary** and **Open folder**. Interrupted captures show **Finalize**. |

Derived values: distance = √(x² + y² [+ z²]), and angle = atan2(x, y) in degrees. They are labelled calculated from sensor-reported coordinates.

### Threading

- A daemon reader thread reads the transport with a short timeout (0.1 s) into a decoder and pushes results to a `queue.Queue`.
- A `QTimer` (100 ms) in the panel drains the queue.
- Disconnect, unplugging and read errors end the thread cleanly and show the error. The UI never blocks.
- The transport interface is `read(max_bytes) -> bytes` plus `close()`. There is deliberately no write method.
- Transports:
  - serial: pyserial is already a dependency; open read-only with `exclusive=True`, falling back without it as the AT transport does;
  - command: subprocess stdout; stdin is not connected.

### Captures

- Stored at `<data_dir>/instrument-captures/<capture_id>.json`. `capture_id` is a UTC timestamp plus a short random suffix.
- While recording, raw chunks are appended as JSON lines to `<capture_id>.partial.jsonl`, each `{t, b64}` with t in seconds since the start.
- **Stop** writes the final file atomically and deletes the partial. A partial found later is listed as interrupted; **Finalize** writes it with status `interrupted`.
- Final file contents:
  - `format: "veilbreaker.instrument.capture"`, `version: 1`;
  - `capture_id`, `status` (`complete` or `interrupted`), `started_utc`, `ended_utc`;
  - `instrument` (model, port, baud, decoder id, format source);
  - `chunks` (the raw bytes with times);
  - `frames` (the decoded frames with times);
  - `stats` and `summary`.
- Validation on load:
  - format and version must match;
  - the raw chunks are re-decoded and must equal the stored frames;
  - size is at most 32 MiB.
- Recording stops by itself at 30 minutes or 32 MiB, with a note.
- **Summary** (calculated from sensor-reported values):
  - duration, frames, mean frames per second, rejected frames;
  - most targets at once, nearest and farthest distance, angle range;
  - dropouts (gaps over 0.5 s), plus presence time per zone for the LD6004;
  - for JSON lines: object count and the field names seen.

### Surveys

- Survey → **Attach instrument capture…** (file picker opening in the captures folder). It attaches to the selected point if one is selected, otherwise survey-wide.
- Mirrors the walk-evidence module:
  - the capture is copied to `instrument-evidence/<survey stem>/<sha256>.json`;
  - the record in `session['instrument_sources']` holds sha256, capture_id, model, status, frame_count, run_id (or none) and attached_utc;
  - at most 20 captures and 64 MiB per survey;
  - the survey must not be completed.
- The export bundles `instrument-capture-<sha256>.json`. The report gets a section, "Attached instrument captures", with summary values labelled sensor-reported and calculated.

### Tools and library

- Calculator `radome`. Inputs:
  - frequency (GHz);
  - relative permittivity εr;
  - order N (1–5).

  Outputs:
  - wall thickness T = N·c / (2f√εr) in mm;
  - antenna-to-inner-surface spacing d = N·c / (2f) in mm;
  - wavelength in the material in mm.

  Uses c = 299 792 458 m/s; the manuals round to 3×10⁸. Notes: uniform thickness, loss tangent not modelled.
- Calculator `fmcw_range_resolution`. Inputs: sweep bandwidth (MHz). Outputs: ΔR = c/(2B) in cm. Note: theoretical; module firmware reports coarser gates. The LD2450 reports a resolution field.
- Both calculators are registered in the RF group.
- Article "mmWave presence radar: reading LD2450 and LD6004 output", group RF fundamentals, reviewed 2026-12-23. Structure: observe / measure / assumptions / next test / in Veilbreaker / limitations / sources. It covers:
  - FMCW in one paragraph;
  - what x, y, speed, resolution, doppler index and zones mean;
  - worked range resolution;
  - field of view and mounting;
  - radome worked values from the manuals' material tables;
  - ghost targets from reflections;
  - mutual interference between 24 GHz radars;
  - what Veilbreaker does not verify.

### Documentation and qualification

- New `docs/radar-and-instruments.md`.
- Rows in `docs/hardware-support.md` and FEATURE_MATRIX.
- Field acceptance steps for the owner: connect each module, check the live view against a person at known distances, record, attach and export.
- Handoff entry with the rulings.

## What is left to the builder

- Colours and painting details within the existing charcoal/teal style.
- The exact decoder class shapes and test layout.
- The wording of messages beyond the notices above.

## Rulings in this design

- **Read-only.** Configuration commands are out. If wrong: the owner configures modules in Hi-Link's tool. Adding commands later is a separate security decision.
- **Captures are JSON with base64 raw chunks.** They are small: about 300 B/s for the LD2450 and about 1 KB/s for the LD6004 without point cloud. If wrong: a binary container would be needed for high-rate instruments.
- **The instrument config lives in `AppConfig`.** It is additive. If wrong: a migration of one section.

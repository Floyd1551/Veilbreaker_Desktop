# Radar sensors and external instruments: design

Date: 2026-12-23. Owner request (Jesse Floyd): "Before installing the next build, find some way to add in radar into veilbreaker as well. I'm working on a project that utilizes 24Ghz and 60Ghz HLK-LD2450 and HLK-LD6004. However, there are probably other engineering tools out there that we could interface with. I just don't have them or have access to them." The owner approved the design below ("Sounds good") on 2026-12-23, then answered two open questions: "wall or ceiling", and "They can both be connected to search for and avoid interferrence." They also have a PCB design for a custom array and remote worker units, to be developed another time (out of scope here; the JSON-lines connection is the likely bridge).

## Intent

The owner builds a product on Hi-Link mmWave presence radars. Veilbreaker becomes their bench and installation instrument for it. They should be able to:

- plug a module into a USB serial adapter and see what it reports, live;
- record a session as tamper-evident evidence and attach it to a survey;
- size a radome or cover correctly.

- connect several modules at once on one clock, to look for and avoid interference between them.

The connection is generic, so that a later instrument that emits JSON lines can be recorded without new code.

## Goals

1. Decode the HLK-LD2450 and HLK-LD6004 serial output, live and read-only, from up to four devices at once. Each device has an operator-stated mounting: wall or ceiling.
2. Show a live top-down view, a target table and link health in a new Investigate section.
3. Record captures (raw bytes plus decoded frames) with integrity checks, then summarize them and attach them to a survey.
4. Add two calculators (radome thickness/spacing, FMCW range resolution) and one library article.
5. Provide a generic "JSON lines" instrument connection over serial or an external command.
6. Show interference symptoms side by side on a shared clock: rejected frames, dropouts and transient (ghost) targets per device, and the moments when two or more devices show them together.

## Non-goals

- Configuring the modules:
  - no baud, zone, sensitivity or mode commands;
  - no firmware or OTA;
  - no enabling of the LD6004 point cloud.
  Hi-Link's own tools do this.
- People counting, fall detection, tracking analytics or presence inference beyond what the module reports.
- Other radar models. The decoder interface allows them later.
- A command-line recorder.
- Claiming to detect interference itself. Veilbreaker cannot see 24 or 60 GHz radio (the HackRF stops at 6 GHz). It shows symptoms in the sensors' own output and when they coincide, never a cause.
- The custom array and remote worker units (later).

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
- Axis orientation depends on mounting. The LD6004 has a top (ceiling) and side (wall) mode, set in Hi-Link's tool. Veilbreaker cannot read it, so the operator states the mounting for each device. It is recorded as operator-stated.
- A 24 GHz and a 60 GHz module use different bands and are not expected to interfere with each other directly. Modules in the same band can. The LD2450 manual advises not installing several 24 GHz radars facing each other.

## Approaches considered

1. **Live panel plus capture files plus survey attachment, all inside the app (chosen).**
   - Read-only serial reader thread, pure decoders and a self-contained JSON capture file.
   - Captures attach to surveys the way Mobile walk sessions already do.
   - Fits the existing evidence model and works offline.
2. **External bridge only.** Users run a separate script that converts radar output to JSON for the existing adapter mechanism. Rejected: no live view, and the user has to write code.
3. **Radar as a diagnostic run option** that collects N seconds during an investigation run. Rejected for now: radar is a continuous bench activity, not a one-shot metric. Run reports can still reference attached captures through surveys.

## Design

### Configuration

- New `instruments` list in the app configuration: up to four entries, each with `name`, `model`, `port`, `baudrate`, `mounting` and `json_command`.
  - `model` is one of `hlk_ld2450`, `hlk_ld6004` or `json_lines`. An unused slot is not stored.
  - `mounting` is `wall` or `ceiling`; the default is `wall`. It is ignored for JSON lines.
  - `name` defaults to "Device N".
  - `baudrate` of 0 means the model default.
  - `json_command` is the argument list for JSON lines over a command. When it is set and the model is `json_lines`, the command is used instead of the port.
- Configuration → Connections gets an **Instruments** section with four device rows. Each row has name, model (Not used / HLK-LD2450 / HLK-LD6004 / JSON lines), serial port, baud rate (0 = default) and mounting, plus a guidance line. The command is set only in Advanced JSON, as for the cellular adapter.
- This is an additive change to `AppConfig` in `core.py`, which is a high-conflict file. It is recorded in the coordination log.

### Investigate → new group "Instruments", section "Radar and instruments"

| Part | Contents |
| --- | --- |
| Device cards | One card per configured device: name, model, port, baud and mounting, with its own **Connect** / **Disconnect**, notice, health line and view. Cards sit side by side when there is room and stack otherwise. A link-style button goes to Configuration. |
| Panel buttons | **Connect all**, **Disconnect all** and **Record** / **Stop recording**. Record records every connected device into one capture on one clock. It is enabled while at least one device is connected. |
| Interference strip | Shown when two or more devices are connected. A 60-second strip chart per device of valid frames per second, plus marks for rejected frames, dropouts and transient targets. Seconds where two or more devices show a symptom are highlighted. Caption: "Symptoms in the sensors' own output. Veilbreaker cannot see 24 or 60 GHz radio, so it cannot identify a cause." |
| Notice | "Sensor-reported values. Veilbreaker only listens; it never sends anything to the device." For the LD6004, add "Data format is community-documented, not published by Hi-Link." |
| Health line | Frames per second, frames received, rejected frames and bytes discarded, time since the last frame. After 3 s with no valid frame: "No valid frames: check wiring, power and baud rate". |
| Radar view, wall mounting | A custom painted top-down widget. Sensor at the bottom centre; 1 m range rings to 6 m; ±60° lines; up to three targets as numbered dots with 3-second trails. Equal metre scale on both axes. Axes labelled x and y (sensor-reported). |
| Radar view, ceiling mounting | The same widget, centred: sensor in the middle, full-circle rings to 6 m and no field-of-view lines. Targets with negative y stay visible. Each dot is labelled with z when the model reports it. |
| Target table | Target, x m, y m, z m (LD6004 only), distance m, angle ° (wall) or horizontal distance m (ceiling), speed. Speed is in cm/s with "(sign: direction not defined by manual)" for the LD2450, and "doppler index (raw)" for the LD6004. For the LD6004, a presence line: Zone 1–4 occupied/empty. |
| JSON lines view | A table of field → latest value for the most recent object, plus objects received and lines rejected. |
| Recent captures | Time, model, duration, frames, status. **Show summary** and **Open folder**. Interrupted captures show **Finalize**. |

Derived values: distance = √(x² + y² [+ z²]), angle = atan2(x, y) in degrees (wall), and horizontal distance = √(x² + y²) (ceiling). They are labelled calculated from sensor-reported coordinates.

### Threading

- One daemon reader thread per connected device reads the transport with a short timeout (0.1 s) into a decoder and pushes results to a `queue.Queue`.
- All devices share one clock, `time.monotonic()` taken when the panel starts. Each chunk is stamped when it is read.
- A `QTimer` (100 ms) in the panel drains the queues.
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
  - `devices`: one entry per recorded device, each with:
    - `instrument` (name, model, port, baud, mounting stated by the operator, decoder id, format source);
    - `chunks` (the raw bytes with times on the shared clock);
    - `frames` (the decoded frames with times);
    - `stats` and `summary`;
  - `comparison` (when there are two or more devices).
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
- **Symptoms** per one-second bin, per device:
  - a rejected frame;
  - a dropout (no valid frame for more than 0.5 s);
  - a transient target: a target slot that is present for three frames or fewer between empty frames.
- **Comparison:** the seconds where two or more devices show a symptom together, with counts per device pair. Labelled as coincidence, not cause.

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
  - mutual interference between same-band radars: symptoms, separation and orientation, and what coincident symptoms do and do not show;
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
- **At most four devices.** That is enough for side-by-side comparison and keeps the panel readable. If wrong: raise the limit; nothing else changes.
- **Symptom thresholds:** dropout over 0.5 s (five missed frames at 10 Hz); transient target three frames or fewer. If wrong: thresholds are constants, and captures keep the raw bytes, so a summary can be recomputed.

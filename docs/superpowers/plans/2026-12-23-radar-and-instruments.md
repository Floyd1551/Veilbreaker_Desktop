# Radar Sensors and External Instruments Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Read-only live decoding, viewing, recording and survey attachment for HLK-LD2450 and HLK-LD6004 radars, and for generic JSON-lines instruments, with up to four devices on one clock, plus radome and range-resolution calculators and a library article.

**Architecture:**
- Pure decoders turn bytes into frame events.
- One reader thread per device reads a write-less transport and posts events to a queue.
- A Qt panel drains the queue, paints views and feeds a recorder.
- The recorder journals raw chunks and finalizes a self-contained JSON capture, which is validated on load by re-decoding.
- Survey attachment copies the approach of `survey_walk_evidence.py`.

**Tech Stack:** Python 3.13, PySide6, pyserial 3.5 (already a dependency), unittest.

**Spec:** `docs/superpowers/specs/2026-12-23-radar-and-instruments-design.md` (read it; protocol facts and copy are there).

## Global Constraints

### Read-only

- Never write a byte to a device.
- Transports have no `write` method.
- Serial is opened for reading only. The command transport's stdin is `subprocess.DEVNULL`.

### Labels and copy

- Values are labelled "sensor-reported". Derived values (distance, angle, horizontal distance, summaries) are labelled "calculated from sensor-reported values".
- LD6004 notice, verbatim: "Data format is community-documented, not published by Hi-Link."
- Panel notice, verbatim: "Sensor-reported values. Veilbreaker only listens; it never sends anything to the device."
- Interference caption, verbatim: "Symptoms in the sensors' own output. Veilbreaker cannot see 24 or 60 GHz radio, so it cannot identify a cause."
- LD2450 speed unit: "cm/s (sign: direction not defined by manual)". LD6004 speed unit: "doppler index (raw)".
- Mounting is recorded as operator-stated.

### Limits and thresholds

- Up to 4 devices.
- A capture is at most 1800 s and 32 MiB.
- A survey holds at most 20 captures and 64 MiB of them.
- A dropout is a gap of more than 0.5 s between valid frames.
- A transient target is a run of 3 frames or fewer.
- "No valid frames" warning after 3 s.

### Defaults

| Model | Baud | Range rings | Field of view |
| --- | --- | --- | --- |
| LD2450 | 256000 | 6 m | ±60° |
| LD6004 | 115200 | 6 m | ±60° |
| JSON lines | 115200 | — | — |

### Project rules

- Keep the charcoal/teal style (`from veilbreaker.gui import STYLE`).
- Check layouts at 1280×720, 1366×768 and 1920×1080, at 100% and 125%.
- Tests use unittest.
- Isolated gate:
  ```
  QT_QPA_PLATFORM=offscreen FONTCONFIG_FILE=… python -c "…run_source_tests(Path('tests').resolve())"
  ```
- Do not edit `docs/planning/PROGRESS_CHECKLIST.md` or `android-companion/`. No version change.
- Commit trailer:
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01C836xbVWcFKpCmGHaoxked
  ```

## Review Focus

1. A device unplugged mid-session (the read raises `SerialException` or `OSError`). Expected: that card shows the error and returns to Disconnected; other devices and the recording continue. Covered by Task 2 `test_read_error_posts_error_and_ends` and Task 6 `test_device_error_keeps_others_running`.
2. Garbage or wrong baud (random bytes, or a header split across reads). Expected: no crash, rejected frames and discarded bytes are counted, and the warning appears after 3 s. Covered by Task 1 `test_ld2450_resyncs_after_garbage_and_split_reads` and `test_ld6004_bad_checksums_rejected`, and Task 6 `test_no_valid_frames_warning`.
3. The app is closed or crashes while recording. Expected: the partial journal survives and is listed as interrupted, and Finalize produces a valid capture with status `interrupted`. Covered by Task 3 `test_finalize_partial_marks_interrupted`, including a truncated last line.
4. A capture file edited after recording. Expected: loading fails integrity validation and survey attachment refuses it. Covered by Task 3 `test_load_rejects_edited_frames` and Task 7 `test_attach_rejects_tampered_capture`.
5. A port already open in another program (Hi-Link's tool). Expected: a clear "port is in use or unavailable" error, nothing hangs. Covered by Task 2 `test_serial_open_failure_is_readable`.

---

### Task 1: Decoders

**Files:**
- Create: `src/veilbreaker/radar_protocols.py`
- Test: `tests/test_radar_protocols.py`

**Interfaces:**
- Produces:
  - `make_decoder(model: str) -> Decoder` for models `'hlk_ld2450' | 'hlk_ld6004' | 'json_lines'`. Anything else raises `ValueError`.
  - `Decoder` has `id: str`, `format_source: str`, `default_baud: int`, `max_targets: int`, `feed(data: bytes) -> list[dict]` and `stats: dict` with keys `frames`, `rejected`, `discarded_bytes` and `other_types` (a dict of `'0x0A08'` → count).
  - `MODELS = {'hlk_ld2450': 'HLK-LD2450 (24 GHz radar)', 'hlk_ld6004': 'HLK-LD6004 (60 GHz radar)', 'json_lines': 'JSON lines instrument'}`.
  - `feed` returns events:
    - `{'kind': 'targets', 'targets': [ {slot:int 1.., x_m, y_m, z_m|None, speed, speed_unit, resolution_m|None, id|None}, … ]}`. Only present targets are listed; an empty list is valid.
    - LD6004 presence: `{'kind': 'presence', 'zones': [bool]*4}`.
    - JSON lines: `{'kind': 'object', 'object': dict}`.
    - `{'kind': 'rejected', 'reason': str}`.
    - `{'kind': 'other', 'type': '0x0100'}`.
  - Decoding is deterministic for the same chunk sequence.

- [ ] **Step 1: Write failing tests** in `tests/test_radar_protocols.py`:
  - `test_ld2450_manual_example`. Feed `bytes.fromhex('AAFF0300 0E03B186 10004001' + '00'*16 + '55CC')`. Expect one targets event with one target: `slot 1`, `x_m == -0.782`, `y_m == 1.713`, `speed == -16`, `speed_unit == 'cm/s (sign: direction not defined by manual)'`, `resolution_m == 0.32`, `z_m is None`. Comment: the manual prints 360 mm, but 0x0140 is 320.
  - `test_ld2450_empty_frame_has_no_targets`. All-zero slots give `targets == []`.
  - `test_ld2450_resyncs_after_garbage_and_split_reads`. Feed `b'\x13\x37' + frame[:7]`, then `frame[7:] + frame`. Expect two targets events, `discarded_bytes == 2` and `rejected == 0`.
  - `test_ld2450_bad_tail_rejected`. A frame ending `55 CD` gives one rejected event, and the next good frame still decodes.
  - `test_ld6004_target_frame`. Build a frame with a test helper `tf(type, payload, id=0)` that computes BE header and XOR-NOT checksums, with a payload of `<I` 2 plus two `<fffii` targets `(0.5, 2.0, 1.1, -3, 7)` and `(-1.0, 3.0, 0.9, 0, 8)`. Expect `x_m ≈ 0.5`, `z_m ≈ 1.1`, `speed == -3`, `speed_unit == 'doppler index (raw)'` and `id == 7`. Assert the header bytes of `tf(0x0A0A, b'\0'*16)` equal `01 00 00 00 10 0A 0A EE`.
  - `test_ld6004_presence_and_zero_length_and_other`. A 0x0A0A payload of `<4I` (0, 1, 0, 2) gives zones `[False, True, False, True]`. LEN 0 (9 bytes, checksum 0xFF) and 0x0100 both give `other` events counted in `other_types`.
  - `test_ld6004_bad_checksums_rejected`. A corrupt header checksum is discarded and resyncs on the next 0x01. A corrupt data checksum gives a rejected event. LEN 2000 is rejected. A target count that disagrees with LEN gives a rejected event.
  - `test_json_lines`. `b'{"a": 1}\n{"b"'` then `b': 2}\nnot json\n[1]\n'` gives two object events and two rejected events (not JSON; not an object). A line over 65536 bytes is rejected without memory growth.
  - `test_unknown_model`. `make_decoder('x')` raises `ValueError`.
- [ ] **Step 2: Run them.** Command: `PYTHONPATH=tests:src python -m unittest test_radar_protocols -v`. Expected: ImportError.
- [ ] **Step 3: Implement `radar_protocols.py`.** The signed-field rule is in the spec. Docstrings cite the sources. Buffers are bounded: drop to the last header candidate when the buffer exceeds 4096 bytes (radar) or 65536 bytes (JSON).
- [ ] **Step 4: Run again.** Expected: all pass.
- [ ] **Step 5: Commit.** Message: `Radar: LD2450, LD6004 and JSON-lines decoders`.

### Task 2: Read-only transports and device readers

**Files:**
- Create: `src/veilbreaker/instrument_session.py`
- Test: `tests/test_instrument_session.py`

**Interfaces:**
- Consumes: `make_decoder`.
- Produces:
  - `SerialTransport(port: str, baudrate: int)` and `CommandTransport(argv: list[str])`. Both have `read(max_bytes: int) -> bytes` and `close()`, and neither has `write`.
  - `open_transport(device: InstrumentConfig) -> transport` (from Task 4; until then accept any object with `.model .port .baudrate .json_command`).
  - `DeviceReader(index: int, transport, decoder, clock: Callable[[], float], events: queue.Queue)` with `.start()`, `.stop()` and `.running`.
  - Queue items:
    - `('data', index, t, raw: bytes, events: list[dict])`;
    - `('error', index, t, message: str)`;
    - `('closed', index, t)`.

- [ ] **Step 1: Write failing tests:**
  - `test_reader_posts_data_with_clock_time`. A fake transport returns one LD2450 frame and then `b''`; the clock returns 5.0. Expect a `'data'` item with `t == 5.0` and one targets event. `stop()` gives `'closed'`.
  - `test_read_error_posts_error_and_ends`. The fake read raises `OSError('device disconnected')`. Expect an `'error'` item containing that text, then `running` is False.
  - `test_transports_have_no_write`. `assert not hasattr(SerialTransport, 'write')` and the same for `CommandTransport`.
  - `test_serial_never_writes`. Patch `serial.Serial` with a fake whose `write` raises `AssertionError`, open a `SerialTransport`, read, then close. Assert the fake was constructed with `exclusive=True` and the right baud.
  - `test_serial_open_failure_is_readable`. The fake raises `serial.SerialException('busy')`. Expect `RuntimeError` with "port COM9 is in use or unavailable" in the message.
  - `test_command_transport_reads_stdout_and_stdin_is_devnull`. Run `[sys.executable, '-c', 'print(\'{"v": 1}\')']`, read until `b''` and get `b'{"v": 1}\n'`. Patch `subprocess.Popen` to capture kwargs and assert `stdin is subprocess.DEVNULL`.
- [ ] **Step 2: Run them.** Expected: failures.
- [ ] **Step 3: Implement.**
  - `SerialTransport` opens with `timeout=0.1, exclusive=True`, retrying without `exclusive` on `TypeError`, as in `core.py`'s AT transport.
  - `CommandTransport` uses `Popen(argv, stdout=PIPE, stdin=DEVNULL, stderr=DEVNULL)` and `stdout.read1`. `close()` terminates, then kills after 2 s.
  - The reader is a daemon `threading.Thread`.
- [ ] **Step 4: Run again.** Expected: all pass.
- [ ] **Step 5: Commit.** Message: `Instruments: read-only transports and per-device reader threads`.

### Task 3: Captures, summaries, symptoms and comparison

**Files:**
- Create: `src/veilbreaker/instrument_capture.py`
- Test: `tests/test_instrument_capture.py`

**Interfaces:**
- Consumes: `make_decoder` and the event shapes from Task 1.
- Produces:
  - `CAPTURE_FORMAT = 'veilbreaker.instrument.capture'`, `MAX_CAPTURE_SECONDS = 1800`, `MAX_CAPTURE_BYTES = 32*1024*1024`.
  - `captures_folder(config) -> Path`, which is `config.root / 'instrument-captures'`, created on use.
  - `CaptureRecorder(folder: Path, devices: list[dict])`. Each device dict has `name, model, port, baudrate, mounting`. Methods:
    - `.capture_id`;
    - `.add(index: int, t: float, raw: bytes) -> bool` (False once a limit is reached);
    - `.stop() -> Path`.
    - Times are on the panel clock; the recorder stores `t - t0`, where `t0` is the first `add` time, and records `started_utc`.
  - `finalize_partial(path: Path) -> Path` sets status `interrupted`.
  - `load_capture(path: Path) -> dict` raises `ValueError` on any integrity failure.
  - `list_captures(folder: Path) -> list[dict]` returns `{path, capture_id, status ('complete' | 'interrupted' | 'partial'), started_utc, models, duration_s, frames}`, newest first.
  - `summarize(device_entry: dict) -> dict`, `symptoms(device_entry: dict) -> dict[int, list[str]]` and `compare(devices: list[dict]) -> dict`.

- [ ] **Step 1: Write failing tests.** Use a temp folder. Feed LD2450 frames at 0.1 s spacing via `recorder.add`.
  - `test_record_stop_and_load_round_trip`. The file has format, version 1, status `complete`, `devices[0]['instrument']` with `mounting_source == 'operator-stated'`, `decoder` and `format_source`. `load_capture` returns frames equal to those originally decoded. The partial journal is deleted after stop.
  - `test_load_rejects_edited_frames`. Change one stored `x_m`. `load_capture` raises `ValueError('…failed integrity validation…')`. Also reject a wrong format, a wrong version, and a file over 32 MiB (patch the limit to keep the test small).
  - `test_limits_stop_recording`. Patch `MAX_CAPTURE_SECONDS` to 1. `add` at t = 0 and t = 1.2 gives True then False. The final file has `notes` containing "time limit".
  - `test_finalize_partial_marks_interrupted`. Write a partial with a truncated final line. `finalize_partial` gives a loadable capture with status `interrupted` that keeps the complete lines. `list_captures` shows the partial before finalizing.
  - `test_summary_values`. For frames with targets at (0, 2 m) and (1, 1 m): `nearest_m ≈ 1.414`, `farthest_m == 2.0`, `max_targets == 2`, angle range 0–45° for wall mounting and none for ceiling, `frames_per_s ≈ 10`. A 0.8 s gap gives `dropouts == {'count': 1, 'longest_s': 0.8}`. LD6004 presence adds `zone_presence_s`. JSON lines gives `objects` and a sorted `fields` list (at most 50).
  - `test_symptoms_and_compare`. Device A has a rejected frame at 3.2 s and a transient target at 5.0–5.2 s (3 frames, then empty). Device B has a dropout starting at 3.0 s. `symptoms(A) == {3: ['rejected'], 5: ['transient target']}`. `compare([A, B])` has `coincident_count == 1`, `coincident_seconds == [3]`, `pairs == {'Device 1 + Device 2': 1}` and a `note` starting "Coincidence, not cause". A run of 4 frames is not transient.
- [ ] **Step 2: Run them.** Expected: failures.
- [ ] **Step 3: Implement.**
  - The journal is `<capture_id>.partial.jsonl`. The first line is a header (`format: CAPTURE_FORMAT + '.partial'`, devices, `started_utc`); each later line is `{"d", "t", "b64"}`, flushed per chunk.
  - The final file is written with `recovery.atomic_json`.
  - `load_capture` re-decodes each device's chunks in order, stamping each event with its chunk's `t`, and compares the result to the stored `frames`.
  - The summary is stored per device, and `comparison` at top level when there are two or more devices.
- [ ] **Step 4: Run again.** Expected: all pass.
- [ ] **Step 5: Commit.** Message: `Instruments: integrity-checked captures, summaries and interference symptoms`.

### Task 4: Configuration

**Files:**
- Modify: `src/veilbreaker/core.py` (`InstrumentConfig`, `AppConfig.instruments`, the `from_dict` parsing). This is a high-conflict file; keep the change additive.
- Create: `src/veilbreaker/instrument_settings.py`
- Modify: `src/veilbreaker/gui.py` (`CONFIGURATION_GROUPS` Connections gets "Instruments"; `build_connection_sections`, `save_network_settings`, `sync_network_settings`, `connection_values` and the feedback signals)
- Modify: `src/veilbreaker/settings_form.py` (`apply_instrument_settings`)
- Test: `tests/test_instrument_settings.py`

**Interfaces:**
- Produces:
  - `core.InstrumentConfig(name='', model='hlk_ld2450', port='', baudrate=0, mounting='wall', json_command=None)`, a dataclass.
  - `AppConfig.instruments: list[InstrumentConfig]`, default empty.
  - `InstrumentConfig.effective_baud() -> int`: the decoder default when `baudrate` is 0.
  - `InstrumentSettings(tabs, config)` with `.values() -> list[dict]` (4 rows, model `''` for Not used), `.sync(config)` and `.signals()` (list of change signals).
  - `settings_form.apply_instrument_settings(raw: dict, rows: list[dict]) -> AppConfig`.

- [ ] **Step 1: Write failing tests:**
  - `test_config_round_trip`. `from_dict` with two instruments and an invalid model or mounting falls back (an invalid model drops the entry, an invalid mounting becomes `'wall'`). More than 4 entries are truncated to 4. `json_command` is kept as a list of strings. Old configs without `instruments` load as `[]`.
  - `test_effective_baud`. Defaults are 256000, 115200 and 115200; an explicit 921600 is kept.
  - `test_apply_instrument_settings`:
    - Not-used rows are dropped.
    - The name defaults to "Device N".
    - A port with control characters, a baud outside 0–4,000,000, and a `json_lines` row with neither port nor `json_command` each raise `ValueError`.
    - The existing `json_command` for that slot is preserved.
  - `test_settings_panel_in_configuration`. `MainWindow` with a temp `data_dir` has a Configuration section "Instruments" with 4 rows. Setting row 1 to LD6004, `COM7`, ceiling and saving persists it to `config.json`.
- [ ] **Step 2: Run them.** Expected: failures.
- [ ] **Step 3: Implement.** Follow `HardwareSettings` patterns. The guidance line reads: "Veilbreaker only listens to these devices. Mounting is your statement of how the sensor is installed; it sets the live view. A JSON-lines command is set in Advanced JSON (instruments[n].json_command)."
- [ ] **Step 4: Run again,** plus `test_hardware_settings_ui` and `test_settings_form`. Expected: all pass.
- [ ] **Step 5: Commit.** Message: `Configuration: Instruments section (up to four devices)`.

### Task 5: Radar view widget and device card

**Files:**
- Create: `src/veilbreaker/radar_view.py`
- Create: `src/veilbreaker/instrument_card.py`
- Test: `tests/test_radar_view.py`

**Interfaces:**
- Consumes: the event shapes from Task 1, and `InstrumentConfig`.
- Produces:
  - `RadarView(mounting: str, max_range_m: float = 6.0, fov_deg: float | None = 60.0)` with `.set_targets(t: float, targets: list[dict])` and `.to_widget_point(x_m, y_m) -> QPointF`. Trails keep 3 s.
  - `derived(target: dict, mounting: str) -> dict` with `distance_m`, plus `angle_deg` for wall or `horizontal_m` for ceiling.
  - `DeviceCard(index: int, device: InstrumentConfig)` with:
    - signals `connect_requested(int)` and `disconnect_requested(int)`;
    - methods `.set_state('disconnected' | 'connecting' | 'connected' | 'error', message='')`, `.apply(t, events)`, `.set_health(fps: float, frames: int, rejected: int, discarded: int, since_last_s: float | None)` and `.reset()`;
    - attributes `.table` (QTableWidget), `.view` (`RadarView`, or None for JSON lines), `.zones_label` and `.health_label`.

- [ ] **Step 1: Write failing tests:**
  - `test_wall_view_geometry`. The sensor point is at bottom centre: `to_widget_point(0, 0)` has y close to the widget height minus a margin. `to_widget_point(0, 6)` is near the top, and a point with negative y lies below the sensor (clipped region).
  - `test_ceiling_view_geometry`. `to_widget_point(0, 0)` is the widget centre, and (0, −3) is visible inside the widget.
  - `test_derived_values`. (3, 4) wall gives `distance_m == 5`, `angle_deg ≈ 36.87`. With `z = 1.2` on ceiling it gives `horizontal_m == 5` and `distance_m ≈ 5.142`.
  - `test_card_table_and_units`. An LD2450 card applies the manual example and shows one row with "-0.78", "1.71" and the speed unit text from Global Constraints. An LD6004 card has a z column, a zones label "Zone 1 empty · Zone 2 occupied …" and the community-format notice. A JSON card has no view, and its table lists field → value.
  - `test_health_text`. `set_health(10.0, 120, 2, 5, 0.1)` gives text containing "10.0 frames/s", "2 rejected" and "5 bytes discarded". `since_last_s=3.5` with a connected state shows "No valid frames: check wiring, power and baud rate".
- [ ] **Step 2: Run them.** Expected: failures.
- [ ] **Step 3: Implement.** `RadarView` is a `QWidget` with `paintEvent`, using an equal scale on both axes, 1 m rings, ±fov lines for wall, numbered target dots and trails. Colours come from the existing palette. The card holds a header, a notice label, Connect/Disconnect buttons, the health label, the view and the table.
- [ ] **Step 4: Run again.** Expected: all pass.
- [ ] **Step 5: Commit.** Message: `Instruments: radar top-down view (wall/ceiling) and device card`.

### Task 6: Instruments panel, interference strip and Investigate wiring

**Files:**
- Create: `src/veilbreaker/instruments_ui.py`
- Modify: `src/veilbreaker/gui.py` (`RESULT_GROUPS` gets a group `("Instruments", ("Radar and instruments",))`; build the panel; refresh it on config save)
- Test: `tests/test_instruments_ui.py`

**Interfaces:**
- Consumes: Tasks 1–5.
- Produces:
  - `InstrumentsPanel(config, opener=open_transport, clock=time.monotonic)`. Methods:
    - `.connect_device(i)`, `.disconnect_device(i)`, `.connect_all()`, `.disconnect_all()`;
    - `.start_recording()`, `.stop_recording() -> Path | None`;
    - `.drain()` (called by a 100 ms `QTimer`);
    - `.reload(config)`.
  - Attributes: `.cards`, `.strip` (`InterferenceStrip`), `.captures_table`.
  - `InterferenceStrip` with `.add(index, t, events)`, `.symptom_seconds() -> dict[int, set[int]]` and `.coincident_seconds() -> list[int]`. It keeps 60 s.

- [ ] **Step 1: Write failing tests.** Use fake transports via `opener`, and a fake clock.
  - `test_cards_follow_configuration`. Two configured devices give two cards. With none, the panel shows "No instruments configured" and a button that navigates to Configuration → Instruments.
  - `test_connect_drain_and_display`. A fake LD2450 transport is drained; card 1 shows the target and the health line shows frames.
  - `test_device_error_keeps_others_running`. Device 2's fake raises `OSError` on read. Card 2 shows an error state with the message; card 1 keeps updating; a recording in progress continues and stops cleanly.
  - `test_record_all_devices_one_capture`. With two devices connected, record, drain, and stop. The capture has 2 devices, shared times, and a `comparison` key. It appears in `captures_table`. Record is disabled when nothing is connected.
  - `test_no_valid_frames_warning`. A connected device that has sent no valid frame for over 3 s (fake clock) shows the warning.
  - `test_strip_coincidence`. Rejected events on device 1 at t = 3.2 and device 2 at t = 3.7 give `coincident_seconds() == [3]`. The strip is hidden with fewer than 2 connected devices, and its caption matches Global Constraints.
  - `test_interrupted_capture_listed_and_finalized`. A partial file in the folder is listed with **Finalize**; clicking it gives a capture with status `interrupted`.
  - `test_section_in_investigate`. `MainWindow` has the section "Radar and instruments" under the group "Instruments".
- [ ] **Step 2: Run them.** Expected: failures.
- [ ] **Step 3: Implement.**
  - Closing the main window calls `disconnect_all()` and stops recording.
  - Hitting the recording limit stops recording and shows "Recording stopped at the 30-minute / 32 MiB limit."
  - Cards sit in a `FlowLayout` (existing widget) so they wrap on narrow windows.
- [ ] **Step 4: Run again,** plus `test_gui_finish` and `test_section_nav`. Expected: all pass.
- [ ] **Step 5: Check layouts.** Screenshots at 1280×720, 1366×768 and 1920×1080, at 100% and 125%, with 1 and 2 fake-connected devices (wall and ceiling). Nothing clipped; tables have at least 3 visible rows; buttons not stretched.
- [ ] **Step 6: Commit.** Message: `Investigate: Radar and instruments section with interference strip`.

### Task 7: Survey attachment, report and export

**Files:**
- Create: `src/veilbreaker/survey_instrument_evidence.py`
- Modify: `src/veilbreaker/survey.py` (export copies `instrument-capture-<sha256>.json`)
- Modify: `src/veilbreaker/survey_report.py` (`instrument_sources_html(session)`)
- Modify: `src/veilbreaker/survey_ui.py` (button "Attach instrument capture…", plus report/view validation as for walks)
- Test: `tests/test_survey_instrument_evidence.py`

**Interfaces:**
- Consumes: `load_capture` and `captures_folder`.
- Produces:
  - `attach_capture(config, path, source, run_id=None) -> dict` returns the session.
  - `read_attached_captures(config, path, session) -> list[dict]` returns `{record, capture, raw_bytes, sha256, path}`.
  - The record in `session['instrument_sources']` is `{sha256, capture_id, models: [..], status, frame_count, run_id, attached_utc}`.
  - Stored at `<survey dir>/instrument-evidence/<survey stem>/<sha256>.json`.

- [ ] **Step 1: Write failing tests,** using a temp survey made the way `tests/test_survey_walk_evidence.py` makes them:
  - `test_attach_and_read`. The record fields are as above, `run_id` is kept when it matches a step, and an unknown `run_id` raises "Choose a point from this survey."
  - `test_attach_rejects_tampered_capture` (the integrity error propagates).
  - `test_attach_refuses_duplicates_limits_and_completed_survey`. Duplicate `capture_id`, 21st capture, total over 64 MiB (patch the limit) and a completed survey are each refused.
  - `test_export_and_report`. The export ZIP contains `instrument-capture-<sha>.json` listed in the manifest. The report HTML has "Attached instrument captures", the model names, "sensor-reported" and "calculated", and the coincidence note when there are two or more devices.
- [ ] **Step 2: Run them.** Expected: failures.
- [ ] **Step 3: Implement,** mirroring `survey_walk_evidence.py`: the same `_link_or_reparse` checks, the `xb` write and the rollback.
- [ ] **Step 4: Run again,** plus the survey test modules (`test_survey*.py`). Expected: all pass.
- [ ] **Step 5: Commit.** Message: `Surveys: attach instrument captures; report and export them`.

### Task 8: Calculators and library article

**Files:**
- Create: `src/veilbreaker/radar_tools.py`
- Modify: `src/veilbreaker/field_tools.py` and `src/veilbreaker/tool_registry.py` (RF group)
- Modify: `src/veilbreaker/references/rf.py` (new article)
- Modify: `tests/test_tool_registry.py` (count 33 → 35)
- Modify: `tests/test_field_library_content.py` (the new slug in the 2026-12-23 set)
- Test: `tests/test_radar_tools.py`

**Interfaces:**
- Produces:
  - `TOOLS` (`radome`, `fmcw_range_resolution`), `REGISTRY` and `calculate(tool_id, inputs)` in the same shape as `geo_tools`.
  - Article slug `mmwave-presence-radar`.

- [ ] **Step 1: Write failing tests:**
  - `test_radome_values`, with c = 299 792 458:
    - f = 24.125, εr = 2.0, N = 1 gives thickness 4.393 mm (±0.001), spacing 6.213 mm and wavelength in material 8.787 mm;
    - f = 60, εr = 2.6, N = 1 gives thickness 1.549 mm and spacing 2.498 mm;
    - N = 2 doubles both.
  - `test_range_resolution_values`. 250 MHz gives 59.96 cm and 6000 MHz gives 2.498 cm.
  - `test_registered_in_rf`. Both tools are in the registry with group 'RF'.
  - `test_article_structure`. The slug exists, reviewed 2026-12-23, with headings for observe, measure, assumptions, next test, in Veilbreaker, limitations and sources. It contains "24.0–24.25 GHz", "±60°", "59.96 cm", "2.50 cm", "4.39 mm", "community-documented" and "do not install them" (paraphrasing the LD2450 manual's facing-radars advice). `related_tools` include `radome` and `fmcw_range_resolution`.
- [ ] **Step 2: Run them.** Expected: failures.
- [ ] **Step 3: Implement.**
  - Method text gives both formulas and states c.
  - Limitations: loss tangent not modelled; uniform thickness; firmware gates are coarser than ΔR; the manuals use 3×10⁸.
  - Article sources:
    - the LD2450 manual URL;
    - the LD6004 manual (V1.0, 2025-09) URL `https://ae01.alicdn.com/kf/S87abd006fa134f908f1d4b5e43b8ab0fK.pdf`;
    - swherdman/HLK-LD6004;
    - the ESPHome LD6004 docs.
- [ ] **Step 4: Run again,** plus the library and registry tests. Expected: all pass.
- [ ] **Step 5: Commit.** Message: `Toolbox: radome and FMCW range-resolution calculators; mmWave radar article`.

### Task 9: Documentation, acceptance steps, gate, push and install

**Files:**
- Create: `docs/radar-and-instruments.md`
- Modify:
  - `docs/hardware-support.md` (radar rows: read-only, community format for the LD6004);
  - `FEATURE_MATRIX.md` (new row; calculator, reference and record counts recomputed with `build_registry()`);
  - `docs/qualification/field-acceptance-protocol-1.0.md` (a new section of radar steps: connect each module; a person at 1, 2 and 4 m on the centre line and at ±45°; compare the readings; ceiling mounting check; two devices; record; attach; export; tamper check; unplug during recording);
  - `README.md` (one Investigate bullet);
  - `docs/planning/AGENT_HANDOFF.md` (an entry at the top with rulings: `AppConfig.instruments`, the new Investigate group, `session['instrument_sources']`, read-only stance).

- [ ] **Step 1: Write the docs.** The user guide covers wiring (3.3 V logic: use a 3.3 V USB-serial adapter; the LD6004 needs a ≥1 A 3.3 V supply per its manual), settings, live view, mounting, recording, interference reading, attaching and limits.
- [ ] **Step 2: Run the full isolated gate.** Expected: exit 0. The test count is the previous 1,220 plus the new tests, and the only skip is the 1 Windows-only skip.
- [ ] **Step 3: Commit.**
  - Message: `Docs: radar and instruments guide, acceptance steps, handoff`.
  - Then push: `git push origin claude/sleepy-maxwell-cb546k`.
  - Confirm CI passes on windows-latest and ubuntu-24.04.
- [ ] **Step 4: Build and install on the owner's PC,** using the established release-build route on jcf-win, with the owner's history and `offline-data` preserved. Then check the result:
  - self-test passes;
  - the new section opens;
  - with no device attached, Connect on a non-existent port shows the readable error.

  If a module is attached to jcf-win, run a read-only live check and record what was seen, labelled as an agent check, not field acceptance.
- [ ] **Step 5: Record the CI and install results** in the handoff entry. Commit and push.

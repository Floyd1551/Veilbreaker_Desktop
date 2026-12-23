# Radar and instruments

Status as of 2026-12-23, Desktop 0.77.0rc1. Implemented and fixture-tested. **Not yet qualified with real modules**: the field acceptance protocol, section 12, has the steps.

Veilbreaker can listen to up to four serial instruments at once:

- HLK-LD2450 24 GHz radar modules;
- HLK-LD6004 60 GHz radar modules;
- any instrument that prints one JSON object per line.

It shows their reports live, records them together on one clock, and marks interference-like symptoms. It can attach recordings to surveys.

> **Read only.** Veilbreaker never sends a byte to an instrument. It does not configure sensitivity, gates, zones or firmware. Use the manufacturer's tool for that, after closing the port in Veilbreaker.

## What the values mean

| Kind | Examples | Label in the app |
| --- | --- | --- |
| Sensor-reported | Target x, y, z; speed; LD6004 zone states | "Sensor-reported" |
| Calculated from sensor-reported values | Distance, angle, horizontal distance, frames/s, dropouts, coincidences, capture summaries | "Calculated" |
| Operator-stated | Mounting (wall or ceiling), device names | "Operator-stated" |

Units:

- **LD2450.**
  - Positions are reported in millimetres and shown in metres.
  - Speed is in cm/s. The manual does not define which direction is positive, so the sign is shown as reported.
- **LD6004.**
  - Positions are reported in metres.
  - "Speed" is the module's raw doppler index. It is not converted to a velocity.
  - The LD6004 data format is **community-documented, not published by Hi-Link**, and may change with firmware.

Veilbreaker cannot see 24 or 60 GHz radio. It only sees what the modules report. A symptom in a module's output can come from:

- placement;
- supply;
- cabling;
- firmware;
- another radio.

## Wiring

Both modules use **3.3 V serial logic**. Use a USB-serial adapter set to 3.3 V, not 5 V.

| Module | Supply | Serial | Notes |
| --- | --- | --- | --- |
| HLK-LD2450 | 5 V, more than 200 mA (per its manual); IO level 3.3 V | 256000 baud, 8N1 | Connect module TX to adapter RX and ground to ground. The module streams about 10 frames/s without any command. |
| HLK-LD6004 | 3.3 V, at least 1 A (per its manual) | 115200 baud, 8N1 | A weak USB adapter supply causes resets and gaps. Use a separate 3.3 V regulator if the adapter cannot supply 1 A. |

Veilbreaker does not need the module's RX line, because it never sends anything.

If you have several 24 GHz modules, do not install them facing each other; the LD2450 manual advises against it.

## Settings

Open **Configuration › Instruments**. There are four rows; a row whose model is **Not used** is ignored. Each row has:

- **Name**: optional, shown on cards, captures and reports. It defaults to "Device N".
- **Model**: HLK-LD2450, HLK-LD6004 or JSON lines.
- **Serial port**: for example `COM7` on Windows or `/dev/ttyUSB0` on Linux.
- **Baud rate**: 0 means the model default (256000 for the LD2450; 115200 for the LD6004 and JSON lines).
- **Mounting**: wall or ceiling. This is your statement. It sets the live view and is recorded as operator-stated.

Press **Save connection settings**.

### JSON-lines instruments from a command

A JSON-lines instrument can also come from a local command instead of a serial port. Set `instruments[n].json_command` in **Advanced JSON**, for example `["python", "bridge.py"]`.

- The command's output is read line by line.
- Its input is closed.
- Veilbreaker stops it when you disconnect.

## Live view

Open **Investigate › Instruments › Radar and instruments**. Use **Connect** on a card, or **Connect all**.

Each card shows:

- the model, port, baud rate and mounting;
- the read-only notice (and, for the LD6004, the community-format notice);
- **link health**: frames/s, total frames, rejected frames (failed checks), bytes discarded while finding the next frame, and how long since the last valid frame.

  After 3 seconds with no valid frame, the card warns: "No valid frames: check wiring, power and baud rate".
- **a top-down view**:
  - *Wall*: the sensor is at the bottom, x to the right and y forward, with 1 m rings to 6 m and dashed ±60° lines.
  - *Ceiling*: the sensor is in the centre, with rings around it and each target's z next to it.

  Targets are numbered by slot and leave a 3-second trail.
- **a table**: x, y (and z for the LD6004), distance, then angle (wall) or horizontal distance (ceiling), and speed. Hover over a column header for its full name.
- **LD6004 zone states**, when the module sends them.
- **JSON-lines instruments**: the latest object, field by field.

If a port is open in another program, the card shows "Serial port … is in use or unavailable". Close the other program and connect again.

If a device is unplugged, only that card shows the error. Other devices and any recording carry on.

## Recording

1. Connect the devices you want.
2. Press **Record**. All connected devices go into **one capture**, timed on one shared clock from the moment you pressed Record. Devices connected afterwards are not added.
3. Press **Stop recording**. The capture is saved to `<data folder>/instrument-captures/`.

A capture stops by itself at **30 minutes or 32 MiB**. The capture's notes say which limit was reached.

If the journal cannot be written while recording (for example, the disk is full or the data drive was removed), recording stops. The status line says why, and what was already received is saved.

A capture is a single JSON file. It contains:

- each device's raw bytes with their times;
- the decoded frames, decoder statistics and summaries;
- for two or more devices, a comparison.

Opening a capture rebuilds it from its raw bytes and checks that every other value matches. It fails integrity validation if any of these were edited:

- frames, statistics, summaries or the comparison;
- duration, end time or notes;
- model labels, format or provenance labels;
- any unexpected field.

Some values cannot be proven from the file alone: device names, ports, the start time and whether a capture is complete. Attaching a capture to a survey records its SHA-256, and from then on any change is detected.

**Recorded captures** lists each capture from the header of its file. **Summary** validates the capture and shows its calculated summary. **Open folder** opens the captures folder.

While recording, Veilbreaker writes a journal (`<id>.partial.jsonl`). If the app is closed or crashes, the journal survives:

- it is listed under **Recorded captures** as *partial*, with a **Finalize** button;
- Finalize turns it into a capture marked **interrupted**;
- an incomplete last line is left out, and a note says so.

## Reading the interference strip

With two or more devices connected, the strip shows the last 60 seconds. There is one row per device.

**Teal bars** show valid frames per second, scaled to the busiest second shown. A gap or a dip shows a slow or silent second. Marks above the bars show symptoms:

- **Amber**: rejected frames (failed checks).
- **Red**: a dropout, meaning more than 0.5 s between valid frames.
- **Violet**: a transient target, meaning a target slot that appears for 3 frames or fewer between frames where it is empty.

The bottom row marks, in **yellow**, the seconds where two or more devices show symptoms together.

**Coincidence is not cause.** To test whether two radars disturb each other:

1. Record both together.
2. Record each alone, with the other powered off.
3. Compare.

Symptoms that occur together only when both are powered point to interaction. Then separate them, angle them apart or move them to different heights, and test again.

## Attaching to a survey

In **Surveys**, open a survey. Optionally select a point, then press **Attach instrument capture…**. With no point selected, the capture is attached to the whole survey.

- The capture is copied byte for byte into `instrument-evidence/<survey>/<sha256>.json` beside the survey. It is re-validated every time the survey reads it.
- A survey holds up to 20 captures and 64 MiB of them.
- Duplicates are refused. Completed surveys must be reopened first. Interrupted journals must be finalized first.
- The survey report has an **Attached instrument captures** section, with each device's calculated summary and the coincidence note.
- Exports include each capture as `instrument-capture-<sha256>.json`, listed in the evidence manifest.

## Related tools

In **Tools**:

- **Radar radome thickness and spacing**: T = N·c / (2f√εr), and spacing N·c / (2f).
- **FMCW radar range resolution**: ΔR = c / (2B).

The library article **mmWave presence radar** explains the modules, resolution, covers and a two-radar test.

## Other instruments

Anything that can print one JSON object per line over serial or from a command can be shown and recorded through the **JSON lines** model. Veilbreaker lists the fields it receives and records the raw lines.

Examples:

- an ESP32 bridge for your own sensor array;
- a lab instrument's logging output.

This is also the intended route for the owner's custom array and remote worker units until they get a dedicated decoder.

## Limits

- Read only: no configuration of modules; no parameters, gates or zones.
- No radio measurement at 24 or 60 GHz. Symptoms are in the modules' own output.
- The LD6004 point cloud (frame type 0x0A08) is counted but not decoded.
- Firmware tracking, filtering and update rates vary between firmware versions.
- Mounting height and tilt are not recorded beyond wall or ceiling.

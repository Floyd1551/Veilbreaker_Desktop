# Hardware breadth, generic receiver naming and release licensing: design

Date: 2026-12-25. Branch `claude/sleepy-maxwell-cb546k`. Owner approval: "Go ahead and make any edits needed" (2026-12-25), after the proposal in conversation.

## Intent

The owner wants Veilbreaker to work with the gear a field professional or a beginner brings, without overstating what has been tested. The owner has a HackRF now, will get an Ettus USRP B210 for a private cellular deployment, and has several cellular routers. The 1.0 release must also carry the owner's copyright and meet the open-source licence conditions (owner asked for the best approach "if possible" to copyright Veilbreaker).

## Goals

1. **Check.** Full source gate, layout screenshots of every workspace at 1280×720, 1366×768 and 1920×1080 at 100% and 125%, a click-through of the installed build. Fix what breaks.
2. **Generic receiver naming.** User-visible "HackRF" sections become receiver-neutral: Configuration › **Spectrum receivers**, **Discover receivers**, run option **Spectrum sweep**, readiness rows **Receiver tools** / **Receiver connection**, survey label **Spectrum receive**. Model and tool names stay where they are facts (a detected "HackRF One", `hackrf_sweep`, the capture's recorded command).
3. **Receiver types.** `SDRConfig.receiver` chooses `hackrf` (default, unchanged behaviour), `soapy_power` (SoapySDR: USRP B200/B210 through UHD, LimeSDR, bladeRF, Airspy, SDRplay, RTL-SDR) or `rtl_power` (RTL-SDR). All three tools write the rtl_power CSV that `parse_sweep_csv` already reads. Receive-only: Veilbreaker builds a fixed argument list (no shell) with no transmit options.
4. **Modem families.** Native read-only parsers for families whose response format is confirmed from the vendor's published AT manual (research in progress): Quectel LTE modules (EC25/EG25-G/EM06/EM12/EG18), SIMCom (`AT+CPSI?`), Telit (`AT#RFSTS`), Fibocom (`AT+GTCCINFO?`), Thales/Cinterion (`AT^SMONI`), u-blox (`AT+UCGED`). A family without an authoritative source stays on generic 3GPP and goes to the catalog as Planned.
5. **Private and test networks.** Cell matching reports PLMN 001-xx (test network), 999-xx (ITU-T E.212 internal use / private networks) and 315-010 (CBRS shared HNI) as **private or test network (not in public references)** instead of "not found". Serves the owner's B210 deployment.
6. **USB GPS without gpsd.** A GPS source setting: Auto (gpsd, then serial if configured), gpsd, Serial NMEA (port, baud), Off. The serial reader only listens: GGA, RMC and GSA sentences with valid checksums, the same `gps_*` metric keys as gpsd, fix quality and satellites kept, no writes to the port.
7. **Hardware catalog.** Configuration › **Hardware catalog** plus `docs/hardware-roadmap.md`: every device family with status Field-qualified, Fixture-tested, Planned (with what it needs), or Not planned (with the reason). Queue: B210 field qualification, KrakenSDR (direction finding of interference sources), spectrum analyzers (Signal Hound, tinySA, RF Explorer, SCPI bench analyzers), Ekahau project import and Sidekick, iBwave export import, NetAlly AirCheck/EtherScope, u-blox F9P, Windows Location API, cellular routers by brand.
8. **Release licensing** (owner's recommendations accepted as "make any edits needed"): a proprietary `LICENSE`; copyright line in an About dialog, README and report footers; an installer licence page showing a draft licence agreement marked for attorney review, with the LGPL carve-out (users may replace and debug the Qt libraries); OpenCellID CC BY-SA 4.0 attribution on reports that use cell reference data; an LGPL written offer in the notices and a tool that downloads and checksums the exact LGPL source archives for a release into a folder outside the repository; Qt WebEngine (Chromium) third-party attribution bundled as text with a checksum manifest, like the native licence texts. Qt's resource files carry no Chromium credits page (checked 2026-12-25), so the attribution comes from Qt's published documentation for the bundled version.

## Non-goals and anti-goals

- No transmit path, ever. No control of the owner's private network, no B210 FPGA images beyond UHD's standard ones.
- No claim of support beyond what is tested: every new driver is labelled "fixture-tested, not physically qualified".
- No guessed modem formats. A parser is written only from a vendor manual's documented syntax and examples.
- No stored router passwords in this round. Router support waits for the owner's brands and models.
- Ekahau, iBwave, KrakenSDR and analyzers are catalogued, not built, in this round.
- No version number change (owner: 1.0.0 at the end of the planned cycle).

## Approaches considered

1. **Chosen: external sweep tools behind one receiver setting.** `soapy_power` and `rtl_power` write the same CSV as `hackrf_sweep`, so one new collector reuses parsing, summaries, band survey and reports. The operator installs radioconda (UHD, SoapySDR and device modules) and `pip install soapy_power` in it. Matches how HackRF already works.
2. Native SoapySDR sampling inside Veilbreaker with numpy FFTs: no extra tool, but bundling UHD, SoapySDR and FPGA images adds hundreds of MB and driver risk to every install.
3. UHD-only support for the B210: covers the owner's next radio only and leaves LimeSDR, RTL-SDR and others out.

## Decided details

- `SDRConfig` gains `receiver` (`hackrf`), `device` (SoapySDR device string or RTL index, empty = first), `gain_db` (for soapy_power/rtl_power) and `sample_rate_hz` (soapy_power). Old configuration files load unchanged.
- Frequency limits: HackRF 1–6000 MHz (as now); rtl_power 24–1766 MHz; soapy_power 1–6000 MHz with the device's own limits enforced by the tool. Levels are relative dB for every receiver.
- Discovery: `soapy_power --detect`, `rtl_test -t`; absence is recorded only when the tool says so.
- Captures record receiver type, tool, device string and the exact command, as HackRF captures do.
- HackRF-only settings (amplifier, antenna power, LNA/VGA) appear only when HackRF is selected.
- The B210 cannot be shared: readiness notes that the private network software must be stopped before a Veilbreaker sweep uses the same radio.
- The copyright holder name is one constant; the owner names it (themself or Outpost Relay, the publisher name already in the installer).

## Left to the builder

Widget layout inside the new sections, exact wording of notes, test fixture contents, and the order of catalog rows.

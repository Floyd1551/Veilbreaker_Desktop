"""Failure paths of the HackRF collector.

Host-tool output below follows the upstream hackrf_info and hackrf_sweep sources
(greatscottgadgets/hackrf, host/hackrf-tools/src). It is fixture text, not a
record of a physical device test.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core
from veilbreaker.core import CommandResult, HackRFCollector, SDRConfig, SDRRange

HEADER = "hackrf_info version: 2024.02.1\nlibhackrf version: 2024.02.1 (0.9)\n"
FOUND = HEADER + (
    "Found HackRF\nIndex: 0\nSerial number: 0000000000000000a06063c8234e925f\n"
    "Board ID Number: 2 (HackRF One)\nFirmware Version: 2024.02.1 (API:1.08)\n"
    "Part ID Number: 0xa000cb3c 0x00614764\n"
)
RANGE = SDRRange("ISM 2.4", 2400, 2420)


def result(rc=0, stdout="", stderr="", timed_out=False):
    return CommandResult([], rc, stdout, stderr, 0.1, timed_out=timed_out)


class HackRFInfoFailureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.collector = HackRFCollector(SDRConfig(), Path(self.tmp.name))
        tools = patch.object(self.collector, "tool_path", side_effect=lambda name: name)
        tools.start()
        self.addCleanup(tools.stop)

    def info(self, res):
        with patch.object(core, "run_command", return_value=res):
            return self.collector.info()

    def test_missing_tools_leave_presence_unknown(self):
        with patch.object(self.collector, "tool_path", return_value=None):
            metrics, notes, summaries = self.collector.collect()
        self.assertEqual(summaries, [])
        self.assertNotIn("sdr_present", metrics)
        self.assertEqual(notes, ["hackrf_info not installed"])

    def test_no_board_is_reported_absent(self):
        metrics, notes = self.info(result(1, HEADER + "No HackRF boards found.\n"))
        self.assertIs(metrics["sdr_present"], False)
        self.assertEqual(len(notes), 1)
        self.assertIn("no HackRF boards", notes[0])
        self.assertNotIn("libhackrf version", notes[0])

    def test_no_board_skips_sweeps(self):
        calls = []

        def run(argv, timeout):
            calls.append(argv[0])
            return result(1, HEADER + "No HackRF boards found.\n")

        with patch.object(core, "run_command", side_effect=run):
            metrics, _, summaries = self.collector.collect([RANGE])
        self.assertEqual(calls, ["hackrf_info"])
        self.assertEqual(summaries, [])
        self.assertIs(metrics["sdr_present"], False)

    def test_busy_board_is_present_with_unknown_details(self):
        # hackrf_info continues past a LIBUSB open failure and exits 0.
        stdout = HEADER + "Found HackRF\nIndex: 0\nSerial number: 0000000000000000a06063c8234e925f\n"
        stderr = "hackrf_open() failed: USB error (-1000)\n"
        metrics, notes = self.info(result(0, stdout, stderr))
        self.assertIs(metrics["sdr_present"], True)
        self.assertEqual(metrics["sdr_serial"], "0000000000000000a06063c8234e925f")
        self.assertNotIn("sdr_board_id", metrics)
        self.assertTrue(any("hackrf_open() failed: USB error (-1000)" in n for n in notes), notes)
        self.assertTrue(any("remain unknown" in n for n in notes), notes)

    def test_read_failure_after_found_keeps_presence(self):
        stdout = HEADER + "Found HackRF\nIndex: 0\nSerial number: 0000000000000000a06063c8234e925f\n"
        stderr = "hackrf_board_id_read() failed: Pipe error (-9999)\n"
        metrics, notes = self.info(result(1, stdout, stderr))
        self.assertIs(metrics["sdr_present"], True)
        self.assertTrue(any("hackrf_board_id_read() failed" in n for n in notes), notes)

    def test_timeout_leaves_presence_unknown(self):
        metrics, notes = self.info(result(124, timed_out=True))
        self.assertNotIn("sdr_present", metrics)
        self.assertEqual(len(notes), 1)
        self.assertIn("timed out after 5 s", notes[0])

    def test_init_failure_leaves_presence_unknown(self):
        metrics, notes = self.info(result(1, "", "hackrf_init() failed: USB error (-1000)\n"))
        self.assertNotIn("sdr_present", metrics)
        self.assertIn("hackrf_init() failed: USB error (-1000)", notes[0])

    def test_unable_to_launch_leaves_presence_unknown(self):
        metrics, notes = self.info(result(126, "", "[Errno 13] Permission denied"))
        self.assertNotIn("sdr_present", metrics)
        self.assertIn("Permission denied", notes[0])

    def test_healthy_board_reports_identity(self):
        metrics, notes = self.info(result(0, FOUND))
        self.assertIs(metrics["sdr_present"], True)
        self.assertEqual(metrics["sdr_board_id"], "2 (HackRF One)")
        self.assertEqual(notes, [])


class HackRFSweepFailureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.collector = HackRFCollector(SDRConfig(sweeps=1), Path(self.tmp.name))
        tools = patch.object(self.collector, "tool_path", side_effect=lambda name: name)
        tools.start()
        self.addCleanup(tools.stop)

    def sweep(self, rc=0, csv_text=None, stderr="", timed_out=False):
        def run(argv, timeout):
            if csv_text is not None:
                Path(argv[argv.index("-r") + 1]).write_text(csv_text, encoding="utf-8")
            return result(rc, "", stderr, timed_out)

        with patch.object(core, "run_command", side_effect=run):
            return self.collector.sweep_range(RANGE)

    def capture_record(self):
        records = list(Path(self.tmp.name).glob("*.capture.json"))
        self.assertEqual(len(records), 1)
        return json.loads(records[0].read_text(encoding="utf-8"))

    def test_timeout_names_the_limit_and_is_recorded(self):
        with self.assertRaises(RuntimeError) as raised:
            self.sweep(124, "", timed_out=True)
        self.assertIn("timed out after", str(raised.exception))
        record = self.capture_record()
        self.assertIs(record["timed_out"], True)
        self.assertEqual(record["returncode"], 124)

    def test_busy_device_reports_the_open_failure_only(self):
        stderr = "call hackrf_sample_rate_set(20.000 MHz)\nhackrf_open() failed: Resource busy (-1000)\n"
        with self.assertRaises(RuntimeError) as raised:
            self.sweep(1, None, stderr)
        self.assertIn("hackrf_open() failed: Resource busy (-1000)", str(raised.exception))
        self.assertNotIn("call hackrf_sample_rate_set", str(raised.exception))

    def test_stalled_transfer_reports_the_stall_not_progress_lines(self):
        stderr = ("Stop with Ctrl-C\n3 total sweeps completed, 3.00 sweeps/second\n"
                  "0 total sweeps completed, 0.00 sweeps/second\n\n"
                  "Couldn't transfer any data for one second.\n\nExiting... hackrf_is_streaming() result: "
                  "HACKRF_TRUE (1)\nTotal sweeps: 3 in 2.00 seconds (1.50 sweeps/second)\n")
        with self.assertRaises(RuntimeError) as raised:
            self.sweep(1, "", stderr)
        message = str(raised.exception)
        self.assertIn("Couldn't transfer any data for one second.", message)
        self.assertNotIn("sweeps/second", message)

    def test_success_without_output_file_is_explicit(self):
        with self.assertRaises(RuntimeError) as raised:
            self.sweep(0, None, "")
        self.assertIn("no output file", str(raised.exception))

    def test_empty_capture_reports_no_bins(self):
        with self.assertRaises(ValueError) as raised:
            self.sweep(0, "")
        self.assertIn("No spectrum bins", str(raised.exception))

    def test_malformed_and_truncated_rows_are_skipped(self):
        rows = (
            "2026-12-21, 10:00:00.0, 2400000000, 2405000000, 1000000, 20, -70, -71, -72, -73, -74\n"
            "garbage line\n"
            "2026-12-21, 10:00:00.0, not-a-number, 2410000000, 1000000, 20, -60, -61\n"
            "2026-12-21, 10:00:00.0, 2405000000, 2410000000, 1000000, 20, -50, -51, -52, -53, -54\n"
            "2026-12-21, 10:00:00.0, 2410000000, 2415"
        )
        summary = self.sweep(0, rows)
        self.assertEqual(summary.bins, 10)
        self.assertEqual(summary.peak_db, -50.0)

    def test_collect_turns_sweep_failure_into_a_note(self):
        calls = []

        def run(argv, timeout):
            calls.append(argv[0])
            if argv[0] == "hackrf_info":
                return result(0, FOUND)
            return result(124, "", "", timed_out=True)

        with patch.object(core, "run_command", side_effect=run):
            metrics, notes, summaries = self.collector.collect([RANGE])
        self.assertEqual(calls, ["hackrf_info", "hackrf_sweep"])
        self.assertEqual(summaries, [])
        self.assertIs(metrics["sdr_present"], True)
        self.assertFalse(any(k.startswith("sdr_ism_2_4") for k in metrics))
        self.assertTrue(any(n.startswith("SDR sweep ISM 2.4 failed:") and "timed out" in n for n in notes), notes)


if __name__ == "__main__":
    unittest.main()

"""The operator-configured JSON command adapter (modem, router or satellite bridge)."""
import unittest
from unittest.mock import patch

from veilbreaker import core
from veilbreaker.core import AdapterConfig, CommandResult, JSONCommandAdapter


def adapter(prefix="", **config):
    config.setdefault("command", ["bridge", "--json"])
    return JSONCommandAdapter("satellite", AdapterConfig(**config), prefix=prefix)


def run(collector, rc=0, stdout="", stderr="", timed_out=False, exists=True):
    calls = []

    def fake(argv, timeout):
        calls.append((argv, timeout))
        return CommandResult(list(argv), rc, stdout, stderr, 0.1, timed_out=timed_out)

    with patch.object(core, "command_exists", return_value=exists), patch.object(core, "run_command", side_effect=fake):
        metrics, notes = collector.collect()
    return metrics, notes, calls


class JSONAdapterTests(unittest.TestCase):
    def test_unconfigured_adapter_is_silent(self):
        self.assertEqual(adapter(command=[]).collect(), ({}, []))

    def test_missing_command(self):
        metrics, notes, calls = run(adapter(), exists=False)
        self.assertEqual((metrics, calls), ({}, []))
        self.assertEqual(notes, ["satellite adapter command unavailable: bridge"])

    def test_field_map_and_prefix(self):
        body = '{"signal": {"rsrp": -97, "sinr": 12.5}, "registered": true, "vendor": {"model": "X1"}}'
        metrics, notes, calls = run(adapter(prefix="satellite_", field_map={"signal.rsrp": "rsrp"}, timeout_s=4), stdout=body)
        self.assertEqual(notes, [])
        self.assertEqual(calls[0][1], 4)
        # Mapped nested fields keep their canonical name; unmapped top-level fields get the prefix;
        # unmapped nested fields are dropped rather than guessed.
        self.assertEqual(metrics, {"rsrp": -97, "satellite_registered": True})

    def test_null_values_are_kept_as_unknown(self):
        metrics, _, _ = run(adapter(), stdout='{"rsrp": null}')
        self.assertIn("rsrp", metrics)
        self.assertIsNone(metrics["rsrp"])

    def test_failure_uses_stdout_when_stderr_empty(self):
        _, notes, _ = run(adapter(), rc=2, stdout="modem busy")
        self.assertEqual(notes, ["satellite adapter failed rc=2: modem busy"])

    def test_timeout_names_limit(self):
        metrics, notes, _ = run(adapter(timeout_s=3), rc=124, timed_out=True)
        self.assertEqual(metrics, {})
        self.assertEqual(notes, ["satellite adapter timed out after 3 s"])

    def test_invalid_json(self):
        _, notes, _ = run(adapter(), stdout="rsrp=-97")
        self.assertTrue(notes[0].startswith("satellite adapter did not return valid JSON"))

    def test_non_object_json_is_noted(self):
        for body in ("[1, 2]", "42", '"ok"', "null"):
            with self.subTest(body=body):
                metrics, notes, _ = run(adapter(), stdout=body)
                self.assertEqual(metrics, {})
                self.assertEqual(len(notes), 1)
                self.assertIn("not a JSON object", notes[0])


if __name__ == "__main__":
    unittest.main()

"""Connection guidance follows the selected backend without contacting hardware."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QTabWidget
from veilbreaker.core import AppConfig
from veilbreaker.hardware_settings import HardwareSettings


class HardwareSettingsUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_backend_guidance_updates_without_changing_other_fields(self):
        tabs = QTabWidget()
        form = HardwareSettings(tabs, AppConfig())
        before = form.values()
        self.assertIn("fallback", form.backend_help["cellular.backend"].text().lower())
        combo = form.fields["cellular.backend"]
        combo.setCurrentIndex(combo.findData("json"))
        self.assertIn("advanced json", form.backend_help["cellular.backend"].text().lower())
        after = form.values()
        self.assertEqual(after["cellular.backend"], "json")
        self.assertEqual({k: v for k, v in after.items() if k != "cellular.backend"},
                         {k: v for k, v in before.items() if k != "cellular.backend"})
        combo = form.fields["starlink.backend"]
        combo.setCurrentIndex(combo.findData("grpcurl"))
        self.assertIn("grpcurl", form.backend_help["starlink.backend"].text().lower())
        self.assertNotIn("connected", form.backend_help["starlink.backend"].text().lower())
        tabs.close()

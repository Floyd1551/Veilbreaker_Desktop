import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from veilbreaker.core import InstrumentConfig
from veilbreaker.instrument_card import DeviceCard
from veilbreaker.radar_protocols import make_decoder
from veilbreaker.radar_view import RadarView, derived
from test_radar_protocols import LD2450_EXAMPLE, tf
import struct


class RadarViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_wall_view_geometry(self):
        view = RadarView('wall')
        view.resize(400, 300)
        sensor = view.to_widget_point(0, 0)
        self.assertAlmostEqual(sensor.x(), 200, delta=1)
        self.assertGreater(sensor.y(), 300 - 40)
        far = view.to_widget_point(0, 6)
        self.assertLess(far.y(), 150)
        self.assertGreater(far.y(), 0)
        self.assertGreater(view.to_widget_point(0, -1).y(), sensor.y())
        view.grab()  # paints without error

    def test_ceiling_view_geometry(self):
        view = RadarView('ceiling')
        view.resize(400, 300)
        centre = view.to_widget_point(0, 0)
        self.assertAlmostEqual(centre.x(), 200, delta=1)
        self.assertAlmostEqual(centre.y(), 150, delta=1)
        behind = view.to_widget_point(0, -3)
        self.assertTrue(0 < behind.y() < 300)
        view.set_targets(1.0, [{'slot': 1, 'x_m': 0.0, 'y_m': -3.0, 'z_m': 1.2}])
        view.grab()

    def test_trails_keep_three_seconds(self):
        view = RadarView('wall')
        view.set_targets(0.0, [{'slot': 1, 'x_m': 0.0, 'y_m': 1.0, 'z_m': None}])
        view.set_targets(2.0, [{'slot': 1, 'x_m': 0.0, 'y_m': 2.0, 'z_m': None}])
        view.set_targets(4.0, [{'slot': 1, 'x_m': 0.0, 'y_m': 3.0, 'z_m': None}])
        self.assertEqual([point[0] for point in view.trails[1]], [2.0, 4.0])

    def test_derived_values(self):
        wall = derived({'x_m': 3.0, 'y_m': 4.0, 'z_m': None}, 'wall')
        self.assertAlmostEqual(wall['distance_m'], 5.0)
        self.assertAlmostEqual(wall['angle_deg'], 36.8699, places=3)
        ceiling = derived({'x_m': 3.0, 'y_m': 4.0, 'z_m': 1.2}, 'ceiling')
        self.assertAlmostEqual(ceiling['horizontal_m'], 5.0)
        self.assertAlmostEqual(ceiling['distance_m'], 5.142, places=3)
        self.assertNotIn('angle_deg', ceiling)


class DeviceCardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_card_table_and_units(self):
        card = DeviceCard(0, InstrumentConfig(model='hlk_ld2450', port='COM7'))
        card.apply(1.0, make_decoder('hlk_ld2450').feed(LD2450_EXAMPLE))
        self.assertEqual(card.table.rowCount(), 1)
        cells = [card.table.item(0, c).text() for c in range(card.table.columnCount())]
        self.assertIn('-0.78', cells)
        self.assertIn('1.71', cells)
        self.assertIn('cm/s (sign: direction not defined by manual)', card.units_label.text())
        self.assertIn('calculated from sensor-reported', card.units_label.text())
        self.assertIn('metres', card.units_label.text())
        self.assertIn('never sends anything', card.notice.text())
        self.assertNotIn('community-documented', card.notice.text())
        self.assertEqual([card.table.horizontalHeaderItem(c).text() for c in range(card.table.columnCount())],
                         ['x', 'y', 'Dist.', 'Angle', 'Speed'])
        self.assertEqual(card.table.verticalHeaderItem(0).text(), '1')

        ld6004 = DeviceCard(1, InstrumentConfig(model='hlk_ld6004', port='COM8', mounting='ceiling'))
        headers = [ld6004.table.horizontalHeaderItem(c).text() for c in range(ld6004.table.columnCount())]
        self.assertIn('z', headers)
        self.assertIn('Horiz.', headers)
        self.assertIn('Data format is community-documented, not published by Hi-Link.', ld6004.notice.text())
        ld6004.apply(1.0, make_decoder('hlk_ld6004').feed(tf(0x0A0A, struct.pack('<4I', 0, 1, 0, 0))))
        self.assertEqual(ld6004.zones_label.text(),
                         'Zones (sensor-reported): Zone 1 empty · Zone 2 occupied · Zone 3 empty · Zone 4 empty')
        self.assertIn('doppler index (raw)', ld6004.units_label.text())

        json_card = DeviceCard(2, InstrumentConfig(model='json_lines', port='COM9'))
        self.assertIsNone(json_card.view)
        json_card.apply(1.0, [{'kind': 'object', 'object': {'temp_c': 21.5, 'nested': {'a': 1}}}])
        rows = {json_card.table.item(r, 0).text(): json_card.table.item(r, 1).text() for r in range(json_card.table.rowCount())}
        self.assertEqual(rows, {'temp_c': '21.5', 'nested': '{"a": 1}'})

    def test_health_text(self):
        card = DeviceCard(0, InstrumentConfig(model='hlk_ld2450', port='COM7'))
        card.set_state('connected')
        card.set_health(10.0, 120, 2, 5, 0.1)
        text = card.health_label.text()
        for part in ('10.0 frames/s', '120 frames', '2 rejected', '5 bytes discarded'):
            self.assertIn(part, text)
        self.assertNotIn('No valid frames', text)
        card.set_health(0.0, 120, 2, 5, 3.5)
        self.assertIn('No valid frames: check wiring, power and baud rate', card.health_label.text())
        card.set_state('disconnected')
        card.set_health(0.0, 120, 2, 5, 3.5)
        self.assertNotIn('No valid frames', card.health_label.text())

    def test_states_drive_buttons(self):
        card = DeviceCard(0, InstrumentConfig(model='hlk_ld2450', port='COM7'))
        requested = []
        card.connect_requested.connect(requested.append)
        card.connect_button.click()
        self.assertEqual(requested, [0])
        card.set_state('connected')
        self.assertFalse(card.connect_button.isEnabled())
        self.assertTrue(card.disconnect_button.isEnabled())
        card.set_state('error', 'Serial port COM7 is in use or unavailable: busy')
        self.assertTrue(card.connect_button.isEnabled())
        self.assertIn('in use or unavailable', card.state_label.text())


if __name__ == '__main__':
    unittest.main()

import math
import unittest

from veilbreaker.engineering_tools import calculate
from veilbreaker.engineering_diagrams import diagram_data


class EngineeringToolsTests(unittest.TestCase):
    def test_mtu_mss_ipv4_ipv6_and_tunnel_overhead(self):
        basic = calculate('mtu_mss', dict(mtu=1500, ip_header=20, tcp_header=20, encapsulation=0))
        self.assertEqual(basic['outputs']['Effective IP MTU (bytes)'], 1500)
        self.assertEqual(basic['outputs']['TCP MSS (bytes)'], 1460)
        v6 = calculate('mtu_mss', dict(mtu=1500, ip_header=40, tcp_header=20, encapsulation=40))
        self.assertEqual(v6['outputs']['TCP MSS (bytes)'], 1400)
        self.assertEqual(v6['kind'], 'calculated estimate')

    def test_tcp_bandwidth_delay_product(self):
        result = calculate('tcp_bdp', dict(bandwidth=100, rtt=40))
        self.assertEqual(result['outputs']['Bandwidth-delay product (bytes)'], 500000)
        self.assertAlmostEqual(result['outputs']['Bandwidth-delay product (MiB)'], 500000 / 1048576)

    def test_fiber_budget_and_shortfall(self):
        values = dict(tx_min=-3, rx_sensitivity=-20, length=10, attenuation=.35,
                      connectors=2, connector_loss=.5, splices=4, splice_loss=.1, reserve=3)
        result = calculate('fiber_budget', values)
        self.assertAlmostEqual(result['outputs']['Estimated receive power (dBm)'], -7.9)
        self.assertAlmostEqual(result['outputs']['Margin after reserve (dB)'], 9.1)
        values['length'] = 100
        self.assertLess(calculate('fiber_budget', values)['outputs']['Margin after reserve (dB)'], 0)

    def test_poe_budget_and_shortfall(self):
        values = dict(supply=180, allocated=100, target=30, reserve=20)
        result = calculate('poe_budget', values)
        self.assertEqual(result['outputs']['Headroom after target (W)'], 30)
        self.assertEqual(result['outputs']['Additional same-demand devices after target'], 1)
        values['allocated'] = 160
        self.assertEqual(calculate('poe_budget', values)['outputs']['Additional same-demand devices after target'], 0)
        self.assertLess(calculate('poe_budget', values)['outputs']['Headroom after target (W)'], 0)
        fractional = calculate('poe_budget', dict(supply='.3', allocated='0', target='.1', reserve='0'))
        self.assertEqual(fractional['outputs']['Additional same-demand devices after target'], 2)

    def test_schematic_diagrams_use_the_calculation_snapshot(self):
        fiber = calculate('fiber_budget', dict(tx_min=-3, rx_sensitivity=-20, length=10, attenuation=.35,
                                               connectors=2, connector_loss=.5, splices=4, splice_loss=.1, reserve=3))
        data = diagram_data(fiber)
        self.assertEqual(data['kind'], 'fiber_budget')
        self.assertIn('-7.9', ' '.join(data['stages']))
        self.assertIn('9.1', data['caption'])
        self.assertFalse(data['shortfall'])
        poe = calculate('poe_budget', dict(supply=180, allocated=100, target=30, reserve=20))
        data = diagram_data(poe)
        self.assertEqual(data['kind'], 'poe_budget')
        self.assertIn('30', data['caption'])
        self.assertFalse(data['shortfall'])
        poe['outputs']['Headroom after target (W)'] = -5
        self.assertTrue(diagram_data(poe)['shortfall'])
        self.assertIsNone(diagram_data(calculate('tcp_bdp', dict(bandwidth=100, rtt=40))))

    def test_schematic_stages_fit_narrow_canvas(self):
        from veilbreaker.engineering_diagrams import stage_rects
        for width in (200, 270, 900):
            rectangles = stage_rects(width)
            self.assertEqual(len(rectangles), 3)
            self.assertTrue(all(rect.left() >= 0 and rect.right() <= width for rect in rectangles))

    def test_reject_bad_inputs_and_inconsistent_headers(self):
        with self.assertRaises(ValueError):
            calculate('mtu_mss', dict(mtu=68, ip_header=40, tcp_header=60, encapsulation=0))
        with self.assertRaises(ValueError):
            calculate('mtu_mss', dict(mtu=1500, ip_header=21, tcp_header=20, encapsulation=0))
        with self.assertRaises(ValueError):
            calculate('tcp_bdp', dict(bandwidth=0, rtt=40))
        with self.assertRaises(ValueError):
            calculate('fiber_budget', dict(tx_min=-3, rx_sensitivity=-20, length=math.nan,
                                           attenuation=.35, connectors=2, connector_loss=.5,
                                           splices=4, splice_loss=.1, reserve=3))
        with self.assertRaises(ValueError):
            calculate('poe_budget', dict(supply=True, allocated=0, target=30, reserve=0))
        with self.assertRaises(ValueError):
            calculate('fiber_budget', dict(tx_min=-3, rx_sensitivity=-20, length=1,
                                           attenuation=.35, connectors=1.5, connector_loss=.5,
                                           splices=0, splice_loss=.1, reserve=3))
        with self.assertRaises(ValueError):
            calculate('mtu_mss', dict(mtu=1500.5, ip_header=20, tcp_header=20, encapsulation=0))


class EngineeringReferenceAuditTests(unittest.TestCase):
    """2026-12-21 audit: independent anchors for tools the October audit did not cover.

    See docs/rf-calculator-accuracy.md for sources and findings.
    """

    def out(self, tool, **values):
        return calculate(tool, values)['outputs']

    def test_ethernet_frame_rate_reference_values(self):
        # Classic Ethernet maxima (8-byte preamble + 12-byte gap = 20 bytes of wire overhead):
        # 64-byte frames: 1,488,095 frame/s at 1 Gbit/s and 148,810 at 100 Mbit/s;
        # 1518-byte frames: 81,274 at 1 Gbit/s and 8,127 at 100 Mbit/s.
        for frame, rate, frames_per_s, serialization_us in [(64, 1000, 1488095.238, .512), (64, 100, 148809.524, 5.12),
                                                            (1518, 1000, 81274.382, 12.144), (1518, 100, 8127.438, 121.44)]:
            with self.subTest(frame=frame, rate=rate):
                result = self.out('serialization_delay', frame_bytes=frame, wire_overhead=20, link_rate=rate)
                self.assertAlmostEqual(result['Ideal maximum frame rate (frames/s)'], frames_per_s, places=2)
                self.assertAlmostEqual(result['Frame serialization delay (µs)'], serialization_us, places=9)
                self.assertAlmostEqual(result['Wire occupancy per frame (µs)'] * result['Ideal maximum frame rate (frames/s)'], 1e6, places=3)

    def test_tcp_window_ceiling_reference_values(self):
        # 64 KiB window over 40 ms RTT: 65535 x 8 / 0.040 s = 13.107 Mbit/s (RFC 6349 section 3.3.1 form).
        result = self.out('tcp_window_rate', window=65535, rtt=40, path_rate=100)
        self.assertAlmostEqual(result['Window-limited rate (Mbit/s)'], 13.107, places=9)
        self.assertAlmostEqual(result['Combined upper bound (Mbit/s)'], 13.107, places=9)
        # The path rate caps a large window.
        self.assertEqual(self.out('tcp_window_rate', window=4194304, rtt=10, path_rate=100)['Combined upper bound (Mbit/s)'], 100)

    def test_window_and_bdp_are_consistent(self):
        # A window equal to the bandwidth-delay product exactly fills the path.
        for rate, rtt in [(100, 40), (1000, 2.5), (50, 600)]:
            with self.subTest(rate=rate, rtt=rtt):
                bdp = self.out('tcp_bdp', bandwidth=rate, rtt=rtt)['Bandwidth-delay product (bytes)']
                self.assertTrue(float(bdp).is_integer(), bdp)  # The window field takes whole bytes.
                limit = self.out('tcp_window_rate', window=bdp, rtt=rtt, path_rate=1000000)['Window-limited rate (Mbit/s)']
                self.assertAlmostEqual(limit, rate, places=9)

    def test_latency_budget_is_a_plain_sum(self):
        result = self.out('latency_budget', propagation=5, serialization=1.2, switching=.3, queueing=2, processing=0)
        self.assertAlmostEqual(result['One-way budget (ms)'], 8.5, places=12)
        zero = self.out('latency_budget', propagation=0, serialization=0, switching=0, queueing=0, processing=0)
        self.assertEqual(zero['One-way budget (ms)'], 0)

    def test_battery_runtime_reference_and_limits(self):
        result = self.out('battery_runtime', energy=1000, load=100, efficiency=85, reserve=20)
        self.assertAlmostEqual(result['Available output energy (Wh)'], 680, places=9)
        self.assertAlmostEqual(result['Estimated runtime (hours)'], 6.8, places=12)
        self.assertEqual(self.out('battery_runtime', energy=1000, load=100, efficiency=85, reserve=100)['Estimated runtime (hours)'], 0)
        self.assertAlmostEqual(self.out('battery_runtime', energy=1000, load=100, efficiency=100, reserve=0)['Estimated runtime (hours)'], 10, places=12)

    def test_mtu_mss_common_paths(self):
        # IPv4 Ethernet 1460; IPv6 Ethernet 1440; PPPoE (8 bytes) 1452; IPv4 TCP timestamps (+12) 1448.
        for mtu, ip, tcp, encapsulation, mss in [(1500, 20, 20, 0, 1460), (1500, 40, 20, 0, 1440),
                                                 (1500, 20, 20, 8, 1452), (1500, 20, 32, 0, 1448)]:
            with self.subTest(mss=mss):
                self.assertEqual(self.out('mtu_mss', mtu=mtu, ip_header=ip, tcp_header=tcp,
                                          encapsulation=encapsulation)['TCP MSS (bytes)'], mss)

    def test_window_field_admits_values_beyond_tcp_window_scaling(self):
        # Informational audit note NET-1: a single TCP connection's window cannot exceed
        # 65535 x 2^14 = 1,073,725,440 bytes (RFC 7323), but the field accepts up to 2^32 - 1.
        # Recorded, not asserted as a defect: the label says "effective in-flight window".
        self.assertEqual(calculate('tcp_window_rate', dict(window=4294967295, rtt=1, path_rate=1))['inputs']['window'], 4294967295)


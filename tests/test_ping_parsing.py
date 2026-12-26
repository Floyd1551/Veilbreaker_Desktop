"""Ping output parsing. The Windows text is representative fixture output, not a
capture from a qualified host. Echo replies carry an untranslated "TTL=" field."""
import unittest

from veilbreaker.core import _parse_ping_output

WIN_EN = """
Pinging 192.0.2.1 with 32 bytes of data:
Reply from 192.0.2.1: bytes=32 time=12ms TTL=117
Reply from 192.0.2.1: bytes=32 time=16ms TTL=117
Request timed out.
Reply from 192.0.2.1: bytes=32 time<1ms TTL=117

Ping statistics for 192.0.2.1:
    Packets: Sent = 4, Received = 3, Lost = 1 (25% loss),
Approximate round trip times in milli-seconds:
    Minimum = 0ms, Maximum = 16ms, Average = 9ms
"""

WIN_EN_UNREACHABLE = """
Pinging 192.0.2.1 with 32 bytes of data:
Reply from 10.0.0.1: Destination host unreachable.
Reply from 10.0.0.1: Destination host unreachable.

Ping statistics for 192.0.2.1:
    Packets: Sent = 2, Received = 2, Lost = 0 (0% loss),
"""

WIN_DE = """
Ping wird ausgeführt für 192.0.2.1 mit 32 Bytes Daten:
Antwort von 192.0.2.1: Bytes=32 Zeit=12ms TTL=117
Antwort von 192.0.2.1: Bytes=32 Zeit=16ms TTL=117
Zeitüberschreitung der Anforderung.

Ping-Statistik für 192.0.2.1:
    Pakete: Gesendet = 3, Empfangen = 2, Verloren = 1
    (33% Verlust),
Ca. Zeitangaben in Millisek.:
    Minimum = 12ms, Maximum = 16ms, Mittelwert = 14ms
"""

WIN_FR = """
Envoi d'une requête 'Ping'  192.0.2.1 avec 32 octets de données :
Réponse de 192.0.2.1 : octets=32 temps=20 ms TTL=117
Réponse de 192.0.2.1 : octets=32 temps=24 ms TTL=117
"""

WIN_DE_UNREACHABLE = """
Antwort von 10.0.0.1: Zielhost nicht erreichbar.
Antwort von 10.0.0.1: Zielhost nicht erreichbar.
"""

LINUX = """PING 192.0.2.1 (192.0.2.1) 56(84) bytes of data.
64 bytes from 192.0.2.1: icmp_seq=1 ttl=117 time=12.1 ms
64 bytes from 192.0.2.1: icmp_seq=3 ttl=117 time=16.0 ms

--- 192.0.2.1 ping statistics ---
3 packets transmitted, 2 received, 33.3333% packet loss, time 2003ms
rtt min/avg/max/mdev = 12.100/14.050/16.000/1.950 ms
"""


class WindowsPingTests(unittest.TestCase):
    def parse(self, text, rc=0):
        return _parse_ping_output(text, system="Windows", returncode=rc)

    def test_english_summary_is_reported_values(self):
        r = self.parse(WIN_EN)
        self.assertTrue(r.reachable)
        self.assertEqual((r.transmitted, r.received, r.loss_pct), (4, 3, 25.0))
        self.assertEqual((r.min_ms, r.avg_ms, r.max_ms), (0.0, 9.0, 16.0))
        # Jitter: mean absolute difference of consecutive reply times 12, 16, <1 (read as 1).
        self.assertAlmostEqual(r.jitter_ms, (4 + 15) / 2)

    def test_unreachable_replies_are_not_reachability(self):
        # ping.exe counts ICMP "unreachable" replies as received and can exit 0.
        r = self.parse(WIN_EN_UNREACHABLE, rc=0)
        self.assertFalse(r.reachable)
        self.assertEqual((r.transmitted, r.received), (2, 2))
        self.assertIsNone(r.avg_ms)

    def test_localized_output_uses_echo_replies(self):
        r = self.parse(WIN_DE)
        self.assertTrue(r.reachable)
        self.assertEqual(r.received, 2)
        # The localized summary is not read: sent count and loss stay unknown.
        self.assertEqual(r.transmitted, 0)
        self.assertIsNone(r.loss_pct)
        # Calculated from the two echo replies.
        self.assertEqual((r.min_ms, r.avg_ms, r.max_ms), (12.0, 14.0, 16.0))
        self.assertEqual(r.jitter_ms, 4.0)

    def test_localized_time_with_space_before_ms(self):
        r = self.parse(WIN_FR)
        self.assertTrue(r.reachable)
        self.assertEqual((r.min_ms, r.avg_ms, r.max_ms), (20.0, 22.0, 24.0))

    def test_localized_unreachable_is_not_reachable_despite_exit_zero(self):
        r = self.parse(WIN_DE_UNREACHABLE, rc=0)
        self.assertFalse(r.reachable)
        self.assertEqual(r.received, 0)
        self.assertIsNone(r.loss_pct)
        self.assertIsNone(r.avg_ms)

    def test_no_output_is_unreachable(self):
        self.assertFalse(self.parse("", rc=1).reachable)


class LinuxPingTests(unittest.TestCase):
    def test_summary(self):
        r = _parse_ping_output(LINUX, system="Linux", returncode=1)
        self.assertTrue(r.reachable)
        self.assertEqual((r.transmitted, r.received), (3, 2))
        self.assertAlmostEqual(r.loss_pct, 33.3333)
        # Jitter is the mean successive difference of reply times on every platform (review I-7), not mdev.
        self.assertEqual((r.min_ms, r.avg_ms, r.max_ms, r.jitter_ms), (12.1, 14.05, 16.0, 3.9))


if __name__ == "__main__":
    unittest.main()

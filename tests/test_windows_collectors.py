"""Windows collector parsing and failure paths, run on any host.

The netsh and route.exe text below is representative fixture output, not a
capture from a qualified Windows machine.
"""
import unittest
from unittest.mock import patch

from veilbreaker import core
from veilbreaker.core import (CommandResult, SystemCollector, WindowsNetworkCollector,
                              WindowsWiFiCollector)

NETSH_EN = """
There is 1 interface on the system:

    Name                   : Wi-Fi
    Description            : Intel(R) Wi-Fi 6 AX201 160MHz
    GUID                   : 0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0
    Physical address       : aa:bb:cc:dd:ee:ff
    State                  : connected
    SSID                   : FieldNet
    {bssid_key}           : 11:22:33:44:55:66
    Network type           : Infrastructure
    Radio type             : 802.11ax
    Authentication         : WPA2-Personal
    Cipher                 : CCMP
    Channel                : 36
    Receive rate (Mbps)    : 1201
    Transmit rate (Mbps)   : 960.5
    Signal                 : 96%
    Profile                : FieldNet
"""

NETSH_DE = """
Es ist 1 Schnittstelle auf dem System vorhanden:

    Name                   : WLAN
    Beschreibung           : Intel(R) Wi-Fi 6 AX201 160MHz
    Status                 : Verbunden
    SSID                   : FieldNet
    BSSID                  : 11:22:33:44:55:66
    Kanal                  : 36
    Signal                 : 96%
"""

ROUTE_PRINT_DE = """
IPv4-Routentabelle
===========================================================================
Aktive Routen:
     Netzwerkziel    Netzwerkmaske          Gateway    Schnittstelle Metrik
          0.0.0.0          0.0.0.0      192.168.1.1    192.168.1.20     35
          0.0.0.0          0.0.0.0         10.0.0.1       10.0.0.7     25
        127.0.0.0        255.0.0.0   Auf Verbindung         127.0.0.1    331
===========================================================================
"""


def result(rc=0, stdout="", stderr="", timed_out=False):
    return CommandResult([], rc, stdout, stderr, 0.1, timed_out=timed_out)


def on_windows():
    return patch.object(core.platform, "system", return_value="Windows")


class WindowsWiFiTests(unittest.TestCase):
    def collect(self, res):
        with on_windows(), patch.object(core, "command_exists", return_value=True), \
             patch.object(core, "run_command", return_value=res):
            return WindowsWiFiCollector().collect()

    def test_english_connected_interface(self):
        metrics, notes = self.collect(result(0, NETSH_EN.format(bssid_key="BSSID   ")))
        self.assertEqual(notes, [])
        self.assertIs(metrics["wifi_connected"], True)
        self.assertEqual(metrics["wifi_ssid"], "FieldNet")
        self.assertEqual(metrics["wifi_bssid"], "11:22:33:44:55:66")
        self.assertEqual(metrics["wifi_channel"], 36)
        self.assertEqual(metrics["wifi_tx_bitrate_mbps"], 960.5)
        self.assertEqual(metrics["wifi_signal_pct"], 96.0)
        # netsh reports link quality, not calibrated RSSI.
        self.assertEqual(metrics["wifi_signal_source"], "windows_netsh_quality_percent")
        self.assertNotIn("wifi_rssi_dbm", metrics)

    def test_ap_bssid_label_is_read(self):
        metrics, _ = self.collect(result(0, NETSH_EN.format(bssid_key="AP BSSID")))
        self.assertEqual(metrics["wifi_bssid"], "11:22:33:44:55:66")

    def test_english_disconnected_interface(self):
        text = "    Name    : Wi-Fi\n    State   : disconnected\n"
        metrics, notes = self.collect(result(0, text))
        self.assertIs(metrics["wifi_connected"], False)
        self.assertNotIn("wifi_ssid", metrics)
        self.assertEqual(notes, [])

    def test_localized_output_leaves_connection_unknown(self):
        metrics, notes = self.collect(result(0, NETSH_DE))
        self.assertNotIn("wifi_connected", metrics)
        self.assertEqual(metrics, {})
        self.assertEqual(len(notes), 1)
        self.assertIn("not recognised", notes[0])

    def test_no_wireless_interface_message_is_kept(self):
        metrics, notes = self.collect(result(0, "There is no wireless interface on the system.\n"))
        self.assertEqual(metrics, {})
        self.assertEqual(notes, ["netsh wlan: There is no wireless interface on the system."])

    def test_netsh_failure_and_timeout(self):
        _, notes = self.collect(result(1, "", "The Wireless AutoConfig Service (wlansvc) is not running."))
        self.assertIn("wlansvc", notes[0])
        _, notes = self.collect(result(124, timed_out=True))
        self.assertIn("timed out after 5 s", notes[0])

    def test_unavailable_off_windows(self):
        with patch.object(core.platform, "system", return_value="Linux"):
            self.assertEqual(WindowsWiFiCollector().collect(), ({}, ["netsh WLAN interface query unavailable"]))


class PowerShellJsonTests(unittest.TestCase):
    def run_ps(self, res):
        with patch.object(core, "_powershell_executable", return_value="powershell.exe"), \
             patch.object(core, "run_command", return_value=res):
            return core._powershell_json("Get-Thing", 8.0)

    def test_missing_powershell(self):
        with patch.object(core, "_powershell_executable", return_value=None):
            self.assertEqual(core._powershell_json("x"), (None, "PowerShell not found"))

    def test_timeout_names_limit(self):
        obj, err = self.run_ps(result(124, timed_out=True))
        self.assertIsNone(obj)
        self.assertEqual(err, "PowerShell timed out after 8 s")

    def test_error_empty_and_bad_json(self):
        self.assertEqual(self.run_ps(result(1, "", "No active IPv4 default route found"))[1],
                         "No active IPv4 default route found")
        self.assertEqual(self.run_ps(result(0, "  "))[1], "PowerShell returned no data")
        self.assertIn("JSON parse failed", self.run_ps(result(0, "not json"))[1])

    def test_valid_json(self):
        self.assertEqual(self.run_ps(result(0, '{"a": 1}')), ({"a": 1}, None))


class WindowsNetworkTests(unittest.TestCase):
    def collect(self, ps, route=None, route_exists=True):
        with on_windows(), patch.object(core, "_powershell_json", return_value=ps), \
             patch.object(core, "command_exists", return_value=route_exists), \
             patch.object(core, "run_command", return_value=route or result(1)):
            return WindowsNetworkCollector().collect()

    def test_nettcpip_result_drops_empty_values(self):
        metrics, notes = self.collect(({"gateway_ip": "192.168.1.1", "mtu": 1500, "link_speed": "",
                                         "adapter_desc": None}, None))
        self.assertEqual(metrics, {"gateway_ip": "192.168.1.1", "mtu": 1500})
        self.assertEqual(notes, [])

    def test_route_fallback_is_locale_independent(self):
        metrics, notes = self.collect((None, "PowerShell timed out after 8 s"), result(0, ROUTE_PRINT_DE))
        self.assertEqual(metrics["gateway_ip"], "10.0.0.1")
        self.assertEqual(metrics["local_ipv4"], "10.0.0.7")
        self.assertEqual(metrics["route_metric"], 25)
        self.assertEqual(notes, ["NetTCPIP query failed: PowerShell timed out after 8 s"])

    def test_route_fallback_without_default_route_says_so(self):
        metrics, notes = self.collect((None, "No active IPv4 default route found"),
                                      result(0, "Active Routes:\nNone\n"))
        self.assertNotIn("gateway_ip", metrics)
        self.assertTrue(any("no IPv4 default route" in n for n in notes), notes)

    def test_route_fallback_failure_is_noted_without_stderr(self):
        metrics, notes = self.collect((None, "PowerShell not found"), result(1, "", ""))
        self.assertEqual(metrics, {})
        self.assertTrue(any("route fallback failed rc=1" in n for n in notes), notes)

    def test_no_route_command(self):
        metrics, notes = self.collect((None, "PowerShell not found"), route_exists=False)
        self.assertEqual(metrics, {})
        self.assertEqual(notes, ["NetTCPIP query failed: PowerShell not found"])

    def test_off_windows(self):
        with patch.object(core.platform, "system", return_value="Linux"):
            self.assertEqual(WindowsNetworkCollector().collect(),
                             ({}, ["Windows network collector selected on a non-Windows host"]))


class SystemCollectorTests(unittest.TestCase):
    def test_unreadable_host_files_leave_metrics_absent(self):
        with patch.object(core.Path, "read_text", side_effect=OSError("denied")), \
             patch.object(core.Path, "glob", return_value=[]), \
             patch.object(core.os, "getloadavg", side_effect=OSError("n/a"), create=True), \
             patch.object(core.platform, "system", return_value="Linux"):
            metrics, notes = SystemCollector().collect()
        for key in ("memory_pct", "host_uptime_s", "temperature_c", "load1_per_cpu"):
            self.assertNotIn(key, metrics)
        self.assertEqual(metrics["host_os"], "Linux")
        self.assertEqual(notes, [])

    def test_windows_api_failure_is_noted_not_raised(self):
        with patch.object(core.Path, "read_text", side_effect=OSError("no /proc")), \
             patch.object(core.platform, "system", return_value="Windows"), \
             patch("ctypes.windll", create=True, new=None):
            metrics, notes = SystemCollector().collect()
        self.assertNotIn("memory_pct", metrics)
        self.assertEqual(len(notes), 1)
        self.assertIn("Windows system metrics partially unavailable", notes[0])


if __name__ == "__main__":
    unittest.main()

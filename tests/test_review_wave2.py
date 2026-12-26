"""Pre-1.0 review, wave 2: important correctness (docs/qualification/1.0-review-2026-12-25.md)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core

ROOT = Path(__file__).resolve().parents[1]

LINUX_PING = """PING 192.0.2.1 (192.0.2.1) 56(84) bytes of data.
64 bytes from 192.0.2.1: icmp_seq=1 ttl=64 time=10.0 ms
64 bytes from 192.0.2.1: icmp_seq=2 ttl=64 time=30.0 ms
64 bytes from 192.0.2.1: icmp_seq=3 ttl=64 time=20.0 ms

--- 192.0.2.1 ping statistics ---
3 packets transmitted, 3 received, 0% packet loss, time 2003ms
rtt min/avg/max/mdev = 10.000/20.000/30.000/8.165 ms
"""
WINDOWS_PING = """Pinging 192.0.2.1 with 32 bytes of data:
Reply from 192.0.2.1: bytes=32 time=10ms TTL=64
Reply from 192.0.2.1: bytes=32 time=30ms TTL=64
Reply from 192.0.2.1: bytes=32 time=20ms TTL=64

Ping statistics for 192.0.2.1:
    Packets: Sent = 3, Received = 3, Lost = 0 (0% loss),
Approximate round trip times in milli-seconds:
    Minimum = 10ms, Maximum = 30ms, Average = 20ms
"""


class PingTiming(unittest.TestCase):
    def test_i1_timeout_allows_every_echo_to_time_out(self):
        seen = {}
        def run(argv, timeout_s=15.0, env=None):
            seen['timeout'] = timeout_s
            return core.CommandResult(list(argv), 1, '', '', 0.0)
        for system in ('Windows', 'Linux'):
            with self.subTest(system=system), patch.object(core, 'command_exists', return_value=True), \
                    patch.object(core.platform, 'system', return_value=system), patch.object(core, 'run_command', run):
                core.ping_host('192.0.2.1', count=8, timeout_s=12)
                # 8 lost echoes at the 2 s per-echo wait, plus start-up.
                self.assertGreaterEqual(seen['timeout'], 8 * 2 + 2)

    def test_i7_jitter_is_the_same_statistic_on_both_platforms(self):
        linux = core._parse_ping_output(LINUX_PING, system='linux', returncode=0)
        windows = core._parse_ping_output(WINDOWS_PING, system='windows', returncode=0)
        self.assertEqual(linux.jitter_ms, windows.jitter_ms)
        self.assertEqual(linux.jitter_ms, 15.0)   # mean of |30-10| and |20-30|



class ByteOrderMark(unittest.TestCase):
    """I-2: Windows PowerShell 5.1 writes UTF-8 with a byte-order mark."""

    def test_config_and_metrics_with_bom_load(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / 'config.json'
            config.write_text(json.dumps({'site_id': 'bom-site'}), encoding='utf-8-sig')
            self.assertEqual(core.load_config(str(config)).site_id, 'bom-site')
            metrics = Path(folder) / 'metrics.json'
            metrics.write_text(json.dumps({'rsrp': -90}), encoding='utf-8-sig')
            self.assertEqual(core.VeilbreakerApplication.load_metrics_file(str(metrics))['rsrp'], -90)



class ImportedMetrics(unittest.TestCase):
    """I-3: imported values never replace measured ones, are labelled, and stay out of baselines."""

    def test_measured_values_win_and_imports_are_labelled(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg = core.AppConfig(data_dir=folder)
            path = Path(folder) / 'm.json'
            path.write_text(json.dumps({'rsrp': -60, 'sinr': 20}), encoding='utf-8')
            app = core.VeilbreakerApplication(cfg)
            try:
                with patch.object(app, 'collect_passive', return_value=({'rsrp': -110}, [])):
                    result = app.run(metrics_file=str(path))
            finally:
                app.close()
            self.assertEqual(result.metrics['rsrp'], -110)
            self.assertEqual(result.metrics['sinr'], 20)
            text = ' '.join(result.report.summary)
            self.assertIn('Imported', text)
            self.assertIn('sinr', text)
            self.assertTrue(any('rsrp' in n and 'measured' in n for n in result.notes), result.notes)

    def test_analysis_is_labelled_and_not_in_baselines(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg = core.AppConfig(data_dir=folder)
            path = Path(folder) / 'm.json'
            path.write_text(json.dumps({'latency_ms': 900}), encoding='utf-8')
            app = core.VeilbreakerApplication(cfg)
            try:
                result = None
                for _ in range(6):
                    result = app.analyze_file(str(path))
                self.assertIn('imported', ' '.join(result.report.summary).lower())
                self.assertEqual(app.store.recent_metric_sets(cfg.site_id, cfg.scenario, 20), [])
            finally:
                app.close()


class SDRBaselineQualification(unittest.TestCase):
    """I-5: SDR baselines work for every receiver and ignore runs without SDR captures."""

    def context(self, receiver='soapy_power', device='driver=uhd', gain=30, metrics=None):
        from veilbreaker.sdr_assessment import capture_context
        cfg = core.SDRConfig(receiver=receiver, device=device, gain_db=gain)
        return capture_context(cfg, metrics or {})

    def test_soapy_and_rtl_contexts_compare(self):
        from veilbreaker.sdr_assessment import compare_capture_context
        self.assertTrue(compare_capture_context(self.context(), self.context())['compatible'])
        changed = compare_capture_context(self.context(gain=40), self.context())
        self.assertFalse(changed['compatible'])
        self.assertIn('gain_db', changed['reasons'])
        other = compare_capture_context(self.context(device='driver=lime'), self.context())
        self.assertIn('receiver', other['reasons'])
        rtl = self.context('rtl_power', '0')
        self.assertTrue(compare_capture_context(rtl, dict(rtl))['compatible'])

    def test_unnamed_device_cannot_qualify(self):
        from veilbreaker.sdr_assessment import compare_capture_context
        self.assertFalse(compare_capture_context(self.context(device=''), self.context(device=''))['compatible'])

    def test_hackrf_context_still_matches_one_from_an_earlier_build(self):
        from veilbreaker.sdr_assessment import compare_capture_context
        current = self.context('hackrf', None, metrics={'sdr_serial': 'abc'})
        earlier = {k: v for k, v in current.items() if k in ('receiver', 'ranges', 'bin_width', 'lna', 'vga', 'antenna_power', 'amp')}
        self.assertTrue(compare_capture_context(current, earlier)['compatible'])

    def test_runs_without_sdr_captures_do_not_disqualify(self):
        from veilbreaker.sdr_assessment import qualify_baseline
        ctx = self.context()
        prior = [{'sdr_capture_context': ctx}] * 5 + [{'latency_ms': 20}] * 3
        self.assertTrue(qualify_baseline(ctx, prior, min_samples=5))
        self.assertFalse(qualify_baseline(ctx, prior[:4] + prior[5:], min_samples=5))



class SweepComparisonForEveryReceiver(unittest.TestCase):
    """I-5: before/after comparison works for a named SoapySDR or RTL-SDR device and checks its gain."""

    def capture(self, folder, name, device_serial, **settings):
        path = Path(folder) / f'{name}.csv'
        path.write_text('d,t,2400000000,2404000000,1000000,4,-60,-60,-60,-60\n', encoding='utf-8')
        base = {'receiver': 'soapy_power', 'device': 'driver=uhd', 'gain_db': 30, 'sample_rate_hz': 2000000,
                'bin_width_hz': 1000000, 'sweeps': 1, 'lna_gain_db': 16, 'vga_gain_db': 20,
                'amp_enable': False, 'antenna_power': False}
        base.update(settings)
        path.with_suffix('.capture.json').write_text(json.dumps({'returncode': 0, 'device_serial': device_serial,
                                                                 'settings': base}), encoding='utf-8')
        return {'csv_path': str(path), 'min_mhz': 2400, 'max_mhz': 2404, 'bin_width_hz': 1000000}

    def test_named_soapy_device_compares_and_gain_is_checked(self):
        from veilbreaker import receivers
        from veilbreaker.rf_workflow import compare_sweeps
        collector = receivers.SweepToolCollector(core.SDRConfig(receiver='soapy_power', device='driver=uhd'), Path('.'))
        self.assertEqual(collector.device_serial, 'soapy_power:driver=uhd')
        with tempfile.TemporaryDirectory() as folder:
            before = self.capture(folder, 'b', 'soapy_power:driver=uhd')
            after = self.capture(folder, 'a', 'soapy_power:driver=uhd')
            self.assertEqual(compare_sweeps(before, after)['median_delta_db'], 0)
            louder = self.capture(folder, 'g', 'soapy_power:driver=uhd', gain_db=40)
            with self.assertRaisesRegex(ValueError, 'gain_db'):
                compare_sweeps(before, louder)
            unnamed = self.capture(folder, 'u', None)
            with self.assertRaisesRegex(ValueError, 'same recorded receiver'):
                compare_sweeps(before, unnamed)



class WiredSites(unittest.TestCase):
    """I-4: a wired or Wi-Fi-only run is not told its cellular radio data is missing."""

    WIRED = {'gateway_reachable': True, 'internet_reachable': True, 'latency_ms': 18, 'packet_loss_pct': 0,
             'jitter_ms': 2, 'dns_success': True, 'gateway_ip': '192.0.2.1'}

    def test_no_radio_snapshot_demanded(self):
        report = core.VeilbreakerLogicEngine().analyze(self.WIRED)
        self.assertNotIn('TEST-RF-SNAPSHOT', [t.test_id for t in report.next_tests])
        coverage = [f for f in report.findings if f.finding_id == 'DATA-002']
        self.assertFalse(any('rsrp' in f.observation for f in coverage))

    def test_cellular_runs_still_ask_for_radio_values(self):
        report = core.VeilbreakerLogicEngine().analyze(dict(self.WIRED, modem_registered=True))
        self.assertIn('TEST-RF-SNAPSHOT', [t.test_id for t in report.next_tests])



class StarlinkGrpcurl(unittest.TestCase):
    """I-6: zero values reach Veilbreaker; I-8: the terminal ID is collected only by opt-in."""

    STATUS = {'dishGetStatus': {'deviceInfo': {'id': 'ut-synthetic', 'hardwareVersion': 'rev4'},
                                'deviceState': {'uptimeS': '3600'}, 'popPingLatencyMs': 38.5,
                                'popPingDropRate': 0, 'obstructionStats': {'fractionObstructed': 0}}}

    def collect(self, **config):
        seen = {}
        def run(argv, timeout):
            seen['argv'] = argv
            return core.CommandResult(list(argv), 0, json.dumps(self.STATUS), '', 0.1)
        cfg = core.StarlinkConfig(enabled=True, backend='grpcurl', **config)
        with patch.multiple('veilbreaker.core', command_exists=lambda n: n == 'grpcurl', run_command=run):
            metrics, _ = core.StarlinkCollector(cfg).collect()
        return seen['argv'], metrics

    def test_emit_defaults(self):
        argv, metrics = self.collect()
        self.assertIn('-emit-defaults', argv)
        self.assertEqual(metrics.get('satellite_packet_loss_pct'), 0)

    def test_terminal_id_needs_opt_in(self):
        _, metrics = self.collect()
        self.assertNotIn('starlink_terminal_id', metrics)
        _, metrics = self.collect(collect_device_identifiers=True)
        self.assertEqual(metrics['starlink_terminal_id'], 'ut-synthetic')

    def test_opt_in_survives_a_save(self):
        cfg = core.AppConfig()
        cfg.starlink.collect_device_identifiers = True
        self.assertTrue(core.AppConfig.from_dict(cfg.to_dict()).starlink.collect_device_identifiers)



class DNSFromCache(unittest.TestCase):
    """I-9: an answer from the operating system cache is not reported as resolver latency."""

    def collect(self, elapsed_s):
        cfg = core.AppConfig(public_ping_target='', dns_test_host='example.com')
        clock = iter([100.0, 100.0 + elapsed_s])
        with patch.object(core.socket, 'getaddrinfo', return_value=[('x',)]), \
                patch.object(core.time, 'monotonic', side_effect=lambda: next(clock)):
            return core.ActiveNetworkCollector(cfg, {}).collect()

    def test_cached_answer_has_no_latency_and_a_note(self):
        metrics, notes = self.collect(0.0003)
        self.assertIs(metrics['dns_success'], True)
        self.assertNotIn('dns_latency_ms', metrics)
        self.assertTrue(any('cache' in n for n in notes), notes)

    def test_real_lookup_keeps_latency_and_names_the_method(self):
        metrics, _ = self.collect(0.045)
        self.assertEqual(metrics['dns_latency_ms'], 45.0)
        self.assertEqual(metrics['dns_test_basis'], 'system_resolver')



class PathMTU(unittest.TestCase):
    """I-10: a silent target, one lost probe and IPv6 targets are not misread as an MTU problem."""

    def run_mtu(self, target, answer):
        calls = []
        def ping(t, count=5, timeout_s=8.0, payload_size=None, do_not_fragment=False):
            calls.append(payload_size)
            ok = answer(payload_size, len(calls))
            return core.PingResult(ok, 2, 2 if ok else 0, 0.0 if ok else 100.0)
        with patch.object(core, 'ping_host', side_effect=ping), patch.object(core.platform, 'system', return_value='Linux'):
            return core.ActiveTestExecutor(core.AppConfig()).path_mtu(target), calls

    def test_target_that_ignores_ping_is_not_an_mtu_result(self):
        (metrics, notes), _ = self.run_mtu('192.0.2.9', lambda size, n: False)
        self.assertNotIn('pmtu_test_success', metrics)
        self.assertTrue(any('does not answer' in n for n in notes), notes)

    def test_one_lost_probe_is_retried(self):
        lost_once = {1336}
        def answer(size, n):
            if size in lost_once:
                lost_once.discard(size)
                return False
            return size <= 1472
        (metrics, _), _ = self.run_mtu('192.0.2.9', answer)
        self.assertEqual(metrics['pmtu_payload_bytes'], 1472)
        self.assertEqual(metrics['pmtu_estimated_ipv4_bytes'], 1500)

    def test_ipv6_target_is_not_given_ipv4_sizes(self):
        (metrics, notes), calls = self.run_mtu('2001:db8::1', lambda size, n: True)
        self.assertNotIn('pmtu_estimated_ipv4_bytes', metrics)
        self.assertEqual(calls, [])
        self.assertTrue(any('IPv4' in n for n in notes), notes)



class EvidenceAnchoredInHistory(unittest.TestCase):
    """I-11: an edited ZIP with a regenerated manifest fails when its run is in local history."""

    def test_rebuilt_manifest_is_caught(self):
        import zipfile
        from veilbreaker.evidence import MANIFEST, verify_bundle, write_manifest
        with tempfile.TemporaryDirectory() as folder:
            cfg = core.AppConfig(data_dir=folder)
            app = core.VeilbreakerApplication(cfg)
            try:
                with patch.object(app, 'collect_passive', return_value=({'rsrp': -90}, [])):
                    result = app.run()
            finally:
                app.close()
            history = core.evidence_history(cfg)
            good = verify_bundle(result.evidence_zip, history)
            self.assertEqual(good['status'], 'verified')
            self.assertIn('local history', good['message'])
            # Tamper: edit report.json and regenerate the manifest.
            work = Path(folder) / 'tamper'
            work.mkdir()
            with zipfile.ZipFile(result.evidence_zip) as archive:
                archive.extractall(work)
                manifest = json.loads(archive.read(MANIFEST))
            (work / 'report.json').write_text('{"edited": true}', encoding='utf-8')
            (work / MANIFEST).unlink()
            write_manifest(work, manifest['metadata'])
            forged = Path(folder) / 'forged.zip'
            with zipfile.ZipFile(forged, 'w') as archive:
                for path in sorted(work.iterdir()):
                    archive.write(path, arcname=path.name)
            self.assertEqual(verify_bundle(forged)['status'], 'verified')   # self-consistent on its own
            self.assertEqual(verify_bundle(forged, history)['status'], 'failed')



class QuectelLteSinr(unittest.TestCase):
    """I-12: RM5xx LTE SINR is coded (manual: dB = 2X - 20, unconfirmed on hardware), so it stays raw."""

    def parse(self, **responses):
        return core.QuectelRM5xxDriver().parse(responses)

    def test_lte_servingcell_sinr_is_kept_raw(self):
        m = self.parse(**{'AT+QENG="servingcell"': '+QENG: "servingcell","NOCONN","LTE","FDD",310,260,'
                          '"1A2B3C4",123,5110,12,3,3,"2E07",-95,-11,-65,18,0,-\r\nOK\r\n'})
        self.assertEqual(m['lte_rsrp'], -95.0)
        self.assertIsNone(m.get('lte_sinr'))
        self.assertIsNone(m.get('sinr'))
        self.assertEqual(m['quectel_lte_sinr_raw'], 18.0)

    def test_nsa_anchor_and_qcsq_sinr_are_kept_raw(self):
        m = self.parse(**{'AT+QENG="servingcell"': '+QENG: "servingcell","NOCONN"\r\n'
                          '+QENG: "LTE","FDD",310,260,"1A2B3C4",123,5110,12,3,3,"2E07",-95,-11,-65,18,0,-\r\n'
                          '+QENG: "NR5G-NSA",310,260,500,-90,20,-11,632448,77,12,1\r\nOK\r\n'})
        self.assertIsNone(m.get('lte_sinr'))
        self.assertEqual(m['quectel_lte_sinr_raw'], 18.0)
        m = self.parse(**{'AT+QCSQ': '+QCSQ: "LTE",-65,-95,20,-11\r\nOK\r\n'})
        self.assertIsNone(m.get('lte_sinr'))
        self.assertEqual(m['quectel_lte_sinr_raw'], 20.0)



class RtlPowerSweepCount(unittest.TestCase):
    """I-13: rtl_power runs one sweep per call (-1), so the record counts the sweeps in the CSV."""

    def test_records_actual_sweeps_and_keeps_the_rate(self):
        import sys
        sys.path.insert(0, str(Path(__file__).parent))
        from test_band_survey import FakeHackRF, Clock
        from veilbreaker.band_survey import RATE_FILE, BandSurveyCollector
        from veilbreaker.core import SDRConfig, WirelessSurveyConfig

        class OneShot(FakeHackRF):
            def sweep_range(self, r, timeout_s=None):
                import dataclasses
                self.config = dataclasses.replace(self.config, sweeps=1)
                return super().sweep_range(r, timeout_s)

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); run = root / 'run'; run.mkdir()
            (root / RATE_FILE).write_text(json.dumps({'rtl_power:162-163@5000': 0.5}), encoding='utf-8')
            log = []
            factory = lambda config, artifact_dir: OneShot(log, artifact_dir, config)
            collector = BandSurveyCollector(SDRConfig(receiver='rtl_power', gain_db=30), WirelessSurveyConfig(['noaa'], 'standard', 10.0, 20),
                                            run, root, factory=factory, clock=Clock(2.0))
            metrics, _ = collector.collect()
            noaa = next(p for p in metrics['band_survey']['profiles'] if p['key'] == 'noaa')
            self.assertTrue(noaa['ranges'])
            self.assertTrue(all(r['sweeps'] == 1 for r in noaa['ranges']), noaa['ranges'])
            self.assertEqual(json.loads((root / RATE_FILE).read_text())['rtl_power:162-163@5000'], 0.5)



class SoapyBinWidth(unittest.TestCase):
    """I-14: a SoapySDR bin width needs at least two FFT bins inside the sample rate."""

    def collector(self, **cfg):
        from veilbreaker import receivers
        return receivers.SweepToolCollector(core.SDRConfig(receiver='soapy_power', device='driver=uhd', gain_db=30, **cfg), Path('.'))

    def test_bin_wider_than_half_the_sample_rate_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'sample rate'):
            self.collector(bin_width_hz=2_000_000, sample_rate_hz=2_000_000)._validate(core.SDRRange('x', 900, 950))

    def test_ordinary_settings_pass(self):
        self.collector(bin_width_hz=100_000, sample_rate_hz=2_000_000)._validate(core.SDRRange('x', 900, 950))



class ReceiverNamedInReports(unittest.TestCase):
    """I-15: the survey report and CLI help name the receiver actually used, not always a HackRF."""

    def point(self, receiver=None):
        survey = {'schema': 1, 'profiles': [], 'notes': []}
        if receiver:
            survey['receiver'] = receiver
        return {'label': 'P1', 'placement': None, 'metrics': {'band_survey': survey}}

    def test_report_names_the_recorded_receiver(self):
        from veilbreaker.survey_report import wireless_html
        html = wireless_html({}, [self.point('RTL-SDR (rtl_power)')])
        self.assertIn('uncalibrated RTL-SDR (rtl_power)', html)
        self.assertNotIn('HackRF', html)
        self.assertIn('uncalibrated spectrum receiver', wireless_html({}, [self.point()]))

    def test_band_survey_records_its_receiver(self):
        import sys
        sys.path.insert(0, str(Path(__file__).parent))
        from test_band_survey import FakeHackRF, Clock
        from veilbreaker.band_survey import BandSurveyCollector
        from veilbreaker.core import SDRConfig, WirelessSurveyConfig
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); run = root / 'run'; run.mkdir()
            factory = lambda config, artifact_dir: FakeHackRF([], artifact_dir, config)
            metrics, _ = BandSurveyCollector(SDRConfig(), WirelessSurveyConfig(['noaa'], 'quick', 10.0, 20), run, root,
                                             factory=factory, clock=Clock(2.0)).collect()
        self.assertEqual(metrics['band_survey']['receiver'], 'HackRF')

    def test_cli_help_is_generic(self):
        help_text = core.build_parser().format_help()
        sdr = [a for a in core.build_parser()._subparsers._group_actions[0].choices['sdr'].format_help().splitlines()]
        self.assertNotIn('HackRF Pro', help_text + '\n'.join(sdr))



class ComparisonAcrossRadioTechnologies(unittest.TestCase):
    """I-16: LTE RSRP and NR SS-RSRP share 'rsrp'; a change between them is not a delta."""

    def visit(self, survey_id, metrics):
        return {'survey_id': survey_id, 'site_id': 's', 'scenario': 'x',
                'steps': [{'label': 'P1', 'status': 'complete', 'options': {}, 'metrics': metrics}]}

    def rows(self, before, after):
        from veilbreaker.survey_compare import compare_visits
        result = compare_visits(self.visit('a', before), self.visit('b', after), settings_match=True)
        return {r['metric']: r for r in result['rows']}

    def test_lte_against_nr_is_withheld(self):
        rows = self.rows({'technology': 'LTE', 'rsrp': -100, 'latency_ms': 40},
                         {'technology': '5G SA', 'rsrp': -90, 'latency_ms': 30})
        self.assertIsNone(rows['rsrp']['delta'])
        self.assertIn('Radio technology differs', rows['rsrp']['notes'])
        self.assertEqual(rows['latency_ms']['delta'], -10)

    def test_nsa_anchor_compares_with_lte(self):
        rows = self.rows({'technology': 'LTE', 'rsrp': -100}, {'technology': '5G NSA', 'rsrp': -95})
        self.assertEqual(rows['rsrp']['delta'], 5)

    def test_android_radio_is_used(self):
        rows = self.rows({'android_radio': 'LTE', 'rsrp': -100}, {'android_radio': 'NR', 'rsrp': -90})
        self.assertIsNone(rows['rsrp']['delta'])



class ComparisonUsesSettingsThatRan(unittest.TestCase):
    """I-17: 'settings match' is decided per point from the settings each step ran with."""

    def visit(self, survey_id, settings):
        step = {'label': 'P1', 'status': 'complete', 'options': {}, 'metrics': {'latency_ms': 40}}
        if settings is not None:
            step['settings'] = dict(settings, data_dir=f'/data/{survey_id}')
        return {'survey_id': survey_id, 'site_id': 's', 'scenario': 'x', 'steps': [step]}

    def compare(self, a, b, snapshot_match):
        from veilbreaker.survey_compare import compare_visits
        return compare_visits(self.visit('a', a), self.visit('b', b), settings_match=snapshot_match)

    def test_reconfigured_visit_that_ran_the_same_settings_matches(self):
        result = self.compare({'ping_count': 10}, {'ping_count': 10}, snapshot_match=False)
        self.assertEqual(result['rows'][0]['delta'], 0)
        self.assertTrue(result['settings_match'])

    def test_steps_that_ran_different_settings_do_not_match(self):
        result = self.compare({'ping_count': 10}, {'ping_count': 4}, snapshot_match=True)
        self.assertIsNone(result['rows'][0]['delta'])
        self.assertFalse(result['settings_match'])

    def test_older_steps_without_settings_use_the_snapshot(self):
        self.assertEqual(self.compare(None, None, snapshot_match=True)['rows'][0]['delta'], 0)
        self.assertIsNone(self.compare(None, None, snapshot_match=False)['rows'][0]['delta'])



class SurveyExportFailureIsAWarning(unittest.TestCase):
    """I-18: a damaged attachment stops the export, not the saved measurement."""

    def test_point_is_saved_and_the_export_failure_is_reported(self):
        from veilbreaker import survey
        with tempfile.TemporaryDirectory() as folder:
            cfg = core.AppConfig(data_dir=folder)
            with patch.object(core.VeilbreakerApplication, 'collect_passive', return_value=({'latency_ms': 1}, [])), \
                    patch.object(survey, 'export_session', side_effect=ValueError('Photo P1.jpg is damaged')):
                result = survey.execute_survey(cfg, 'Damaged photo', [{}])
            self.assertEqual(result['survey']['steps'][0]['status'], 'complete')
            self.assertIsNone(result['evidence_zip'])
            self.assertIn('Photo P1.jpg is damaged', result['export_warning'])
            self.assertIn('measurements were saved', result['export_warning'])



class DataLicencesInNotices(unittest.TestCase):
    """I-21: the notices cover the bundled data and state the Qt runtime version."""

    def test_data_licences_and_qt_runtime(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
        import third_party_notices as notices
        from PySide6.QtCore import qVersion
        with tempfile.TemporaryDirectory() as folder:
            text = notices.write_notices(Path(folder), libraries=[]).read_text(encoding='utf-8')
        self.assertIn('OpenStreetMap contributors', text)
        self.assertIn('ODbL', text)
        self.assertIn('opendatacommons.org/licenses/odbl', text)
        self.assertIn('CC BY-SA 4.0', text)
        self.assertIn('Antenna Structure Registration', text)
        self.assertIn(f'Qt {qVersion()} libraries', text)


if __name__ == '__main__':
    unittest.main()

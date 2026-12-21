"""Content and offline-consumer contracts for the field planning reference batch."""

from html.parser import HTMLParser
import unittest
from urllib.parse import urlparse

from veilbreaker.planning_references import REFERENCES
from veilbreaker.tool_registry import ToolRecord, _plain_text, search_registry


class ReferenceMarkup(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.elements = []
        self.preformatted = []
        self.in_pre = False
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))
        if tag == 'pre':
            self.in_pre = True
            self.preformatted.append('')

    def handle_endtag(self, tag):
        if tag == 'pre':
            self.in_pre = False

    def handle_data(self, data):
        if self.in_pre:
            self.preformatted[-1] += data


class PlanningReferenceTests(unittest.TestCase):
    def test_five_unique_pages_cover_the_assigned_workflows(self):
        self.assertIsInstance(REFERENCES, tuple)
        titles = [title for title, _ in REFERENCES]
        self.assertEqual(len(set(titles)), 5)
        self.assertEqual(set(titles), {
            'RF passive loss stacks and splitter planning',
            'RF SNR, interference and noise power',
            'RF Doppler and far-field power density',
            'Networking propagation delay versus serialization',
            'Fiber receiver windows and optical attenuators',
        })

    def test_each_page_has_a_practical_complete_offline_reading(self):
        for title, body in REFERENCES:
            with self.subTest(title=title):
                text = _plain_text(body)
                words = text.split()
                self.assertGreaterEqual(len(words), 180)
                self.assertLessEqual(len(words), 260)
                for section in ('Worked example', 'Assumptions and limitations',
                                'Next steps', 'Related tools', 'Sources',
                                'Reference version: 1', '2026-12-21'):
                    self.assertIn(section.casefold(), text.casefold())
                parsed = ReferenceMarkup(body)
                tags = [tag for tag, _ in parsed.elements]
                self.assertIn('h2', tags)
                self.assertIn('table', tags)
                self.assertGreaterEqual(tags.count('tr'), 3)
                self.assertIn('th', tags)
                self.assertTrue(parsed.preformatted)
                for schematic in parsed.preformatted:
                    self.assertIn('->', schematic)
                    self.assertLessEqual(max(map(len, schematic.splitlines())), 42)
                links = [attrs['href'] for tag, attrs in parsed.elements
                         if tag == 'a' and 'href' in attrs]
                self.assertTrue(links)
                for link in links:
                    self.assertEqual(urlparse(link).scheme, 'https')
                    self.assertTrue(urlparse(link).netloc)

    def test_basic_html_never_loads_active_or_remote_resources(self):
        allowed = {'h2', 'h3', 'p', 'b', 'i', 'table', 'tr', 'th', 'td', 'pre', 'a'}
        for title, body in REFERENCES:
            with self.subTest(title=title):
                for tag, attrs in ReferenceMarkup(body).elements:
                    self.assertIn(tag, allowed)
                    self.assertFalse(any(key.startswith('on') for key in attrs))
                    self.assertNotIn('src', attrs)
                    self.assertNotIn('style', attrs)
                self.assertNotIn('url(', body.casefold())

    def test_loss_stack_keeps_split_ratio_and_excess_loss_distinct(self):
        body = _plain_text(dict(REFERENCES)['RF passive loss stacks and splitter planning'])
        for term in ('3.01 dB', '6.02 dB', '9.03 dB', 'excess loss',
                     '7.5 dB', '17.78%', 'matched', 'RF passive loss stack'):
            self.assertIn(term, body)

    def test_sinr_example_adds_noise_as_power_and_preserves_shortfall(self):
        body = _plain_text(dict(REFERENCES)['RF SNR, interference and noise power'])
        for term in ('−70 dBm', '−90 dBm', '−86.99 dBm', '20 dB',
                     '16.99 dB', '−1.01 dB', 'bandwidth', 'uncorrelated',
                     'SNR and SINR margin'):
            self.assertIn(term, body)

    def test_motion_and_density_examples_expose_units_and_model_limits(self):
        body = _plain_text(dict(REFERENCES)['RF Doppler and far-field power density'])
        for term in ('2400 MHz', '+30 m/s', '+240.17 Hz', 'one-way',
                     'closing', 'receding', '0.007958 W/m²', '0.0007958 mW/cm²',
                     '1.731 V/m', '376.730313412', '2022 CODATA',
                     'near-field', 'One-way Doppler shift', 'Far-field power density'):
            self.assertIn(term, body)

    def test_propagation_example_keeps_transit_separate_from_wire_time(self):
        body = _plain_text(dict(REFERENCES)['Networking propagation delay versus serialization'])
        for term in ('100 m', '0.67', '0.4979 µs', '0.9957 µs', '4.9786 ns/m',
                     '12 µs', '1 Gbit/s', 'queueing', 'Cable propagation delay',
                     'serialization delay'):
            self.assertIn(term, body)

    def test_optical_example_checks_both_receiver_limits_and_infeasibility(self):
        body = _plain_text(dict(REFERENCES)['Fiber receiver windows and optical attenuators'])
        for term in ('−12 dBm', '0 dBm', '−20 dBm', '−3 dBm',
                     '3 dB', '5 dB', 'infeasible', 'tolerance',
                     'sensitivity', 'Optical attenuator window'):
            self.assertIn(term, body)

    def test_table_and_operator_terms_reach_the_existing_search_consumer(self):
        records = tuple(ToolRecord('planning-reference:' + str(index), title,
                                  'References', 'reference', '', (_plain_text(body),), title)
                        for index, (title, body) in enumerate(REFERENCES))
        for query, expected in (
            ('splitter excess loss', 'RF passive loss stacks and splitter planning'),
            ('uncorrelated bandwidth', 'RF SNR, interference and noise power'),
            ('closing near-field', 'RF Doppler and far-field power density'),
            ('velocity factor queueing', 'Networking propagation delay versus serialization'),
            ('infeasible receiver sensitivity', 'Fiber receiver windows and optical attenuators'),
        ):
            with self.subTest(query=query):
                found = search_registry(records, query, 'References')
                self.assertIn(expected, [record.title for record in found])


if __name__ == '__main__':
    unittest.main()

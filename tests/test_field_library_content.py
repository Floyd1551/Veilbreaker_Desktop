"""Pinned facts for the field library content: each article exists and keeps its key values."""
import unittest

from veilbreaker.references import ARTICLES, by_slug

GUIDE_HEADINGS = ('Symptom', 'Checks', 'What it means', 'In Veilbreaker', 'Escalate')


class ContentCase(unittest.TestCase):
    def assert_fragments(self, expected, group=None):
        for slug, fragments in expected.items():
            with self.subTest(article=slug):
                article = by_slug(slug)
                if group is not None:
                    self.assertEqual(article.group, group)
                body = article.body.casefold()
                for fragment in fragments:
                    self.assertIn(fragment.casefold(), body, fragment)
                if slug.startswith('troubleshooting-'):
                    for heading in GUIDE_HEADINGS:
                        self.assertIn(f'<h3>{heading}</h3>'.casefold(), body)


class RFContentTests(ContentCase):
    def test_rf_content(self):
        self.assert_fragments({
            'frequency-wavelength-and-band-names': ('299.792458 / f (MHz)', 'HF', '3–30 MHz', 'VHF', '30–300 MHz', 'UHF',
                                                    '300 MHz–3 GHz', 'SHF', 'veilbreaker://tool/wavelength'),
            'antennas-gain-beamwidth-and-polarization': ('dBi = dBd + 2.15', 'beamwidth', 'polarization'),
            'coax-cables-and-connectors': ('velocity factor', 'datasheet', 'N-type', 'SMA', 'RP-SMA'),
            'vswr-return-loss-and-matching': ('2:1', '9.54 dB', '11.1%', '1.5:1', '4%'),
            'path-loss-and-fade-margin': ('32.44', '20 log10', '6 dB', 'fade margin'),
            'troubleshooting-interference-and-noise': ('noise floor', 'Spectrum', 'veilbreaker://result/Spectrum'),
            'rf-power-and-decibels': ('0 dBm = 1 mW', '30 dBm = 1 W', 'dBW = dBm − 30', 'ITU-R P.525'),
        }, 'RF fundamentals')

    def test_interference_guide_is_receive_side(self):
        body = by_slug('troubleshooting-interference-and-noise').body.casefold()
        for word in ('transmit', 'jam'):
            self.assertNotIn(word, body)

    def test_rf_new_articles_are_reviewed(self):
        for article in ARTICLES:
            if article.group == 'RF fundamentals' and article.slug not in (
                    'rf-power-and-decibels', 'propagation-fresnel-obstacles-and-materials',
                    'rf-thermal-noise-and-receiver-noise-figure'):
                self.assertEqual(article.reviewed, '2026-12-21', article.slug)


if __name__ == '__main__':
    unittest.main()

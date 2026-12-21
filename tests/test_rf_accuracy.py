"""Independent numeric anchors and physical invariants for all toolbox calculators.

Reference methods and tolerances: docs/rf-calculator-accuracy.md.
"""
import json
import math
import unittest

from veilbreaker.rf_tools import TOOLS, calculate, format_snapshot


def defaults(tool):
    return {field.key: field.default for field in tool.fields}


class RFAccuracyTests(unittest.TestCase):
    def test_all_registered_defaults_are_finite_and_serializable(self):
        self.assertEqual(len({tool.key for tool in TOOLS}), len(TOOLS))
        for tool in TOOLS:
            with self.subTest(tool=tool.key):
                values = defaults(tool)
                result = calculate(tool.key, values)
                self.assertTrue(all(math.isfinite(x) for x in result['outputs'].values()))
                self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
                text = format_snapshot(result)
                for label in result['input_labels'].values():
                    self.assertIn(label, text)
                for label in result['outputs']:
                    self.assertIn(label, text)
                self.assertIn(result['limitations'], text)
                values.clear()
                self.assertTrue(result['inputs'])

    def test_every_field_rejects_missing_nonfinite_and_out_of_bounds(self):
        for tool in TOOLS:
            for field in tool.fields:
                bad = [None, '', 'nan', 'inf', '-inf', True, False, [], {},
                       field.minimum - max(1, abs(field.minimum)),
                       field.maximum + max(1, abs(field.maximum))]
                for value in bad:
                    with self.subTest(tool=tool.key, field=field.key, value=value):
                        values = defaults(tool)
                        values[field.key] = value
                        with self.assertRaises(ValueError):
                            calculate(tool.key, values)
                values = defaults(tool)
                del values[field.key]
                with self.assertRaises(ValueError):
                    calculate(tool.key, values)

    def test_every_field_accepts_documented_limits_with_valid_path(self):
        for tool in TOOLS:
            for field in tool.fields:
                for value in (field.minimum, field.maximum):
                    values = defaults(tool)
                    values[field.key] = value
                    if tool.key in ('fresnel', 'curvature'):
                        if field.key == 'distance':
                            values['position'] = value / 2
                        elif field.key == 'position':
                            if value >= 100:
                                continue  # Explicitly excluded endpoint by relational validation.
                            values['distance'] = max(1, value * 2)
                    if tool.key == 'fspl':
                        # Far-field use requires compatible distance/frequency, not all pairs.
                        values['distance' if field.key == 'frequency' else 'frequency'] = 100000
                    with self.subTest(tool=tool.key, field=field.key, value=value):
                        result = calculate(tool.key, values)
                        self.assertTrue(all(math.isfinite(x) for x in result['outputs'].values()))

    def test_power_reference_points_and_round_trips(self):
        for dbm, mw in [(-120, 1e-12), (-30, .001), (0, 1), (10, 10), (30, 1000), (60, 1e6)]:
            with self.subTest(dbm=dbm):
                result = calculate('power_dbm', {'power': dbm})['outputs']
                self.assertTrue(math.isclose(result['Power (mW)'], mw, rel_tol=1e-12))
                for tool, value in [('power_mw', mw), ('power_w', mw / 1000)]:
                    self.assertAlmostEqual(calculate(tool, {'power': value})['outputs']['Power (dBm)'], dbm, places=10)

    def test_wavelength_frequency_inverse(self):
        for frequency, wavelength in [(1, 299.792458), (100, 2.99792458), (2400, .12491352416666667), (6000, .04996540966666667)]:
            result = calculate('wavelength', {'frequency': frequency})['outputs']
            self.assertAlmostEqual(result['Wavelength (m)'], wavelength, places=11)
            self.assertAlmostEqual(result['Quarter wavelength (m)'] * 4, wavelength, places=11)

    def test_fspl_independent_itu_logarithmic_form(self):
        # ITU's engineering-unit form, with constant from exact vacuum light speed.
        for frequency, distance in [(100, 1), (900, 10), (2400, .1), (5800, 5), (60000, 1)]:
            expected = 32.44778322188338 + 20 * math.log10(frequency) + 20 * math.log10(distance)
            actual = calculate('fspl', {'frequency': frequency, 'distance': distance})['outputs']['Free-space path loss (dB)']
            self.assertAlmostEqual(actual, expected, places=10)
        with self.assertRaises(ValueError):
            calculate('fspl', {'frequency': .001, 'distance': .000001})

    def test_eirp_and_budget_against_linear_power_chain(self):
        values = dict(tx_power=17, tx_gain=9, tx_loss=2, path_loss=93,
                      rx_gain=4, rx_loss=1, other_loss=3, sensitivity=-80)
        # Independent multiplication of linear power/gain/loss ratios.
        tx_mw = 50.11872336272722
        eirp_mw = tx_mw * 7.943282347242816 / 1.5848931924611136
        received_mw = eirp_mw * 2.51188643150958 / (1995262314.9688828 * 1.2589254117941673 * 1.9952623149688795)
        result = calculate('link_budget', values)['outputs']
        self.assertAlmostEqual(result['EIRP (dBm)'], 10 * math.log10(eirp_mw), places=10)
        self.assertAlmostEqual(result['Estimated received power (dBm)'], 10 * math.log10(received_mw), places=10)
        self.assertAlmostEqual(result['Margin above sensitivity (dB)'], 11, places=10)
        values['sensitivity'] = -69
        self.assertAlmostEqual(calculate('link_budget', values)['outputs']['Margin above sensitivity (dB)'], 0)

    def test_fresnel_symmetry_and_scaling(self):
        def radius(frequency, length, position):
            return calculate('fresnel', dict(frequency=frequency, distance=length, position=position))['outputs']['First Fresnel radius (m)']
        self.assertAlmostEqual(radius(2400, 10, 2), radius(2400, 10, 8), places=10)
        self.assertAlmostEqual(radius(2400, 10, 5) / radius(9600, 10, 5), 2, places=10)
        self.assertAlmostEqual(radius(2400, 40, 20) / radius(2400, 10, 5), 2, places=10)
        self.assertGreater(radius(2400, 10, 5), radius(2400, 10, 2))

    def test_fresnel_warns_when_paraxial_approximation_is_inaccurate(self):
        unsuitable = calculate('fresnel', dict(frequency=1, distance=.001, position=.0005))
        # Exact first-ellipsoid midpoint radius is 75.4464577 m, not 8.6572579 m.
        self.assertIn('more than 1%', unsuitable['limitations'])
        self.assertIn('Do not use', unsuitable['limitations'])
        ordinary = calculate('fresnel', dict(frequency=2400, distance=1, position=.5))
        self.assertNotIn('more than 1%', ordinary['limitations'])
        self.assertIn('approximation', ordinary['limitations'])

    def test_curvature_against_spherical_sagitta(self):
        # Independent exact midpoint spherical geometry; small-angle error grows with path length.
        for length_km in (1, 10, 100):
            result = calculate('curvature', dict(distance=length_km, position=length_km / 2))['outputs']
            for label, k in [('Geometric Earth bulge (m)', 1), ('4/3 effective Earth bulge (m)', 4/3)]:
                radius = 6371008.8 * k
                angle = length_km * 1000 / (2 * radius)
                exact = 2 * radius * math.sin(angle / 2) ** 2
                self.assertTrue(math.isclose(result[label], exact, rel_tol=6e-6))

    def test_noise_physical_limits_and_bandwidth_scaling(self):
        one_hz = calculate('noise', dict(bandwidth=.000001, temperature=290, noise_figure=0))['outputs']
        self.assertAlmostEqual(one_hz['Thermal noise (dBm)'], -173.9751871942, places=8)
        self.assertEqual(one_hz['Thermal noise (dBm)'], one_hz['Input-referred receiver noise (dBm)'])
        for temp in (145, 290, 580):
            result = calculate('noise', dict(bandwidth=1, temperature=temp, noise_figure=0))['outputs']
            twice = calculate('noise', dict(bandwidth=2, temperature=temp, noise_figure=0))['outputs']
            self.assertAlmostEqual(twice['Thermal noise (dBm)'] - result['Thermal noise (dBm)'], 3.01029995664, places=9)

    def test_cable_power_conservation_and_cascading(self):
        for loss, percent in [(0, 100), (10, 10), (20, 1), (30, .1)]:
            result = calculate('cable_loss', dict(length=100, attenuation=loss, connector_loss=0))['outputs']
            self.assertAlmostEqual(result['Power delivered (%)'], percent, places=10)
        a = calculate('cable_loss', dict(length=30, attenuation=10, connector_loss=1))['outputs']
        b = calculate('cable_loss', dict(length=60, attenuation=10, connector_loss=2))['outputs']
        self.assertAlmostEqual(b['Power delivered (%)'] / 100, (a['Power delivered (%)'] / 100) ** 2, places=12)

    def test_return_loss_reflection_and_vswr(self):
        result = calculate('return_loss', {'return_loss': 20})['outputs']
        self.assertAlmostEqual(result['Reflection coefficient magnitude'], .1)
        self.assertAlmostEqual(result['Reflected power (%)'], 1)
        self.assertAlmostEqual(result['VSWR'], 1.1 / .9)
        self.assertAlmostEqual(result['Mismatch loss (dB)'], -10 * math.log10(.99))
        stronger_match = calculate('return_loss', {'return_loss': 30})['outputs']
        self.assertLess(stronger_match['Reflected power (%)'], result['Reflected power (%)'])

    def test_two_stage_noise_figure_friis(self):
        result = calculate('cascade_nf', {'nf1': 4, 'gain1': 25, 'nf2': 30})['outputs']
        expected = 10 * math.log10(10 ** .4 + (10 ** 3 - 1) / (10 ** 2.5))
        self.assertAlmostEqual(result['Cascaded noise figure (dB)'], expected)
        self.assertAlmostEqual(result['First-stage gain (linear)'], 10 ** 2.5)
        low_gain = calculate('cascade_nf', {'nf1': 4, 'gain1': 0, 'nf2': 30})['outputs']
        self.assertGreater(low_gain['Cascaded noise figure (dB)'], result['Cascaded noise figure (dB)'])

    def test_new_rf_schematics_label_estimates(self):
        from veilbreaker.engineering_diagrams import diagram_data
        reflection = diagram_data(calculate('return_loss', {'return_loss': 20}))
        self.assertEqual(reflection['kind'], 'return_loss')
        self.assertIn('1', reflection['caption'])
        chain = diagram_data(calculate('cascade_nf', {'nf1': 4, 'gain1': 25, 'nf2': 30}))
        self.assertEqual(chain['kind'], 'cascade_nf')
        self.assertEqual(len(chain['stages']), 3)
        self.assertIn('7.54', chain['caption'])


class RFReferenceAuditTests(unittest.TestCase):
    """2026-12-21 audit of the calculators added after the October audit.

    Reference values are computed independently below or are published
    anchors. Discrepancies are recorded in docs/rf-calculator-accuracy.md.
    """

    def out(self, tool, **values):
        return calculate(tool, values)['outputs']

    def test_vswr_published_anchors(self):
        # VSWR 1.5:1 and 2:1 rows of the standard VSWR/return-loss table (Keysight 5952-3706).
        for vswr, gamma, return_loss, reflected_pct, mismatch in [
                (1.5, .2, 13.979400086720377, 4.0, 0.17728766960431602),
                (2.0, 1 / 3, 9.542425094393248, 100 / 9, 0.5115252244738129),
                (3.0, .5, 6.020599913279624, 25.0, 1.2493873660829993)]:
            with self.subTest(vswr=vswr):
                result = self.out('vswr', vswr=vswr)
                self.assertAlmostEqual(result['Reflection coefficient magnitude'], gamma, places=12)
                self.assertAlmostEqual(result['Return loss (dB)'], return_loss, places=10)
                self.assertAlmostEqual(result['Reflected power (%)'], reflected_pct, places=10)
                self.assertAlmostEqual(result['Mismatch loss (dB)'], mismatch, places=10)

    def test_vswr_and_return_loss_tools_are_inverses(self):
        # Shared range only: return loss is limited to >= 0.01 dB (VSWR <= ~1737); see audit note RF-4.
        for vswr in (1.01, 1.2, 2, 5, 100, 1000):
            with self.subTest(vswr=vswr):
                forward = self.out('vswr', vswr=vswr)
                back = self.out('return_loss', return_loss=forward['Return loss (dB)'])
                self.assertTrue(math.isclose(back['VSWR'], vswr, rel_tol=1e-9))
                self.assertTrue(math.isclose(back['Mismatch loss (dB)'], forward['Mismatch loss (dB)'], rel_tol=1e-9))

    def test_ideal_match_has_no_finite_return_loss(self):
        result = calculate('vswr', {'vswr': 1})
        self.assertNotIn('Return loss (dB)', result['outputs'])
        self.assertEqual(result['outputs']['Mismatch loss (dB)'], 0.0)
        self.assertIn('Return loss (dB): infinite (ideal)', result['result_notes'])

    @unittest.expectedFailure
    def test_return_loss_mismatch_keeps_precision_for_excellent_match(self):
        # Audit finding RF-3: 1 - |G|^2 cancels at high return loss, so the 8-digit
        # display shows wrong trailing digits (4.3428487e-12 instead of 4.3429448e-12).
        # The VSWR tool computes the same quantity with log1p.
        for return_loss in (80, 100, 120):
            reflected = 10 ** (-return_loss / 10)
            expected = -math.log1p(-reflected) * 10 / math.log(10)
            actual = self.out('return_loss', return_loss=return_loss)['Mismatch loss (dB)']
            self.assertTrue(math.isclose(actual, expected, rel_tol=1e-9), (return_loss, actual, expected))

    def test_effective_aperture_reference_and_friis_consistency(self):
        # Isotropic aperture at 1 GHz is lambda^2 / (4 pi) = 0.00715207 m^2.
        self.assertAlmostEqual(self.out('aperture', frequency=1000, gain=0)['Effective aperture (m²)'],
                               0.299792458 ** 2 / (4 * math.pi), places=15)
        # Received power from aperture (Pt Gt Ae / 4 pi d^2) must equal the FSPL form.
        for frequency, distance_km, tx_gain, rx_gain in [(900, 3, 9, 2), (2400, .5, 6, 6), (5800, 12, 23, 23)]:
            with self.subTest(frequency=frequency):
                aperture = self.out('aperture', frequency=frequency, gain=rx_gain)['Effective aperture (m²)']
                d = distance_km * 1000
                via_aperture = 10 * math.log10(10 ** (tx_gain / 10) * aperture / (4 * math.pi * d * d))
                fspl = self.out('fspl', frequency=frequency, distance=distance_km)['Free-space path loss (dB)']
                self.assertAlmostEqual(via_aperture, tx_gain + rx_gain - fspl, places=9)

    def test_polarization_mismatch_anchors(self):
        for angle, percent, loss in [(0, 100, 0), (30, 75, 1.2493873660829993), (45, 50, 3.010299956639812),
                                     (60, 25, 6.020599913279624)]:
            with self.subTest(angle=angle):
                result = self.out('polarization', angle=angle)
                self.assertAlmostEqual(result['Relative received power (%)'], percent, places=10)
                self.assertAlmostEqual(result['Polarization mismatch loss (dB)'], loss, places=10)
        crossed = calculate('polarization', {'angle': 90})
        self.assertEqual(crossed['outputs'], {'Relative received power (%)': 0.0})
        self.assertIn('infinite', crossed['result_notes'][0])

    def test_receiver_sensitivity_against_kt0_reference(self):
        # At T = 290 K, input noise = kT0 (-173.975 dBm/Hz) + 10 log10(B) + NF.
        kt0 = 10 * math.log10(1.380649e-23 * 290 * 1000)
        self.assertAlmostEqual(kt0, -173.97518719, places=7)
        for bandwidth, nf, snr, margin in [(20, 5, 10, 2), (.18, 7, -3, 0), (100, 9, 20, 3)]:
            with self.subTest(bandwidth=bandwidth):
                result = self.out('receiver_sensitivity', bandwidth=bandwidth, temperature=290, noise_figure=nf,
                                  required_snr=snr, implementation_loss=margin)
                expected = kt0 + 10 * math.log10(bandwidth * 1e6) + nf + snr + margin
                self.assertAlmostEqual(result['Estimated receiver sensitivity (dBm)'], expected, places=9)

    def test_receiver_noise_uses_source_temperature_plus_te(self):
        # A cold source (50 K) with NF 1 dB: system temperature 50 + 290 (10^0.1 - 1) K.
        te = 290 * (10 ** .1 - 1)
        expected = 10 * math.log10(1.380649e-23 * (50 + te) * 1e6 * 1000)
        result = self.out('noise', bandwidth=1, temperature=50, noise_figure=1)
        self.assertAlmostEqual(result['Input-referred receiver noise (dBm)'], expected, places=9)
        self.assertLess(result['Input-referred receiver noise (dBm)'],
                        self.out('noise', bandwidth=1, temperature=290, noise_figure=1)['Input-referred receiver noise (dBm)'])

    def test_cascade_with_lossy_first_stage(self):
        # A passive first stage with 3 dB loss has NF = 3 dB and G = -3 dB: total NF = 3 + NF2 (dB).
        result = self.out('cascade_nf', nf1=3, gain1=-3, nf2=6)
        f1, g1, f2 = 10 ** .3, 10 ** -.3, 10 ** .6
        self.assertAlmostEqual(result['Cascaded noise figure (dB)'], 10 * math.log10(f1 + (f2 - 1) / g1), places=12)
        self.assertAlmostEqual(result['Cascaded noise figure (dB)'], 9.0, delta=.01)


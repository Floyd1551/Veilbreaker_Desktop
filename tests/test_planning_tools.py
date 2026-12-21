"""Independent numerical anchors and snapshot contracts for field planning tools."""
import itertools
import json
import math
import unittest
from decimal import localcontext

from veilbreaker.planning_tools import REGISTRY, TOOLS, calculate
from veilbreaker.rf_tools import format_snapshot


def defaults(tool_id):
    return {field.key: field.default for field in REGISTRY[tool_id].fields}


class PlanningToolsTests(unittest.TestCase):
    def test_six_calculators_return_detached_version_one_snapshots(self):
        self.assertEqual(set(REGISTRY), {'rf_loss_stack', 'sinr_margin', 'doppler_shift',
                                        'power_density', 'propagation_delay', 'optical_attenuator'})
        self.assertEqual(len(TOOLS), 6)
        for tool in TOOLS:
            with self.subTest(tool=tool.key):
                inputs = defaults(tool.key)
                result = calculate(tool.key, inputs)
                self.assertEqual(result['kind'], 'calculated estimate')
                self.assertEqual(result['tool_id'], tool.key)
                self.assertEqual(result['version'], 1)
                self.assertEqual(set(result['inputs']), {f.key for f in tool.fields})
                self.assertEqual(set(result['input_labels']), set(result['inputs']))
                self.assertTrue(all(type(x) in (float, int) and math.isfinite(x)
                                    for x in result['outputs'].values()))
                self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
                text = format_snapshot(result)
                self.assertIn(result['method'], text)
                self.assertIn(result['limitations'], text)
                inputs.clear()
                self.assertTrue(result['inputs'])
                result['outputs'].clear()
                result['input_labels'].clear()
                again = calculate(tool.key, defaults(tool.key))
                self.assertTrue(again['outputs'])
                self.assertTrue(again['input_labels'])

    def test_passive_loss_adds_db_and_converts_power_ratio(self):
        output = calculate('rf_loss_stack', dict(cable=3, connectors=1, splitters=3,
                                                attenuators=2, other=1))['outputs']
        self.assertEqual(output['Total passive loss (dB)'], 10)
        self.assertAlmostEqual(output['Power delivered (%)'], 10)
        self.assertAlmostEqual(output['Linear loss ratio'], 10)

    def test_lossless_stack_delivers_all_power(self):
        output = calculate('rf_loss_stack', dict.fromkeys(defaults('rf_loss_stack'), 0))['outputs']
        self.assertEqual(output, {'Total passive loss (dB)': 0,
                                 'Power delivered (%)': 100, 'Linear loss ratio': 1})

    def test_maximum_stack_loss_stays_nonzero_and_finite(self):
        output = calculate('rf_loss_stack', dict.fromkeys(defaults('rf_loss_stack'), 300))['outputs']
        self.assertEqual(output['Total passive loss (dB)'], 1500)
        self.assertTrue(math.isclose(output['Power delivered (%)'], 1e-148, rel_tol=1e-14))
        self.assertTrue(math.isclose(output['Linear loss ratio'], 1e150, rel_tol=1e-14))

    def test_equal_noise_and_interference_double_power_not_dbm(self):
        output = calculate('sinr_margin', dict(signal=-60, noise=-90, interference=-90,
                                             required_sinr=25))['outputs']
        self.assertAlmostEqual(output['Combined interference and noise (dBm)'], -86.98970004336019, places=11)
        self.assertEqual(output['SNR (dB)'], 30)
        self.assertAlmostEqual(output['SINR (dB)'], 26.98970004336019, places=11)
        self.assertAlmostEqual(output['Margin above required SINR (dB)'], 1.98970004336019, places=11)

    def test_sinr_defaults_have_small_negative_margin(self):
        output = calculate('sinr_margin', defaults('sinr_margin'))['outputs']
        self.assertAlmostEqual(output['Combined interference and noise (dBm)'], -84.58607314841775, places=11)
        self.assertAlmostEqual(output['SINR (dB)'], 19.58607314841775, places=11)
        self.assertAlmostEqual(output['Margin above required SINR (dB)'], -.41392685158225, places=11)

    def test_sinr_extreme_powers_and_source_order(self):
        for noise, interference, combined, sinr in [(-300, -300, -296.9897000433602, 396.9897000433602),
                                                   (100, 100, 103.01029995663981, -3.01029995663981),
                                                   (-300, 100, 100, 0), (100, -300, 100, 0)]:
            with self.subTest(noise=noise, interference=interference):
                output = calculate('sinr_margin', dict(signal=100, noise=noise, interference=interference,
                                                     required_sinr=-50))['outputs']
                self.assertAlmostEqual(output['Combined interference and noise (dBm)'], combined, places=10)
                self.assertAlmostEqual(output['SINR (dB)'], sinr, places=10)

    def test_doppler_one_way_signed_radial_motion_and_zero(self):
        for speed, shift, received in [(1, 1, 299.792459), (-1, -1, 299.792457), (0, 0, 299.792458)]:
            with self.subTest(speed=speed):
                output = calculate('doppler_shift', dict(frequency=299.792458, radial_speed=speed))['outputs']
                self.assertAlmostEqual(output['One-way Doppler shift (Hz)'], shift, places=12)
                self.assertAlmostEqual(output['Received frequency (MHz)'], received, places=11)
                self.assertAlmostEqual(output['Fractional shift (ppm)'], speed * .0033356409519815205, places=15)

    def test_doppler_defaults_use_exact_light_speed(self):
        output = calculate('doppler_shift', defaults('doppler_shift'))['outputs']
        self.assertAlmostEqual(output['One-way Doppler shift (Hz)'], 240.16614854266948, places=10)
        self.assertAlmostEqual(output['Fractional shift (ppm)'], .10006922855944561, places=14)
        self.assertAlmostEqual(output['Received frequency (MHz)'], 2400.0002401661487, places=10)

    def test_power_density_watt_area_units_and_rms_field(self):
        # One watt isotropic-equivalent at one metre: independent high-precision anchor.
        output = calculate('power_density', dict(eirp=30, distance=1))['outputs']
        self.assertAlmostEqual(output['Power density (W/m²)'], .07957747154594767, places=15)
        self.assertAlmostEqual(output['Power density (mW/cm²)'], .007957747154594767, places=16)
        self.assertAlmostEqual(output['Plane-wave electric field (V/m)'], 5.475330656320162, places=12)

    def test_power_density_inverse_square_and_milliwatt_conversion(self):
        output = calculate('power_density', dict(eirp=0, distance=2))['outputs']
        self.assertTrue(math.isclose(output['Power density (W/m²)'], .000019894367886486918, rel_tol=1e-14))
        self.assertTrue(math.isclose(output['Plane-wave electric field (V/m)'], .0865725790825816, rel_tol=1e-14))

    def test_propagation_delay_independent_light_speed_anchor(self):
        output = calculate('propagation_delay', dict(length=299.792458, velocity_factor=1))['outputs']
        self.assertEqual(output['Propagation speed (m/s)'], 299792458)
        self.assertAlmostEqual(output['One-way propagation delay (µs)'], 1, places=14)
        self.assertAlmostEqual(output['Propagation-only two-way delay (µs)'], 2, places=14)
        self.assertAlmostEqual(output['Delay per metre (ns/m)'], 3.3356409519815204, places=13)

    def test_propagation_defaults_and_zero_length(self):
        output = calculate('propagation_delay', defaults('propagation_delay'))['outputs']
        self.assertAlmostEqual(output['Propagation speed (m/s)'], 197863022.28, places=6)
        self.assertAlmostEqual(output['One-way propagation delay (µs)'], .5054001442396243, places=14)
        zero = calculate('propagation_delay', dict(length=0, velocity_factor=.5))['outputs']
        self.assertEqual(zero['One-way propagation delay (µs)'], 0)
        self.assertEqual(zero['Propagation-only two-way delay (µs)'], 0)
        self.assertAlmostEqual(zero['Delay per metre (ns/m)'], 6.671281903963041, places=13)

    def test_optical_default_feasible_interval(self):
        result = calculate('optical_attenuator', defaults('optical_attenuator'))
        self.assertEqual(result['outputs'], {'Weakest receive power (dBm)': -6,
                                            'Strongest receive power (dBm)': 0,
                                            'Minimum attenuation to avoid overload (dB)': 3,
                                            'Maximum attenuation preserving reserve (dB)': 11,
                                            'Attenuator window headroom (dB)': 8})
        self.assertIn('feasible', ' '.join(result['result_notes']).lower())

    def test_optical_manufacturer_example_requires_nine_db(self):
        result = calculate('optical_attenuator', dict(tx_min=-2.7, tx_max=4.5, rx_sensitivity=-21.2,
                                                     rx_max=-4.5, loss_min=0, loss_max=0, reserve=0))
        self.assertEqual(result['outputs']['Minimum attenuation to avoid overload (dB)'], 9)
        self.assertEqual(result['outputs']['Maximum attenuation preserving reserve (dB)'], 18.5)

    def test_optical_no_overload_uses_zero_minimum_attenuation(self):
        result = calculate('optical_attenuator', dict(tx_min=-3, tx_max=-1, rx_sensitivity=-20,
                                                     rx_max=0, loss_min=1, loss_max=2, reserve=3))
        self.assertEqual(result['outputs']['Minimum attenuation to avoid overload (dB)'], 0)
        self.assertEqual(result['outputs']['Attenuator window headroom (dB)'], 12)

    def test_optical_conflicting_constraints_retain_negative_headroom(self):
        for values, maximum, headroom in [(dict(tx_min=-3, tx_max=4, rx_sensitivity=-10, rx_max=-3,
                                               loss_min=0, loss_max=3, reserve=2), 2, -5),
                                           (dict(tx_min=-20, tx_max=-18, rx_sensitivity=-15, rx_max=0,
                                                 loss_min=1, loss_max=2, reserve=3), -10, -10)]:
            with self.subTest(values=values):
                result = calculate('optical_attenuator', values)
                self.assertEqual(result['outputs']['Maximum attenuation preserving reserve (dB)'], maximum)
                self.assertEqual(result['outputs']['Attenuator window headroom (dB)'], headroom)
                self.assertIn('no feasible', ' '.join(result['result_notes']).lower())
                self.assertIn('no feasible', format_snapshot(result).lower())

    def test_optical_decimal_exact_boundary_is_feasible(self):
        # 0.1 - (-0.2) = 0.3; -0.4 - (-0.8) - 0.1 = 0.3.
        values = dict(tx_min=-.4, tx_max=.1, rx_sensitivity=-.8, rx_max=-.2,
                      loss_min=0, loss_max=0, reserve=.1)
        result = calculate('optical_attenuator', values)
        self.assertEqual(result['outputs']['Minimum attenuation to avoid overload (dB)'], .3)
        self.assertEqual(result['outputs']['Maximum attenuation preserving reserve (dB)'], .3)
        self.assertEqual(result['outputs']['Attenuator window headroom (dB)'], 0)
        self.assertNotIn('no feasible', ' '.join(result['result_notes']).lower())

    def test_optical_tiny_actual_shortfall_is_not_rounded_away(self):
        values = dict(tx_min=-.400000000001, tx_max=.1, rx_sensitivity=-.8, rx_max=-.2,
                      loss_min=0, loss_max=0, reserve=.1)
        result = calculate('optical_attenuator', values)
        self.assertLess(result['outputs']['Attenuator window headroom (dB)'], 0)
        self.assertIn('no feasible', ' '.join(result['result_notes']).lower())

    def test_optical_subnormal_loss_shortfall_is_not_dropped(self):
        values = dict(tx_min=.1, tx_max=.1, rx_sensitivity=.1, rx_max=.1,
                      loss_min=0, loss_max=5e-324, reserve=0)
        result = calculate('optical_attenuator', values)
        self.assertEqual(result['outputs']['Attenuator window headroom (dB)'], -5e-324)
        self.assertIn('no feasible', ' '.join(result['result_notes']).lower())

    def test_optical_result_does_not_depend_on_callers_decimal_context(self):
        values = dict(tx_min=-.400000000001, tx_max=.1, rx_sensitivity=-.8, rx_max=-.2,
                      loss_min=0, loss_max=0, reserve=.1)
        with localcontext() as context:
            context.prec = 6
            result = calculate('optical_attenuator', values)
        self.assertAlmostEqual(result['outputs']['Attenuator window headroom (dB)'], -1e-12, places=25)
        self.assertIn('no feasible', ' '.join(result['result_notes']).lower())

    def test_reversed_optical_bounds_are_rejected(self):
        for lower, upper in [('tx_min', 'tx_max'), ('loss_min', 'loss_max'), ('rx_sensitivity', 'rx_max')]:
            values = defaults('optical_attenuator')
            values[lower], values[upper] = values[upper], values[lower]
            with self.subTest(bounds=(lower, upper)), self.assertRaises(ValueError):
                calculate('optical_attenuator', values)

    def test_every_field_rejects_missing_boolean_nonfinite_and_out_of_bounds(self):
        for tool in TOOLS:
            for field in tool.fields:
                bad = [None, '', 'nan', 'inf', '-inf', math.nan, math.inf, -math.inf,
                       True, False, [], {}, complex(1, 2), 10 ** 1000,
                       field.minimum - max(1, abs(field.minimum)),
                       field.maximum + max(1, abs(field.maximum))]
                for value in bad:
                    with self.subTest(tool=tool.key, field=field.key, value=value):
                        values = defaults(tool.key)
                        values[field.key] = value
                        with self.assertRaises(ValueError):
                            calculate(tool.key, values)
                values = defaults(tool.key)
                del values[field.key]
                with self.assertRaises(ValueError):
                    calculate(tool.key, values)

    def test_all_valid_limit_combinations_produce_finite_json(self):
        for tool in TOOLS:
            for limits in itertools.product(*[(f.minimum, f.maximum) for f in tool.fields]):
                values = dict(zip((f.key for f in tool.fields), limits))
                if tool.key == 'optical_attenuator' and any(values[lo] > values[hi] for lo, hi in
                        [('tx_min', 'tx_max'), ('loss_min', 'loss_max'), ('rx_sensitivity', 'rx_max')]):
                    continue
                with self.subTest(tool=tool.key, values=values):
                    result = calculate(tool.key, values)
                    self.assertTrue(all(math.isfinite(x) for x in result['outputs'].values()))
                    self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_numeric_strings_normalize_to_detached_numeric_inputs(self):
        result = calculate('propagation_delay', dict(length='299.792458', velocity_factor='1'))
        self.assertEqual(result['inputs'], dict(length=299.792458, velocity_factor=1))
        self.assertAlmostEqual(result['outputs']['One-way propagation delay (µs)'], 1)

    def test_unknown_calculator_and_invalid_input_container_raise_value_error(self):
        for tool_id in ('missing', None, []):
            with self.subTest(tool_id=tool_id), self.assertRaises(ValueError):
                calculate(tool_id, {})
        for inputs in (None, [], 'length=100', 42):
            with self.subTest(inputs=inputs), self.assertRaises(ValueError):
                calculate('propagation_delay', inputs)


if __name__ == '__main__':
    unittest.main()

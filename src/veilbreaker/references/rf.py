"""RF fundamentals: power, propagation, noise, antennas and feed lines.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'RF fundamentals'

ARTICLES = (
    Article('rf-power-and-decibels', 'RF power and decibels', GROUP, '2026-10-30', '''<h2>RF power and decibels</h2>
<p><b>dB</b> expresses a ratio. <b>dBm</b> is power relative to one milliwatt. <b>dBi</b> is antenna gain relative to an isotropic radiator. These are different quantities: do not substitute one for another.</p>
<table border="1" cellpadding="6"><tr><th>Power change</th><th>Ratio</th></tr><tr><td>+3.01 dB</td><td>2 ×</td></tr><tr><td>+10 dB</td><td>10 ×</td></tr><tr><td>−3.01 dB</td><td>0.5 ×</td></tr><tr><td>−10 dB</td><td>0.1 ×</td></tr></table>
<p>Add antenna gain and subtract cable losses when computing EIRP. Use gain in the relevant direction. More transmitter power does not automatically improve the return path.</p>
<p><b>Try:</b> compare both directions, keep antenna orientation fixed and record feed loss before attributing a change to propagation.</p>
<p>Reference: <a href="https://www.itu.int/rec/R-REC-P.525/en">ITU-R P.525: free-space propagation</a>.</p>''',
            related_tools=('power_dbm', 'power_mw', 'power_w', 'eirp'), keywords=('dB', 'dBm', 'dBi', 'ratio')),
    Article('propagation-fresnel-obstacles-and-materials', 'Propagation: Fresnel, obstacles and materials', GROUP, '2026-10-30', '''<h2>Seeing the path around the signal</h2>
<p>Visual line of sight alone does not establish radio clearance. The first Fresnel zone occupies space around the direct path. The 60% radius is a planning guide, not a guarantee of service.</p>
<table border="1" cellpadding="6"><tr><th>Operator observation</th><th>Possible effect to investigate</th></tr>
<tr><td>Concrete or reinforced pillar</td><td>Attenuation, reflection and edge diffraction; composition and geometry matter.</td></tr>
<tr><td>Metal panels or coated glazing</td><td>Reflection and attenuation; the effect depends on frequency and angle.</td></tr>
<tr><td>Foliage, moisture or people</td><td>Variable absorption, scattering and obstruction.</td></tr>
<tr><td>Different antenna orientations</td><td>Polarization and antenna-pattern differences.</td></tr></table>
<p>A power measurement cannot identify which mechanism caused a change. Avoid assigning a fixed loss to all concrete walls. Record material, position, orientation and uncertainty; compare repeat measurements on both sides or along a route.</p>
<p>References: <a href="https://www.itu.int/rec/R-REC-P.526/en">ITU-R P.526</a>, <a href="https://www.itu.int/rec/R-REC-P.2040/en">ITU-R P.2040</a>.</p>''',
            related_tools=('fresnel', 'curvature', 'fspl'), keywords=('line of sight', 'obstruction', 'materials')),
    Article('rf-thermal-noise-and-receiver-noise-figure', 'RF thermal noise and receiver noise figure', GROUP, '2026-10-30', '''<h2>RF thermal noise and receiver noise figure</h2>
<p>At the standard reference temperature of 290 K, available thermal noise is approximately −174 dBm/Hz. For bandwidth B in hertz, the ideal input noise is approximately −174 + 10 log10(B) dBm. Add receiver noise figure in dB for a simple input-referred estimate.</p>
<table border="1" cellpadding="6"><tr><th>Equivalent noise bandwidth</th><th>Thermal noise at 290 K</th><th>With 5 dB receiver noise figure</th></tr>
<tr><td>1 Hz</td><td>−174 dBm</td><td>−169 dBm</td></tr><tr><td>10 kHz</td><td>−134 dBm</td><td>−129 dBm</td></tr><tr><td>1 MHz</td><td>−114 dBm</td><td>−109 dBm</td></tr><tr><td>10 MHz</td><td>−104 dBm</td><td>−99 dBm</td></tr><tr><td>20 MHz</td><td>−101 dBm</td><td>−96 dBm</td></tr></table>
<p><b>Limitations:</b> These are rounded estimates for matched thermal noise, not an SDR measurement or a sensitivity guarantee. Equivalent noise bandwidth may differ from nominal channel width. Temperature, filtering, interference and other noise sources matter; −174 dBm/Hz is not an absolute lower bound at other temperatures.</p>
<p>Source: <a href="https://www.keysight.com/us/en/assets/7018-06808/application-notes/5952-8255.pdf">Keysight, Noise Figure Measurement Accuracy, application note 57-2</a>; reference checked 2026-10-30.</p>''',
            related_tools=('noise', 'receiver_sensitivity', 'cascade_nf'), keywords=('kTB', '-174 dBm/Hz', 'noise floor')),
)

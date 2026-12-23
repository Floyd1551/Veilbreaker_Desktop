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
<p>Reference: <a href="https://www.itu.int/rec/R-REC-P.525/en">ITU-R P.525: free-space propagation</a>.</p>
<h3>Absolute power references: dBm and dBW</h3>
<p>dBm = 10 log10(power in mW), so <b>0 dBm = 1 mW</b> and <b>30 dBm = 1 W</b>. dBW is referenced to one watt: <b>dBW = dBm − 30</b>. Each 10 dB step is a factor of ten in power.</p>
<table border="1" cellpadding="6"><tr><th>dBm</th><th>dBW</th><th>Power</th></tr>
<tr><td>−100 dBm</td><td>−130 dBW</td><td>0.1 pW (10<sup>−13</sup> W)</td></tr>
<tr><td>−90 dBm</td><td>−120 dBW</td><td>1 pW</td></tr>
<tr><td>−60 dBm</td><td>−90 dBW</td><td>1 nW</td></tr>
<tr><td>−30 dBm</td><td>−60 dBW</td><td>1 µW</td></tr>
<tr><td>0 dBm</td><td>−30 dBW</td><td>1 mW</td></tr>
<tr><td>10 dBm</td><td>−20 dBW</td><td>10 mW</td></tr>
<tr><td>20 dBm</td><td>−10 dBW</td><td>100 mW</td></tr>
<tr><td>30 dBm</td><td>0 dBW</td><td>1 W</td></tr>
<tr><td>40 dBm</td><td>10 dBW</td><td>10 W</td></tr></table>
<p>Add or subtract dB (gains, losses) to dBm. Never add two dBm values: the sum of two equal powers is +3.01 dB, not double the dBm figure. Convert with the <a href="veilbreaker://tool/power_dbm">dBm</a>, <a href="veilbreaker://tool/power_mw">mW</a> and <a href="veilbreaker://tool/power_w">W</a> tools.</p>
<p>Source: <a href="https://www.itu.int/rec/R-REC-V.574/en">ITU-R V.574, use of the decibel and the neper</a>.</p>''',
            related_tools=('power_dbm', 'power_mw', 'power_w', 'eirp'), keywords=('dB', 'dBm', 'dBi', 'ratio')),
    Article('propagation-fresnel-obstacles-and-materials', 'Propagation: Fresnel, obstacles and materials', GROUP, '2026-12-23', '''<h2>Seeing the path around the signal</h2>
<p><b>Reviewed 2026-12-23.</b> How much space a radio path needs around the straight line, how much the Earth's curve takes, and what obstacles do.</p>
<p>Visual line of sight alone does not establish radio clearance. The first Fresnel zone occupies space around the direct path. The 60% radius is a planning guide, not a guarantee of service.</p>
<h3>First Fresnel zone radius</h3>
<p>r1 (m) = 17.32 × √(d1 × d2 / (f × D)), with d1 and d2 the distances to each end and D the path length in km, and f in GHz. For a 5 km path at 5.8 GHz, at the midpoint: r1 = <b>8.04 m</b>, and 60% of it is <b>4.82 m</b>. The zone is widest at the midpoint and narrows toward each antenna; lower frequencies need more room. Calculate with the <a href="veilbreaker://tool/fresnel">Fresnel zone</a> tool.</p>
<h3>Earth bulge</h3>
<p>h (m) = d1 × d2 / (12.74 × k), distances in km. At the middle of the 5 km path it is 0.49 m with geometric Earth (k = 1) and <b>0.37 m</b> with the standard-atmosphere assumption k = 4/3. On a 30 km path it is <b>13.25 m</b> at k = 4/3, enough to block a path that looks clear on a flat map. The k factor changes with weather: values below 1 (sub-refraction) raise the effective bulge. See the <a href="veilbreaker://tool/curvature">Earth curvature</a> tool.</p>
<p>For planning, a point on the path is clear when the line between the antennas passes above obstacle height + Earth bulge + 0.6 × r1 at that point. Veilbreaker's <a href="veilbreaker://reference/terrain-path-assessment-and-line-of-sight">terrain path assessment</a> applies this to sampled terrain.</p>
<h3>Obstacles and materials</h3>
<table border="1" cellpadding="6"><tr><th>Operator observation</th><th>Possible effect to investigate</th></tr>
<tr><td>Concrete or reinforced pillar</td><td>Attenuation, reflection and edge diffraction; composition and geometry matter.</td></tr>
<tr><td>Metal panels or coated glazing</td><td>Reflection and attenuation; the effect depends on frequency and angle.</td></tr>
<tr><td>Foliage, moisture or people</td><td>Variable absorption, scattering and obstruction.</td></tr>
<tr><td>Different antenna orientations</td><td>Polarization and antenna-pattern differences.</td></tr></table>
<p>A power measurement cannot identify which mechanism caused a change. Avoid assigning a fixed loss to all concrete walls. Record material, position, orientation and uncertainty; compare repeat measurements on both sides or along a route.</p>
<p><b>Limitations:</b> These are planning geometry, not a prediction of received signal. Diffraction, multipath, foliage and buildings are not modelled, and material losses vary widely with frequency, thickness and moisture.</p>
<p><b>Sources:</b> <a href="https://www.itu.int/rec/R-REC-P.526/en">ITU-R P.526, propagation by diffraction</a>; <a href="https://www.itu.int/rec/R-REC-P.2040/en">ITU-R P.2040, building materials</a>; <a href="https://www.itu.int/rec/R-REC-P.530/en">ITU-R P.530, terrestrial line-of-sight systems</a>.</p>''',
            related_tools=('fresnel', 'curvature', 'fspl'), keywords=('line of sight', 'obstruction', 'materials', 'earth bulge', 'k-factor')),
    Article('rf-thermal-noise-and-receiver-noise-figure', 'RF thermal noise and receiver noise figure', GROUP, '2026-12-23', '''<h2>RF thermal noise and receiver noise figure</h2>
<p><b>Reviewed 2026-12-23.</b> The noise floor a receiver starts from, how a chain of components adds to it, and how that sets sensitivity.</p>
<p>At the standard reference temperature of 290 K, available thermal noise is approximately −174 dBm/Hz. For bandwidth B in hertz, the ideal input noise is approximately −174 + 10 log10(B) dBm. Add receiver noise figure in dB for a simple input-referred estimate.</p>
<table border="1" cellpadding="6"><tr><th>Equivalent noise bandwidth</th><th>Thermal noise at 290 K</th><th>With 5 dB receiver noise figure</th></tr>
<tr><td>1 Hz</td><td>−174 dBm</td><td>−169 dBm</td></tr><tr><td>10 kHz</td><td>−134 dBm</td><td>−129 dBm</td></tr><tr><td>1 MHz</td><td>−114 dBm</td><td>−109 dBm</td></tr><tr><td>10 MHz</td><td>−104 dBm</td><td>−99 dBm</td></tr><tr><td>20 MHz</td><td>−101 dBm</td><td>−96 dBm</td></tr></table>
<h3>Cascaded noise figure</h3>
<p>For stages in order, using linear noise factors F and gains G (not dB): F = F1 + (F2 − 1)/G1 + (F3 − 1)/(G1 × G2) + … The first stage dominates when it has gain.</p>
<p>A low-noise amplifier with 1 dB noise figure and 20 dB gain, followed by a receiver with 8 dB noise figure, gives a system noise figure of <b>1.18 dB</b>. Put 3 dB of coax loss in front of the same amplifier and it becomes <b>4.18 dB</b>: loss ahead of the first amplifier adds directly to the noise figure. This is why amplifiers are mounted at the antenna. Calculate chains with the <a href="veilbreaker://tool/cascade_nf">cascaded noise figure</a> tool.</p>
<h3>From noise floor to sensitivity</h3>
<p>Sensitivity ≈ −174 + 10 log10(B) + noise figure + required signal-to-noise ratio. For a 20 MHz channel, 5 dB noise figure and 10 dB required SNR: −101 + 5 + 10 = <b>−86 dBm</b>. The required SNR depends on modulation and coding; take it from the standard or the equipment datasheet. See the <a href="veilbreaker://tool/receiver_sensitivity">receiver sensitivity</a> tool.</p>
<p><b>Limitations:</b> These are rounded estimates for matched thermal noise, not an SDR measurement or a sensitivity guarantee. Equivalent noise bandwidth may differ from nominal channel width. Temperature, filtering, interference and other noise sources matter; −174 dBm/Hz is not an absolute lower bound at other temperatures. Veilbreaker does not claim a noise figure for any SDR.</p>
<p><b>Sources:</b> <a href="https://www.keysight.com/us/en/assets/7018-06808/application-notes/5952-8255.pdf">Keysight, Noise Figure Measurement Accuracy, application note 57-2</a>; reference checked 2026-10-30.</p>''',
            related_tools=('noise', 'receiver_sensitivity', 'cascade_nf'), keywords=('kTB', '-174 dBm/Hz', 'noise floor')),
    Article('frequency-wavelength-and-band-names', 'Frequency, wavelength and band names', GROUP, '2026-12-21', '''<h2>Frequency, wavelength and band names</h2>
<p><b>Reviewed 2026-12-21.</b> Converting between frequency and wavelength, and reading ITU band names correctly.</p>
<p>In free space a radio wave travels at the speed of light, c = 299 792 458 m/s (an exact SI value). Wavelength in metres is therefore <b>λ = 299.792458 / f (MHz)</b>. A quick field approximation is 300 / f (MHz); it is about 0.07% long.</p>
<table border="1" cellpadding="6"><tr><th>Frequency</th><th>Free-space wavelength</th><th>Quarter wavelength</th></tr>
<tr><td>146 MHz</td><td>2.053 m</td><td>0.513 m</td></tr>
<tr><td>450 MHz</td><td>0.666 m</td><td>0.167 m</td></tr>
<tr><td>900 MHz</td><td>0.333 m</td><td>0.083 m</td></tr>
<tr><td>2400 MHz</td><td>0.125 m</td><td>0.031 m</td></tr>
<tr><td>5800 MHz</td><td>0.052 m</td><td>0.013 m</td></tr></table>
<h3>ITU band names</h3>
<p>The ITU names bands by decade of frequency. Each band runs from 0.3 × 10<sup>N</sup> to 3 × 10<sup>N</sup> Hz (lower limit excluded, upper limit included), so each name also corresponds to a decade of wavelength.</p>
<table border="1" cellpadding="6"><tr><th>ITU band</th><th>Name</th><th>Frequency range</th><th>Wavelength range</th></tr>
<tr><td>4</td><td>VLF (very low frequency)</td><td>3–30 kHz</td><td>100–10 km</td></tr>
<tr><td>5</td><td>LF (low frequency)</td><td>30–300 kHz</td><td>10–1 km</td></tr>
<tr><td>6</td><td>MF (medium frequency)</td><td>300–3000 kHz</td><td>1 km–100 m</td></tr>
<tr><td>7</td><td>HF (high frequency)</td><td>3–30 MHz</td><td>100–10 m</td></tr>
<tr><td>8</td><td>VHF (very high frequency)</td><td>30–300 MHz</td><td>10–1 m</td></tr>
<tr><td>9</td><td>UHF (ultra high frequency)</td><td>300 MHz–3 GHz</td><td>1 m–10 cm</td></tr>
<tr><td>10</td><td>SHF (super high frequency)</td><td>3–30 GHz</td><td>10–1 cm</td></tr>
<tr><td>11</td><td>EHF (extremely high frequency)</td><td>30–300 GHz</td><td>10–1 mm</td></tr></table>
<p>Most cellular, Wi-Fi and GNSS signals sit in UHF and SHF. The 2.4 GHz Wi-Fi band is UHF; 5 GHz and 6 GHz Wi-Fi are SHF. Letter designations such as L, S, C, X, Ku and Ka come from a different system (IEEE Std 521) and do not line up with ITU names; check which system a document uses before comparing.</p>
<h3>Why wavelength matters in the field</h3>
<ul><li><b>Antenna size:</b> resonant elements scale with wavelength. The <a href="veilbreaker://tool/wavelength">Wavelength</a> tool gives the free-space quarter wave; a real element is usually somewhat shorter because of construction and end effects, so follow the antenna maker's dimensions.</li>
<li><b>Inside cable:</b> a wave travels slower, so the wavelength in the cable is the velocity factor × the free-space wavelength. See <a href="veilbreaker://reference/coax-cables-and-connectors">Coax cables and connectors</a>.</li>
<li><b>Path loss:</b> between isotropic antennas, doubling frequency adds about 6 dB of free-space loss. A fixed-size antenna, though, has more gain at higher frequency. Effective aperture = gain × λ²/(4π); try the <a href="veilbreaker://tool/aperture">aperture</a> tool. See <a href="veilbreaker://reference/path-loss-and-fade-margin">Path loss and fade margin</a>.</li>
<li><b>Fresnel zone:</b> its radius grows with √λ, so lower frequencies need more clearance around the direct path (<a href="veilbreaker://reference/propagation-fresnel-obstacles-and-materials">Propagation</a>).</li></ul>
<p><b>Limitations:</b> These are vacuum (free-space) wavelengths. In air the difference is negligible for field work, but in cable, dielectric materials and near structures the wavelength differs. Band names describe frequency ranges only. They do not identify a service, an allocation or what is permitted in a band. Check the current national frequency allocation table for that (recheck before operational use).</p>
<p><b>Sources:</b> <a href="https://www.itu.int/rec/R-REC-V.431/en">ITU-R V.431, nomenclature of frequency and wavelength bands</a>; <a href="https://www.itu.int/pub/R-REG-RR">ITU Radio Regulations, Article 2</a>; <a href="https://physics.nist.gov/cgi-bin/cuu/Value?c">NIST CODATA, speed of light in vacuum</a>.</p>''',
            related_tools=('wavelength', 'aperture'),
            keywords=('frequency', 'wavelength', 'band names', 'HF', 'VHF', 'UHF', 'SHF', 'EHF', 'ITU bands', 'quarter wave', 'MHz', 'GHz')),
    Article('antennas-gain-beamwidth-and-polarization', 'Antennas: gain, beamwidth and polarization', GROUP, '2026-12-21', '''<h2>Antennas: gain, beamwidth and polarization</h2>
<p><b>Reviewed 2026-12-21.</b> Reading antenna datasheets and diagnosing orientation problems on the receive side.</p>
<h3>Gain is directional</h3>
<p>A passive antenna does not create power. Its gain is concentration: more response in some directions means less in others. Gain is quoted relative to a reference:</p>
<ul><li><b>dBi</b>: relative to an ideal isotropic radiator, which responds equally in all directions.</li>
<li><b>dBd</b>: relative to a lossless half-wave dipole, which has about 2.15 dBi of gain. So <b>dBi = dBd + 2.15</b>.</li></ul>
<p>A datasheet that says "5 dB" without i or d is ambiguous: ask the maker, or treat it as dBi, the more conservative reading. Veilbreaker's link tools expect dBi. The same pattern applies whichever way the antenna is used (reciprocity). A receive antenna's gain in the direction of the wanted signal adds directly to received power, but gain toward an unwanted source adds to that too.</p>
<h3>Beamwidth</h3>
<p>The half-power <b>beamwidth</b> is the angle between the −3 dB points of the main lobe. It is usually quoted separately for the horizontal (azimuth) and vertical (elevation) planes. For a given efficiency, higher gain requires a narrower beam in at least one plane.</p>
<table border="1" cellpadding="6"><tr><th>Antenna type</th><th>Pattern trait</th><th>Field consequence</th></tr>
<tr><td>Omnidirectional</td><td>Uniform in azimuth; gain comes from a flatter vertical pattern</td><td>A high-gain omni can be weak toward a source well above or below it.</td></tr>
<tr><td>Panel / sector</td><td>Moderate horizontal beamwidth</td><td>Aim matters; off-axis sources are reduced.</td></tr>
<tr><td>Yagi, dish, grid</td><td>Narrow beam, high gain</td><td>Small aiming errors cost several dB; sidelobes and back lobe still pick up signals.</td></tr></table>
<p>Read the datasheet pattern plots for front-to-back ratio, sidelobes and nulls. Nearby metal, masts and walls change the real pattern.</p>
<h3>Polarization</h3>
<p><b>Polarization</b> is the orientation of the wave's electric field. It can be linear (vertical, horizontal, or slant ±45° on many cross-polarized cellular panels) or circular (right- or left-hand, common on satellite links). For ideal linear antennas the mismatch loss is −10 log10(cos² angle):</p>
<table border="1" cellpadding="6"><tr><th>Angle between linear polarizations</th><th>Ideal mismatch loss</th></tr>
<tr><td>0°</td><td>0 dB</td></tr><tr><td>30°</td><td>1.25 dB</td></tr><tr><td>45°</td><td>3.01 dB</td></tr><tr><td>60°</td><td>6.02 dB</td></tr><tr><td>90°</td><td>Theoretically infinite; in practice limited by cross-polar response and reflections</td></tr></table>
<p>An ideal linear antenna receiving a circularly polarized wave loses about 3 dB. Opposite-hand circular antennas ideally reject each other. Reflections and scattering can change polarization, so a measured cross-polarized loss is usually far smaller than the ideal figure.</p>
<p><b>Try:</b> before blaming the path, rotate or re-aim the receive antenna in steps and record the reading at each position. Use the <a href="veilbreaker://tool/polarization">polarization</a> tool for ideal mismatch, the <a href="veilbreaker://tool/aperture">aperture</a> tool for effective area, and the <a href="veilbreaker://tool/eirp">EIRP</a> tool when a link owner supplies far-end figures.</p>
<p><b>Limitations:</b> Datasheet gain and beamwidth are measured under ideal mounting and usually at specific frequencies (recheck before operational use). Installed performance differs with mounting, cable routing, nearby objects and frequency. Gain figures do not prove coverage. Effective aperture is not physical area.</p>
<p><b>Sources:</b> <a href="https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nbsspecialpublication300v4.pdf">NIST SP 300-4, antenna measurement</a>; <a href="https://faculty.nps.edu/jenn/EC3630/Systems_and_Noise%28v1.5.4%29.pdf">Naval Postgraduate School, EC3630 systems and noise</a>; <a href="https://www.itu.int/pub/R-REG-RR">ITU Radio Regulations, Article 1 definitions</a>.</p>''',
            related_tools=('polarization', 'aperture', 'eirp', 'downtilt'),
            keywords=('antenna', 'gain', 'dBi', 'dBd', 'dipole', 'beamwidth', 'half-power', 'polarization', 'cross-polarization', 'circular', 'omni', 'directional', 'effective aperture')),
    Article('coax-cables-and-connectors', 'Coax cables and connectors', GROUP, '2026-12-21', '''<h2>Coax cables and connectors</h2>
<p><b>Reviewed 2026-12-21.</b> Choosing, checking and accounting for feedline and connectors on a receive path.</p>
<h3>Impedance</h3>
<p>Most RF communications and test equipment uses <b>50 Ω</b>. Cable TV and satellite TV receive systems commonly use <b>75 Ω</b>. Joining an ideal 50 Ω system to a 75 Ω system produces a 1.5:1 mismatch: about 4% of power reflected and 0.18 dB mismatch loss (see <a href="veilbreaker://reference/vswr-return-loss-and-matching">VSWR, return loss and matching</a>). Check the impedance printed on cable and connectors, not just the connector shape.</p>
<h3>Attenuation</h3>
<p>Cable loss in dB grows in proportion to length and rises with frequency. It varies widely between cable types and makers. Do not use a remembered or generic figure. Take the attenuation from the cable maker's <b>datasheet</b> at your operating frequency (often quoted in dB per 100 m or per 100 ft; convert carefully). Enter it with length and connector loss in the <a href="veilbreaker://tool/cable_loss">cable loss</a> calculator. Include feed loss only once in a link budget.</p>
<h3>Velocity factor</h3>
<p>The <b>velocity factor</b> (VF) is the speed of a wave in the cable as a fraction of its speed in free space. It is set by the dielectric: roughly 1/√(relative permittivity). Solid polyethylene gives about 0.66; foamed dielectrics are higher. The wavelength in the cable is VF × free-space wavelength. That matters for cut-to-length stubs and phasing lines, and when reading distance-to-fault results. Use the datasheet value.</p>
<h3>Connectors</h3>
<table border="1" cellpadding="6"><tr><th>Connector</th><th>Coupling</th><th>Typical use and cautions</th></tr>
<tr><td>N-type</td><td>Threaded, larger body</td><td>Outdoor antennas and feedlines. 50 Ω and 75 Ω versions exist and should not be mated with each other.</td></tr>
<tr><td>SMA</td><td>Threaded, small</td><td>Radio modules, SDR receivers (HackRF uses SMA), test leads. Delicate: tighten by hand or to the maker's torque, and avoid loading the port with heavy cable.</td></tr>
<tr><td>RP-SMA</td><td>Same thread as SMA, centre contact genders swapped</td><td>Common on Wi-Fi equipment. RP-SMA and SMA screw together but make no centre connection, so the link fails or becomes very lossy with no visible fault.</td></tr>
<tr><td>BNC</td><td>Bayonet</td><td>Test equipment and video. 50 Ω and 75 Ω versions exist.</td></tr>
<tr><td>F-type</td><td>Threaded, 75 Ω</td><td>Cable TV and satellite TV receive equipment.</td></tr></table>
<h3>Field checks</h3>
<ol><li>Confirm every connector pair actually mates (SMA vs RP-SMA, 50 vs 75 Ω).</li>
<li>Count adapters. Each one adds loss and a failure point; record them as connector loss.</li>
<li>Inspect for kinks, crushing, tight bends below the maker's minimum bend radius, and water ingress at outdoor joints. Each of these changes impedance and loss.</li>
<li>Substitute a known-good short cable and compare readings at the same position and orientation.</li></ol>
<p><b>Limitations:</b> Calculated cable loss is an estimate from datasheet values, not a measurement. It excludes damage, moisture, ageing, temperature and mismatch. Connector frequency ratings and torque values vary by maker (recheck before operational use). Veilbreaker cannot test a cable.</p>
<p><b>Sources:</b> <a href="https://hackrf.readthedocs.io/en/latest/">Great Scott Gadgets, HackRF documentation</a>; <a href="https://go.keysight.com/us/en/assets/7018-06829/application-notes/5952-3706.pdf">Keysight application note 5952-3706</a>; <a href="https://www.timesmicrowave.com/">Times Microwave Systems cable datasheets</a>.</p>''',
            related_tools=('cable_loss',),
            keywords=('coax', 'coaxial', 'cable', 'feedline', 'attenuation', 'velocity factor', 'impedance', '50 ohm', '75 ohm', 'N-type', 'SMA', 'RP-SMA', 'BNC', 'F connector', 'adapter')),
    Article('vswr-return-loss-and-matching', 'VSWR, return loss and matching', GROUP, '2026-12-21', '''<h2>VSWR, return loss and matching</h2>
<p><b>Reviewed 2026-12-21.</b> Interpreting VSWR and return-loss figures from datasheets or measurement reports.</p>
<p>When a load (antenna, cable, receiver input) does not match the system impedance, part of the incident wave is reflected. The reflection coefficient is Γ = (Z<sub>L</sub> − Z<sub>0</sub>) / (Z<sub>L</sub> + Z<sub>0</sub>). Several quantities express the same magnitude |Γ|:</p>
<ul><li><b>VSWR</b> = (1 + |Γ|) / (1 − |Γ|), written as a ratio such as 2:1.</li>
<li><b>Return loss</b> = −20 log10 |Γ| dB, a positive number. Larger is better. An analyzer showing S11 = −14 dB means a return loss of 14 dB.</li>
<li><b>Reflected power</b> = |Γ|², as a fraction of incident power.</li>
<li><b>Mismatch loss</b> = −10 log10(1 − |Γ|²) dB, the power not delivered because of reflection.</li></ul>
<table border="1" cellpadding="6"><tr><th>VSWR</th><th>|Γ|</th><th>Return loss</th><th>Reflected power</th><th>Mismatch loss</th></tr>
<tr><td>1.2:1</td><td>0.091</td><td>20.83 dB</td><td>0.83%</td><td>0.04 dB</td></tr>
<tr><td>1.5:1</td><td>0.200</td><td>13.98 dB</td><td>4%</td><td>0.18 dB</td></tr>
<tr><td>2:1</td><td>0.333</td><td>9.54 dB</td><td>11.1%</td><td>0.51 dB</td></tr>
<tr><td>3:1</td><td>0.500</td><td>6.02 dB</td><td>25%</td><td>1.25 dB</td></tr></table>
<p>These are calculated values; the <a href="veilbreaker://tool/vswr">VSWR</a> and <a href="veilbreaker://tool/return_loss">return loss</a> tools use the same formulas. Note how small the mismatch loss is even at 2:1. A moderate mismatch alone rarely explains a large drop in received signal. A sudden change in VSWR, though, is a strong sign that something physical changed.</p>
<h3>Reading figures carefully</h3>
<ul><li><b>Cable hides mismatch.</b> Measured at the far end of a lossy feedline, the reflection is attenuated twice (out and back). The apparent return loss improves by about twice the one-way cable loss, so a damaged antenna can look acceptable.</li>
<li><b>Good match is not good antenna.</b> A matched load or a very lossy cable also shows a low VSWR. Match says nothing about pattern, gain or efficiency.</li>
<li><b>Frequency matters.</b> VSWR varies across a band; a datasheet "≤ 1.5:1" applies only over its stated range (recheck before operational use).</li>
<li><b>Connector faults</b> such as an SMA/RP-SMA mix or water in an N-type joint can show up as poor match (see <a href="veilbreaker://reference/coax-cables-and-connectors">Coax cables and connectors</a>).</li></ul>
<p><b>Limitations:</b> Veilbreaker does not measure VSWR or return loss. It converts values you supply from a datasheet or from a measurement report made with suitable test equipment by the system owner or qualified staff. A scalar magnitude at one frequency carries no phase information and cannot locate a fault on its own.</p>
<p><b>Sources:</b> <a href="https://go.keysight.com/us/en/assets/7018-06829/application-notes/5952-3706.pdf">Keysight application note 5952-3706</a>; <a href="https://www.itu.int/rec/R-REC-V.574/en">ITU-R V.574, use of the decibel</a>.</p>''',
            related_tools=('vswr', 'return_loss'),
            keywords=('VSWR', 'SWR', 'return loss', 'reflection coefficient', 'S11', 'mismatch loss', 'impedance match', 'reflected power')),
    Article('path-loss-and-fade-margin', 'Path loss and fade margin', GROUP, '2026-12-21', '''<h2>Path loss and fade margin</h2>
<p><b>Reviewed 2026-12-21.</b> Estimating free-space loss and the margin a receiver has above its sensitivity.</p>
<h3>Free-space path loss</h3>
<p>Between two isotropic antennas in free space:</p>
<p><b>FSPL (dB) = 32.44 + 20 log10(d km) + 20 log10(f MHz)</b></p>
<p>The constant is 32.45 when computed exactly. The <a href="veilbreaker://tool/fspl">FSPL</a> tool uses the exact form 20 log10(4π d f / c), so results agree with the rounded formula to within about 0.01 dB. Because both terms are 20 log10, every doubling of distance or of frequency adds about <b>6 dB</b>, and ten times the distance adds 20 dB.</p>
<table border="1" cellpadding="6"><tr><th>Frequency</th><th>1 km</th><th>2 km</th><th>10 km</th></tr>
<tr><td>900 MHz</td><td>91.5 dB</td><td>97.6 dB</td><td>111.5 dB</td></tr>
<tr><td>2400 MHz</td><td>100.1 dB</td><td>106.1 dB</td><td>120.1 dB</td></tr>
<tr><td>5800 MHz</td><td>107.7 dB</td><td>113.7 dB</td><td>127.7 dB</td></tr></table>
<p>Free space is a best case. Terrain, buildings, foliage and an obstructed Fresnel zone add loss; multipath can add or subtract. Check clearance with the <a href="veilbreaker://tool/fresnel">Fresnel</a> tool and <a href="veilbreaker://reference/propagation-fresnel-obstacles-and-materials">Propagation: Fresnel, obstacles and materials</a>.</p>
<h3>Link budget and fade margin</h3>
<p>Received level = EIRP − path loss + receive antenna gain − receive feed loss − other losses. <b>Fade margin</b> = received level − receiver sensitivity. Sensitivity must be for the bandwidth and data rate actually in use.</p>
<table border="1" cellpadding="6"><tr><th>Worked example (calculated; inputs are assumed)</th><th>Value</th></tr>
<tr><td>Far-end EIRP, as stated by the link owner</td><td>30 dBm</td></tr>
<tr><td>Free-space loss, 2 km at 5800 MHz</td><td>−113.7 dB</td></tr>
<tr><td>Receive antenna gain</td><td>+16 dBi</td></tr>
<tr><td>Receive cable and connectors (from <a href="veilbreaker://tool/cable_loss">cable loss</a>)</td><td>−1 dB</td></tr>
<tr><td>Predicted received level</td><td>−68.7 dBm</td></tr>
<tr><td>Sensitivity from datasheet for the chosen rate</td><td>−80 dBm</td></tr>
<tr><td>Fade margin</td><td>11.3 dB</td></tr></table>
<p>Run your own numbers in the <a href="veilbreaker://tool/link_budget">link budget</a> tool. Margin is headroom against fading from multipath, atmospheric effects, rain (mainly at higher microwave frequencies), foliage, aiming drift and equipment ageing. There is no universal correct margin: the required value depends on frequency, path, climate and availability target. ITU-R P.530 gives fading prediction methods for terrestrial line-of-sight links.</p>
<h3>Compare prediction with measurement</h3>
<p>If a measured level is far below prediction, look for extra loss: obstruction, aiming, polarization (<a href="veilbreaker://reference/antennas-gain-beamwidth-and-polarization">Antennas</a>), or feedline faults (<a href="veilbreaker://reference/coax-cables-and-connectors">Coax</a>). Treat device-reported levels with care: calibration and reporting definitions vary (<a href="veilbreaker://reference/wireless-measurements-rssi-rsrp-rsrq-and-sinr">Wireless measurements</a>).</p>
<p><b>Limitations:</b> FSPL is an ideal far-field model. A link budget is a calculated estimate that relies on assumed inputs. Positive margin does not prove service, throughput or availability, and negative margin does not prove failure. Interference is not included; see <a href="veilbreaker://reference/troubleshooting-interference-and-noise">Troubleshooting: interference and noise</a>.</p>
<p><b>Sources:</b> <a href="https://www.itu.int/rec/R-REC-P.525/en">ITU-R P.525, free-space attenuation</a>; <a href="https://www.itu.int/rec/R-REC-P.530/en">ITU-R P.530, terrestrial line-of-sight design</a>; <a href="https://www.itu.int/rec/R-REC-P.838/en">ITU-R P.838, rain attenuation model</a>.</p>''',
            related_tools=('fspl', 'link_budget', 'fresnel'),
            keywords=('path loss', 'free-space path loss', 'FSPL', 'fade margin', 'link budget', 'link margin', 'inverse square', 'sensitivity', 'fading', 'rain fade')),
    Article('troubleshooting-interference-and-noise', 'Troubleshooting: interference and noise', GROUP, '2026-12-21', '''<h2>Troubleshooting: interference and noise</h2>
<p><b>Reviewed 2026-12-21.</b> Receive-side guide: signal power looks adequate but quality does not.</p>
<h3>Symptom</h3>
<p>Received power (RSSI, RSRP) is normal, but SINR or RSRQ is poor, errors are high, or service degrades at certain times or positions. A sweep may show a raised <b>noise floor</b> or unexpected peaks near the service band.</p>
<h3>Checks</h3>
<ol><li><b>Separate coverage from quality.</b> Compare power with quality at the same moment (<a href="veilbreaker://reference/wireless-measurements-rssi-rsrp-rsrq-and-sinr">Wireless measurements</a>). Weak power is a coverage problem first.</li>
<li><b>Check your own setup.</b> Reseat connectors and inspect cables (<a href="veilbreaker://reference/coax-cables-and-connectors">Coax</a>). Move the antenna away from the laptop, USB 3 devices, switch-mode supplies and LED drivers.</li>
<li><b>Switch off local equipment you control</b>, one item at a time, and watch whether the symptom changes.</li>
<li><b>Rotate and relocate the antenna.</b> Direction-dependent change suggests a localized source.</li>
<li><b>Capture a receive-only sweep</b> of the service band; record antenna, position, gain and bin width.</li>
<li><b>Compare with a baseline</b> from the same site with identical antenna, gain, range and bin width.</li>
<li><b>Test for receiver overload.</b> Reduce LNA or VGA gain. A genuine external signal shifts roughly with the rest of the trace. A peak or floor that changes shape or vanishes suggests overload or a product generated inside the receiver.</li>
<li><b>Correlate in time.</b> Repeat at the times service degrades and compare with times it does not.</li></ol>
<h3>What it means</h3>
<table border="1" cellpadding="6"><tr><th>Result</th><th>Indicates (inferred, not proven)</th></tr>
<tr><td>Quality recovers when local equipment is off</td><td>Local noise source; fix or relocate it.</td></tr>
<tr><td>Broad floor rise versus baseline, same settings</td><td>Changed RF environment or new sources; correlate with degradation before concluding.</td></tr>
<tr><td>New persistent narrow peak in the service band</td><td>Possible in-band emitter; a sweep cannot identify it or prove it is harmful.</td></tr>
<tr><td>Feature collapses with lower gain</td><td>Receiver overload or internally generated product, not necessarily over-the-air activity.</td></tr>
<tr><td>Spectrum stable while service is poor</td><td>Interference less likely; check load and the network (<a href="veilbreaker://reference/networking-dhcp-dns-mtu-and-test-sequence">Networking</a>).</td></tr></table>
<h3>In Veilbreaker</h3>
<ul><li><a href="veilbreaker://workspace/Investigate">Investigate</a>: under SELECT COLLECTORS tick <b>SDR sweep</b> (plus <b>Cellular</b> or <b>Starlink</b> if relevant), press <b>Check selected test readiness</b>, then <b>Run diagnostic</b>. Diagnostic sweeps use the SDR ranges in <a href="veilbreaker://workspace/Settings">Settings</a> under <b>Advanced configuration (JSON)</b>. CLI: <code>veilbreaker run --sdr</code>.</li>
<li><a href="veilbreaker://configuration/RF%20receiver">RF receiver</a>: choose <b>Receive band</b>, <b>Sweep count</b>, <b>Requested bin width</b>, <b>LNA gain</b> and <b>VGA gain</b>, then <b>Capture selected preset</b> (RF amplifier and antenna power stay off). CLI: <code>veilbreaker sdr sweep --range 2400:2500 --sweeps 3</code>.</li>
<li><a href="veilbreaker://result/Spectrum">Spectrum</a>: pick the range, toggle <b>Show band reference</b>, and use <b>Compare saved capture…</b> against an earlier run at the same site and range. Values are relative and uncalibrated, not dBm.</li>
<li><a href="veilbreaker://result/SDR%20report">SDR report</a>: read <b>Estimated floor</b> and <b>Observed bins above floor + 10 dB</b>; check <a href="veilbreaker://result/Findings">Findings</a> and <a href="veilbreaker://result/Next%20tests">Next tests</a>.</li>
<li>CLI history: <code>veilbreaker history</code>, <code>veilbreaker baseline --site SITE</code>, <code>veilbreaker compare BEFORE_RUN AFTER_RUN</code>.</li>
<li>Theoretical reference only: <a href="veilbreaker://tool/noise">thermal noise</a> and <a href="veilbreaker://tool/receiver_sensitivity">receiver sensitivity</a> (<a href="veilbreaker://reference/rf-thermal-noise-and-receiver-noise-figure">noise figure notes</a>).</li></ul>
<h3>Escalate</h3>
<p>Your own equipment fault goes to the equipment vendor. A Wi-Fi or private network issue goes to the network owner. Licensed cellular service goes to the carrier, and satellite service to Starlink support or the satellite provider. Suspected harmful interference to licensed service is for the carrier or network owner to raise with the regulator; do not try to locate or confront a source yourself. Follow your organisation's escalation process. Attach the saved evidence ZIP (<b>Save evidence ZIP…</b>), a readiness snapshot (<a href="veilbreaker://configuration/Readiness">Readiness</a> or <code>veilbreaker doctor</code>), sweep settings and antenna details, times of degradation, and the steps already tried.</p>
<p><b>Limitations:</b> HackRF sweeps are relative, uncalibrated measurements. They cannot identify a protocol, source or cause; bin activity is not time occupancy; strong wideband signals bias the floor estimate; and gain, antenna or position changes invalidate comparisons.</p>
<p><b>Sources:</b> <a href="https://www.itu.int/rec/R-REC-P.372/en">ITU-R P.372, radio noise</a>; <a href="https://hackrf.readthedocs.io/en/latest/">Great Scott Gadgets, HackRF documentation</a>; <a href="https://www.keysight.com/us/en/assets/7018-06808/application-notes/5952-8255.pdf">Keysight application note 57-2, noise figure</a>.</p>''',
            related_tools=('noise', 'receiver_sensitivity'),
            keywords=('interference', 'noise', 'noise floor', 'SINR', 'spectrum', 'SDR', 'HackRF', 'desense', 'overload', 'intermodulation', 'raised floor', 'baseline')),
)

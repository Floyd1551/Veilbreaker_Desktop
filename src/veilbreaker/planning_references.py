"""Original, static field-planning notes; source links are optional background."""

REFERENCES = (
    ('RF passive loss stacks and splitter planning', '''<h2>RF passive loss stacks and splitter planning</h2>
<p>A passive loss stack describes one selected route from an input to an output. Add positive losses in dB along that route. Keep vendor specifications, operator estimates and measured insertion losses labeled separately; missing component data remains unknown.</p>
<table border="1" cellpadding="6"><tr><th>Equal splitter outputs</th><th>Ideal loss per branch</th></tr>
<tr><td>2</td><td>3.01 dB</td></tr><tr><td>4</td><td>6.02 dB</td></tr><tr><td>8</td><td>9.03 dB</td></tr></table>
<p>The ideal division loss is 10 log10(N). A real splitter also has excess loss. Check whether its published insertion loss already includes division; counting division twice exaggerates the loss.</p>
<pre>input -> cable -> splitter -> A
                       +---> B</pre>
<h3>Worked example</h3>
<p>For branch A, enter cable 2 dB, connectors 0.5 dB, splitter 3.5 dB and attenuator 1.5 dB. Total loss is 7.5 dB, delivering 17.78% of input power to that branch. The other branch is a separate route, not another series loss.</p>
<h3>Assumptions and limitations</h3>
<p>This is a matched, frequency-specific power estimate. Reflections, port imbalance, termination, temperature and component power ratings need separate checks. A passive stack does not predict receiver noise performance.</p>
<h3>Next steps</h3>
<p>Draw each route, record frequency and termination, then compare specifications with calibrated insertion-loss measurements. Save the component assumptions with the calculation.</p>
<p><b>Related tools:</b> RF passive loss stack; Cable / feed loss; EIRP.</p>
<p><b>Sources:</b> <a href="https://www.minicircuits.com/appdoc/AN10-006.html">Mini-Circuits AN-10-006, Understanding Power Splitters, Rev. A (2015)</a>. Reference version: 1; checked 2026-12-21.</p>'''),
    ('RF SNR, interference and noise power', '''<h2>RF SNR, interference and noise power</h2>
<p>SNR compares desired signal power with noise. SINR compares it with interference plus noise. Use the same receiver reference point, observation period and effective bandwidth for every power. A strong signal alone does not establish usable quality.</p>
<table border="1" cellpadding="6"><tr><th>Synthetic input</th><th>Power</th></tr>
<tr><td>Desired signal</td><td>−70 dBm</td></tr><tr><td>Noise</td><td>−90 dBm</td></tr><tr><td>Interference</td><td>−90 dBm</td></tr></table>
<pre>signal -----------------> receiver
noise + interference ---> receiver</pre>
<h3>Worked example</h3>
<p>Equal −90 dBm noise and interference powers combine to −86.99 dBm. Convert each to linear power, add, then convert back; adding the dBm numbers is incorrect. The signal therefore has SNR 20 dB and SINR 16.99 dB. Against an operator-entered 18 dB requirement, margin is −1.01 dB: a shortfall, not a pass.</p>
<h3>Assumptions and limitations</h3>
<p>The calculation treats disturbance powers as uncorrelated and additive. Correlated waveforms, receiver compression, burst timing and technology-specific reporting can require different analysis. The entered noise must exclude interference already counted separately. Neither a required SINR nor an unavailable power should be invented.</p>
<h3>Next steps</h3>
<p>Record channel width, receiver settings and measurement source. Repeat under representative load; compare quieter times or locations and actual packet errors before attributing degradation to interference.</p>
<p><b>Related tools:</b> SNR and SINR margin; Thermal noise floor; Receiver sensitivity estimate.</p>
<p><b>Sources:</b> <a href="https://www.analog.com/en/resources/technical-articles/redefining-role-of-adcs-in-wireless.html">Analog Devices, Redefining the Role of ADCs in Wireless (2001), noise-power addition</a>. Reference version: 1; checked 2026-12-21.</p>'''),
    ('RF Doppler and far-field power density', '''<h2>RF Doppler and far-field power density</h2>
<p>Motion and spreading are separate estimates. For one-way radio Doppler, frequency shift is approximately f × v / c. This tool defines positive radial speed as closing; receding speed is negative. Use radial speed along the path, not total vehicle speed.</p>
<pre>moving TX -> radio path -> RX
closing +v; receding -v</pre>
<h3>Worked example</h3>
<p>At 2400 MHz and +30 m/s, the shift is +240.17 Hz. Reversing motion reverses its sign. Separately, directional EIRP 40 dBm (10 W) gives the idealized densities below.</p>
<table border="1" cellpadding="6"><tr><th>Distance</th><th>Calculated density</th></tr>
<tr><td>10 m</td><td>0.007958 W/m²</td></tr><tr><td>20 m</td><td>0.001989 W/m²</td></tr></table>
<p>At 10 m this is 0.0007958 mW/cm² and RMS electric field 1.731 V/m. Density is EIRP/(4πr²); field is sqrt(Z0 × density). Use exact c = 299792458 m/s and Z0 = 376.730313412 ohms, the non-exact 2022 CODATA vacuum impedance.</p>
<h3>Assumptions and limitations</h3>
<p>Doppler assumes speed much smaller than c; reflected radar has different geometry. Density assumes far-field free-space spreading and directional gain. It does not model near-field coupling, reflections, obstruction or prove exposure compliance.</p>
<h3>Next steps</h3>
<p>Verify motion geometry, oscillator accuracy, antenna pattern and far-field applicability. Preserve averaging assumptions and compare suitable measurements.</p>
<p><b>Related tools:</b> One-way Doppler shift; Far-field power density.</p>
<p><b>Sources:</b> <a href="https://imagine.gsfc.nasa.gov/features/yba/M31_velocity/spectrum/doppler_more.html">NASA Doppler (2020)</a>; <a href="https://physics.nist.gov/cuu/pdf/RevModPhys.97.025002.pdf">NIST 2022 CODATA, Table XXXIII (2025)</a>; <a href="https://archive.cdc.gov/www_cdc_gov/niosh/mining/content/emergencymanagementandresponse/commtracking/advcommtrackingtutorialb.html">NIOSH tutorial B, sections B.3.2–B.3.3</a>. Reference version: 1; checked 2026-12-21.</p>'''),
    ('Networking propagation delay versus serialization', '''<h2>Networking propagation delay versus serialization</h2>
<p>Propagation is the travel time of a signal along a path. Serialization is the time required to put a chosen number of bits onto a link. Increasing link rate shortens serialization; it does not change a cable's physical propagation speed.</p>
<pre>sender -> cable transit -> receiver
bits enter over a finite interval</pre>
<h3>Worked example</h3>
<p>Use an operator-entered 100 m path with velocity factor 0.67 of vacuum light speed, c = 299792458 m/s. Speed is 0.67 × c; divide length by speed for transit time.</p>
<table border="1" cellpadding="6"><tr><th>Calculated quantity</th><th>Example</th></tr>
<tr><td>One-way propagation</td><td>0.4979 µs</td></tr><tr><td>Propagation-only two-way</td><td>0.9957 µs</td></tr><tr><td>Delay per metre</td><td>4.9786 ns/m</td></tr></table>
<p>A chosen 1500-byte block takes 12 µs to serialize at 1 Gbit/s. This example counts only those bytes; Ethernet headers, preamble and interframe gap require their own wire-time accounting.</p>
<h3>Assumptions and limitations</h3>
<p>The path has uniform speed. Real cables have frequency-dependent delay and pair-to-pair delay skew. The two-way value excludes receiver turnaround, processing, switching and queueing, so it is not a predicted ping RTT or a cable certification.</p>
<h3>Next steps</h3>
<p>Obtain the actual cable's velocity factor, retain length uncertainty and compare a cable tester's delay measurement. Document each latency component before combining estimates.</p>
<p><b>Related tools:</b> Cable propagation delay; Packet serialization delay; One-way latency budget.</p>
<p><b>Sources:</b> <a href="https://de.flukenetworks.com/knowledge-base/dtx-cableanalyzer/propagation-delay">Fluke Networks, Network Cable Propagation Delay (2014)</a>; <a href="https://physics.nist.gov/cuu/Constants/Value/c.html">NIST speed of light, 2022 CODATA</a>. Reference version: 1; checked 2026-12-21.</p>'''),
    ('Fiber receiver windows and optical attenuators', '''<h2>Fiber receiver windows and optical attenuators</h2>
<p>A receiver has both a weak-signal sensitivity and a maximum permitted input. A short optical path can overload it. Plan an attenuator against both extremes using compatible wavelength, rate and module specifications. These bounds describe estimated power, not measured link performance.</p>
<table border="1" cellpadding="6"><tr><th>Synthetic input</th><th>Bounds</th></tr>
<tr><td>Transmitter power</td><td>−6 to +2 dBm</td></tr><tr><td>Path loss</td><td>2 to 6 dB</td></tr><tr><td>Receiver window</td><td>−20 dBm sensitivity; −3 dBm maximum</td></tr></table>
<pre>TX -> path -> attenuator -> RX
weakest and strongest both matter</pre>
<h3>Worked example</h3>
<p>Weakest receive power is −6 − 6 = −12 dBm; strongest is +2 − 2 = 0 dBm. To avoid overload, attenuation must be at least 3 dB. Keeping 3 dB reserve above sensitivity allows at most 5 dB. The feasible interval is 3–5 dB. Raising reserve to 6 dB lowers the maximum to 2 dB: the interval becomes infeasible.</p>
<h3>Assumptions and limitations</h3>
<p>Component bounds are ordered and cover operating conditions. Include attenuator tolerance: its smallest loss must meet the minimum and its largest loss must meet the maximum. Dispersion, reflections and contaminated connectors need separate evaluation.</p>
<h3>Next steps</h3>
<p>Verify module compatibility and receiver limits, inspect and clean connectors, measure both directions and test errors. Save specifications, wavelength and reserve assumptions before selecting hardware.</p>
<p><b>Related tools:</b> Optical attenuator window; Fiber optical power budget.</p>
<p><b>Sources:</b> <a href="https://www.cisco.com/c/en/us/products/collateral/interfaces-modules/cwdm-transceiver-modules/product_data_sheet09186a00801a557c.pdf">Cisco CWDM SFP Solution data sheet (2022), Table 2 and short-link attenuator note</a>. Reference version: 1; checked 2026-12-21.</p>'''),
)

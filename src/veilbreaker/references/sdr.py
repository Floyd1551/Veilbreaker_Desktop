"""Software-defined receivers: settings, spectrum displays and troubleshooting.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'SDR'

ARTICLES = (
    Article('sdr-basics-sample-rate-gain-and-overload', 'SDR basics: sample rate, gain and overload', GROUP, '2026-12-21', '''<h2>SDR basics: sample rate, gain and overload</h2>
<p><b>Reviewed 2026-12-21.</b> Receive-only concepts you need before you trust any SDR trace.</p>
<h3>Sample rate and bandwidth</h3>
<p>An SDR digitises complex (I/Q) samples. At a complex <b>sample rate</b> of <i>f</i>s, the instantaneous span you can observe is at most <i>f</i>s, centred on the tuned frequency. The usable span is somewhat smaller because filters roll off at the edges. Wider spans are built by retuning in steps and stitching the results together; <code>hackrf_sweep</code> works this way. Frequency resolution is the bin width. Narrower bins resolve finer detail, take longer to capture and lower the noise per bin.</p>
<h3>Gain stages</h3>
<table border="1" cellpadding="6"><tr><th>Stage on HackRF</th><th>Range Veilbreaker accepts</th><th>Use</th></tr>
<tr><td>RF amplifier</td><td>On or off; off for Veilbreaker presets</td><td>Extra front-end gain. It makes overload more likely near strong signals.</td></tr>
<tr><td><b>LNA</b> gain</td><td>0–40 dB in 8 dB steps (default 16)</td><td>Earlier stage. Raise it first for weak signals, within overload limits.</td></tr>
<tr><td><b>VGA</b> (baseband) gain</td><td>0–62 dB in 2 dB steps (default 20)</td><td>Later stage. Use it for fine adjustment.</td></tr></table>
<p>Too little gain buries weak signals under the receiver's own noise. Too much gain causes <b>overload</b>. An 8-bit converter, as on HackRF One, has limited dynamic range, so a strong nearby signal can compress the receiver. Signs of overload are a raised floor, spurious peaks that are not on air (mixing products and images) and signals that flatten instead of growing. <b>Test:</b> lower the gain one step. Real signals and the floor shift together by about the gain change. Spurs that vanish, or levels that change disproportionately, indicate overload. If overload persists at low gain, add external attenuation or move away from the strong source.</p>
<h3>DC spike</h3>
<p>Direct-conversion receivers, including HackRF, can show a narrow <b>DC</b> offset spike exactly at the tuned centre frequency. It is an artefact of the receiver, not a signal. If a spike moves when you retune by a small amount, so that it stays at the centre, it is the DC offset.</p>
<h3>In Veilbreaker</h3>
<p>Veilbreaker sweeps through one of three receive-only tools: <code>hackrf_sweep</code> for a HackRF, <code>soapy_power</code> for a SoapySDR device such as a USRP B210, and <code>rtl_power</code> for an RTL-SDR. You choose bin width and gain. Veilbreaker sets a sample rate only for <code>soapy_power</code> (default 2 MHz). A HackRF has separate LNA and VGA gains; SoapySDR and RTL-SDR take one overall gain. Presets in <a href="veilbreaker://configuration/RF%20receiver">Configuration › RF receiver</a> keep the RF amplifier and antenna port power off. A before/after comparison is refused unless the receiver, its serial or device string, range, bin width, sweep count and gain settings all match (for a HackRF, also the amplifier and antenna power). Keep antenna port power off unless the connected equipment is designed for it. See <a href="veilbreaker://reference/reading-a-spectrum-display">Reading a spectrum display</a> and <a href="veilbreaker://reference/rf-thermal-noise-and-receiver-noise-figure">RF thermal noise</a>. Use the <a href="veilbreaker://tool/noise">noise</a> and <a href="veilbreaker://tool/receiver_sensitivity">receiver sensitivity</a> calculators for estimates.</p>
<p><b>Limitations:</b> Levels are relative, uncalibrated dB, not dBm. Gain and bin width change the displayed level, so compare only captures taken with identical settings. These checks suggest overload; they do not prove it.</p>
<p><b>Sources:</b> <a href="https://hackrf.readthedocs.io/en/latest/hackrf_one.html">Great Scott Gadgets, HackRF One documentation</a>; <a href="https://hackrf.readthedocs.io/en/latest/faq.html">Great Scott Gadgets, HackRF FAQ (DC offset, maximum input)</a>.</p>''',
            related_tools=('noise', 'receiver_sensitivity'),
            keywords=('SDR', 'sample rate', 'bandwidth', 'gain', 'LNA', 'VGA', 'overload', 'DC spike', 'DC offset', 'bin width', 'IQ')),
    Article('hackrf-one-receive-use', 'HackRF One receive use', GROUP, '2026-12-21', '''<h2>HackRF One receive use</h2>
<p><b>Reviewed 2026-12-21.</b> <b>Veilbreaker uses the HackRF for receive only.</b> It has no transmit path or transmit command, and Veilbreaker never transmits.</p>
<table border="1" cellpadding="6"><tr><th>HackRF One characteristic</th><th>Published value</th></tr>
<tr><td>Operating frequency</td><td>1 MHz to 6 GHz</td></tr>
<tr><td>Sample rate</td><td>Up to 20 Msps (20 million samples per second)</td></tr>
<tr><td>Sample format</td><td>8-bit quadrature (8-bit I and 8-bit Q)</td></tr>
<tr><td>Duplex</td><td>Half-duplex hardware. Veilbreaker uses receive only.</td></tr>
<tr><td>Maximum RF input</td><td><b>−5 dBm</b> (recheck before operational use). Exceeding it can cause permanent damage.</td></tr></table>
<p>Values are from the Great Scott Gadgets HackRF documentation. Other HackRF models differ, so check that model's own documentation. Near strong emitters, use an external attenuator rather than relying on low gain settings: a software or operator error can switch the RF amplifier on.</p>
<h3>What Veilbreaker runs</h3>
<p>Discovery runs <code>hackrf_info</code>, which records serial, board ID, firmware and host-tool version. Captures run <code>hackrf_sweep</code>. Veilbreaker saves the raw CSV, the command, the settings and the tool log with each capture.</p>
<h3>Settings Veilbreaker exposes</h3>
<table border="1" cellpadding="6"><tr><th>Where</th><th>Setting</th><th>Values</th></tr>
<tr><td><a href="veilbreaker://configuration/Spectrum%20receivers">Configuration › Spectrum receivers</a></td><td>Receiver; Host tools folder; HackRF serial; Device</td><td>Choose HackRF, SoapySDR or RTL-SDR. Leave the folder blank to discover installed tools. Leave the serial and device blank to use the first available receiver.</td></tr>
<tr><td><a href="veilbreaker://configuration/RF%20receiver">Configuration › RF receiver</a></td><td>Receive band; Sweep count; Requested bin width; LNA gain; VGA gain</td><td>2.4 GHz (2400–2500 MHz), Sub-1 GHz (600–1000 MHz) or 5 GHz (5150–5850 MHz). 1–20 sweeps (default 3). 100, 250, 500 or 1000 kHz bins (default 1000). LNA 0–40 dB in 8 dB steps (default 16). VGA 0–62 dB in 2 dB steps (default 20). The RF amplifier and antenna power stay off.</td></tr>
<tr><td>Settings › Advanced configuration (JSON)</td><td>Ranges and power settings for diagnostic sweeps</td><td>Default ranges are 600–1000, 1700–2700, 3300–4200 and 5150–5850 MHz, with 1 MHz bins, 1 sweep and the amplifier and antenna power off. Ranges must be whole MHz within 1–6000; bin width must be 2445 Hz–5 MHz.</td></tr></table>
<p>Use <b>Discover receivers</b> and <b>Capture selected preset</b> in Configuration › RF receiver, or select <b>SDR sweep</b> in Investigate. CLI: <code>veilbreaker sdr info</code> and <code>veilbreaker sdr sweep --range LABEL:MIN:MAX --bin-width HZ --sweeps N</code>. View results in <a href="veilbreaker://result/Spectrum">Spectrum</a> and <a href="veilbreaker://result/SDR%20report">SDR report</a>.</p>
<p><b>Limitations:</b> HackRF levels in Veilbreaker are relative dB, not calibrated dBm. A sweep cannot identify a protocol or transmitter, and it does not prove interference. Physical qualification so far covers bounded 2400–2500 MHz captures on one device. Some host-tool versions report board or firmware names as unknown; Veilbreaker records this as a note.</p>
<p><b>Sources:</b> <a href="https://hackrf.readthedocs.io/en/latest/hackrf_one.html">Great Scott Gadgets, HackRF One documentation</a>; <a href="https://hackrf.readthedocs.io/en/latest/faq.html">Great Scott Gadgets, HackRF FAQ (maximum RX input)</a>; <a href="https://github.com/greatscottgadgets/hackrf">HackRF host software (hackrf_info, hackrf_sweep)</a>.</p>''',
            related_tools=('receiver_sensitivity', 'noise', 'power_dbm'),
            keywords=('HackRF', 'HackRF One', 'SDR', 'hackrf_sweep', 'hackrf_info', 'receive-only', 'maximum input', 'LNA', 'VGA', 'preset', 'bin width')),
    Article('reading-a-spectrum-display', 'Reading a spectrum display', GROUP, '2026-12-21', '''<h2>Reading a spectrum display</h2>
<p><b>Reviewed 2026-12-21.</b> How to read Veilbreaker's <a href="veilbreaker://result/Spectrum">Spectrum</a> plot and <a href="veilbreaker://result/SDR%20report">SDR report</a>.</p>
<p>The horizontal axis is frequency in MHz. The vertical axis is <b>relative power in dB, uncalibrated</b>. It is not dBm. Changing gain, bin width, antenna or cable shifts every value.</p>
<h3>The two traces</h3>
<table border="1" cellpadding="6"><tr><th>Trace</th><th>What it is</th><th>Read it as</th></tr>
<tr><td>Cyan: <b>median</b></td><td>The median of all saved readings for each frequency bin across the repeated sweeps</td><td>What is usually present. Persistent signals and the floor.</td></tr>
<tr><td>Amber dashed: <b>maximum</b></td><td>The highest reading for each bin</td><td>What appeared at least once. Bursts and intermittent signals.</td></tr></table>
<p>A large gap between maximum and median suggests intermittent activity. With a single sweep the two traces usually coincide. Hover to read frequency, median and maximum; use the wheel or <b>+</b>/<b>−</b> to zoom and drag to pan. <b>Show band reference</b> overlays expected uses from the band table. These are reference context, not detected services.</p>
<h3>Noise floor and peaks</h3>
<p>The <b>noise floor</b> is the level where no signal is present. It is set by receiver noise, gain and bin width. Noise per bin rises by 10 log10 of the bin-width ratio. A narrowband signal does not, so it stands higher above the floor in narrower bins. The SDR report estimates the floor as the median of the lowest 20% of bin medians. It reports the share of bins more than 10 dB above that floor and lists the strongest bins, ranked by maximum. Adjacent strong bins may be a single signal. Run metrics also include the median, 10th and 90th percentiles, the peak, the peak's excess over the median, the share of bins at least 6 dB above the median, and spectral flatness. A strong wideband signal can bias the floor estimate upwards.</p>
<h3>Comparing captures</h3>
<p><b>Compare saved capture…</b> overlays the earlier median (purple dashed) on the new one and reports the change in relative dB. Veilbreaker refuses the comparison unless the receiver serial, range, bin grid and receiver settings match. Change only one thing, such as placement, between captures.</p>
<h3>Check first</h3>
<ul><li>Is there a narrow spike at a tuned centre? It may be the receiver's DC offset (see <a href="veilbreaker://reference/sdr-basics-sample-rate-gain-and-overload">SDR basics</a>).</li>
<li>Does a peak survive one step less gain? If not, suspect overload.</li>
<li>Is the frequency coverage complete? The SDR report shows coverage and partial captures.</li></ul>
<p><b>Limitations:</b> A sweep samples energy per bin. It does not demodulate, identify a protocol or carrier, measure time occupancy, or prove harmful interference. Use calibrated instruments for compliance measurements. Correlate peaks with service symptoms and repeat at another position.</p>
<p><b>Sources:</b> Keysight Application Note 150, <i>Spectrum Analysis Basics</i> (resolution bandwidth and displayed noise); <a href="https://hackrf.readthedocs.io/en/latest/faq.html">Great Scott Gadgets, HackRF FAQ</a>.</p>''',
            related_tools=('noise', 'power_dbm'),
            keywords=('spectrum', 'median', 'maximum', 'noise floor', 'peak', 'bin width', 'occupancy', 'relative dB', 'compare', 'band reference')),
    Article('troubleshooting-sdr-not-found', 'Troubleshooting: SDR not found', GROUP, '2026-12-26', '''<h2>SDR not found</h2>
<p><b>Reviewed 2026-12-26.</b> A guide for when Veilbreaker cannot find, open or sweep a spectrum receiver: a HackRF, a SoapySDR device such as a USRP B210, or an RTL-SDR.</p>
<h3>Symptom</h3>
<p><b>Discover receivers</b> reports no device. Readiness shows the receiver's tool as Missing (<code>hackrf_info</code> or <code>hackrf_sweep</code>; <code>soapy_power</code>; <code>rtl_test</code> or <code>rtl_power</code>). Collection notes report "No HackRF boards found", "soapy_power --detect found no SoapySDR devices", "rtl_test found no RTL-SDR devices", a permissions error, a timeout, or a sweep that "Couldn't transfer any data".</p>
<h3>Checks</h3>
<ol>
<li>Check that the receiver chosen in Configuration › Spectrum receivers is the one plugged in, and that its tools are installed. Readiness must show them as Available: <code>hackrf_info</code> and <code>hackrf_sweep</code> for a HackRF, <code>soapy_power</code> for SoapySDR, <code>rtl_test</code> and <code>rtl_power</code> for an RTL-SDR.</li>
<li>Close any other program that may be holding the receiver, such as another SDR application, a running capture or a private cellular network that uses the same radio.</li>
<li>Reseat the USB cable. Try a known data-capable cable and a direct port rather than an unpowered hub.</li>
<li>Confirm that the operating system sees the device: <code>lsusb</code> on Linux, Device Manager on Windows.</li>
<li>Linux: check USB permissions. Install the device's udev rule (for example 53-hackrf.rules from the HackRF host software, or the rules that come with rtl-sdr or UHD), reload the rules and replug the device.</li>
<li>Windows: check the driver. A HackRF or RTL-SDR must be bound to a libusb-accessible driver such as WinUSB; Zadig can install WinUSB for a selected device. A USRP uses the USB driver that comes with UHD.</li>
<li>Clear <b>HackRF serial</b> or <b>Device</b> in Configuration › Spectrum receivers if it names a different device.</li>
<li>Run the discovery tool outside Veilbreaker to separate an app problem from a device problem: <code>hackrf_info</code>, <code>soapy_power --detect</code> or <code>rtl_test -t</code>.</li>
</ol>
<h3>What it means</h3>
<table border="1" cellpadding="6"><tr><th>Result</th><th>Indicates</th></tr>
<tr><td>Tools Missing</td><td>The tools are not installed, or not in the Host tools folder, PATH or the common Radioconda locations.</td></tr>
<tr><td>"No HackRF boards found", or "found no SoapySDR devices" or "found no RTL-SDR devices"</td><td>USB was enumerated and no receiver answered. The cause is cable, port, driver, or a device that is not powered.</td></tr>
<tr><td>Board found, but open or read failed (access denied or busy)</td><td>Permissions (udev or driver) or another program holding the board. Board details Veilbreaker could not read stay unknown.</td></tr>
<tr><td><code>hackrf_info</code> timed out</td><td>Presence is unknown, not absent. Replug the device and retry.</td></tr>
<tr><td>Sweep stalled ("Couldn't transfer any data")</td><td>A USB transfer problem. Try another port or cable. A sweep that times out has its partial capture discarded.</td></tr>
<tr><td>Works outside Veilbreaker only</td><td>Check Host tools folder and Receiver serial.</td></tr></table>
<p>When using Zadig, select only the receiver's entry. Replacing the driver of the wrong device can stop that device from working.</p>
<h3>In Veilbreaker</h3>
<ul>
<li>In Investigate, select <b>SDR sweep</b>, then in <a href="veilbreaker://configuration/Readiness">Configuration › Readiness</a> press <b>Check selected diagnostic prerequisites</b>. It checks for the tools without opening the device.</li>
<li><b>Check readiness</b> (CLI <code>veilbreaker doctor</code>) also runs the receiver's discovery tool, for example <code>hackrf_info</code>, which reports "HackRF detected". On Windows it adds a USB driver note.</li>
<li><a href="veilbreaker://configuration/Spectrum%20receivers">Configuration › Spectrum receivers</a>: receiver, Host tools folder, HackRF serial or Device, then <b>Save connection settings</b>. The environment variable <code>VEILBREAKER_HACKRF_DIR</code> also sets the tools folder.</li>
<li>Configuration › RF receiver › <b>Discover receivers</b>; CLI <code>veilbreaker sdr info</code>.</li>
<li>Investigate › <a href="veilbreaker://result/Collection%20notes">Collection notes</a> shows the tool's error lines. Use <b>Retry after reconnect</b> after replugging.</li>
</ul>
<h3>Escalate</h3>
<p>If the HackRF is not seen on several computers, cables and ports, escalate to the <b>equipment vendor</b> (Great Scott Gadgets or the reseller). If drivers or USB access are locked down, escalate to the computer's owner or IT. Follow your organisation's escalation process. Attach the saved evidence ZIP if a run exists, the readiness snapshot, the <code>veilbreaker doctor</code> and <code>hackrf_info</code> output, the OS version, and the steps already tried.</p>
<p><b>Limitations:</b> Veilbreaker does not install drivers, udev rules or firmware, and never changes firmware. Readiness results are snapshots. Physical failure handling (unplug, busy device) is still being qualified.</p>
<p><b>Sources:</b> <a href="https://github.com/greatscottgadgets/hackrf">HackRF host software and udev rule (Great Scott Gadgets)</a>; <a href="https://hackrf.readthedocs.io/en/latest/faq.html">Great Scott Gadgets, HackRF FAQ</a>; <a href="https://zadig.akeo.ie/">Zadig</a>; <a href="https://github.com/pbatard/libwdi/wiki/Zadig">Zadig documentation (libwdi)</a>.</p>''',
            related_tools=(),
            keywords=('HackRF', 'SDR', 'not found', 'No HackRF boards found', 'hackrf_info', 'udev', 'Zadig', 'WinUSB', 'driver', 'USB', 'permissions', 'troubleshooting')),
    Article('spectrum-traces-markers-and-occupancy', 'Spectrum traces, markers and occupancy', GROUP, '2026-12-22', '''<h2>Spectrum traces, markers and occupancy</h2>
<p><b>Reviewed 2026-12-22.</b> How to read the trace options, markers and occupancy strip in Investigate › Spectrum for a saved capture with several sweeps.</p>
<h3>In one line</h3>
<p>Max hold shows the loudest moment, min hold the quietest, the median a typical sweep and the average the mean power. A big gap between max hold and the others means something came and went.</p>
<h3>The traces</h3>
<ul><li><b>Median</b> (cyan): the middle level in each frequency bin across the sweeps. Short bursts barely move it.</li>
<li><b>Max hold</b> (amber dashed): the highest level seen in each bin. Intermittent and bursty signals show up here first.</li>
<li><b>Min hold</b> (blue dotted): the lowest level seen. It approximates the receiver's quiet floor at these settings where nothing is always present.</li>
<li><b>Average (power)</b> (green): levels are converted to linear power, averaged and converted back to dB. Averaging dB values directly would understate signals that are only present part of the time, so a power average sits above the median when a signal is intermittent.</li></ul>
<p>With a single sweep all four traces are the same. Capture more sweeps (Configuration › RF receiver) to see variation.</p>
<h3>Markers</h3>
<p>Press <b>P</b> or <b>Next peak</b> to mark the strongest unmarked peak, <b>M</b> to mark the bin under the cursor and <b>Delete</b> to clear. Up to four markers are kept. With two or more, the readout shows the difference M2 − M1 in frequency and level. Marker levels are the saved median for that bin.</p>
<h3>Occupancy</h3>
<p>Occupancy is the share of sweeps in which a bin was at or above the threshold. The default threshold is the capture's median level plus 6 dB; adjust it to suit the band. The gold strip along the bottom of the plot darkens as occupancy rises, and the summary counts bins that were above the threshold in at least half the sweeps.</p>
<p>Occupancy says where energy was present. It is not proof of interference, does not identify a transmitter, and depends on receiver gain, antenna, bin width and sweep timing.</p>
<p><b>Limitations:</b> Levels are relative dB from an uncalibrated receiver; they are not dBm and cannot be compared across different gain, antenna or bin settings. A sweep visits each frequency only briefly, so short transmissions can be missed between sweeps. Occupancy here is a per-bin sweep count, not the time-based duty cycle defined for regulatory monitoring.</p>
<p><b>Sources:</b> <a href="https://hackrf.readthedocs.io/en/latest/hackrf_tools.html">HackRF tools documentation (hackrf_sweep)</a>; <a href="https://www.itu.int/rec/R-REC-SM.1880">ITU-R SM.1880, Spectrum occupancy measurement and evaluation</a>; <a href="https://www.keysight.com/us/en/assets/7018-06714/application-notes/5952-0292.pdf">Keysight Application Note 150, Spectrum Analysis Basics</a>.</p>''',
            related_tools=(),
            keywords=('max hold', 'min hold', 'occupancy', 'marker', 'peak', 'power average', 'waterfall')),
)

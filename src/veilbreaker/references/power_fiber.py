"""Power and fiber: PoE budgets, batteries and optical links.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'Power and fiber'

ARTICLES = (
    Article('poe-power-source-and-powered-device', 'PoE power: source and powered device', GROUP, '2026-12-23', '''<h2>PoE power: source and powered device</h2>
<p><b>Reviewed 2026-12-23.</b> Why a powered device receives less than the switch port supplies, and how to check a switch's power budget.</p>
<p>A power sourcing equipment (PSE) rating is not identical to the power available to a powered device (PD). The figures below are maximum standard type capabilities, not an assertion that every port or switch supports them.</p>
<table border="1" cellpadding="6"><tr><th>PoE type</th><th>Maximum PSE output</th><th>Maximum PD power</th><th>Pairs</th></tr><tr><td>Type 1 / 802.3af</td><td>15.4 W</td><td>12.95 W</td><td>2</td></tr><tr><td>Type 2 / 802.3at</td><td>30 W</td><td>25.5 W</td><td>2</td></tr><tr><td>Type 3 / 802.3bt</td><td>60 W</td><td>51 W</td><td>4</td></tr><tr><td>Type 4 / 802.3bt</td><td>90 W</td><td>71 W</td><td>4</td></tr></table>
<h3>Power classes</h3>
<table border="1" cellpadding="6"><tr><th>Class</th><th>PSE output</th><th>PD power</th><th>Type</th></tr>
<tr><td>Class 0 (default)</td><td>15.4 W</td><td>12.95 W</td><td>1</td></tr>
<tr><td>Class 1</td><td>4.0 W</td><td>3.84 W</td><td>1</td></tr>
<tr><td>Class 2</td><td>7.0 W</td><td>6.49 W</td><td>1</td></tr>
<tr><td>Class 3</td><td>15.4 W</td><td>12.95 W</td><td>1</td></tr>
<tr><td>Class 4</td><td>30 W</td><td>25.5 W</td><td>2</td></tr>
<tr><td>Class 5</td><td>45 W</td><td>40 W</td><td>3</td></tr>
<tr><td>Class 6</td><td>60 W</td><td>51 W</td><td>3</td></tr>
<tr><td>Class 7</td><td>75 W</td><td>62 W</td><td>4</td></tr>
<tr><td>Class 8</td><td>90 W</td><td>71.3 W (often quoted as 71 W)</td><td>4</td></tr></table>
<h3>Where the difference goes</h3>
<p>The gap between PSE output and PD power is the allowance for heating in a 100 m channel. Type 1 assumes 350 mA through 20 Ω of loop resistance: 0.35² × 20 = 2.45 W, which is 15.4 − 12.95. Type 2 assumes 600 mA through 12.5 Ω: 0.6² × 12.5 = 4.5 W, which is 30 − 25.5. Shorter or heavier cable loses less, but the switch still budgets by class unless it allocates by measured draw.</p>
<h3>Budget example</h3>
<p>A switch with a 370 W PoE budget that allocates by class can power twelve Class 4 access points (12 × 30 W = 360 W) with 10 W to spare; a thirteenth is refused even if the others draw less. A switch that allocates by measured draw may accept it and then shed a port when radios or heaters load up. Read the switch's own PoE status for the method it uses, and plan with the <a href="veilbreaker://tool/poe_budget">PoE budget</a> tool.</p>
<h3>Field checks</h3>
<ul><li>Port reports power denied, or the device boot-loops: budget exhausted or class negotiation failing.</li>
<li>Device restarts under load: marginal budget, long or damaged cable, or a bad patch.</li>
<li>Passive injectors (fixed 24 V or 48 V) do not negotiate. Connecting one to equipment that expects IEEE negotiation, or the reverse, can damage it: verify before connecting.</li></ul>
<p><b>Limitations:</b> Actual allocation depends on negotiation, equipment capabilities, the shared switch budget, cable condition and channel loss. Check device power needs and vendor specifications. Passive or proprietary powering may not follow IEEE negotiation; verify compatibility before connecting. Veilbreaker does not measure PoE.</p>
<p><b>Sources:</b> <a href="https://www.cisco.com/c/en/us/products/collateral/networking/industrial-switches/poe-ind-data-control-single-cable-so.html">Cisco, PoE for Industrial Automation, Tables 1–2</a>; reference checked 2026-10-30. Class values follow IEEE Std 802.3bt-2018.</p>''',
            related_tools=('poe_budget',), keywords=('PSE', 'PD', '802.3at', '802.3bt')),
    Article('fiber-optics-loss-and-power-budget', 'Fiber optics loss and power budget', GROUP, '2026-12-23', '''<h2>Fiber optics loss and power budget</h2>
<p><b>Reviewed 2026-12-23.</b> Adding up a link's allowable loss, comparing it with what was measured, and checking the transceivers have margin.</p>
<p>Estimate optical path loss at the operating wavelength by adding fiber attenuation, mated connector pair loss, splice loss and any other optical components. Compare worst-case transmitter output minus path loss with the receiver sensitivity and maximum input limits; retain margin.</p>
<table border="1" cellpadding="6"><tr><th>Path element</th><th>Planning input</th><th>Field check</th></tr><tr><td>Fiber</td><td>Length × attenuation per distance at the wavelength</td><td>Use cable specification and test at the applicable wavelength.</td></tr><tr><td>Connector</td><td>Loss per mated pair</td><td>Inspect and clean; count connections along the full link.</td></tr><tr><td>Splice</td><td>Loss per splice</td><td>Use actual splice specifications and test results.</td></tr><tr><td>Transceiver</td><td>Worst-case transmit power, sensitivity and maximum input</td><td>Use the actual module and link specifications.</td></tr></table>
<h3>Planning allowances</h3>
<p>TIA-568-C.3 gives these maximum allowances. Later editions tightened some of them, so use the edition your contract names; real components are usually better.</p>
<table border="1" cellpadding="6"><tr><th>Element</th><th>Maximum allowance</th></tr>
<tr><td>Multimode fiber, 850 nm</td><td>3.5 dB/km</td></tr>
<tr><td>Multimode fiber, 1300 nm</td><td>1.5 dB/km</td></tr>
<tr><td>Single-mode fiber, inside plant (1310 and 1550 nm)</td><td>1.0 dB/km</td></tr>
<tr><td>Single-mode fiber, outside plant (1310 and 1550 nm)</td><td>0.5 dB/km</td></tr>
<tr><td>Mated connector pair</td><td>0.75 dB</td></tr>
<tr><td>Splice</td><td>0.3 dB</td></tr></table>
<h3>Worked examples</h3>
<p>Single-mode outside plant, 2 km at 1310 nm, a connector pair at each patch panel and two splices: 2 × 0.5 + 2 × 0.75 + 2 × 0.3 = <b>3.1 dB</b> allowable. A measured 1.4 dB passes. A measured 4.0 dB fails and usually points to a dirty connector or a tight bend before the fiber itself.</p>
<p>Multimode, 300 m at 850 nm with two connector pairs: 0.3 × 3.5 + 2 × 0.75 = <b>2.55 dB</b>.</p>
<p>Power budget is the minimum transmitter output minus the receiver sensitivity. For a hypothetical module with −8.2 dBm minimum output and −14.4 dBm sensitivity, the budget is 6.2 dB, leaving 3.1 dB of margin over the first example. Also check the receiver's maximum input: a long-reach optic on a short link can overload the receiver and need an attenuator. Calculate with the <a href="veilbreaker://tool/fiber_budget">fiber budget</a> tool.</p>
<h3>Wavelength matters</h3>
<p>Bend loss rises sharply at longer wavelengths. A single-mode link that passes at 1310 nm but shows extra loss at 1550 nm suggests a tight bend (macrobend) rather than a connector fault.</p>
<p><b>Limitations:</b> A calculated loss budget is not measured loss or proof of performance. Bend loss, contamination, mismatched launch conditions, measurement uncertainty and receiver overload can affect results. Do not apply one generic attenuation value to every fiber or wavelength. Follow the appropriate link standard and manufacturer instructions. Veilbreaker does not measure optical power.</p>
<p><b>Sources:</b> <a href="https://www.flukenetworks.com/knowledge-base/simplifiber-pro/loss-budget-calculation-simplifiber-pro">Fluke Networks, Fiber Optic Link Loss Budget Calculation (2014-03-03)</a>; reference checked 2026-10-30. Allowances follow ANSI/TIA-568-C.3.</p>''',
            related_tools=('fiber_budget',), keywords=('splice', 'connector loss', 'optical')),
    Article('fiber-connectors-and-inspection', 'Fiber connectors and inspection', GROUP, '2026-12-21', '''<h2>Fiber connectors and inspection</h2>
<p><b>Reviewed 2026-12-21.</b> Recognizing connectors, avoiding the costly mistakes, and inspecting before connecting.</p>
<p><b>Safety:</b> never look into a fiber end, connector or transceiver port. Communication wavelengths are infrared and invisible, so a dark-looking fiber may be live. Inspect with a video probe that shows the image on a screen. Collect bare-fiber offcuts in a marked container; they are sharp and hard to see.</p>
<table border="1" cellpadding="6"><tr><th>Connector</th><th>Ferrule</th><th>Recognize by</th></tr>
<tr><td>LC</td><td>1.25 mm</td><td>Small latching connector, often duplex; common on SFP transceivers.</td></tr>
<tr><td>SC</td><td>2.5 mm</td><td>Square push-pull body.</td></tr>
<tr><td>ST</td><td>2.5 mm</td><td>Round bayonet twist-lock.</td></tr>
<tr><td>FC</td><td>2.5 mm</td><td>Threaded metal coupling.</td></tr></table>
<h3>APC and UPC polish</h3>
<p><b>UPC</b> (ultra physical contact) end faces are polished domed and perpendicular. <b>APC</b> (angled physical contact) end faces are polished at 8° to reduce back-reflection. By convention APC connector bodies are <b>green</b> and singlemode UPC bodies are <b>blue</b>; multimode connectors are often beige or aqua. Colour is a convention, not a guarantee: confirm with labels, documentation or inspection.</p>
<p><b>Never mate APC with UPC.</b> The angled and flat faces do not touch properly, which causes high loss and reflection and can damage the end faces.</p>
<h3>Wavelength windows</h3>
<table border="1" cellpadding="6"><tr><th>Fiber</th><th>Common wavelengths</th></tr>
<tr><td>Multimode</td><td>850 nm and 1300 nm</td></tr>
<tr><td>Singlemode</td><td>1310 nm and 1550 nm</td></tr></table>
<p>Loss depends on wavelength. Use values at the operating wavelength in the <a href="veilbreaker://tool/fiber_budget">Fiber optical power budget</a> tool, and never mix multimode and singlemode in one link.</p>
<h3>Inspect, clean, inspect, connect</h3>
<ol><li>Inspect both sides: the patch cord and the bulkhead or transceiver port.</li>
<li>If contaminated, clean with a purpose-made fiber cleaner, then inspect again.</li>
<li>Connect only when the end face passes. IEC 61300-3-35 defines inspection zones and pass/fail criteria.</li>
<li>Replace dust caps immediately; a cap does not guarantee a clean end face.</li></ol>
<p>One dirty connector can contaminate every port it is mated with. Received optical power can be read from a power meter or from the transceiver's digital diagnostics (SFF-8472 on SFP), where supported. Compare it with the module's specified receive range rather than with a generic threshold.</p>
<p><b>Limitations:</b> Colour codes, ferrule sizes and polish types vary between manufacturers and older installations. A clean end face does not prove the rest of the link is good; bends, splices and damaged fiber also cause loss. Follow the manufacturer's cleaning instructions and your site safety rules (recheck before operational use). See <a href="veilbreaker://reference/fiber-optics-loss-and-power-budget">Fiber optics loss and power budget</a>.</p>
<p><b>Sources:</b> <a href="https://www.thefoa.org/tech/connID.htm">Fiber Optic Association, connector identifier</a>; <a href="https://www.thefoa.org/tech/safety.htm">Fiber Optic Association, fiber optic safety</a>; <a href="https://www.flukenetworks.com/knowledge-base/simplifiber-pro/loss-budget-calculation-simplifiber-pro">Fluke Networks, fiber link loss budget</a>.</p>''',
            related_tools=('fiber_budget',),
            keywords=('fiber', 'fibre', 'connector', 'LC', 'SC', 'APC', 'UPC', 'inspection', 'cleaning', 'singlemode', 'multimode', '1310', '1550', '850', 'safety')),
    Article('field-power-batteries-and-runtime', 'Field power: batteries and runtime', GROUP, '2026-12-21', '''<h2>Field power: batteries and runtime</h2>
<p><b>Reviewed 2026-12-21.</b> Converting battery ratings to energy and estimating runtime. All runtimes here are calculated estimates.</p>
<h3>Energy, not amp-hours</h3>
<p>Compare batteries by energy: <b>Wh = Ah × V</b>, using the battery's nominal voltage. A 100 Ah battery at 12.8 V stores about 1280 Wh nominal; 100 Ah at 25.6 V is twice the energy. Amp-hours alone are not comparable across voltages.</p>
<table border="1" cellpadding="6"><tr><th>Chemistry</th><th>Nominal cell voltage</th><th>Typical pack</th></tr>
<tr><td>LiFePO4 (lithium iron phosphate)</td><td>3.2 V</td><td>4 cells in series ≈ 12.8 V</td></tr>
<tr><td>Lithium-ion (NMC/NCA)</td><td>3.6–3.7 V</td><td>Power banks, laptop packs</td></tr>
<tr><td>Lead-acid</td><td>2 V</td><td>6 cells in series = 12 V</td></tr></table>
<p>Power-bank mAh ratings are often stated at the internal cell voltage, so a 5 V or 12 V output delivers fewer mAh than the label suggests. Convert to Wh before comparing (recheck before operational use against the datasheet).</p>
<h3>Runtime estimate</h3>
<p>Runtime (h) = nominal Wh × (1 − reserve) × conversion efficiency ÷ load (W). Example: 1280 Wh, 20% retained reserve, 85% efficiency, 60 W load → 1280 × 0.8 × 0.85 ÷ 60 ≈ 14.5 h. Use the <a href="veilbreaker://tool/battery_runtime">Portable battery / UPS runtime</a> tool; enter nominal energy and apply reserve and efficiency only once.</p>
<ul><li><b>Load:</b> measure the actual draw with an inline meter where possible; nameplate maximums and typical draws differ. Include everything on the battery: laptop, router, modem, terminal, PoE switch.</li>
<li><b>Conversion:</b> every DC-to-AC inverter or DC-DC stage loses energy, and an inverter draws idle power even with no load. Powering DC equipment directly from DC usually wastes less.</li>
<li><b>Discharge rate:</b> lead-acid capacity is commonly rated at a long (often 20-hour) discharge; heavier loads deliver fewer usable amp-hours.</li>
<li><b>Temperature and age:</b> cold reduces available capacity, and capacity fades with age and cycles. Many LiFePO4 manufacturers do not allow charging below 0 °C; check the datasheet.</li>
<li><b>PoE:</b> a PoE switch's input power exceeds the sum delivered to devices. Check the source budget with the <a href="veilbreaker://tool/poe_budget">PoE source power budget</a> tool and see <a href="veilbreaker://reference/poe-power-source-and-powered-device">PoE power: source and powered device</a>.</li></ul>
<h3>Safety</h3>
<p>Fuse the positive lead close to the battery and size wiring for the current. Charge lead-acid batteries only with ventilation; they can release hydrogen while charging. Use a charger designed for the battery chemistry. Follow the manufacturer's instructions and transport rules.</p>
<p><b>Limitations:</b> Estimates assume a constant load and nominal capacity. Actual runtime depends on battery age, temperature, state of charge, battery-management cut-offs, load peaks and real conversion efficiency. Verify with a timed test on the actual equipment before relying on a runtime.</p>
<p><b>Sources:</b> <a href="https://www.se.com/us/en/faqs/FA158934/">Schneider Electric, UPS battery runtime FAQ</a>; <a href="https://batteryuniversity.com/article/bu-205-types-of-lithium-ion">Battery University (Cadex), BU-205 Types of lithium-ion</a>.</p>''',
            related_tools=('battery_runtime', 'poe_budget'),
            keywords=('battery', 'runtime', 'Wh', 'Ah', 'LiFePO4', 'lithium', 'lead-acid', 'UPS', 'inverter', 'power bank', 'PoE', 'efficiency')),
)

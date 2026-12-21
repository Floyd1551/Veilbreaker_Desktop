"""Power and fiber: PoE budgets, batteries and optical links.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'Power and fiber'

ARTICLES = (
    Article('poe-power-source-and-powered-device', 'PoE power: source and powered device', GROUP, '2026-10-30', '''<h2>PoE power: source and powered device</h2>
<p>A power sourcing equipment (PSE) rating is not identical to the power available to a powered device (PD). The figures below are maximum standard type capabilities, not an assertion that every port or switch supports them.</p>
<table border="1" cellpadding="6"><tr><th>PoE type</th><th>Maximum PSE output</th><th>Maximum PD power</th><th>Pairs</th></tr><tr><td>Type 1 / 802.3af</td><td>15.4 W</td><td>12.95 W</td><td>2</td></tr><tr><td>Type 2 / 802.3at</td><td>30 W</td><td>25.5 W</td><td>2</td></tr><tr><td>Type 3 / 802.3bt</td><td>60 W</td><td>51 W</td><td>4</td></tr><tr><td>Type 4 / 802.3bt</td><td>90 W</td><td>71 W</td><td>4</td></tr></table>
<p><b>Limitations:</b> Actual allocation depends on negotiation, equipment capabilities, the shared switch budget, cable condition and channel loss. Check device power needs and vendor specifications. Passive or proprietary powering may not follow IEEE negotiation; verify compatibility before connecting.</p>
<p>Source: <a href="https://www.cisco.com/c/en/us/products/collateral/networking/industrial-switches/poe-ind-data-control-single-cable-so.html">Cisco, PoE for Industrial Automation, Tables 1–2</a>; reference checked 2026-10-30.</p>''',
            related_tools=('poe_budget',), keywords=('PSE', 'PD', '802.3at', '802.3bt')),
    Article('fiber-optics-loss-and-power-budget', 'Fiber optics loss and power budget', GROUP, '2026-10-30', '''<h2>Fiber optics loss and power budget</h2>
<p>Estimate optical path loss at the operating wavelength by adding fiber attenuation, mated connector pair loss, splice loss and any other optical components. Compare worst-case transmitter output minus path loss with the receiver sensitivity and maximum input limits; retain margin.</p>
<table border="1" cellpadding="6"><tr><th>Path element</th><th>Planning input</th><th>Field check</th></tr><tr><td>Fiber</td><td>Length × attenuation per distance at the wavelength</td><td>Use cable specification and test at the applicable wavelength.</td></tr><tr><td>Connector</td><td>Loss per mated pair</td><td>Inspect and clean; count connections along the full link.</td></tr><tr><td>Splice</td><td>Loss per splice</td><td>Use actual splice specifications and test results.</td></tr><tr><td>Transceiver</td><td>Worst-case transmit power, sensitivity and maximum input</td><td>Use the actual module and link specifications.</td></tr></table>
<p><b>Limitations:</b> A calculated loss budget is not measured loss or proof of performance. Bend loss, contamination, mismatched launch conditions, measurement uncertainty and receiver overload can affect results. Do not apply one generic attenuation value to every fiber or wavelength. Follow the appropriate link standard and manufacturer instructions.</p>
<p>Source: <a href="https://www.flukenetworks.com/knowledge-base/simplifiber-pro/loss-budget-calculation-simplifiber-pro">Fluke Networks, Fiber Optic Link Loss Budget Calculation (2014-03-03)</a>; reference checked 2026-10-30.</p>''',
            related_tools=('fiber_budget',), keywords=('splice', 'connector loss', 'optical')),
)

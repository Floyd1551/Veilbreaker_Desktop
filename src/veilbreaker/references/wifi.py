"""Wi-Fi: channels, standards, surveys and troubleshooting.

Original offline field notes. Links give optional primary-source background.
"""
from .article import Article

GROUP = 'Wi-Fi'

ARTICLES = (
    Article('survey-coverage-ap-identity-and-das', 'Survey coverage, AP identity and DAS', GROUP, '2026-10-30', '''<h2>What a coverage map can claim</h2>
<p>A measurement map can show signal strength without knowing an AP identity. It then describes the connection observed at each point, which may change transmitter while you walk.</p>
<p>For transmitter-specific coverage, retain a stable Wi-Fi BSSID or full cellular identity. An SSID is a network name, and a PCI alone is not a globally unique cell identifier. A DAS can use a shared cell identity across multiple remote antennas; that does not reveal which remote served the phone.</p>
<p><b>Measured points</b> show actual observations. A smoothed heat map estimates between them. Keep floors, visits, metrics, bands and incompatible acquisition settings separate. A missing sample must not appear as weak signal.</p>
<p>Manually placed points are operator observations, not GPS fixes. Floor-plan coordinates have no geographic meaning without explicit registration.</p>
<p>Reference: <a href="https://developer.android.com/reference/android/net/wifi/WifiInfo">Android Wi-Fi connection information</a>.</p>''',
            related_tools=('wifi_channels',), keywords=('heat map', 'BSSID', 'coverage map')),
)

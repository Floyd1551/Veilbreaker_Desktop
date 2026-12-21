"""In-app links used by field library articles.

``veilbreaker://<kind>/<target>`` opens a tool, an article, a workspace, an
Investigate result section or a Configuration section. Targets are
percent-encoded (``veilbreaker://result/SDR%20report``). Web links are
``external``; anything else is rejected.
"""
import re
from urllib.parse import unquote, urlsplit

SCHEME = 'veilbreaker'
KINDS = ('tool', 'reference', 'workspace', 'result', 'configuration')
_LINK = re.compile(r'href="(veilbreaker://[^"]+)"')


def parse_link(url):
    """Return ``(kind, target)`` for a library link; raise ``ValueError`` otherwise."""
    parts = urlsplit(str(url))
    if parts.scheme in ('http', 'https') and parts.netloc:
        return 'external', str(url)
    if parts.scheme != SCHEME or parts.netloc not in KINDS:
        raise ValueError(f'Not a Veilbreaker link: {url}')
    target = unquote(parts.path.lstrip('/'))
    if not target:
        raise ValueError(f'Link has no target: {url}')
    return parts.netloc, target


def internal_links(body):
    """Every ``veilbreaker://`` link in an article body, in order."""
    return _LINK.findall(body)

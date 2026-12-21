"""Offline field library: grouped articles, troubleshooting guides and in-app links.

Each group lives in its own module. ``ARTICLES`` lists every article in group
order; ``toolbox_reference.REFERENCES`` is a derived ``(title, body)`` view.
"""
import html
import re

from . import cellular, field, networking, power_fiber, rf, satellite_gnss, sdr, wifi
from .article import Article

GROUPS = ('RF fundamentals', 'Cellular', 'Wi-Fi', 'Satellite and GNSS', 'SDR', 'Networking',
          'Power and fiber', 'Field procedures')
GROUP_CATEGORY = {'RF fundamentals': 'RF', 'Cellular': 'Cellular', 'Wi-Fi': 'Wi-Fi',
                  'Satellite and GNSS': 'Satellite & GNSS', 'SDR': 'SDR', 'Networking': 'Networking',
                  'Power and fiber': 'Fiber & Power', 'Field procedures': 'Field procedures'}
_MODULES = (rf, cellular, wifi, satellite_gnss, sdr, networking, power_fiber, field)

ARTICLES = tuple(article for module in _MODULES for article in module.ARTICLES)


def by_slug(slug):
    for article in ARTICLES:
        if article.slug == slug:
            return article
    raise KeyError(slug)


def plain_text(article):
    """Article text without markup, for searching."""
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', article.body))).strip()


__all__ = ('Article', 'ARTICLES', 'GROUPS', 'GROUP_CATEGORY', 'by_slug', 'plain_text', 'search')


def search(query, articles=None):
    """Articles whose title, keywords or text (not markup) contain every word of ``query``."""
    words = query.casefold().split()
    found = []
    for article in ARTICLES if articles is None else articles:
        text = ' '.join((article.title, *article.keywords, plain_text(article))).casefold()
        if all(word in text for word in words):
            found.append(article)
    return tuple(found)

"""Compatibility view of the offline field library as ``(title, body)`` pairs.

The articles themselves live in the ``references`` package, one module per group.
"""
from .references import ARTICLES

REFERENCES = tuple((article.title, article.body) for article in ARTICLES)

"""One field library article."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Article:
    slug: str
    title: str
    group: str
    reviewed: str
    body: str
    related_tools: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()

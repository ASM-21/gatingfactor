"""Keyword matching against a filing's title and, if retrieved, its text."""

from __future__ import annotations

import re

from .config import TrackerConfig
from .models import Filing


def _phrase_re(term: str, case_sensitive: bool) -> re.Pattern[str]:
    flags = 0 if case_sensitive else re.IGNORECASE
    words = [re.escape(w) for w in term.split()]
    return re.compile(r"\b" + r"\s+".join(words) + r"\b", flags)


def matched_terms(filing: Filing, cfg: TrackerConfig) -> list[str]:
    """Terms that occur in the filing, in config order, without duplicates."""
    haystack = filing.title + "\n" + (filing.text or "")
    hits: list[str] = []
    for term in cfg.all_terms():
        if _phrase_re(term, case_sensitive=False).search(haystack):
            hits.append(term)
    for acro in cfg.acronyms:
        if _phrase_re(acro, case_sensitive=True).search(haystack):
            hits.append(acro)
    if filing.docket_number in cfg.docket_numbers:
        hits.append(f"docket {filing.docket_number}")
    return hits

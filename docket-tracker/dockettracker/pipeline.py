"""Pull, match, summarize, store."""

from __future__ import annotations

from .config import TrackerConfig
from .match import matched_terms
from .sources import Source
from .store import Store
from .summarize import summarize


def run(source: Source, store: Store, cfg: TrackerConfig) -> dict:
    seen = matched = added = 0
    for filing in source.filings():
        seen += 1
        terms = matched_terms(filing, cfg)
        if not terms:
            continue
        matched += 1
        if store.add(filing, terms, summarize(filing, terms), source.name):
            added += 1
    return {"seen": seen, "matched": matched, "added": added}

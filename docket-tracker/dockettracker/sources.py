"""Where filings come from.

``FixtureSource`` reads a JSON list of filings. The committed fixture is
synthetic and labeled as such; it exercises every code path.

``PaPucSource`` is deliberately not a scraper. The Pennsylvania PUC site was
unreachable from the environment this was built in, so its page structure
could not be inspected, and a parser written against a guessed structure would
silently return wrong or empty results. It raises until someone with access
writes ``parse`` against the real pages and adds a recorded-response test.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Iterable, Protocol

from .fetch import PoliteFetcher
from .models import Filing


class Source(Protocol):
    name: str

    def filings(self) -> Iterable[Filing]: ...


class FixtureSource:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.name = f"fixture:{self.path.name}"

    def filings(self) -> Iterable[Filing]:
        payload = json.loads(self.path.read_text())
        for row in payload["filings"]:
            yield Filing(
                docket_number=row["docket_number"],
                filing_date=date.fromisoformat(row["filing_date"]),
                title=row["title"],
                filer=row.get("filer", ""),
                document_url=row.get("document_url", ""),
                text=row.get("text"),
            )


class PaPucSource:
    """Pennsylvania PUC document search. Not validated; see module docstring."""

    name = "pa-puc"
    BLOCKER = (
        "PA PUC adapter not validated: puc.pa.gov was unreachable from the build "
        "environment, so the page structure was never inspected. Write parse() "
        "against the live site and add a recorded-response test before use."
    )

    def __init__(self, fetcher: PoliteFetcher):
        self.fetcher = fetcher

    def filings(self) -> Iterable[Filing]:
        raise NotImplementedError(self.BLOCKER)

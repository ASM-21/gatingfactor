"""One filing in a docket."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Filing:
    docket_number: str
    filing_date: date
    title: str
    filer: str = ""
    document_url: str = ""
    # Body text of the filed document, when the source could retrieve it.
    # None means "not retrieved", which is different from an empty document.
    text: str | None = None

    @property
    def key(self) -> tuple[str, str, str]:
        """Dedup key: docket number plus filing date, plus the title.

        The plan called for docket number plus filing date. That alone would
        collapse two different documents filed in one docket on one day (a
        petition and its certificate of service, say) into one row, so the
        title is part of the key.
        """
        return (self.docket_number.strip(), self.filing_date.isoformat(), self.title.strip())

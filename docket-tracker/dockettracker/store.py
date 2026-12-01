"""SQLite store. Repeated runs only add filings not already seen."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

from .models import Filing

SCHEMA = """
CREATE TABLE IF NOT EXISTS filings (
    docket_number TEXT NOT NULL,
    filing_date   TEXT NOT NULL,
    title         TEXT NOT NULL,
    filer         TEXT,
    document_url  TEXT,
    matched_terms TEXT,
    summary       TEXT,
    source        TEXT NOT NULL,
    first_seen    TEXT NOT NULL,
    PRIMARY KEY (docket_number, filing_date, title)
);
"""


class Store:
    def __init__(self, path: str | Path = ":memory:"):
        self.conn = sqlite3.connect(str(path))
        self.conn.executescript(SCHEMA)

    def add(self, filing: Filing, terms: list[str], summary: str, source: str,
            now: datetime | None = None) -> bool:
        """Insert if new. Returns True only when a row was added."""
        now = now or datetime.now(timezone.utc)
        d, f, t = filing.key
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO filings VALUES (?,?,?,?,?,?,?,?,?)",
            (d, f, t, filing.filer, filing.document_url, "; ".join(terms), summary,
             source, now.isoformat()),
        )
        self.conn.commit()
        return cur.rowcount == 1

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM filings").fetchone()[0]

    def between(self, start: date, end: date) -> list[sqlite3.Row]:
        """Filings whose filing date is in [start, end]."""
        self.conn.row_factory = sqlite3.Row
        rows = self.conn.execute(
            "SELECT * FROM filings WHERE filing_date BETWEEN ? AND ? "
            "ORDER BY filing_date, docket_number",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
        self.conn.row_factory = None
        return rows

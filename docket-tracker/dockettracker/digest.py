"""Weekly digest as Markdown."""

from __future__ import annotations

from datetime import date, timedelta

from .store import Store

DISCLAIMER = (
    "For personal awareness only. Not for filing deadlines or legal reliance: "
    "check the docket itself before acting on anything listed here."
)


def week_window(today: date) -> tuple[date, date]:
    """The seven days ending yesterday."""
    end = today - timedelta(days=1)
    return end - timedelta(days=6), end


def render(store: Store, start: date, end: date, source_note: str = "") -> str:
    rows = store.between(start, end)
    lines = [f"# Docket digest, {start.isoformat()} to {end.isoformat()}", "", f"> {DISCLAIMER}", ""]
    if source_note:
        lines += [f"> {source_note}", ""]
    if not rows:
        lines.append("No new filings matched a tracked term this week.")
        return "\n".join(lines) + "\n"
    lines.append(f"{len(rows)} filing(s) matched.")
    lines.append("")
    for r in rows:
        lines.append(f"## {r['docket_number']}: {r['title']}")
        lines.append("")
        lines.append(f"- Filed: {r['filing_date']}" + (f" by {r['filer']}" if r["filer"] else ""))
        lines.append(f"- Matched: {r['matched_terms']}")
        if r["document_url"]:
            lines.append(f"- Document: {r['document_url']}")
        lines.append(f"- Summary: {r['summary']}")
        lines.append("")
    return "\n".join(lines)

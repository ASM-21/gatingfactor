"""Extractive summaries only.

The rule from the plan: the summary layer must not fabricate. So it never
writes a sentence of its own. If the document text was retrieved, the summary
is up to ``max_sentences`` sentences quoted verbatim from it, chosen because
they contain a matched term. If the text was not retrieved, the summary says
so. A title is never expanded into a guess at what the filing says.
"""

from __future__ import annotations

import re

from .models import Filing

UNAVAILABLE = "Summary unavailable: the document text was not retrieved. Title and metadata only."
NO_MATCHING_SENTENCE = "Summary unavailable: no sentence in the retrieved text contains a tracked term."

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")


def sentences(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", text).strip()
    return [s for s in _SENTENCE.split(flat) if s]


def summarize(filing: Filing, terms: list[str], max_sentences: int = 2) -> str:
    if filing.text is None:
        return UNAVAILABLE
    chosen = []
    for s in sentences(filing.text):
        if any(re.search(r"\b" + re.escape(t) + r"\b", s, re.IGNORECASE) for t in terms
               if not t.startswith("docket ")):
            chosen.append(s)
        if len(chosen) == max_sentences:
            break
    if not chosen:
        return NO_MATCHING_SENTENCE
    return " ".join(f"“{s}”" for s in chosen)

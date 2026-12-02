"""Tests for docket-tracker.

The rules from the plan, each made into a test: dedup across runs, obey
robots.txt, rate limit, and never fabricate a summary.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "docket-tracker"))

from dockettracker import digest, pipeline  # noqa: E402
from dockettracker.config import TrackerConfig  # noqa: E402
from dockettracker.fetch import FetchRefused, PoliteFetcher, SourceUnavailable  # noqa: E402
from dockettracker.match import matched_terms  # noqa: E402
from dockettracker.models import Filing  # noqa: E402
from dockettracker.sources import FixtureSource, PaPucSource  # noqa: E402
from dockettracker.store import Store  # noqa: E402
from dockettracker.summarize import NO_MATCHING_SENTENCE, UNAVAILABLE, summarize  # noqa: E402

FIXTURE = REPO / "data" / "raw" / "docket-tracker" / "synthetic_filings.json"


def f(title="t", text=None, docket="SYN-1", d=date(2026, 1, 5)):
    return Filing(docket_number=docket, filing_date=d, title=title, text=text)


# --- fixture is labeled -----------------------------------------------------


def test_fixture_is_labeled_synthetic():
    raw = FIXTURE.read_text()
    assert "SYNTHETIC" in raw
    for filing in FixtureSource(FIXTURE).filings():
        assert filing.docket_number.startswith("SYN-")
        assert ".invalid/" in filing.document_url


# --- matching ---------------------------------------------------------------


def test_acronym_does_not_match_inside_words():
    cfg = TrackerConfig()
    assert "DER" not in matched_terms(f(text="The order considered under this docket."), cfg)
    assert "DER" in matched_terms(f(text="Customer DER adoption."), cfg)


def test_phrase_match_is_case_insensitive_and_spans_whitespace():
    cfg = TrackerConfig()
    assert "net metering" in matched_terms(f(title="NET\n  Metering petition"), cfg)


def test_company_is_unset_by_default_and_matches_when_set():
    assert TrackerConfig().company == ""
    cfg = TrackerConfig(company="Example Distribution Company")
    assert "Example Distribution Company" in matched_terms(
        f(title="Filing of Example Distribution Company"), cfg)


def test_watched_docket_always_matches():
    cfg = TrackerConfig(docket_numbers=["SYN-9"])
    assert matched_terms(f(title="Certificate of service", docket="SYN-9"), cfg) == ["docket SYN-9"]


# --- summaries never fabricate ----------------------------------------------


def test_no_text_means_no_summary():
    assert summarize(f(title="Tariff supplement", text=None), ["tariff"]) == UNAVAILABLE


def test_summary_is_verbatim_from_source():
    text = "Intro line. The interconnection screen changes. Unrelated closing."
    s = summarize(f(text=text), ["interconnection"])
    quoted = s.strip("“”")
    assert quoted in text


def test_no_matching_sentence_says_so():
    assert summarize(f(text="Nothing relevant here."), ["tariff"]) == NO_MATCHING_SENTENCE


def test_every_fixture_summary_is_verbatim_or_unavailable():
    cfg = TrackerConfig()
    for filing in FixtureSource(FIXTURE).filings():
        terms = matched_terms(filing, cfg)
        if not terms:
            continue
        s = summarize(filing, terms)
        if s in (UNAVAILABLE, NO_MATCHING_SENTENCE):
            continue
        flat = " ".join((filing.text or "").split())
        for part in s.split("” “"):
            assert part.strip("“”") in flat


# --- store dedups -----------------------------------------------------------


def test_rerun_adds_nothing():
    store, cfg = Store(), TrackerConfig()
    first = pipeline.run(FixtureSource(FIXTURE), store, cfg)
    second = pipeline.run(FixtureSource(FIXTURE), store, cfg)
    assert first["added"] == store.count() == 5
    assert second["added"] == 0


def test_same_day_different_documents_both_kept():
    store = Store()
    assert store.add(f(title="Petition"), ["x"], "s", "test")
    assert store.add(f(title="Certificate of service"), ["x"], "s", "test")
    assert not store.add(f(title="Petition"), ["x"], "s", "test")
    assert store.count() == 2


# --- polite fetching --------------------------------------------------------


class FakeSite:
    def __init__(self, robots: str):
        self.robots = robots
        self.calls: list[str] = []

    def get(self, url, ua):
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            if self.robots is None:
                raise SourceUnavailable("down")
            return self.robots
        return "page"


class FakeClock:
    def __init__(self):
        self.t = 0.0
        self.slept: list[float] = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s


def fetcher(site, clock, interval=10.0):
    return PoliteFetcher("ua", interval, get=site.get, clock=clock.now, sleep=clock.sleep)


def test_robots_disallow_is_obeyed():
    site, clock = FakeSite("User-agent: *\nDisallow: /search/\n"), FakeClock()
    fx = fetcher(site, clock)
    with pytest.raises(FetchRefused):
        fx.get("https://example.invalid/search/documents")
    assert "https://example.invalid/search/documents" not in site.calls


def test_unreadable_robots_means_no_fetch():
    site, clock = FakeSite(None), FakeClock()
    with pytest.raises(FetchRefused):
        fetcher(site, clock).get("https://example.invalid/page")
    assert site.calls == ["https://example.invalid/robots.txt"]


def test_requests_are_spaced():
    site, clock = FakeSite("User-agent: *\nAllow: /\n"), FakeClock()
    fx = fetcher(site, clock, interval=10.0)
    fx.get("https://example.invalid/a")
    fx.get("https://example.invalid/b")
    # robots.txt, then a, then b: each gap is padded to the interval.
    assert clock.slept == [pytest.approx(10.0), pytest.approx(10.0)]


def test_crawl_delay_lengthens_interval():
    site, clock = FakeSite("User-agent: *\nCrawl-delay: 30\n"), FakeClock()
    fx = fetcher(site, clock, interval=10.0)
    fx.get("https://example.invalid/a")
    assert fx.min_interval == 30.0


# --- unvalidated source refuses ---------------------------------------------


def test_pa_puc_adapter_refuses_until_validated():
    src = PaPucSource(fetcher(FakeSite("User-agent: *\nAllow: /\n"), FakeClock()))
    with pytest.raises(NotImplementedError, match="not validated"):
        list(src.filings())


# --- digest -----------------------------------------------------------------


def test_digest_carries_disclaimer_and_window():
    store, cfg = Store(), TrackerConfig()
    pipeline.run(FixtureSource(FIXTURE), store, cfg)
    start, end = digest.week_window(date(2026, 11, 23))
    md = digest.render(store, start, end)
    assert digest.DISCLAIMER in md
    assert "SYN-2026-0006" not in md  # filed before the window
    assert "SYN-2026-0001" in md


def test_empty_week_says_so():
    md = digest.render(Store(), date(2026, 1, 1), date(2026, 1, 7))
    assert "No new filings" in md

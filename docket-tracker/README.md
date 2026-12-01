# docket-tracker

**A polite, non-fabricating monitor for state utility commission filings,
with a weekly digest.** Built for the Pennsylvania PUC; runs today only on a
synthetic fixture.

> **Not validated against the real site.** puc.pa.gov was unreachable from
> the environment this was built in, so its page structure was never
> inspected. The Pennsylvania adapter (`PaPucSource`) raises rather than
> parse a guessed page, because a scraper written blind would fail silently.
> Everything else is built and tested against a synthetic fixture.

> For personal awareness only. Not for filing deadlines or legal reliance.

## What it does

1. Pulls filings from a source: docket number, filing date, title, filer,
   document link and, where retrieved, the document text.
2. Matches tracked terms: interconnection, tariff, net metering, distributed
   energy resource, hosting capacity, rulemaking, and the acronym DER. Phrases
   match case-insensitively across whitespace; acronyms match case-sensitively
   on word boundaries, so "DER" does not fire on "order". A watched docket
   number always matches.
3. Summarizes without fabricating. A summary is up to two sentences quoted
   verbatim from the retrieved text, chosen because they contain a tracked
   term. With no text it says the summary is unavailable. It never expands a
   title into a guess.
4. Stores to SQLite, keyed on docket number, filing date and title, so a
   rerun adds nothing it has already seen. Title is in the key because docket
   plus date alone would merge two documents filed in one docket on one day.
5. Writes a weekly Markdown digest for the seven days ending yesterday.

The company to watch is a config setting, empty by default, so nothing in
the repository is framed around one utility.

## Being a good citizen

`PoliteFetcher` reads `robots.txt` before the first request to a host and
refuses to fetch if it is disallowed or cannot be read. Requests to one host
are at least 10 seconds apart, longer if `robots.txt` sets a crawl delay.
Both rules are tested with a fake clock and a fake site.

## Synthetic fixture

`data/raw/docket-tracker/synthetic_filings.json` is invented. Docket numbers
carry a `SYN-` prefix, filers are placeholders, links point at `.invalid`,
and no text is copied from a real filing. It covers a duplicate row, two
documents in one docket on one day, a filing with no retrieved text, an
acronym trap, a matched filing whose text has no matching sentence, and a
filing outside the digest window. See
[the example digest](../outputs/docket-tracker/digest_example.md).

## To make it real

1. From a machine that can reach puc.pa.gov, read its `robots.txt` and the
   document search pages.
2. Implement `PaPucSource.filings()` with `PoliteFetcher`, save a few real
   responses as test fixtures, and add a recorded-response test.
3. If the PUC site proves impractical to read politely, use another state
   commission's docket system and say why here.

## Run

```bash
python run_tracker.py                 # demo on the synthetic fixture
python run_tracker.py --config my.json --db dockets.sqlite --today 2026-11-30
```

There are no findings in this track. It is a tool.

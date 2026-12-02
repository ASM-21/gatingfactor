"""Run the docket tracker and write a weekly digest.

    python run_tracker.py                        # synthetic fixture, demo
    python run_tracker.py --config my.json --today 2026-11-23

The only source that runs today is the synthetic fixture. The Pennsylvania PUC
adapter is not validated; see dockettracker/sources.py.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dockettracker import digest, pipeline  # noqa: E402
from dockettracker.config import TrackerConfig  # noqa: E402
from dockettracker.sources import FixtureSource  # noqa: E402
from dockettracker.store import Store  # noqa: E402
from shared import paths  # noqa: E402

TRACK = "docket-tracker"
FIXTURE = paths.raw(TRACK, "synthetic_filings.json")
FIXTURE_NOTE = "Demo run on a SYNTHETIC fixture. None of these filings exist."


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path)
    ap.add_argument("--today", type=date.fromisoformat, default=date(2026, 11, 23),
                    help="digest covers the seven days ending the day before")
    ap.add_argument("--db", default=":memory:")
    args = ap.parse_args()

    cfg = TrackerConfig.load(args.config)
    store = Store(args.db)
    stats = pipeline.run(FixtureSource(FIXTURE), store, cfg)
    rerun = pipeline.run(FixtureSource(FIXTURE), store, cfg)
    start, end = digest.week_window(args.today)
    md = digest.render(store, start, end, source_note=FIXTURE_NOTE)
    out = paths.output(TRACK, "digest_example.md")
    out.write_text(md)
    summary = {**stats, "added_on_rerun": rerun["added"], "stored": store.count(),
               "min_seconds_between_requests": cfg.min_seconds_between_requests,
               "digest_start": start.isoformat(), "digest_end": end.isoformat()}
    paths.output(TRACK, "run_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    print("   ", out.relative_to(paths.REPO_ROOT))


if __name__ == "__main__":
    main()

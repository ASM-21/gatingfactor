"""How forecastable is PJM's capacity price from its own history?

The RPM Base Residual Auction sets a capacity price per delivery year. The
track asks the question a forecaster or a prediction market would face: given
every earlier auction, what would you have said about the next one, and how
often would your stated range have contained the answer?

The answer the code is built to expose is a negative one. Ten auctions are a
short series, and the rules changed between several of them, so any range
estimated from the history is estimated from a different market. No forward
forecast is published here for that reason.

Also measured: how often a zone clears above the system price because its
locational deliverability area (LDA) separated, and by how much.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

INTERVAL = 0.80
MIN_HISTORY_CHANGES = 3


def lda_separation(rpm: pd.DataFrame, rto: pd.Series) -> pd.DataFrame:
    """Per delivery year: how many zones cleared above the RTO price, and the
    largest zone-to-RTO ratio."""
    rows = []
    for y, g in rpm.groupby("dy_start_year"):
        r = float(rto.loc[y])
        above = g[g.bra_price > r + 1e-9]
        top = g.loc[g.bra_price.idxmax()]
        rows.append({
            "dy_start_year": y,
            "delivery_year": g.delivery_year.iloc[0],
            "rto_price": r,
            "zones": len(g),
            "zones_above_rto": len(above),
            "max_zone_price": float(top.bra_price),
            "max_lda": top.lda,
            "max_ratio_to_rto": float(top.bra_price / r),
        })
    return pd.DataFrame(rows)


def backtest(rto: pd.Series, interval: float = INTERVAL) -> pd.DataFrame:
    """Rolling-origin backtest of two history-only forecasts of the RTO price.

    For each target delivery year, using only earlier auctions:

    - persistence: next price equals last price
    - empirical range: last price times the ``interval`` central quantiles of
      every earlier year-over-year log change. Starts once at least
      ``MIN_HISTORY_CHANGES`` changes exist.
    """
    years = list(rto.index)
    p = rto.to_numpy(dtype=float)
    lo_q, hi_q = (1 - interval) / 2, 1 - (1 - interval) / 2
    rows = []
    for i in range(1, len(p)):
        changes = np.diff(np.log(p[:i]))
        row = {
            "target_year": years[i],
            "actual": p[i],
            "persistence": p[i - 1],
            "persistence_ratio": p[i] / p[i - 1],
            "abs_log_error": abs(np.log(p[i] / p[i - 1])),
            "history_changes": len(changes),
        }
        if len(changes) >= MIN_HISTORY_CHANGES:
            lo = p[i - 1] * np.exp(np.quantile(changes, lo_q))
            hi = p[i - 1] * np.exp(np.quantile(changes, hi_q))
            row.update(range_low=lo, range_high=hi,
                       inside=bool(lo <= p[i] <= hi))
        rows.append(row)
    return pd.DataFrame(rows)


def backtest_summary(bt: pd.DataFrame) -> dict:
    scored = bt.dropna(subset=["range_low"])
    worst = bt.loc[bt.abs_log_error.idxmax()]
    return {
        "targets": int(len(bt)),
        "scored_ranges": int(len(scored)),
        "ranges_containing_actual": int(scored.inside.sum()),
        "nominal_coverage": INTERVAL,
        "worst_target_year": int(worst.target_year),
        "worst_persistence_ratio": float(worst.persistence_ratio),
        "median_persistence_error_factor": float(np.exp(bt.abs_log_error.median())),
    }

"""Where PJM's day-ahead locational price signal lives.

A zone's LMP is the system energy price plus a congestion component and a
marginal loss component. The energy component is the same in every zone in a
given hour, so everything locational about the price is in the other two. The
questions here:

1. How much of the locational part is congestion rather than losses?
2. Is congestion spread across the year or concentrated in a few hours?
3. Does a zone's congestion in one year say much about the next?

All of it is measured day-ahead zonal data. Zonal prices are load-weighted
averages over many buses, so nodal congestion is larger and spikier than what
is measured here; zonal results are a floor on concentration, not a ceiling.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TOP_SHARE_HOURS = 0.05


def hours_for_share(x: np.ndarray, share: float = 0.5) -> float:
    """Fraction of hours that, taken largest first, hold ``share`` of sum |x|."""
    a = np.sort(np.abs(np.asarray(x, dtype=float)))[::-1]
    total = a.sum()
    if total == 0:
        return float("nan")
    k = int(np.searchsorted(np.cumsum(a), share * total) + 1)
    return k / len(a)


def top_hours_share(x: np.ndarray, frac: float = TOP_SHARE_HOURS) -> float:
    """Share of sum |x| that falls in the top ``frac`` of hours by |x|."""
    a = np.sort(np.abs(np.asarray(x, dtype=float)))[::-1]
    k = max(1, int(round(frac * len(a))))
    return float(a[:k].sum() / a.sum())


def zone_summary(lmp: pd.DataFrame) -> pd.DataFrame:
    """One row per zone over the full 2017-01 to 2021-11 record."""
    rows = []
    for zone, g in lmp.groupby("node"):
        c, l = g.congestion.to_numpy(), g.loss.to_numpy()
        abs_c, abs_l = np.abs(c).mean(), np.abs(l).mean()
        rows.append({
            "zone": zone,
            "hours": len(g),
            "mean_lmp": g.lmp.mean(),
            "mean_energy": g.energy.mean(),
            "mean_basis": g.basis.mean(),
            "mean_congestion": c.mean(),
            "mean_loss": l.mean(),
            "mean_abs_congestion": abs_c,
            "mean_abs_loss": abs_l,
            "congestion_share_of_basis": abs_c / (abs_c + abs_l),
            "hours_for_half_congestion": hours_for_share(c, 0.5),
            "top5pct_hours_congestion_share": top_hours_share(c),
        })
    return pd.DataFrame(rows).sort_values("zone").reset_index(drop=True)


def yearly_zone_congestion(lmp: pd.DataFrame) -> pd.DataFrame:
    """Mean congestion component by zone and calendar year (UTC).

    2021 covers January through November only.
    """
    return lmp.groupby(["year", "node"]).congestion.mean().unstack("node")


def rank_stability(yearly: pd.DataFrame) -> pd.DataFrame:
    """Spearman rank correlation of zone mean congestion, year t vs t+1."""
    years = list(yearly.index)
    rows = []
    for a, b in zip(years[:-1], years[1:]):
        rho = yearly.loc[a].rank().corr(yearly.loc[b].rank())
        flips = int((np.sign(yearly.loc[a]) != np.sign(yearly.loc[b])).sum())
        rows.append({"year": a, "next_year": b, "spearman_rho": rho,
                     "zones_changing_sign": flips, "zones": yearly.shape[1]})
    return pd.DataFrame(rows)


def location_spread(summary: pd.DataFrame) -> dict:
    """Highest minus lowest zone mean LMP, against the mean energy price."""
    hi = summary.loc[summary.mean_lmp.idxmax()]
    lo = summary.loc[summary.mean_lmp.idxmin()]
    energy = float(summary.mean_energy.iloc[0])
    return {
        "spread_per_mwh": float(hi.mean_lmp - lo.mean_lmp),
        "mean_energy_per_mwh": energy,
        "spread_share_of_energy": float((hi.mean_lmp - lo.mean_lmp) / energy),
    }

"""Regenerate every pjm-market-tools artifact.

    python run_analysis.py                      # from the committed extract
    python run_analysis.py --mirror PATH        # first rebuild the LMP extract
                                                # from a COVID-EMDA checkout
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pjmmkt import congestion as cg, ingest, rpm  # noqa: E402
from shared import io, paths, plotting  # noqa: E402

TRACK = ingest.TRACK
SUB_LMP = (
    "gatingfactor / pjm-market-tools. PJM Data Miner day-ahead hourly zonal LMP, "
    "Jan 2017 to Nov 2021, 20 load zones, via the COVID-EMDA mirror. Measured, day-ahead only."
)
SUB_RPM = (
    "gatingfactor / pjm-market-tools. PJM RPM Base Residual Auction clearing prices, "
    "DY 2018/19 to 2027/28, via the Switchbox transcription and PJM's 2027/28 announcement."
)


def fig_concentration(lmp: pd.DataFrame, summary: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(9, 6))
    for _, g in lmp.groupby("node"):
        a = np.sort(np.abs(g.congestion.to_numpy()))[::-1]
        y = np.cumsum(a) / a.sum()
        x = np.arange(1, len(a) + 1) / len(a)
        ax.plot(100 * x, 100 * y, color=plotting.COLOR_NEUTRAL, lw=0.8, alpha=0.6)
    ax.plot([0, 100], [0, 100], color="black", lw=1, ls="--", label="evenly spread")
    med = summary.hours_for_half_congestion.median()
    ax.axhline(50, color=plotting.PALETTE[1], lw=1)
    ax.axvline(100 * med, color=plotting.PALETTE[1], lw=1)
    ax.text(100 * med + 1, 46, f"median zone: half its congestion\nin {100 * med:.0f}% of hours",
            fontsize=9, va="top", color=plotting.PALETTE[1])
    ax.set_xlabel("Share of hours, largest |congestion| first (%)")
    ax.set_ylabel("Cumulative share of |congestion component| (%)")
    ax.set_title("Zonal congestion arrives in a small share of hours (one line per zone)")
    ax.legend(loc="lower right")
    return plotting.finish(fig, paths.output(TRACK, "congestion_concentration.png"), SUB_LMP)


def fig_components(summary: pd.DataFrame) -> Path:
    s = summary.sort_values("mean_basis")
    fig, ax = plt.subplots(figsize=(11, 6))
    x = np.arange(len(s))
    ax.bar(x - 0.2, s.mean_abs_congestion, 0.4, label="mean |congestion|", color=plotting.PALETTE[0])
    ax.bar(x + 0.2, s.mean_abs_loss, 0.4, label="mean |marginal loss|", color=plotting.PALETTE[1])
    ax.set_xticks(x)
    ax.set_xticklabels(s.zone, rotation=60, ha="right")
    ax.set_ylabel("$/MWh (day-ahead)")
    ax.set_title("The locational part of the zonal price is mostly congestion")
    ax.legend()
    return plotting.finish(fig, paths.output(TRACK, "basis_components.png"), SUB_LMP)


def fig_rpm(sep: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(len(sep))
    ax.plot(x, sep.rto_price, marker="o", color=plotting.PALETTE[0], label="RTO clearing price")
    ax.scatter(x, sep.max_zone_price, marker="^", color=plotting.COLOR_VIOLATION,
               label="highest-priced zone (constrained LDA)", zorder=3)
    ax.set_xticks(x)
    ax.set_xticklabels(sep.delivery_year, rotation=30)
    ax.set_ylabel("BRA clearing price ($/MW-day UCAP)")
    ax.set_title("Capacity prices: regime moves, and zones that clear above the system price")
    ax.legend()
    return plotting.finish(fig, paths.output(TRACK, "rpm_history.png"), SUB_RPM)


def fig_backtest(bt: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(10, 6))
    b = bt.dropna(subset=["range_low"])
    x = b.target_year.to_numpy()
    ax.vlines(x, b.range_low, b.range_high, color=plotting.COLOR_NEUTRAL, lw=6, alpha=0.5,
              label="80% range from earlier year-over-year changes")
    ax.plot(bt.target_year, bt.persistence, "s", color=plotting.PALETTE[1], label="persistence forecast")
    ax.plot(bt.target_year, bt.actual, "o", color=plotting.PALETTE[0], label="actual")
    ax.set_yscale("log")
    ax.set_xlabel("Delivery year start")
    ax.set_ylabel("RTO clearing price ($/MW-day, log scale)")
    ax.set_title("History-only forecasts of the capacity price, scored one auction at a time")
    ax.legend(loc="lower left")
    return plotting.finish(fig, paths.output(TRACK, "rpm_backtest.png"), SUB_RPM)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mirror", type=Path, help="COVID-EMDA checkout to rebuild the LMP extract from")
    args = ap.parse_args()

    if args.mirror:
        print("[ingest] rebuilding LMP extract from", args.mirror)
        ingest.write_lmp_extract(args.mirror)

    print("[congestion]")
    lmp = ingest.load_lmp()
    summary = cg.zone_summary(lmp)
    yearly = cg.yearly_zone_congestion(lmp)
    stability = cg.rank_stability(yearly)
    spread = cg.location_spread(summary)
    io.write_processed(summary, TRACK, "zone_summary")
    io.write_processed(yearly.reset_index(), TRACK, "yearly_zone_congestion")
    io.write_processed(stability, TRACK, "rank_stability")

    print("[rpm]")
    r = ingest.load_rpm()
    rto = ingest.rto_price_series(r)
    sep = rpm.lda_separation(r, rto)
    bt = rpm.backtest(rto)
    io.write_processed(sep, TRACK, "lda_separation")
    io.write_processed(bt, TRACK, "rpm_backtest")

    headline = {
        "lmp_hours": int(lmp.utc.nunique()),
        "lmp_zones": int(lmp.node.nunique()),
        "median_congestion_share_of_basis": float(summary.congestion_share_of_basis.median()),
        "min_congestion_share_of_basis": float(summary.congestion_share_of_basis.min()),
        "median_hours_for_half_congestion": float(summary.hours_for_half_congestion.median()),
        "median_top5pct_share": float(summary.top5pct_hours_congestion_share.median()),
        "rank_rho_min": float(stability.spearman_rho.min()),
        "rank_rho_max": float(stability.spearman_rho.max()),
        **{f"location_{k}": v for k, v in spread.items()},
        "rpm_delivery_years": int(len(sep)),
        "rpm_years_with_zone_above_rto": int((sep.zones_above_rto > 0).sum()),
        "rpm_max_zone_ratio": float(sep.max_ratio_to_rto.max()),
        **{f"backtest_{k}": v for k, v in rpm.backtest_summary(bt).items()},
    }
    paths.output(TRACK, "headline.json").write_text(json.dumps(headline, indent=2))
    for k, v in headline.items():
        print(f"    {k}: {v:.4f}" if isinstance(v, float) else f"    {k}: {v}")

    print("[figures]")
    for p in (fig_concentration(lmp, summary), fig_components(summary), fig_rpm(sep), fig_backtest(bt)):
        print("   ", p.relative_to(paths.REPO_ROOT))


if __name__ == "__main__":
    main()

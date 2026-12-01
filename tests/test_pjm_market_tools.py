"""Tests for pjm-market-tools.

The failure modes guarded here: a column-shifted raw export read as if its
headers were right, superseded price versions counted twice, a concentration
metric that is really a sorting bug, and a backtest that peeks at the year it
is forecasting.
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

warnings.filterwarnings("ignore")

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "pjm-market-tools"))

from pjmmkt import congestion as cg, ingest, rpm  # noqa: E402

HEADLINE = REPO / "outputs" / "pjm-market-tools" / "headline.json"


@pytest.fixture(scope="module")
def lmp():
    return ingest.load_lmp()


@pytest.fixture(scope="module")
def summary(lmp):
    return cg.zone_summary(lmp)


@pytest.fixture(scope="module")
def rpm_df():
    return ingest.load_rpm()


@pytest.fixture(scope="module")
def rto(rpm_df):
    return ingest.rto_price_series(rpm_df)


# --- LMP data integrity -----------------------------------------------------


def test_components_sum_to_lmp(lmp):
    """If the raw columns were read shifted, this identity would fail."""
    resid = lmp.lmp - (lmp.energy + lmp.congestion + lmp.loss)
    assert resid.abs().max() < 1e-6


def test_energy_component_is_system_wide(lmp):
    """The system energy price is one number per hour across all zones."""
    assert lmp.groupby("utc").energy.nunique().max() == 1


def test_complete_hourly_panel(lmp):
    assert lmp.node.nunique() == 20
    hours = pd.date_range("2017-01-01 05:00", "2021-12-01 04:00", freq="h", tz="UTC")
    assert lmp.utc.nunique() == len(hours) == 43080
    assert (lmp.groupby("node").size() == len(hours)).all()


def test_one_row_per_zone_hour(lmp):
    assert not lmp.duplicated(["utc", "node"]).any()


def test_aggregates_excluded(lmp):
    assert not set(lmp.node) & ingest.NON_ZONES


def test_prices_plausible(lmp):
    assert lmp.lmp.min() > -50
    assert lmp.lmp.max() < 1000
    assert 20 < lmp.energy.mean() < 40


# --- congestion metrics -----------------------------------------------------


def test_hours_for_share_known_cases():
    assert cg.hours_for_share(np.ones(100), 0.5) == pytest.approx(0.5)
    one_spike = np.zeros(100)
    one_spike[7] = 5.0
    assert cg.hours_for_share(one_spike, 0.5) == pytest.approx(0.01)


def test_hours_for_share_uses_magnitude():
    """Negative congestion is still congestion; the sign must not cancel."""
    x = np.array([10.0, -10.0, 0.0, 0.0])  # signed sum is zero
    assert cg.hours_for_share(x, 0.5) == pytest.approx(0.25)


def test_top_hours_share_uniform_is_frac():
    assert cg.top_hours_share(np.ones(1000), 0.05) == pytest.approx(0.05)


def test_congestion_dominates_basis_in_every_zone(summary):
    assert (summary.congestion_share_of_basis > 0.5).all()


def test_congestion_concentrated_in_every_zone(summary):
    """Evenly spread congestion would need half the hours for half the total."""
    assert (summary.hours_for_half_congestion < 0.2).all()


def test_rank_stability_shape(lmp):
    st = cg.rank_stability(cg.yearly_zone_congestion(lmp))
    assert list(st.year) == [2017, 2018, 2019, 2020]
    assert st.spearman_rho.between(-1, 1).all()


# --- RPM --------------------------------------------------------------------


def test_rpm_covers_ten_delivery_years_and_twenty_zones(rpm_df):
    assert sorted(rpm_df.dy_start_year.unique()) == list(range(2018, 2028))
    assert (rpm_df.groupby("dy_start_year").zone.nunique() == 20).all()


def test_rto_series_values(rto):
    """Spot-check against PJM's published RTO clearing prices."""
    assert rto.loc[2024] == pytest.approx(28.92)
    assert rto.loc[2025] == pytest.approx(269.92)
    assert rto.loc[2027] == pytest.approx(333.44)


def test_no_zone_clears_below_rto_except_documented(rpm_df, rto):
    """A constrained LDA can only clear at or above the system price, with
    the CP transition years as the documented exception."""
    m = rpm_df.merge(rto.rename("rto"), left_on="dy_start_year", right_index=True)
    below = m[m.bra_price < m.rto - 1e-9]
    assert below.empty, below[["delivery_year", "zone", "bra_price", "rto"]]


def test_backtest_does_not_peek(rto):
    """Changing the target year's price must not change that year's forecast."""
    bt = rpm.backtest(rto)
    bumped = rto.copy()
    bumped.loc[2025] = 1e6
    bt2 = rpm.backtest(bumped)
    row, row2 = bt[bt.target_year == 2025].iloc[0], bt2[bt2.target_year == 2025].iloc[0]
    assert row.persistence == row2.persistence
    assert row.range_low == row2.range_low and row.range_high == row2.range_high


def test_backtest_range_needs_history(rto):
    bt = rpm.backtest(rto)
    assert bt[bt.history_changes < rpm.MIN_HISTORY_CHANGES].range_low.isna().all()
    assert bt[bt.history_changes >= rpm.MIN_HISTORY_CHANGES].range_low.notna().all()


# --- headline pins ----------------------------------------------------------


def test_headlines_pinned():
    h = json.loads(HEADLINE.read_text())
    assert h["median_congestion_share_of_basis"] == pytest.approx(0.811, abs=0.002)
    assert h["median_hours_for_half_congestion"] == pytest.approx(0.105, abs=0.002)
    assert h["median_top5pct_share"] == pytest.approx(0.341, abs=0.002)
    assert h["rank_rho_min"] == pytest.approx(0.847, abs=0.002)
    assert h["rpm_years_with_zone_above_rto"] == 8
    assert h["rpm_max_zone_ratio"] == pytest.approx(3.33, abs=0.01)
    assert h["backtest_worst_persistence_ratio"] == pytest.approx(9.33, abs=0.01)
    assert h["backtest_ranges_containing_actual"] == 4
    assert h["backtest_scored_ranges"] == 6

"""Load the two public PJM datasets this track uses.

Both are measured market data, not models.

1. Day-ahead hourly zonal LMP with its energy, congestion and loss components,
   January 2017 through November 2021. These are PJM Data Miner
   ``da_hrl_lmps`` exports (``type = ZONE``) as redistributed, unmodified, in
   the MIT-licensed COVID-EMDA repository. PJM Data Miner itself was not
   reachable from the build environment. See NOTICE.

2. RPM Base Residual Auction clearing prices by zone, delivery years 2018/19
   through 2026/27, as transcribed from PJM's auction result workbooks in the
   MIT-licensed Switchbox rate-design-platform repository, plus the 2027/28
   result from PJM's own announcement. See NOTICE.

``extract_lmp_from_mirror`` rebuilds the committed LMP extract from a checkout
of the mirror. Everything downstream reads the committed extract, so the
analysis runs from a clean clone without the network.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from shared import paths  # noqa: E402

TRACK = "pjm-market-tools"

LMP_EXTRACT = "zonal_da_lmp_2017_2021.parquet"
RPM_TRANSCRIBED = "rpm_capacity_prices.csv"
RPM_LATEST = "rpm_bra_2027_28.csv"

# Mirror provenance, pinned so a rebuild is checkable.
EMDA_REPO = "https://github.com/tamu-engineering-research/COVID-EMDA"
EMDA_COMMIT = "f066e2d89d4581ec1cab224402d94ee35713915d"
EMDA_LMP_DIR = "data_source/pjm/lmp"
SWITCHBOX_REPO = "https://github.com/switchbox-data/rate-design-platform"
SWITCHBOX_COMMIT = "f724f44ce525d7eed43579cc7f1b5aff7b15e882"
SWITCHBOX_RPM_PATH = "data/pjm/capacity/rpm/rpm_capacity_prices.csv"

# Pricing nodes in the zonal feed that are not transmission zones: the RTO
# average, the Mid-Atlantic/APS aggregate, and OVEC, which has no retail load
# and is missing from the feed for about 40% of the period.
NON_ZONES = {"PJM-RTO", "MID-ATL/APS", "OVEC"}

# Raw Data Miner columns. In these exports the ``zone`` column is empty for
# zone-type rows, so the price columns sit where their headers say; the
# component identity below is checked rather than assumed.
_RAW_COLS = {
    "datetime_beginning_utc": "utc",
    "pnode_name": "node",
    "system_energy_price_da": "energy",
    "total_lmp_da": "lmp",
    "congestion_price_da": "congestion",
    "marginal_loss_price_da": "loss",
    "row_is_current": "row_is_current",
    "version_nbr": "version",
}


def extract_lmp_from_mirror(mirror_root: Path) -> pd.DataFrame:
    """Collapse the mirror's daily and range CSVs into one hourly table.

    Two cleaning rules, both checked:

    - PJM republishes a corrected price as a new ``version_nbr`` and marks the
      superseded row ``row_is_current = False``. Only current rows are kept.
    - Two of the mirror's range files overlap by one day. Overlapping rows must
      agree exactly; they are then dropped as duplicates.
    """
    lmp_dir = Path(mirror_root) / EMDA_LMP_DIR
    files = sorted(lmp_dir.glob("da_hrl_lmps_ZONE_*.csv"))
    if not files:
        raise FileNotFoundError(f"no da_hrl_lmps_ZONE_*.csv under {lmp_dir}")
    raw = pd.concat(
        [pd.read_csv(f, usecols=list(_RAW_COLS), dtype=str) for f in files],
        ignore_index=True,
    ).rename(columns=_RAW_COLS)
    raw = raw[raw.row_is_current.str.lower() == "true"].drop(columns=["row_is_current"])
    raw["utc"] = pd.to_datetime(raw.utc, format="%m/%d/%Y %I:%M:%S %p", utc=True)
    for c in ("energy", "lmp", "congestion", "loss"):
        raw[c] = raw[c].astype(float)
    raw["version"] = raw.version.astype(int)

    key = ["utc", "node"]
    dupes = raw[raw.duplicated(key, keep=False)]
    if len(dupes):
        spread = dupes.groupby(key)[["energy", "lmp", "congestion", "loss"]].agg(
            lambda s: s.max() - s.min()
        )
        if float(spread.to_numpy().max()) > 1e-9:
            raise ValueError("overlapping mirror files disagree on a current price")
    out = raw.drop_duplicates(key).sort_values(key).reset_index(drop=True)
    return out[["utc", "node", "energy", "lmp", "congestion", "loss", "version"]]


PRICE_COLS = ("energy", "lmp", "congestion", "loss")


def write_lmp_extract(mirror_root: Path) -> Path:
    """Store prices as integer micro-dollars per MWh.

    Data Miner publishes six decimal places, so this is lossless (checked
    before writing) and roughly halves the committed file.
    """
    df = extract_lmp_from_mirror(mirror_root)
    for c in PRICE_COLS:
        micro = np.round(df[c].to_numpy() * 1e6)
        if np.abs(df[c].to_numpy() * 1e6 - micro).max() > 1e-3:
            raise ValueError(f"{c} has more than six decimal places; integer storage would round")
        df[c] = micro.astype("int64")
    df["node"] = df.node.astype("category")
    dest = paths.raw(TRACK, LMP_EXTRACT)
    df.to_parquet(dest, index=False, compression="zstd", compression_level=19)
    return dest


def load_lmp() -> pd.DataFrame:
    """Hourly day-ahead LMP for the 20 load zones, with components.

    Adds ``basis`` = LMP minus the system energy price, which is exactly the
    congestion plus loss components (verified to the cent in tests).
    """
    src = paths.raw(TRACK, LMP_EXTRACT)
    if not src.exists():
        raise FileNotFoundError(
            f"{src} missing. Rebuild with: python run_analysis.py --mirror <COVID-EMDA checkout>"
        )
    df = pd.read_parquet(src)
    df["node"] = df.node.astype(str)
    df = df[~df.node.isin(NON_ZONES)].copy()
    for c in PRICE_COLS:
        df[c] = df[c].astype(float) / 1e6
    df["basis"] = df.lmp - df.energy
    df["year"] = df.utc.dt.year
    return df.reset_index(drop=True)


def load_rpm() -> pd.DataFrame:
    """BRA clearing price by delivery year and zone, 2018/19 through 2027/28.

    ``bra_price`` is the Resource Clearing Price of the zone's LDA in the Base
    Residual Auction, $/MW-day UCAP. Final zonal prices, which move with the
    incremental auctions, are kept for 2018/19 to 2026/27 only.
    """
    frames = [pd.read_csv(paths.raw(TRACK, f), comment="#") for f in (RPM_TRANSCRIBED, RPM_LATEST)]
    df = pd.concat(frames, ignore_index=True).rename(columns={
        "bra_price_per_mw_day": "bra_price",
        "final_zonal_capacity_price_per_mw_day": "final_zonal_price",
    })
    df["dy_start_year"] = df.delivery_year.str.slice(0, 4).astype(int)
    return df[["delivery_year", "dy_start_year", "zone", "lda", "bra_price",
               "final_zonal_price"]].sort_values(["dy_start_year", "zone"]).reset_index(drop=True)


def rto_price_series(rpm: pd.DataFrame) -> pd.Series:
    """The unconstrained (RTO) BRA clearing price per delivery year.

    Taken from zones whose LDA is RTO; every such zone carries the same price
    within a year, which is asserted.
    """
    r = rpm[rpm.lda == "RTO"].groupby("dy_start_year").bra_price
    if (r.nunique() != 1).any():
        raise ValueError("RTO-priced zones disagree within a delivery year")
    return r.first().astype(float)


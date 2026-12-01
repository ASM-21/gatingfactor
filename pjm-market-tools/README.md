# pjm-market-tools

**Where PJM's locational price signal lives, and how much of the capacity
price its own history can predict.**

Two studies on measured PJM market data. Both ask what a DER project's
market value depends on before any dispatch logic is applied: which hours the
energy price carries a locational premium, and which capacity price regime
the project lands in.

## Data

| Dataset | Coverage | Source |
|---|---|---|
| Day-ahead hourly zonal LMP with energy, congestion and loss components | Jan 2017 to Nov 2021, 20 load zones, 43,080 hours | PJM Data Miner `da_hrl_lmps`, redistributed unmodified in the MIT-licensed COVID-EMDA repository (Texas A&M) |
| RPM Base Residual Auction clearing prices by zone | Delivery years 2018/19 to 2026/27 | Transcribed from PJM's auction result workbooks in the MIT-licensed Switchbox `rate-design-platform` repository |
| 2027/28 BRA clearing price | One price for the whole footprint | PJM's December 17, 2025 announcement |

pjm.com and PJM Data Miner were not reachable from the environment this was
built in, so both datasets come from public GitHub copies. Provenance, commit
hashes and licenses are in [NOTICE](../NOTICE). The LMP extract is committed
as integer micro-dollars per MWh, which is lossless because Data Miner
publishes six decimals; `run_analysis.py --mirror PATH` rebuilds it from a
COVID-EMDA checkout.

All of it is measured market data. Nothing in this track is synthetic.

## Results

### 1. The locational part of the price is mostly congestion, and it arrives in few hours

A zone's LMP is the system energy price, which is the same everywhere in a
given hour, plus a congestion component and a marginal loss component. Only
the last two are locational.

- **Congestion is most of the locational signal.** Measured as mean absolute
  value, congestion is a median **81.1%** of the locational component across
  the 20 zones, and no less than **61.0%** in any zone.
- **It is concentrated in time.** In the median zone, the largest **10.5%**
  of hours carry half of all absolute congestion, and the top 5% of hours
  carry **34.1%** of it. Evenly spread congestion would need half the hours for
  half the total.
- **The ranking of zones is persistent.** The Spearman rank correlation of
  zone mean congestion between consecutive years runs from **0.85 to 0.97**
  over 2017 to 2021, and in only one of the four year pairs did any zone's
  mean congestion change sign.
- **The location spread is not small.** The highest and lowest zone mean LMP
  differ by **$7.23/MWh**, about **24%** of the mean system energy price over
  the period.

So for an energy-market DER, which zone it sits in is a stable, first-order
term, and most of that term is earned in a small minority of hours.

![](../outputs/pjm-market-tools/congestion_concentration.png)

**Scope.** Day-ahead only; real-time congestion is not in the extract.
Zonal prices are load-weighted averages over many buses, so nodal congestion
is larger and spikier than this; zonal concentration is a floor, not an
estimate of what a single node sees. 2017 to 2021 predates the recent growth
in large new loads, and 2020 to 2021 includes the pandemic demand dip. 2021
covers January through November.

**Falsified if.** Real-time or nodal data over the same period show
congestion spread across more than a fifth of hours for half its total in
most zones, or a later five-year window shows zone rankings with year-on-year
rank correlation below 0.5.

### 2. History-only forecasts of the capacity price miss the moves that matter

The RTO-wide BRA clearing price, $/MW-day UCAP:

| DY | 2018/19 | 2019/20 | 2020/21 | 2021/22 | 2022/23 | 2023/24 | 2024/25 | 2025/26 | 2026/27 | 2027/28 |
|---|---|---|---|---|---|---|---|---|---|---|
| RTO | 164.77 | 100.00 | 76.53 | 140.00 | 50.00 | 34.13 | 28.92 | 269.92 | 329.17 | 333.44 |

Scored one auction at a time, using only earlier auctions:

- **Persistence** (next price equals last price) is off by a median factor of
  **1.46x**, and missed 2025/26 by **9.33x**.
- **An 80% range** built from every earlier year-over-year change contained
  the actual price in **4 of 6** auctions it could be scored on. That is too
  few auctions to call the range calibrated or not. What it shows is where it
  failed: the two large moves, 2022/23 down and 2025/26 up, both landed outside.
- **The two most recent prices were not set by the history at all.** PJM's
  2027/28 announcement says the price "came in at the FERC-approved cap" that
  applies to the 2026/27 and 2027/28 auctions. Persistence looks good there
  because both auctions hit the same administrative cap.

No forward forecast is published here. A range estimated from ten auctions
under changing rules is estimated from a different market than the next one,
and the backtest above is the evidence. Anyone framing the next auction as a
prediction market question should start from the rules in force for it, not
from this series.

**Zones that clear above the system price.** In **8 of 10** delivery years at
least one zone's locational deliverability area separated and cleared above
the RTO price. The widest gap was **3.33x** (DEOK, 2024/25). In the two capped
auctions no LDA separated.

![](../outputs/pjm-market-tools/rpm_backtest.png)

**Scope.** Base Residual Auction prices only; incremental auctions and final
zonal prices are carried in the data but not analyzed. Ten auctions is a
short series, and the backtest says nothing about why any price moved.

**Falsified if.** A history-only method, fixed before the 2028/29 auction and
scored the same way, contains the next several auction results at close to
its stated rate across a rule change.

## Prior art

PJM's Independent Market Monitor (Monitoring Analytics) decomposes zonal LMP
into energy, congestion and loss components in every annual *State of the
Market Report for PJM*, and tracks congestion cost by zone and constraint. The
component shares here overlap that work and corroborate rather than discover;
the IMM reports were not reachable from the build environment, so the figures
were not checked against them one by one. On capacity prices, the periodic
reviews of PJM's Variable Resource Requirement curve (for example Brattle's
2022 VRR curve study for PJM) and the New Jersey BPU's 2026 investigation of
PJM's capacity market analyze the market design that drives the series; this
track only measures how far a history-only forecast gets without it.

## Run

```bash
python run_analysis.py
```

Writes `data/processed/pjm-market-tools/*.parquet`,
`outputs/pjm-market-tools/headline.json` and four figures. Code:
`pjmmkt/congestion.py` (zone summary, concentration, rank stability) and
`pjmmkt/rpm.py` (LDA separation, rolling-origin backtest).

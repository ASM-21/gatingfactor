# Findings

The citable summary. Each finding is numbered, scoped, and paired with the
code that recomputes it. `python tools/check_claims.py` fails the build if any
figure here drifts from the committed results.

---

## The argument

Distributed energy resources are usually discussed as a control problem: how
well does the scheduler dispatch, how smart is the inverter, how good is the
forecast. Five independent studies here, each with its own data and method,
converge on the same structural answer.

**What gates a DER project's value is its context, not the sophistication of
the control layered on top.** Across all five tracks, the context variable
dominates by a margin that control improvements cannot close:

| Track | Context variable | Spread it produces |
|---|---|---|
| 1 | whether the project survives the queue at all | 68.0% withdraw vs 23.8% complete in PJM |
| 2 | which feeder it connects to | 5.7x to 17.1x gap between screen and physics |
| 3 | which rate structure the utility picked | 69 percentage point swing on one customer |
| 4 | which zone it sits in, and which capacity regime it lands in | zone mean LMP spread of $7.23/MWh; one capacity auction moved 9.33x |
| 6 | which carbon signal the controller reads | sign flip: -2.9% becomes +10.5% |

This is not a claim that control does not matter. It is a claim about
ordering: in each case the context term is first-order and the control term is
second-order, and a project team optimizing the second while taking the first
as given is working on the wrong variable.

---

## Scope conditions (shared by all findings)

These bound every number below. They are stated once here rather than repeated.

1. **Region.** Tracks 1, 4 and 6 are PJM-specific in their headline numbers.
   Track 1 reports all nine US balancing areas but the PPL and PJM cuts are
   the ones emphasized. Nothing here establishes behavior in other RTOs.
2. **Synthetic models where stated.** Track 2's feeders and track 3's load
   shapes are parameterized archetypes, not measured circuits or metered
   customers. Their *relative* comparisons hold; their absolute levels do not
   transfer.
3. **Estimated, not measured, marginal emissions.** Track 6's marginal factors
   come from a regression on system-level fuel mix, not from observed dispatch
   response.
4. **Three archetypes are not a population.** Tracks 2 and 3 each rest on a
   small hand-picked set of archetypes. Direction is better supported than
   magnitude. See "Known weaknesses" below.
5. **Point-in-time data.** LBNL Queued Up runs through end of 2024; CarbonCast
   covers 2020-2021; the PJM queue snapshot is a single 2026-05-05 export;
   track 4's prices are day-ahead zonal LMP for 2017 to 2021 and the ten Base
   Residual Auctions for 2018/19 through 2027/28.
6. **Mirrored public data.** pjm.com, emp.lbl.gov and puc.pa.gov were not
   reachable from the build environment. Each dataset taken from a public
   GitHub copy instead is named, with its commit, in NOTICE.

---

## 1. There is no median wait, and the quoted median describes the completers

**Claim.** No cohort entering the queue from 1995 through 2019 has had more
than **34.1%** of its requests reach operation, and none can reach half: if
every project still waiting completed, the highest any of those cohorts could
finish at is **38.4%**. So there is no median time to interconnect for a project
entering the queue. The median that gets quoted is computed over completed
projects and describes that minority.

**Second mechanism.** Read before a cohort resolves, the completed-only median
is also right-truncated, because only the fast completions have happened yet.
Re-reading three fully resolved cohorts at earlier record end dates, the median
read at the close of the entry window ran **1.55x to 2.06x** below its eventual
value. The 2020-24 cohort is read at exactly that point today, and its median
reads as a speed-up from the previous cohort. Truncation pushes in that
direction, so a slowing queue measured this way can look like it is speeding up.

**Evidence.** 36,441 LBNL Queued Up requests. Outcome shares come from status,
which covers every row. The backtest uses dated completions only.

**Prior art.** Berkeley Lab's *Queued Up* report (2025 edition) presents
durations over projects that reached each milestone, indexed mostly by the year
projects came online, and does not use survival or competing-risks methods.
Indexing by completion year avoids the truncation above but still describes
completers. The report's figures are not wrong; they answer a narrower question
than the one usually asked of them.

**Falsified if.** A pre-2020 cohort is found whose eventual completion share
exceeds one half, or the backtest is shown to depend on which completions carry
dates.

**Code.** `interconnection-analytics/iqueue/analysis.py`, `cohort_outcomes()`
and `realtime_backtest()`.

---

## 2. Withdrawal is the modal outcome everywhere

**Claim.** In PJM, **68.0%** of mature-cohort requests withdraw against
**23.8%** completing. No region in the dataset completes more than 29%.
PPL's own queue (**470 requests**, 49.5 GW) tracks the PJM pattern at
**67.7%** withdrawal and **15.5%** completion, so it is not an outlier.

**Scope.** Mature cohorts only: requests entering within 5 years of the record
end are excluded, because they have not had time to resolve and their inclusion
reads as a throughput collapse that is purely an artifact of elapsed time.

**Code.** `interconnection-analytics/iqueue/analysis.py`, `by_region()`.

---

## 3. The Fast Track 15% screen is far more conservative than the physics

**Claim.** On three synthetic feeder archetypes, the FERC SGIP Fast Track
15%-of-peak-load screen binds between **5.7x** (rural) and **17.1x** (urban)
below the voltage and thermal limit, and the gap *widens* on stiffer feeders.

**Why it matters.** The screen is most conservative exactly where the circuit
can most easily absorb DER. Failing it routes an application from Fast Track
into Supplemental Review; it does not mean the interconnection is infeasible.

**Known weakness.** Three archetypes are not a population, and they bundle line
length, conductor and load, with peak load also in the screen's denominator. A
companion audit by the same author sampled a continuous feeder parameter space:
the direction held in every sampled feeder and strengthened once load was
controlled, "stiffer" turned out to mean mostly "shorter", and the magnitude
range was several times wider than three points suggested. Treat the direction
as supported and the specific multiples as illustrative.

**Prior art.** That the screen is conservative is established. Sandia's
*Alternatives to the 15% Rule: Modeling and Hosting Capacity Analysis of 16
Feeders* (2015) and its 216-feeder statistical follow-up were groundwork for
replacing it. This finding corroborates rather than discovers.

**Falsified if.** A feeder is found where the 15% screen binds at or above the
voltage/thermal limit.

**Code.** `hosting-capacity-sim/hcsim/hosting_capacity.py`, `search()`.

---

## 4. Volt-var helps only where voltage binds, and only with inverter headroom

**Claim.** With inverters sized at the Category B minimum (S/P = 1.1136),
IEEE 1547-2018 Category B volt-var gives **2.64x** hosting capacity on the
voltage-limited suburban feeder and **0.99x** on the thermally-limited urban
one, where it very slightly *hurts*. At S/P = 1.00 it gives exactly **1.00x**
on every feeder.

**Mechanism.** Two separate ones. First, absorbing reactive power to pull
voltage down adds current, so on a circuit that is already current-limited
volt-var costs capacity. Second, an inverter producing P kW from an S kVA
rating has only sqrt(S^2 - P^2) of reactive headroom; sized at S = P and
running at full output, it has none. The uplift is a cliff in sizing, not a
slope: 2% of oversizing recovers most of it (suburban **2.30x** at
S/P = 1.02), and it saturates once the thermal limit binds.

**Scope.** S/P = 1.1136 is the arithmetic minimum for delivering the full
Category B 44% var capability at rated real power, not a measured fleet
average. Any volt-var uplift quoted without its inverter sizing is
uninterpretable, which is why every result row records it.

**Known weakness.** Three archetypes are not a population. The conditional
structure is the robust part; the specific multiples are one feeder's values.

**Falsified if.** A voltage-limited feeder loses hosting capacity under
volt-var with headroom available, or a thermally-limited one gains it.

**Code.** `hosting-capacity-sim/hcsim/volt_var.py`; sizing sensitivity in
`hosting-capacity-sim/run_analysis.py --stage sizing`.

---

## 5. Siting dominates on weak feeders

**Claim.** Concentrating the same nameplate at the end of the rural feeder
rather than its midpoint costs **3.35x** of hosting capacity. On the urban
feeder the same choice costs only 1.23x.

**Implication.** Locational value of DER is real and scales with feeder
impedance.

**Code.** `hosting-capacity-sim/hcsim/hosting_capacity.py`, `nodal_map()`.

---

## 6. Rate structure swings a solar customer's bill by more than their array size

**Claim.** Holding revenue constant within customer class, the rooftop solar
archetype is the **best** performer under TOU (**-32.6%**) and the **worst**
under a demand charge (**+36.2%**): a **69 percentage point** swing on the same
customer, from two structures both defensible on cost-causation grounds.

**Mechanism.** Solar offsets **83.3%** of annual energy but only 4.9% of peak
demand, because the net peak lands at 20:00 when PV output is zero.

**Secondary.** Load factor predicts demand-charge impact at only **r = -0.59**.
Solar is the outlier precisely because net metering decouples energy from peak,
so the simplest screen for who a demand charge helps fails for exactly the
customers who generate the most controversy. The EV archetype pays **+28.8%**
under a demand charge, the second-worst outcome in the set.

**Design call.** Revenue neutrality is enforced *within* customer class.
Scaling one structure across residential and commercial together produces an
~18% apparent cross-subsidy that is a modeling artifact, since no utility
applies a residential inclining block rate to a 120,000 kWh/yr account.

**Prior art.** The commercial demand-charge result replicates Darghouth et al.,
*Energy Policy* 146:111766 (2020), who report a 7% median demand reduction from
PV against this repo's 6%.

**Code.** `tariff-explorer/texplorer/archetypes.py`,
`revenue_neutral_comparison()`.

---

## 7. The carbon signal a controller reads flips the sign of its result

**Claim.** Scheduling a home battery and EV against PJM's *published average*
carbon intensity scores **-2.9%** on the average yardstick and **+10.5%** on
the marginal one. It helps on average and hurts on marginal on **359 of 364**
days.

**Mechanism.** The two signals are anti-correlated across the day
(**r = -0.66**) and the marginal signal swings **4.1x** harder. Marginal
emissions peak overnight, exactly where cheap TOU prices pull load.

**Resolution.** Optimizing on an estimated marginal signal instead delivers
**-6.7%** marginal emissions while still costing **4.8% less** than no control
at all. There is no cost/carbon tradeoff to negotiate: it is free. The implied
abatement cost from cost-optimal to marginal-optimal is **$713/tonne**.

**Method note.** A naive marginal regression conflates load following with
renewable ramping. Adding a renewable-ramp regressor lifts pooled R2 from
**0.878 to 0.937** and gives the renewable coefficient the expected negative
sign.

**Prior art.** This corroborates rather than discovers. Jiang, Huber, Ferris &
Roald (arXiv:2504.07248, ACM e-Energy 2025) and ACM e-Energy 2024
(DOI 10.1145/3632775.3661953) both showed average-signal load shifting can be
counterproductive; Electricity Maps (2024) reports the symmetric result.

**Falsified if.** The marginal estimate is shown to be an artifact of the
regression rather than of dispatch, or a direct measurement of PJM marginal
units contradicts the overnight peak.

**Code.** `carbon-aware-der/cader/marginal.py`,
`carbon-aware-der/cader/signal_choice.py`.

---

## 8. The locational part of the energy price is mostly congestion, earned in few hours

**Claim.** Across PJM's 20 load zones, 2017 to 2021, congestion is a median
**81.1%** of the locational part of day-ahead LMP (mean absolute congestion
over mean absolute congestion plus loss), and no less than **61.0%** in any
zone. In the median zone the largest **10.5%** of hours carry half of all
absolute congestion, and the top 5% of hours carry **34.1%** of it. The zone
ranking is persistent: year-over-year Spearman rank correlation of zone mean
congestion runs from **0.85 to 0.97**.

**Why it matters.** Which zone a DER sits in moves its average energy value by
up to **$7.23/MWh** (highest minus lowest zone mean LMP), about **24%** of the
mean system energy price, and most of that difference is collected in a small
minority of hours. Zone is a stable, first-order term; a dispatch strategy
that ignores the few congested hours forgoes most of it.

**Scope.** Day-ahead only. Zonal prices average many buses, so this is a floor
on how concentrated congestion is at a single node. 2017 to 2021 predates
recent large-load growth and includes the 2020 demand dip; 2021 runs through
November.

**Prior art.** This corroborates rather than discovers. PJM's Independent
Market Monitor (Monitoring Analytics) decomposes LMP into energy, congestion
and loss components by zone in every annual *State of the Market Report for
PJM*. Those reports could not be read from the build environment, so the
figures here were not checked against them line by line.

**Falsified if.** Real-time or nodal data over the same period show half of
absolute congestion spread over more than a fifth of hours in most zones, or a
later five-year window shows year-over-year zone rank correlation below 0.5.

**Code.** `pjm-market-tools/pjmmkt/congestion.py`.

---

## 9. A history-only forecast of the capacity price misses the moves that matter

**Claim.** Scored one Base Residual Auction at a time on the RTO clearing price,
using only earlier auctions, persistence is off by a median factor of
**1.46x** and missed 2025/26 by **9.33x**. An 80% range built from every earlier
year-over-year change contained the actual price in **4 of 6** auctions it could
be scored on, and both misses were the large moves (2022/23 down, 2025/26 up).
In **8 of 10** delivery years at least one zone cleared above the RTO price, by
up to **3.33x**.

**Why no forecast is published.** The 2026/27 and 2027/28 prices were set at a
FERC-approved cap, per PJM's own announcement, not by the supply and demand the
earlier history reflects. A range fitted to ten auctions under changing rules
describes a different market than the next auction.

**Scope.** Ten auctions is a short series; six scored ranges cannot establish
or reject calibration. Base Residual Auction prices only.

**Prior art.** Capacity price drivers are analyzed directly in the periodic
reviews of PJM's Variable Resource Requirement curve (for example Brattle's
2022 study for PJM) and in the New Jersey BPU's 2026 investigation of PJM's
capacity market. This finding only measures how far price history alone gets
without that market-design analysis.

**Falsified if.** A history-only method, fixed before the 2028/29 auction and
scored the same way, contains the next several results at close to its stated
rate across a rule change.

**Code.** `pjm-market-tools/pjmmkt/rpm.py`.

---

## Retracted

Every superseded claim in the repository is listed here, and each is also
corrected in place where it originally appeared, rather than quietly deleted.

**1. Track 6: the average carbon signal is "conservative".** An earlier version
claimed that using average rather than marginal carbon intensity was
"conservative" and that track 6's conclusion was "robust" to the choice. That
was wrong. The two signals are anti-correlated in PJM, so the average signal
does not understate the achievable saving, it points the controller in the
wrong direction. Finding 7 is the replacement.

**2. Track 2: volt-var gives 2.41x.** An earlier version reported a 2.41x
suburban uplift with inverters sized at S/P = 1.00, and described that setting
as the conservative case in which vars compete with real power headroom. The
code documented that constraint but never enforced it. At the reported hosting
capacity, all 20 inverters were running up to 2.4% over their kVA rating, and
the uplift came from that violation; enforced correctly, S/P = 1.00 gives
exactly 1.00x. Finding 4 is the replacement. The corrected figure at the
Category B minimum, 2.64x, happens to be larger, because a compliant inverter
has more var headroom than the old model allowed. The sign of the finding
survived; the provenance of the number did not.

**3. Track 1: the Kaplan-Meier median.** An earlier version reported a
"Kaplan-Meier median" of 15.06 yr for the 2005-09 cohort and called the 2.87 yr
completed-only median a 5.2x understatement of the true wait. The fit treated
1,408 withdrawn projects in that cohort as censored, which estimates time to
completion in a hypothetical queue where nobody withdraws. Withdrawal is a
competing risk: a withdrawn project can never complete, and projects that
withdraw are not a random draw from those that would eventually have finished.
The 15.06 yr figure described no real project. The module's own docstring
warned against exactly this while its headline function did it. Finding 1 is
the replacement: the honest real-time understatement is 1.55x to 2.06x, and the
deeper point is that most projects never finish at all. The same audit found a
mislabeled figure: "27.8% of withdrawn projects carry a withdrawal date" was
the share of all rows; the share of withdrawn projects is 48.3%.

All three retractions share a cause worth naming: prose described a property the
code did not have, and nothing checked one against the other. In track 1 the
prose was the module's own docstring. That is the failure `tools/check_claims.py`
exists to prevent for figures. For the two modeling constraints, a test now
pins each: the apparent-power test in `tests/test_hosting_capacity.py`, and a
test in `tests/test_interconnection_analytics.py` that reproduces the retracted
15.06 yr figure, asserts it came from censoring withdrawals, and asserts that
treating withdrawal as a competing risk leaves no median at all.

---

## What would change my mind

- Track 1: a pre-2020 cohort whose eventual completion share exceeds one half,
  or evidence that dated completions (about half of all completions) differ
  systematically in duration from undated ones, which would move the backtest.
- Track 2: a sampled feeder population, rather than three archetypes, showing
  the screen binding above the physical limit.
- Track 3: real metered load shapes replacing the synthetic archetypes, and a
  filed tariff replacing the representative rate levels.
- Track 4: nodal or real-time LMP showing congestion spread evenly across
  hours, or a history-only capacity price method that holds its stated coverage
  through a rule change.
- Track 6: measured marginal dispatch response for PJM, or interchange-adjusted
  generation data, replacing the system-level regression.

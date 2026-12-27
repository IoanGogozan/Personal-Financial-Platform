# EXP_006 — Capital protection and trend filters

**Technical verdict — PASS. Economic verdict — NOT PROMISING for all four filters.**

At 15 bps per traded side, all four filters reduced maximum drawdown against their mapped passive benchmark. Each sacrificed more annualized return than the frozen 1.5-percentage-point limit. P3 delivered the strongest protection but earned 8.02% net CAGR against 11.42% for equal-weight buy-and-hold. These are retrospective results on previously examined periods.

## Executive summary

- **Which filters protected capital?** P2 reduced drawdown magnitude from 33.72% to 26.30% versus SPY. P3, P4 and P5 reduced it from 27.00% to 14.36%, 24.57% and 24.40%, respectively, versus equal-weight buy-and-hold. Only P3 shortened the longest underwater period, from 837 to 620 days. The other filters spent 919–1,047 days in their longest episodes.
- **What did protection cost in annualized return?** P2 gave up 7.68 percentage points of net CAGR, P3 3.40, P4 5.66 and P5 2.97. No filter improved both CAGR and drawdown versus its mapped benchmark in any of the four scenario B windows.
- **Did partial exposure beat complete exits?** With the same SPY signal and equity sleeves, P5 earned 8.45% CAGR against P4's 5.76%. It also had a slightly smaller maximum drawdown, 24.40% versus 24.57%, and 98 fewer days in its longest underwater episode. P4 provided a smaller loss during the 2020 equal-weight drawdown, so the comparison depends on the episode.
- **Did independent signals improve protection?** P3 had a 46.84% relative drawdown reduction and 620 days underwater in its longest episode. The common full-exit filter P4 had a 9.00% reduction and 1,047 days. P3 still missed the required return, Sharpe and recovery gates.
- **How often were rebounds missed?** In continuous scenario B, the mapped benchmark rose and the active portfolio lagged in 10 of 10 completed P2 cycles, 31 of 44 P3 sleeve cycles, and 9 of 10 cycles for both P4 and P5. Among completed cycles shorter than 63 trading sessions, the counts were 8/8, 22/26, 8/8 and 8/8 respectively. P3 sleeve cycles can overlap.
- **How sensitive were returns to costs?** Going from zero to 50 bps reduced continuous CAGR by 1.24 points for P2, 1.05 for P3, 0.73 for P4 and 0.45 for P5. All four trailed their mapped benchmarks even at zero fees. Only P5 reached the 8% stress CAGR gate.
- **Was added complexity justified?** No filter passed the mandatory protection gates collectively. P3's smaller losses and quicker recovery relative to P1 came with a material return shortfall. P5 improved on full exits with the same indicator but still failed the drawdown and return-preservation gates.

## Baseline verification

Local and remote main matched `2f59c7d98d61c08d8bb7b06d5468a19bcd696b0d`. All 45 existing tests passed and the local price and manifest SHA-256 hashes matched the audit. Continuous EXP_005 S0 and S1 replays reproduced USD 31,614.31499948 and USD 26,398.01969334 respectively within USD 10⁻⁸. This check uses the original dates and conventions and is separate from EXP_006 results. [AUDIT_001](../../AUDIT_001.md), [EXP_004](../EXP_004/REPORT.md), [EXP_005](../EXP_005/REPORT.md)

## Frozen method and dates

All six strategies share the first eligible open of each period. The initial state uses the preceding closing price and a trailing 200-session simple moving average that includes that close. The first historical entry had 255 prior closes, so no window required truncation. Later decisions use the last actual observed session close of each calendar month and execute on the next observed open. Prices from that next session do not enter the signal. At exact equality, initialization invests and subsequent signals retain the state.

| Window | Initial decision close | First eligible open | Last close | Sessions |
|---|---|---|---|---:|
| Continuous | 2017-12-29 | 2018-01-02 | 2026-12-24 | 2,258 |
| Development | 2017-12-29 | 2018-01-02 | 2022-12-30 | 1,259 |
| Validation | 2022-12-30 | 2023-01-03 | 2024-12-31 | 502 |
| Retrospective test | 2024-12-31 | 2025-01-02 | 2026-12-24 | 497 |

| Strategy | Positions and defensive rule | Mapped benchmark |
|---|---|---|
| P0 · SPY buy-and-hold | One SPY position | P0 |
| P1 · equal buy-and-hold | Five initially equal sleeves held without rebalancing | P1 |
| P2 · SPY trend | SPY moves between fully invested and cash under its own signal | P0 |
| P3 · independent trend | Each of the five sleeves follows its own signal | P1 |
| P4 · market filter | SPY, QQQ and IWM move to cash under SPY's defensive signal. TLT and GLD remain invested. | P1 |
| P5 · partial risk | Same market signal, with each equity sleeve targeting 50% exposure when it becomes defensive. The allocation drifts until the next transition. | P1 |

Initial portfolio capital is USD 10,000. At each change, the audited solver sizes fractional positions from the sleeve's own post-fee value. No sleeve transfers capital. Commissions are proportional to executed notional, including initial buys, at 0, 15, 30 or 50 bps per traded side. Cash earns zero. The starting SPY and equity signals are invested in the continuous and development windows. On the validation entry, SPY, QQQ, IWM and TLT were below their own averages while GLD was above, so initial allocations vary by strategy. Initial defensive allocations establish state and are excluded from transition and cycle counts. Continuous portfolios carry all holdings, cash and state across years and research boundaries. The end value is marked at the adjusted close with no liquidation trade. [Frozen configuration](config.json)

## Continuous scenario B comparison

| Strategy | Terminal equity | Net CAGR | Drawdown | Relative drawdown reduction | Sharpe | Longest underwater | Average cash | Fees |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P0 | $31,614.31 | 13.68% | −33.72% | — | 0.768 | 709 days | 0.00% | $14.98 |
| P1 | $26,398.02 | 11.42% | −27.00% | — | 0.806 | 837 days | 0.00% | $14.98 |
| P2 | $16,870.48 | 6.00% | −26.30% | 22.00% | 0.502 | 919 days | 18.56% | $362.79 |
| P3 | $19,980.48 | 8.02% | −14.36% | 46.84% | 0.793 | 620 days | 28.30% | $363.57 |
| P4 | $16,537.13 | 5.76% | −24.57% | 9.00% | 0.547 | 1,047 days | 10.71% | $219.43 |
| P5 | $20,717.94 | 8.45% | −24.40% | 9.66% | 0.722 | 949 days | 5.72% | $136.38 |

The 96-row [results.csv](results.csv) also gives comparisons with SPY for every strategy, Calmar, trailing returns, order counts, turnover and recovery dates. [annual_results.csv](annual_results.csv) contains 432 annual slices whose starting marks carry forward previous closing equity. The final calendar year is partial. Returns and daily risk follow the earlier audited conventions, with 252 sessions, zero risk-free rate and CAGR based on inclusive elapsed calendar days. Calmar divides CAGR by absolute maximum drawdown. Cash and equity-ETF exposure are averages of daily closing weights. Exposure changes count execution sessions with post-entry trades, with sleeve-level changes reported separately. Rolling returns use complete calendar month-end marks and December 2026 is excluded. Unavailable rolling metrics are blank. Monthly chart exposure includes the partial December observation, and annual returns include the partial year.

![Continuous net equity for all six portfolios](continuous_equity.png)

![Continuous drawdowns from prior closing-equity highs](continuous_drawdown.png)

![Continuous calendar-year return comparison](annual_returns.png)

![Continuous net CAGR versus maximum drawdown magnitude](cagr_drawdown.png)

![Invested share at monthly closing observations](monthly_exposure.png)

## Drawdown episodes and defensive cycles

The three deepest non-overlapping high-water episodes for each passive benchmark span peak close to first recovery of that level, or to cutoff if open. The [drawdown episode export](drawdown_episodes.csv) includes the benchmark dates, active returns over the same intervals, within-episode active drawdowns, reduction execution dates, elapsed time to the first reduction, cash at trough and both recovery statuses.

- **SPY in 2020.** P2 made its first reduction 12 calendar days after the peak. It was fully in cash at the SPY trough and lost 11.99% from peak to trough, compared with SPY's 33.72% loss. From the trough to SPY's recovery, P2 gained 10.84% against SPY's 51.18%. P2 was still down 2.45% over the entire episode as SPY recovered. In SPY's 2018 episode, P2 lost 22.08% to the benchmark trough against SPY's 19.35% loss.
- **Equal-weight in 2021–2024.** P3 reduced after 23 calendar days and was fully in cash at the benchmark trough. It lost 8.49% to that trough against P1's 27.00%. P4 and P5 first reduced 113 days after the peak and lost 21.83% and 24.21% to the trough. P5 captured 22.63% of portfolio return from trough to benchmark recovery, compared with P4's 11.07% and P1's 37.07%.
- **Drawdown censored at cutoff.** Equal-weight's 27 August 2026 peak had not recovered by 24 December. P3 lost 9.73% by the 20 November benchmark trough, compared with P1's 15.19%. P4 and P5 did not reduce exposure during the episode and lost 15.99% and 15.55% to the same trough.

[Defensive events](defensive_events.csv) records every post-entry reduction and restoration in all four windows and scenarios, with affected assets, date of signal, date of execution, traded notional and fees. Trades sharing a date and direction are grouped. [Defensive cycles](defensive_cycles.csv) reports continuous B only. P3 uses one cycle per sleeve, and P4/P5 use one cycle for their shared equity signal. Returns compare the full active and mapped passive portfolios from the open just before reduction to the open after restoration, including the two transition fees. Open cycles are censored and marked through the final close. A missed rebound means the mapped benchmark rose over that completed cycle while the active portfolio earned less. Cycle effects are not additive.

| Strategy | Completed | Censored open | Completed under 63 sessions | Missed rebound | Missed rebound within short cycles |
|---|---:|---:|---:|---:|---:|
| P2 | 10 | 0 | 8 | 10 / 10 | 8 / 8 |
| P3 | 44 | 4 | 26 | 31 / 44 | 22 / 26 |
| P4 | 10 | 0 | 8 | 9 / 10 | 8 / 8 |
| P5 | 10 | 0 | 8 | 9 / 10 | 8 / 8 |

## Cost sensitivity and economic gates

| Strategy | A · 0 bps CAGR | B · 15 bps | C · 30 bps | D · 50 bps |
|---|---:|---:|---:|---:|
| P0 | 13.70% | 13.68% | 13.66% | 13.64% |
| P1 | 11.44% | 11.42% | 11.40% | 11.38% |
| P2 | 6.37% | 6.00% | 5.63% | 5.13% |
| P3 | 8.33% | 8.02% | 7.70% | 7.28% |
| P4 | 5.99% | 5.76% | 5.54% | 5.25% |
| P5 | 8.59% | 8.45% | 8.32% | 8.14% |

| Frozen gate | P2 | P3 | P4 | P5 |
|---|---|---|---|---|
| 1 · Net CAGR ≥ 10% | Fail | Fail | Fail | Fail |
| 2 · Maximum drawdown ≤ 20% · mandatory | Fail | **Pass** | Fail | Fail |
| 3 · Sharpe ≥ 0.85 | Fail | Fail | Fail | Fail |
| 4 · Longest underwater ≤ 600 days | Fail | Fail | Fail | Fail |
| 5 · Relative drawdown reduction ≥ 20% · mandatory | **Pass** | **Pass** | Fail | Fail |
| 6 · CAGR shortfall ≤ 1.5 pp · mandatory | Fail | Fail | Fail | Fail |
| 7 · Scenario D net CAGR ≥ 8% | Fail | Fail | Fail | **Pass** |
| **Passes** | **1/7** | **2/7** | **0/7** | **1/7** |
| **Verdict** | **NOT PROMISING** | **NOT PROMISING** | **NOT PROMISING** | **NOT PROMISING** |

All four active portfolios have a censored underwater episode at cutoff. In each case a completed episode had already exceeded 600 days, so gate 4 fails independently of any future recovery. [Economic gates and exact observations](economic_gates.csv)

## Verification, reproduction and limits

All **54 tests passed**, including nine new tests for the 200-session and warm-up rules, close-to-open causality, equality, full and partial exposure, sleeve conservation and affordability, unchanged states, restoration, uninterrupted year transitions, benchmark mapping, censored recovery and deterministic exports. All 96 result rows reconciled to their annual slices, costs and weights. Independent one-sleeve replays using the audited engine reproduced continuous B terminal equity, maximum drawdown and costs for all four trend rules. The EXP_006 passive continuous B results also matched the EXP_005 baseline within USD 10⁻⁸.

From the repository root using Python 3.12, the pinned requirements and the preserved local price and manifest files:

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python.exe -m unittest discover -s tests -v
$out = Join-Path $env:TEMP ('quantlab-exp006-' + [guid]::NewGuid())
.venv\Scripts\python.exe -m experiments.EXP_006.run $out
```

The common session index and adjustment convention are inherited from the audit. Adjusted prices are total-return proxies. Fractional next-open fills, the flat fee schedule and zero cash yield simplify real execution. Daily marks omit intraday extremes. The five ETFs and historical windows were chosen in earlier research. The fixed protocol tests behavior within that sample and provides no independent out-of-sample evidence, statistical significance or deployment decision. The original data and previous experiments remain intact.

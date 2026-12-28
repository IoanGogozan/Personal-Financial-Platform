# EXP_008 — Cryptocurrency spot strategy research

**Technical verdict — PASS. Economic verdict — NOT PROMISING in both evaluation windows. Overall research decision — STOP.**

The validation-selected strategy was **C5_RELATIVE_MOMENTUM**. It passed **2/7** gates in the retrospective window and **0/7** continuously. All windows use previously examined historical data.

## Executive summary

- **Did trend filters reduce losses?** Yes in the continuous primary run. BTC trend C3 reduced maximum drawdown from 76.63% to 54.34%. Independent trend C4 reduced equal-weight drawdown from 76.81% to 54.63%. In the retrospective window their drawdowns were 37.88% and 39.93%, but their net CAGRs were still negative. The same filters increased drawdown versus their mapped benchmarks during validation.
- **Did relative momentum improve net returns?** C5 trailed equal buy-and-hold on continuous net CAGR, **14.96% versus 20.55%**. Its retrospective CAGR was less negative, **−31.94% versus −33.07%**, and its drawdown was worse at **73.23%**.
- **Did dual momentum outperform simple momentum?** C6 beat C5 on continuous CAGR and drawdown, **20.59% and 69.00%** versus **14.96% and 83.69%**. It also lost less retrospectively. Validation reversed the comparison, with C6 at 30.46% CAGR versus C5 at 108.72%.
- **Did active strategies justify their costs?** C3 and C4 still led their own benchmarks on continuous net CAGR at 30 bps. At 100 bps only C4 preserved that trend-strategy CAGR advantage. C5 paid **$9,596.41** at 30 bps and lost **4.38 percentage points** of CAGR versus its own zero-cost path. It trailed the equal portfolio even at zero costs.
- **How much upside was missed?** After BTC's November 2022 trough, the benchmark rebounded **332.82%** to recovery while C3 gained **152.63%**, capturing about **46%** of that rebound. After the equal portfolio's November 2022 trough, C4 and C6 captured only about **17% and 18%** of its rebound. This is realized portfolio capture, with cash, later trades and asset mix all contributing.
- **Did market cycles matter?** Trend led passive in the development drawdown sequence and fell behind during the 2023–2024 validation rebound. During the still-open 2025–2026 episode, trend reduced trough losses again. C5's validation leadership did not persist across windows.
- **Did the selected strategy improve risk-adjusted performance?** C5's retrospective Sharpe was **−0.432** versus **−0.470** for equal buy-and-hold. Continuously it was **0.557** versus **0.618**. Its relative drawdown reduction was negative in both windows.
- **Does the evidence justify independent validation?** The fixed gates yield **STOP** for C5. The favorable continuous trend results describe how those rules behaved in this sample. They do not supply independent evidence or authorize switching candidates.

## Baseline and data verification

Local and remote main matched baseline `7287b4fa0bbf935e5071771f0583f48f9fde1727`. The complete baseline suite passed 62 tests. The local original price CSV and manifest matched the audited hashes. [AUDIT_001](../../AUDIT_001.md)

| Symbol | First observation | Last observation | Rows | Weekend rows | Missing days | Duplicates | Invalid or nonpositive opens or closes |
|---|---|---|---:|---:|---:|---:|---:|
| BTC-USD | 2016-12-27 | 2026-12-26 | 3,652 | 1,043 | 0 | 0 | 0 |
| ETH-USD | 2017-11-09 | 2026-12-26 | 3,335 | 953 | 0 | 0 | 0 |

Both CSV fields, open and close, are available for every day of each series. Their common segment has 3,335 consecutive dates including all weekends and holidays. The loader does not align crypto to the ETF calendar or fill missing prices. The snapshot converter retains the provider-adjusted close and multiplies raw open by the adjusted-to-raw close ratio, then normalizes the provider timestamp and stores only a date. The audit interprets the crypto date labels as UTC daily bars. Original JSON payloads, upstream timestamps, exchange-timezone metadata and raw prices are unavailable for independent verification. Yahoo bars are reference quotes with no venue-specific execution guarantee. [Source manifest](../../data/manifest.json)

The unchanged SHA-256 values are `e1ece472228fa96f71d7b0001392b3372f88ae693807fc8370c0c56b095106fa` for the original price CSV and `61437e636b99f0e472c727f285fd3a0249c18987c59978c1f4f2a7a1066f6f59` for its manifest.

## Weekly timing and common windows

A Sunday-labeled bar closes at **Monday 00:00 UTC** under the adopted date convention. The entire Monday bar must elapse before execution at **Tuesday 00:00 UTC**. For example, the first warmed signal uses the Sunday 27 May 2018 candle, is available at Monday 28 May 00:00 UTC, and executes at Tuesday 29 May 00:00 UTC. The Monday bar never contributes to that order. All strategies enter at the first eligible scheduled open in the requested window. Earlier crypto results used the audited next-observed-open and different strategies, so their entry dates and timing differ.

| Window | Initial Sunday bar | First Tuesday open | Final close label | Sessions |
|---|---|---|---|---:|
| Continuous | 2018-05-27 | 2018-05-29 | 2026-12-26 | 3,134 |
| Development | 2018-05-27 | 2018-05-29 | 2022-12-31 | 1,678 |
| Validation | 2023-01-01 | 2023-01-03 | 2024-12-31 | 729 |
| Retrospective test | 2025-01-05 | 2025-01-07 | 2026-12-26 | 719 |

The common 200-day close history first matures on 27 May 2018. January through 28 May 2018 is therefore excluded from the continuous and development comparisons for all seven strategies. Validation and retrospective starts move forward to the first scheduled Tuesday. These alignments omit benchmark returns before entry, including part of the 2018 market decline.

The signal uses 200 consecutive closes for SMA and compares the Sunday close with the close 126 calendar days earlier for momentum. The per-asset SMA state retains its preceding weekly state at exact equality, starting from cash when no prior eligible state exists. Relative momentum ranks both assets even when negative, with BTC first on exact ties. Dual momentum checks only the winner's trend state. In the independent strategy each USD 5,000 sleeve retains its own cash and proceeds. Passive allocations drift. Portfolio fees apply to actual sale and purchase notionals, including both legs of a rotation, and the audited solver sizes positions after costs. There is no change trade when targets remain the same. Continuous state survives calendar and research boundaries. [Frozen configuration](config.json)

## Scenario B performance

| Strategy | Development CAGR | Validation CAGR | Retrospective CAGR | Continuous CAGR | Continuous max drawdown | Continuous Sharpe |
|---|---:|---:|---:|---:|---:|---:|
| C0 · BTC hold | 20.04% | 136.67% | −31.07% | 25.23% | −76.63% | 0.677 |
| C1 · ETH hold | 20.01% | 65.56% | −35.13% | 13.87% | −86.37% | 0.569 |
| C2 · Equal hold | 20.02% | 104.22% | −33.07% | 20.55% | −76.81% | 0.618 |
| C3 · BTC trend | 40.39% | 47.93% | −19.76% | 26.25% | −54.34% | 0.758 |
| C4 · Independent trend | 46.96% | 29.82% | −15.59% | 26.04% | −54.63% | 0.732 |
| C5 · Relative momentum | 8.62% | 108.72% | −31.94% | 14.96% | −83.69% | 0.557 |
| C6 · Dual momentum | 38.42% | 30.46% | −22.86% | 20.59% | −69.00% | 0.622 |

C3 and C4 improved continuous Sharpe and drawdown versus their mapped benchmarks at 30 bps. Their relative drawdown reductions were 29.09% and 28.88%, and their absolute drawdowns remained above 50%. C6's continuous CAGR advantage over C2 was only 0.04 percentage points. The comparison maps C3 to BTC and C4–C6 to equal buy-and-hold, and the exports also compare all actives with BTC.

The 112 primary runs use 365-day risk annualization and CAGR from inclusive calendar days divided by 365.25. Annual slices carry forward prior-year closing equity. There are 504 annual slices, with partial years flagged. Rolling returns use complete month-end marks and leave the partial December 2026 month out. Missing horizons are blank. Average weights and time invested use daily closing marks. Turnover is two-sided gross traded notional over average equity and elapsed years. Fees have no minimum per order, and ending positions are marked at the final close without liquidation. [Full results](results.csv), [Annual results](annual_results.csv)

![Continuous spot portfolio equity on a logarithmic scale](continuous_equity.png)

![Continuous crypto drawdowns](continuous_drawdown.png)

![Continuous calendar-year returns, with partial years marked](annual_returns.png)

![BTC, ETH and cash allocations for the four active strategies](spot_allocation.png)

![Net CAGR versus maximum drawdown magnitude](cagr_drawdown.png)

## Market-cycle diagnostics

Each passive portfolio supplies three deepest non-overlapping high-water episodes. Each mapped active strategy is measured on the same closing dates, from benchmark peak to trough and benchmark recovery or cutoff. The export includes peak and trough BTC, ETH and cash exposure, exit and reentry dates within the episode, loss avoided, recovery duration and censoring. If an asset sleeve was already defensive at peak, the episode can have no later exit. The cash-weighted positive passive rebound proxy sums positive passive returns over subsequent open intervals, weighted by cash at the active open. It is a descriptive, uncompounded exposure measure. The realized rebound comparison is calculated separately and also reflects later trades and holdings. [Drawdown episodes](drawdown_episodes.csv)

| Episode | Passive peak-to-trough | Active peak-to-trough | Active cash at trough | Passive / active rebound through recovery or cutoff |
|---|---:|---:|---:|---:|
| BTC, November 2021 to November 2022 trough · C3 | −76.63% | −36.96% | 100% | +332.82% / +152.63% |
| Equal, November 2021 to November 2022 trough · C4 | −76.81% | −42.83% | 100% | +335.42% / +55.46% |
| Equal, November 2021 to November 2022 trough · C5 | −76.81% | −83.69% | 0% | +335.42% / +342.97% |
| Equal, November 2021 to November 2022 trough · C6 | −76.81% | −46.24% | 100% | +335.42% / +61.41% |
| BTC, October 2025 to December 2026 trough · C3 | −65.52% | −30.84% | 100% | +14.60% / 0.00% |
| Equal, October 2025 to December 2026 trough · C4 | −67.62% | −38.68% | 100% | +15.87% / 0.00% |

The October 2025 benchmark peaks were unrecovered at cutoff. The late-sample comparison is censored. In the older equal-weight 2018 episode, C4 and C6 were already defensive at the benchmark peak and had no loss to the December trough, then captured only part of the following recovery. [Strategy transitions](strategy_transitions.csv) contains all 1,560 active state records across windows and fee scenarios, including initial decisions with zero orders when applicable. Entries include exact UTC signal close and execution timestamps, SMA, momentum, post-fee sizing and actual traded notional.

## Sensitivity, selection and gates

| Strategy | Continuous zero-fee CAGR | 30 bps CAGR | 50 bps CAGR | 100 bps CAGR | Fees at 30 bps |
|---|---:|---:|---:|---:|---:|
| C0 | 25.28% | 25.23% | 25.20% | 25.13% | $29.91 |
| C1 | 13.91% | 13.87% | 13.84% | 13.78% | $29.91 |
| C2 | 20.59% | 20.55% | 20.52% | 20.45% | $29.91 |
| C3 | 27.67% | 26.25% | 25.31% | 22.99% | $5,711.92 |
| C4 | 27.28% | 26.04% | 25.22% | 23.19% | $4,999.94 |
| C5 | 19.34% | 14.96% | 12.12% | 5.35% | $9,596.41 |
| C6 | 24.01% | 20.59% | 18.36% | 12.97% | $12,041.47 |

The runner persisted C5 before simulating either evaluation window. Its validation Sharpe of 1.754049 exceeded the other three candidates' values of 1.103427, 0.815214 and 0.823407. The predefined drawdown, turnover and identifier tie-breakers were not needed. Equal-weight buy-and-hold is C5's mapped benchmark in both tables. [Selection checkpoint](selected_candidate.json)

| Gate | Retrospective C5 | Continuous C5 |
|---|---|---|
| 1 · Net CAGR ≥ 15% | −31.94% · FAIL | 14.955% · FAIL |
| 2 · Drawdown magnitude ≤ 40% · mandatory | 73.23% · FAIL | 83.69% · FAIL |
| 3 · Sharpe ≥ 0.90 | −0.432 · FAIL | 0.557 · FAIL |
| 4 · Relative drawdown reduction ≥ 30% · mandatory | −6.56% · FAIL | −8.95% · FAIL |
| 5 · CAGR shortfall ≤ 3 pp · mandatory | −1.14 pp · PASS | 5.59 pp · FAIL |
| 6 · Sharpe exceeds mapped passive | +0.037 · PASS | −0.061 · FAIL |
| 7 · Scenario D CAGR ≥ 10% | −34.55% · FAIL | 5.35% · FAIL |
| **Verdict** | **NOT PROMISING · 2/7** | **NOT PROMISING · 0/7** |

[Exact economic gates and overall decision](economic_gates.csv)

## Verification, reproduction and limitations

All 70 tests passed, including eight new tests with subchecks for the UTC calendar, skipped full bar, warm-up, rankings, cash and sleeve state, costs, benchmark mapping, persistence order and deterministic outputs. Direct rolling calculations reproduced all reported transition SMA and momentum inputs. Independent replays using the audited engine and delayed order schedule reproduced all four continuous B terminal equities, drawdowns and costs. All annual rows reconciled to their corresponding simulation. Five static charts were generated locally.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python.exe -m unittest discover -s tests -v
$out = Join-Path $env:TEMP ('quantlab-exp008-' + [guid]::NewGuid())
.venv\Scripts\python.exe -m experiments.EXP_008.run $out
```

The frozen source is a small, retrospectively chosen universe with a common-data warm-up and a fixed endpoint. It omits trading-venue spreads, fee tiers, slippage, liquidity constraints, taxes, lending and yield. Daily marks cannot capture intraday lows. The delayed daily-open model reduces timing optimism while retaining idealized fills at a provider proxy. No statistical or independent out-of-sample claim is supported. The original raw snapshot and prior experiments are unchanged.

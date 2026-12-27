# EXP_007 — Relative momentum and asset rotation

**Technical verdict — PASS. Economic verdict — PROMISING retrospectively (7/7), NOT PROMISING continuously (1/7).**

Validation selected **M5_MULTI_PERIOD_MOMENTUM**. At 15 bps per traded side it earned **17.80% net CAGR** and **0.950 Sharpe** in the retrospective window, beating both passive benchmarks. The same strategy earned **9.67% CAGR** and **0.628 Sharpe** on the uninterrupted path, trailing both benchmarks. All historical windows were examined in previous experiments.

## Executive summary

- **Net returns and passive benchmarks.** All four active variants beat both passive CAGRs in the retrospective window at 15 bps. All four trailed both in development, validation and the continuous window. M5's retrospective CAGR exceeded SPY by 4.37 percentage points and equal-weight buy-and-hold by 6.34 points, while its continuous CAGR trailed them by 4.01 and 1.75 points.
- **Risk-adjusted performance.** M5's retrospective Sharpe was 0.950 versus 0.797 for SPY and 0.800 for equal buy-and-hold. Its continuous Sharpe was 0.628 versus 0.768 and 0.806. M5's retrospective drawdown was smaller than SPY's and larger than the equal-weight benchmark's.
- **Concentration.** Of the R126 variants, Top 1 had the highest retrospective CAGR at 18.72%, but the lowest continuous CAGR at 2.75% and a 47.83% continuous drawdown. Top 3 earned 10.05% continuous CAGR with a 28.10% drawdown. Concentration amplified how much the result depended on the period.
- **Ranking performance.** R126 rank 1 earned only 0.48% per complete subsequent holding period on average, versus 1.22% for rank 4. Its mean monthly rank correlation was −0.005. The composite had a higher mean of +0.075 and a small selected-minus-unselected spread of +0.035 percentage points per holding period. Its returns were also non-monotonic across ranks.
- **Composite versus R126.** At the same two holdings, M5 beat R126 Top 2 on net CAGR and Sharpe in the continuous and retrospective runs. In validation it had higher Sharpe but slightly lower CAGR. Its continuous 9.67% CAGR also fell short of R126 Top 3's 10.05%. These comparisons do not establish that the composite is generally superior.
- **Trading costs.** Continuous M5 traded 503% of average equity per year on a two-sided basis and paid $975.15. The 15 bps case lowered its terminal equity by $1,683.18 and its CAGR by 0.87 points versus zero fees. Even at zero fees, M5 trailed both passive benchmarks on continuous CAGR.
- **Profit sources.** QQQ contributed $6,560.99 net to continuous M5 and GLD $6,426.22. SPY detracted $2,019.59. SPY and QQQ together averaged 58.84% of M5 equity, so ticker diversification should not be treated as independent economic exposure.
- **Competitiveness and research case.** M5 earned 3.59% CAGR in development versus 6.20% for equal buy-and-hold. It passed all retrospective gates, but only the drawdown limit continuously. The contrast supports testing the frozen rule on genuinely new data if further research proceeds. The available evidence does not establish a durable selection edge or support deployment.

## Baseline verification

Local and remote baseline `33041439f76945a12b271a1cc1c9ed22dafdd7f0` matched. All 54 tests passed and both original dataset hashes matched the audit. Independent EXP_006 scenario B replays on 2018-01-02 through 2026-12-24 reproduced the stored equity, CAGR, drawdown and Sharpe within numerical tolerance. SPY returned 13.68% CAGR at −33.72% drawdown and equal buy-and-hold returned 11.42% at −27.00%. [AUDIT_001](../../AUDIT_001.md), [EXP_004](../EXP_004/REPORT.md), [EXP_005](../EXP_005/REPORT.md), [EXP_006](../EXP_006/REPORT.md)

The original ETF momentum rules scheduled five-session decisions, accepted positive scores only, used two slots and could leave residual cash. The 126-session rule also required the asset to be above its 100-session moving average. EXP_007 ranks all five ETFs monthly, explicitly includes negative scores, uses fixed Top 1–3 or composite Top 2 allocations and targets fully invested exposure.

## Protocol and alignment

EXP_007 requires 253 available closes on the common initial decision date. The longest lookback is 252 sessions and includes the initial endpoint. All dates remained aligned with EXP_006 because the original snapshot already contained enough pre-window history. Every strategy starts at the next eligible adjusted open with USD 10,000. Passive portfolios trade once and drift. Active portfolios rank adjusted close-to-close returns at each final actual trading-session close of a calendar month and execute on the next observed open. Ties follow SPY, QQQ, IWM, TLT, GLD. M2, M3 and M4 hold the top one, two and three R126 names. M5 equally weights the top two under the arithmetic mean of R63, R126 and R252. No exposure threshold or intentional cash allocation applies.

| Window | Initial decision | First open | Last close | Sessions |
|---|---|---|---|---:|
| Continuous | 2017-12-29 | 2018-01-02 | 2026-12-24 | 2,258 |
| Development | 2017-12-29 | 2018-01-02 | 2022-12-30 | 1,259 |
| Validation | 2022-12-30 | 2023-01-03 | 2024-12-31 | 502 |
| Retrospective test | 2024-12-31 | 2025-01-02 | 2026-12-24 | 497 |

The audited solver targets post-cost equity, uses fractional positions and charges 0, 15, 30 or 50 bps per traded side on net position differences. Residual cash reflects numerical tolerance and earns zero interest. Closing marks include no terminal liquidation. Continuous portfolios preserve state through years and research boundaries. Compounded annual slices start from prior-year closing wealth. Calculation conventions follow the previous experiments, including 252 sessions for daily risk, CAGR from calendar days, and gross notional divided by mean daily equity and calendar years for turnover. Holding duration averages observed daily closing position spells, including spells clipped at period boundaries. Concentration is the mean daily sum of squared portfolio weights. A membership change is a changed set after entry and does not include resizing the same holdings. Complete month-end marks feed rolling returns. The partial final calendar month is excluded from rolling windows and unavailable horizons are blank. [Frozen configuration](config.json)

## Scenario B results and cost sensitivity

| Strategy | Development CAGR | Validation CAGR | Retrospective CAGR | Continuous CAGR | Continuous drawdown | Continuous Sharpe |
|---|---:|---:|---:|---:|---:|---:|
| M0 · SPY | 9.21% | 25.18% | 13.43% | 13.68% | −33.72% | 0.768 |
| M1 · Equal buy-and-hold | 6.20% | 19.28% | 11.46% | 11.42% | −27.00% | 0.806 |
| M2 · R126 Top 1 | −8.87% | 19.20% | 18.72% | 2.75% | −47.83% | 0.234 |
| M3 · R126 Top 2 | 1.30% | 17.31% | 16.43% | 8.10% | −31.84% | 0.545 |
| M4 · R126 Top 3 | 5.82% | 16.82% | 13.49% | 10.05% | −28.10% | 0.682 |
| M5 · Composite Top 2 | 3.59% | 17.03% | 17.80% | 9.67% | −25.75% | 0.628 |

| Strategy | Continuous 0 bps CAGR | 15 bps | 30 bps | 50 bps | Continuous fees at 15 bps |
|---|---:|---:|---:|---:|---:|
| M0 | 13.70% | 13.68% | 13.66% | 13.64% | $14.98 |
| M1 | 11.44% | 11.42% | 11.40% | 11.38% | $14.98 |
| M2 | 4.19% | 2.75% | 1.34% | −0.52% | $1,141.54 |
| M3 | 9.00% | 8.10% | 7.22% | 6.05% | $934.65 |
| M4 | 10.69% | 10.05% | 9.42% | 8.57% | $781.59 |
| M5 | 10.54% | 9.67% | 8.81% | 7.66% | $975.15 |

At 15 bps, the four active runs incurred cumulative fee drag between 0.64 and 1.43 percentage points of continuous CAGR versus zero costs. Fee drag on terminal value includes the foregone compounding of amounts paid earlier. M5's continuous terminal equity was $22,901.79 compared with $26,398.02 for M1 and $31,614.31 for M0. Its longest observed continuous underwater episode lasted 814 calendar days, and its worst complete rolling 12-month return was −20.72%. [All 96 simulations](results.csv), [432 continuous-within-window annual slices](annual_results.csv)

![Continuous net equity at 15 bps per side](continuous_equity.png)

![Continuous drawdown relative to each portfolio high](continuous_drawdown.png)

![Annual net returns from uninterrupted portfolios](annual_returns.png)

## Momentum signals and portfolio allocation

The evaluated complete holding period starts at the decision's execution open before trading and ends at the next decision's execution open before its trades. This includes the current trade's fees. Asset-level subsequent returns use the same open prices without portfolio fees. The final incomplete period is marked through the final close and excluded from the aggregate diagnostics. Spearman correlates the cross-sectional score ranks and subsequent asset-return ranks with average ties. Constant rankings or returns yield an undefined coefficient. The sequence's months and assets are related, and the diagnostics make no claim of predictive significance.

| Strategy | Wins vs M0 | Wins vs M1 | Next-decision retention | Mean Spearman | Median Spearman | Positive Spearman | Mean selected / unselected return |
|---|---:|---:|---:|---:|---:|---:|---:|
| M2 | 38.32% | 43.93% | 61.68% | −0.005 | 0.000 | 49.53% | 0.482% / 1.022% |
| M3 | 42.06% | 51.40% | 78.04% | −0.005 | 0.000 | 49.53% | 0.812% / 0.982% |
| M4 | 45.79% | 55.14% | 85.05% | −0.005 | 0.000 | 49.53% | 0.936% / 0.880% |
| M5 | 42.99% | 54.21% | 78.97% | +0.075 | 0.100 | 56.07% | 0.935% / 0.900% |

Each active variant had 108 executed decisions, 107 complete holding periods and one incomplete period. All complete correlations were defined. The R126 variants use identical scores, so their rank-level correlations coincide. Portfolio results differ by selected basket, drift and fees. [Decision-level diagnostics](momentum_decisions.csv), [Signal summaries](signal_diagnostics.csv)

![Average subsequent asset return by signal rank](rank_subsequent_return.png)

Instrument gains come from the prior holdings' close-to-open price movement and the new holdings' open-to-close movement, less fees allocated from the order journal. Purchase and sale principal are transfers. Adjusted prices already represent distributions. All portfolios reconciled within $0.01 with zero cash interest. The invested-time column measures the fraction of sessions with positive close exposure. M5's average portfolio concentration was 0.500 versus 0.218 for M1, and daily combined SPY and QQQ exposure is shown by the dashed line in the chart. These funds can share major US equity holdings and risk drivers. ETF-level weights do not identify security-level overlap. [Full instrument contributions](asset_contributions.csv)

| M5 instrument | Invested time | Average weight | Maximum weight | Net profit | Share of net profit |
|---|---:|---:|---:|---:|---:|
| SPY | 49.11% | 24.53% | 52.70% | −$2,019.59 | −15.65% |
| QQQ | 68.56% | 34.30% | 53.99% | $6,560.99 | 50.85% |
| IWM | 24.93% | 12.44% | 54.05% | $1,712.14 | 13.27% |
| TLT | 11.07% | 5.51% | 56.65% | $222.02 | 1.72% |
| GLD | 46.32% | 23.21% | 54.88% | $6,426.22 | 49.81% |

![Daily allocations of all four active variants, including combined SPY and QQQ exposure](instrument_allocation.png)

## Frozen selection and gates

The runner scored validation B first and wrote [selected_candidate.json](selected_candidate.json) before simulating any other window. M5 Sharpe was 1.300696 versus 1.299864 for M4, 1.256936 for M3 and 1.153319 for M2. The small margin did not require the turnover or strategy ID tie-breakers. Both subsequent evaluations use exactly that candidate.

| Gate | Retrospective M5 | Continuous M5 |
|---|---|---|
| 1 · Scenario B CAGR ≥ 12% | 17.80% · PASS | 9.67% · FAIL |
| 2 · Scenario B Sharpe ≥ 0.85 | 0.950 · PASS | 0.628 · FAIL |
| 3 · Drawdown ≤ 30% in magnitude | 17.19% · PASS | 25.75% · PASS |
| 4 · CAGR exceeds M1 · mandatory | +6.34 pp · PASS | −1.75 pp · FAIL |
| 5 · CAGR exceeds M0 · mandatory | +4.37 pp · PASS | −4.01 pp · FAIL |
| 6 · Scenario D CAGR ≥ 10% | 16.04% · PASS | 7.66% · FAIL |
| 7 · Sharpe exceeds M1 · mandatory | +0.149 · PASS | −0.178 · FAIL |
| **Verdict** | **PROMISING · 7/7** | **NOT PROMISING · 1/7** |

[Full-precision economic gates](economic_gates.csv)

## Verification, reproduction and limitations

All 62 tests passed, including eight new tests with subchecks covering exact simple and composite scores, warm-up, ties, negatives, fixed targets, month-end timing, next-open execution, affordability, net trades, contributions, benchmark alignment, rank diagnostics, causal prefixes and deterministic outputs. All 432 real scores and rankings were independently recalculated. Separate audited-engine runs reproduced continuous B equity, drawdown and fees for each active variant. Annual flows, fees and orders reconcile to the 96 main rows. The data hashes and all prior experiments remain intact.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python.exe -m unittest discover -s tests -v
$out = Join-Path $env:TEMP ('quantlab-exp007-' + [guid]::NewGuid())
.venv\Scripts\python.exe -m experiments.EXP_007.run $out
```

The source is the preserved local adjusted-price snapshot. Adjusted-open fills, fractional positions and proportional fees abstract from executable fills, market impact, taxes and liquidity. Daily marks omit intraday extremes. The universe is small and retrospective, benchmark and ranking returns are correlated, and the same periods informed earlier research. Neither result is independent out-of-sample validation. No provider was added and no raw data were published.

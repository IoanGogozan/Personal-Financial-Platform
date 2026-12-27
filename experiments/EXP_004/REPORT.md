# EXP_004 — Portfolio rebalancing and cost efficiency

## Executive summary

**Technical verdict — PASS. Economic research verdict — PROMISING (5/5).** The validation-selected threshold strategy earned **26.31% net** at 15 bps per side over the retrospective period, with **12.54% CAGR**, **0.882 Sharpe** and **12.92% maximum drawdown magnitude**. It beat equal-weight buy-and-hold by **2.38 percentage points** in cumulative net return and trailed SPY buy-and-hold by **1.98 points**. Threshold rebalancing incurred **$18.82** in costs and executed **two rebalances** after entry, compared with **$40.04** and **99 rebalances** for weekly.

All 72 primary simulations and 216 continuous annual slices reconciled. These periods have already been examined during earlier research. They cannot serve as an untouched out-of-sample test.

## Baseline verification

Baseline commit `91ede510fc1ab998df8eb4e97fa82a6b14e196ec` matched local and remote `main`. All 26 pre-existing tests passed. The preserved price CSV SHA-256 was `e1ece472228fa96f71d7b0001392b3372f88ae693807fc8370c0c56b095106fa` and the preserved manifest SHA-256 was `61437e636b99f0e472c727f285fd3a0249c18987c59978c1f4f2a7a1066f6f59`. Both match the audit. The experiment uses only the frozen ETF series. [AUDIT_001](../../AUDIT_001.md), [EXP_002](../EXP_002/REPORT.md), [EXP_003](../EXP_003/REPORT.md)

The audited engine sizes fractional positions from post-fee capital, executes scheduled close signals at the next open and marks positions at adjusted closes. The same accounting and price conventions apply here. Adjusted prices are historical total-return proxies. Execution at the reported open, fractional fills and flat transaction fees simplify execution. End-of-period positions are valued at the close without a liquidation trade.

## Methodology

- The original Yahoo Finance snapshot contains the five common ETF series for SPY, QQQ, IWM, TLT and GLD. Adjusted close includes the provider's split and distribution adjustments. Adjusted open uses the same session's adjusted-to-raw close ratio, following the audited convention. The price snapshot was verified locally against both recorded hashes before the historical grid. The source JSON and contemporaneous pricing revisions remain unavailable, as documented in the audit.
- A new fully funded portfolio starts each period with USD 10,000, fractional positions and zero cash interest. S0 precommits to SPY and holds. S1 precommits to five equal positions and lets weights drift. S2, S3 and S4 use the same initial equal allocation and reset weights to 20% after every fifth, 21st or 63rd common session, respectively, counting the snapshot's first close as index zero. Decisions on indices divisible by the cadence execute at the next open. The initial order replaces any coincident scheduled execution. A period's first partial rebalance interval can be shorter than its full cadence.
- S5 measures the actual close weights, with cash included in total equity. A position weight at or below 15%, or at or above 25%, releases a next-session order to reset all five targets to 20%. Scheduled opportunities that leave positions unchanged generate no orders. Legs smaller than USD 10⁻⁸ are treated as numerical noise. A rebalance event is a post-entry session with at least one executed order.
- Scenario A charges zero. B charges 15 bps per side and is primary. C and D charge 30 and 50 bps per side. These are generic proportional fee scenarios. The audited solver calculates post-fee equity so traded notional determines the fee on each buy or sell and residual cash stays nonnegative. Initial entry is charged at the same rate. Terminal valuation includes no closing trade.
- Total net return compares ending equity to starting capital. CAGR uses inclusive elapsed calendar days divided by 365.25. Daily risk uses 252 trading sessions per year and a zero risk-free rate. Sharpe uses sample standard deviation. Sortino divides mean daily return by the root mean square of daily negative return components, with positive returns entering the denominator as zero. Annualized turnover is gross buy-plus-sell notional, including entry, divided by mean daily equity and elapsed calendar years. Drawdown uses the initial capital in the high-water mark. Profitable months are the share of calendar-month slices with positive return, including partial months.
- Annual slices carry forward cash and positions. Starting equity for each later year is the previous year's last available close equity. Annual drawdown and other slice metrics are computed from that starting value. Worst calendar year is the lowest return among those slices. Cost impact is scenario A cumulative return minus the scenario's net cumulative return. Excess returns compare cumulative returns in the same period and fee scenario. Calculations use unrounded values.

## Verification

All 35 tests passed before the historical grid, including nine new tests for drift, the periodic schedules, both inclusive threshold boundaries, next-open timing, unchanged holdings, proportional costs, initial costs, nonnegative cash, future-price invariance, selection tie-breaks, annual continuity and deterministic CSV generation.

At 15 bps, the weekly implementation reproduces the audited Equal Weight equity curves, execution dates, signal dates and journal costs across all three periods when it uses the audited initial-entry policy. EXP_004 enters every strategy at the first available open using a precommitted initial allocation. The audit instead waits for the next scheduled weekly fill where needed. The comparison below isolates the entry policy difference. All later weekly signals keep the audited five-session anchor from the 27 December 2016 close.

| Period | Available ETF sessions | EXP_004 entry | Audited weekly entry |
|---|---:|---|---|
| Development | 1,259 | 2018-01-02 | 2018-01-03 |
| Validation | 502 | 2023-01-03 | 2023-01-05 |
| Retrospective test | 497 | 2025-01-02 | 2025-01-02 |

Development ended 30 December 2022, validation ended 31 December 2024, and the retrospective sample ended 24 December 2026. At 15 bps, aligned S2 returned **38.01% vs 37.43%** for audited S2 in development, **39.89% vs 40.96%** in validation, and **25.15%** in both for the retrospective period. The change comes from exposure and any rebalance at the first audited entry date. The retrospective entry dates coincide, and the result matches the audited replay. The final suite had 36 passing tests, including the additional economic-gate boundary test.

## Validation selection and retrospective gates

The runner freezes the challenger immediately after validation and before simulating the retrospective period. The predeclared order is highest scenario B validation Sharpe, then lowest annualized turnover, then ascending strategy ID. No tie-break was needed.

| Challenger | Validation Sharpe, B | Annualized turnover, B |
|---|---:|---:|
| S2_WEEKLY | 1.55130 | 104.13% |
| S3_MONTHLY | 1.55151 | 71.03% |
| S4_QUARTERLY | 1.53815 | 54.95% |
| **S5_THRESHOLD** | **1.56113** | **46.85%** |

| Predefined retrospective gate | S5_THRESHOLD outcome | Result |
|---|---:|---|
| B net CAGR ≥ 8% | 12.54% | PASS |
| B drawdown magnitude ≤ 25% | 12.92% | PASS |
| B Sharpe ≥ 0.80 | 0.88162 | PASS |
| D net total return > 0 | +25.77% | PASS |
| B higher CAGR than S1, or ≥0.10 more Sharpe with at most 1 pp lower CAGR | 12.54% vs 11.46% CAGR, +1.08 pp. Sharpe improvement +0.08116. | PASS via higher CAGR |

**Economic research verdict — PROMISING (5/5).** This label follows the configured gates for this retrospective sample.

## Scenario B comparison and research questions

Net cumulative returns at the primary 15 bps fee, in fixed strategy order.

| Strategy | Development | Validation | Retrospective test | Retrospective Sharpe | Retrospective cost |
|---|---:|---:|---:|---:|---:|
| S0_SPY_BH | 55.28% | 56.55% | 28.28% | 0.797 | $14.98 |
| S1_EQUAL_BH | 35.03% | 42.16% | 23.93% | 0.800 | $14.98 |
| S2_WEEKLY | 38.01% | 39.89% | 25.15% | 0.852 | $40.04 |
| S3_MONTHLY | 37.61% | 39.94% | 25.64% | 0.863 | $27.67 |
| S4_QUARTERLY | 39.87% | 39.49% | 27.23% | 0.910 | $23.83 |
| S5_THRESHOLD | 36.46% | 40.51% | 26.31% | 0.882 | $18.82 |

1. **Does weekly rebalancing destroy economic value?** Weekly fees reduced retrospective return by 0.45 pp at 15 bps and 1.50 pp at 50 bps versus its zero-cost path. Weekly still outperformed equal-weight buy-and-hold in development and the retrospective test at 15 bps. It underperformed equal-weight buy-and-hold in validation even at zero cost. The fee penalty is measurable, while the net effect versus holding depends on the period.
2. **Does lower turnover improve net performance?** It consistently reduced direct costs versus weekly for these slower rules. At 15 bps the three slower rules all returned more than weekly and had higher Sharpe in the retrospective sample. In development, threshold and monthly returned less than weekly, while quarterly returned more. In validation, quarterly returned less than weekly. Lower trading costs alone do not settle the net-return comparison.
3. **Does threshold rebalancing improve efficiency?** Relative to weekly in the retrospective test, threshold cut annualized turnover from 113.25% to 52.80% and fees by about 53%, while adding 1.16 pp of cumulative net return and 0.030 Sharpe. Development shows the trade-off: threshold paid less but returned 1.56 pp less than weekly. Threshold costs include the same initial allocation and two subsequent rebalances in the retrospective sample.
4. **Does a challenger justify its complexity relative to equal-weight buy-and-hold?** The preselected threshold challenger meets the research gate through 1.08 pp higher CAGR than S1, with 1.19 pp less drawdown magnitude. S1 had higher validation Sharpe and cumulative return, and its retrospective strategy required zero rebalances after entry. The evidence supports the threshold rule as a retrospective research candidate. It leaves the case for added complexity across periods unresolved.
5. **How does the selected challenger compare with SPY?** SPY returned more at 15 bps in all three periods. In the retrospective sample, S5 earned 26.31% versus SPY's 28.28%, with 12.54% versus 13.43% CAGR. S5 had higher Sharpe (0.882 versus 0.797) and a smaller drawdown magnitude (12.92% versus 18.76%). SPY buy-and-hold executed one order.

Retrospective annual returns below carry the prior year's portfolio into 2026, through the available 24 December cutoff.

| Strategy, scenario B | 2025 | 2026 through cutoff |
|---|---:|---:|
| SPY buy-and-hold | 16.88% | 9.76% |
| Equal-weight buy-and-hold | 22.76% | 0.95% |
| Threshold | 23.12% | 2.59% |

## Transaction cost sensitivity

The retrospective cumulative net returns and the loss relative to zero fees illustrate the different turnover burden. [cost_impact.csv](cost_impact.csv) contains the equivalent full-precision data for all periods.

| Strategy | A · 0 bps | B · 15 bps | C · 30 bps | D · 50 bps | A to D drag |
|---|---:|---:|---:|---:|---:|
| S0_SPY_BH | 28.48% | 28.28% | 28.09% | 27.84% | 0.64 pp |
| S1_EQUAL_BH | 24.11% | 23.93% | 23.74% | 23.49% | 0.62 pp |
| S2_WEEKLY | 25.60% | 25.15% | 24.70% | 24.10% | 1.50 pp |
| S3_MONTHLY | 25.96% | 25.64% | 25.31% | 24.88% | 1.08 pp |
| S4_QUARTERLY | 27.52% | 27.23% | 26.94% | 26.55% | 0.96 pp |
| S5_THRESHOLD | 26.54% | 26.31% | 26.07% | 25.77% | 0.77 pp |

## All 72 primary results

Every row starts with $10,000. Dev, Val and Test denote the three fixed periods. Volatility and turnover are annualized. Drag and excess returns are in percentage points. Dollar figures are USD. [results.csv](results.csv) contains all values at calculation precision, and [annual_results.csv](annual_results.csv) contains all 216 annual slices.

| Period | Strategy | Fee | End USD | Net / CAGR | Drawdown / vol. | Sharpe / Sortino | Orders / rebalances | Notional USD / turnover | Fees USD / drag | Excess S0 / S1 | Δ Sharpe S1 | Worst year / return | Profitable months |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dev | S0_SPY_BH | A | 15,551.45 | 55.51% / 9.24% | -33.72% / 21.54% | 0.519 / 0.715 | 1 / 0 | 10,000.00 / 14.85% | 0.00 / 0.00 | +0.00 / +20.28 | +0.037 | 2022 / -18.18% | 65.00% |
| Dev | S0_SPY_BH | B | 15,528.15 | 55.28% / 9.21% | -33.72% / 21.54% | 0.517 / 0.713 | 1 / 0 | 9,985.02 / 14.85% | 14.98 / 0.23 | +0.00 / +20.25 | +0.038 | 2022 / -18.18% | 65.00% |
| Dev | S0_SPY_BH | C | 15,504.93 | 55.05% / 9.18% | -33.72% / 21.54% | 0.516 / 0.711 | 1 / 0 | 9,970.09 / 14.85% | 29.91 / 0.47 | +0.00 / +20.22 | +0.039 | 2022 / -18.18% | 65.00% |
| Dev | S0_SPY_BH | D | 15,474.08 | 54.74% / 9.14% | -33.72% / 21.54% | 0.514 / 0.708 | 1 / 0 | 9,950.25 / 14.85% | 49.75 / 0.77 | +0.00 / +20.18 | +0.039 | 2022 / -18.18% | 65.00% |
| Dev | S1_EQUAL_BH | A | 13,523.23 | 35.23% / 6.23% | -27.00% / 14.85% | 0.481 / 0.660 | 5 / 0 | 10,000.00 / 15.37% | 0.00 / 0.00 | -20.28 / +0.00 | +0.000 | 2022 / -22.07% | 58.33% |
| Dev | S1_EQUAL_BH | B | 13,502.98 | 35.03% / 6.20% | -27.00% / 14.85% | 0.479 / 0.657 | 5 / 0 | 9,985.02 / 15.37% | 14.98 / 0.20 | -20.25 / +0.00 | +0.000 | 2022 / -22.07% | 58.33% |
| Dev | S1_EQUAL_BH | C | 13,482.78 | 34.83% / 6.17% | -27.00% / 14.85% | 0.477 / 0.655 | 5 / 0 | 9,970.09 / 15.37% | 29.91 / 0.40 | -20.22 / +0.00 | +0.000 | 2022 / -22.07% | 58.33% |
| Dev | S1_EQUAL_BH | D | 13,455.95 | 34.56% / 6.12% | -27.00% / 14.85% | 0.475 / 0.651 | 5 / 0 | 9,950.25 / 15.37% | 49.75 / 0.67 | -20.18 / +0.00 | +0.000 | 2022 / -22.07% | 58.33% |
| Dev | S2_WEEKLY | A | 13,897.68 | 38.98% / 6.81% | -25.84% / 14.55% | 0.526 / 0.724 | 1265 / 252 | 57,861.23 / 87.71% | 0.00 / 0.00 | -16.54 / +3.74 | +0.045 | 2022 / -20.64% | 58.33% |
| Dev | S2_WEEKLY | B | 13,801.29 | 38.01% / 6.66% | -25.92% / 14.55% | 0.516 / 0.711 | 1265 / 252 | 57,633.18 / 87.75% | 86.45 / 0.96 | -17.27 / +2.98 | +0.037 | 2022 / -20.73% | 58.33% |
| Dev | S2_WEEKLY | C | 13,705.60 | 37.06% / 6.52% | -26.00% / 14.55% | 0.507 / 0.697 | 1265 / 252 | 57,406.36 / 87.79% | 172.22 / 1.92 | -17.99 / +2.23 | +0.029 | 2022 / -20.82% | 58.33% |
| Dev | S2_WEEKLY | D | 13,579.09 | 35.79% / 6.32% | -26.10% / 14.55% | 0.494 / 0.679 | 1265 / 252 | 57,105.91 / 87.84% | 285.53 / 3.19 | -18.95 / +1.23 | +0.019 | 2022 / -20.94% | 58.33% |
| Dev | S3_MONTHLY | A | 13,817.61 | 38.18% / 6.69% | -25.99% / 14.31% | 0.524 / 0.721 | 305 / 60 | 32,757.22 / 49.79% | 0.00 / 0.00 | -17.34 / +2.94 | +0.043 | 2022 / -20.72% | 58.33% |
| Dev | S3_MONTHLY | B | 13,760.73 | 37.61% / 6.60% | -26.02% / 14.31% | 0.518 / 0.713 | 305 / 60 | 32,675.85 / 49.81% | 49.01 / 0.57 | -17.67 / +2.58 | +0.039 | 2022 / -20.77% | 58.33% |
| Dev | S3_MONTHLY | C | 13,704.13 | 37.04% / 6.51% | -26.05% / 14.31% | 0.513 / 0.704 | 305 / 60 | 32,594.81 / 49.83% | 97.78 / 1.13 | -18.01 / +2.21 | +0.035 | 2022 / -20.81% | 58.33% |
| Dev | S3_MONTHLY | D | 13,629.05 | 36.29% / 6.40% | -26.10% / 14.31% | 0.505 / 0.694 | 305 / 60 | 32,487.51 / 49.86% | 162.44 / 1.89 | -18.45 / +1.73 | +0.030 | 2022 / -20.87% | 58.33% |
| Dev | S4_QUARTERLY | A | 14,031.98 | 40.32% / 7.02% | -26.08% / 14.21% | 0.548 / 0.755 | 105 / 20 | 24,859.12 / 37.34% | 0.00 / 0.00 | -15.19 / +5.09 | +0.067 | 2022 / -20.97% | 58.33% |
| Dev | S4_QUARTERLY | B | 13,986.90 | 39.87% / 6.95% | -26.10% / 14.21% | 0.544 / 0.749 | 105 / 20 | 24,809.30 / 37.36% | 37.21 / 0.45 | -15.41 / +4.84 | +0.065 | 2022 / -20.99% | 58.33% |
| Dev | S4_QUARTERLY | C | 13,942.00 | 39.42% / 6.88% | -26.12% / 14.21% | 0.539 / 0.742 | 105 / 20 | 24,759.64 / 37.37% | 74.28 / 0.90 | -15.63 / +4.59 | +0.062 | 2022 / -21.01% | 58.33% |
| Dev | S4_QUARTERLY | D | 13,882.40 | 38.82% / 6.79% | -26.14% / 14.21% | 0.533 / 0.734 | 105 / 20 | 24,693.67 / 37.39% | 123.47 / 1.50 | -15.92 / +4.26 | +0.059 | 2022 / -21.04% | 58.33% |
| Dev | S5_THRESHOLD | A | 13,673.92 | 36.74% / 6.47% | -26.43% / 14.72% | 0.499 / 0.684 | 20 / 3 | 15,388.87 / 23.55% | 0.00 / 0.00 | -18.78 / +1.51 | +0.018 | 2022 / -21.21% | 58.33% |
| Dev | S5_THRESHOLD | B | 13,645.68 | 36.46% / 6.42% | -26.44% / 14.72% | 0.497 / 0.680 | 20 / 3 | 15,366.33 / 23.56% | 23.05 / 0.28 | -18.82 / +1.43 | +0.017 | 2022 / -21.22% | 58.33% |
| Dev | S5_THRESHOLD | C | 13,617.51 | 36.18% / 6.38% | -26.45% / 14.72% | 0.494 / 0.676 | 20 / 3 | 15,343.86 / 23.57% | 46.03 / 0.56 | -18.87 / +1.35 | +0.016 | 2022 / -21.23% | 58.33% |
| Dev | S5_THRESHOLD | D | 13,580.09 | 35.80% / 6.32% | -26.47% / 14.72% | 0.490 / 0.671 | 20 / 3 | 15,313.99 / 23.58% | 76.57 / 0.94 | -18.94 / +1.24 | +0.015 | 2022 / -21.25% | 58.33% |
| Val | S0_SPY_BH | A | 15,678.12 | 56.78% / 25.27% | -9.97% / 12.83% | 1.825 / 2.730 | 1 / 0 | 10,000.00 / 39.17% | 0.00 / 0.00 | +0.00 / +14.41 | +0.230 | 2024 / 24.89% | 70.83% |
| Val | S0_SPY_BH | B | 15,654.64 | 56.55% / 25.18% | -9.97% / 12.83% | 1.818 / 2.719 | 1 / 0 | 9,985.02 / 39.17% | 14.98 / 0.23 | +0.00 / +14.38 | +0.231 | 2024 / 24.89% | 70.83% |
| Val | S0_SPY_BH | C | 15,631.23 | 56.31% / 25.08% | -9.97% / 12.84% | 1.811 / 2.707 | 1 / 0 | 9,970.09 / 39.17% | 29.91 / 0.47 | +0.00 / +14.36 | +0.232 | 2024 / 24.89% | 70.83% |
| Val | S0_SPY_BH | D | 15,600.12 | 56.00% / 24.96% | -9.97% / 12.85% | 1.802 / 2.691 | 1 / 0 | 9,950.25 / 39.17% | 49.75 / 0.78 | +0.00 / +14.33 | +0.233 | 2024 / 24.89% | 70.83% |
| Val | S1_EQUAL_BH | A | 14,237.60 | 42.38% / 19.36% | -10.55% / 11.54% | 1.594 / 2.362 | 5 / 0 | 10,000.00 / 41.23% | 0.00 / 0.00 | -14.41 / +0.00 | +0.000 | 2024 / 17.37% | 66.67% |
| Val | S1_EQUAL_BH | B | 14,216.28 | 42.16% / 19.28% | -10.55% / 11.55% | 1.587 / 2.349 | 5 / 0 | 9,985.02 / 41.23% | 14.98 / 0.21 | -14.38 / +0.00 | +0.000 | 2024 / 17.37% | 66.67% |
| Val | S1_EQUAL_BH | C | 14,195.02 | 41.95% / 19.19% | -10.55% / 11.56% | 1.580 / 2.336 | 5 / 0 | 9,970.09 / 41.23% | 29.91 / 0.43 | -14.36 / +0.00 | +0.000 | 2024 / 17.37% | 66.67% |
| Val | S1_EQUAL_BH | D | 14,166.77 | 41.67% / 19.07% | -10.55% / 11.57% | 1.569 / 2.319 | 5 / 0 | 9,950.25 / 41.23% | 49.75 / 0.71 | -14.33 / +0.00 | +0.000 | 2024 / 17.37% | 66.67% |
| Val | S2_WEEKLY | A | 14,036.86 | 40.37% / 18.52% | -10.71% / 11.27% | 1.567 / 2.335 | 505 / 100 | 25,103.65 / 104.09% | 0.00 / 0.00 | -16.41 / -2.01 | -0.027 | 2024 / 16.09% | 66.67% |
| Val | S2_WEEKLY | B | 13,989.50 | 39.89% / 18.32% | -10.73% / 11.28% | 1.551 / 2.309 | 505 / 100 | 25,050.54 / 104.13% | 37.58 / 0.47 | -16.65 / -2.27 | -0.036 | 2024 / 15.98% | 66.67% |
| Val | S2_WEEKLY | C | 13,942.33 | 39.42% / 18.12% | -10.75% / 11.29% | 1.535 / 2.282 | 505 / 100 | 24,997.63 / 104.17% | 74.99 / 0.95 | -16.89 / -2.53 | -0.044 | 2024 / 15.87% | 66.67% |
| Val | S2_WEEKLY | D | 13,879.73 | 38.80% / 17.85% | -10.77% / 11.30% | 1.514 / 2.246 | 505 / 100 | 24,927.54 / 104.22% | 124.64 / 1.57 | -17.20 / -2.87 | -0.056 | 2024 / 15.73% | 66.67% |
| Val | S3_MONTHLY | A | 14,027.83 | 40.28% / 18.48% | -10.63% / 11.28% | 1.563 / 2.329 | 120 / 23 | 17,107.78 / 71.01% | 0.00 / 0.00 | -16.50 / -2.10 | -0.031 | 2024 / 16.14% | 66.67% |
| Val | S3_MONTHLY | B | 13,994.47 | 39.94% / 18.34% | -10.64% / 11.29% | 1.552 / 2.309 | 120 / 23 | 17,080.38 / 71.03% | 25.62 / 0.33 | -16.60 / -2.22 | -0.036 | 2024 / 16.08% | 66.67% |
| Val | S3_MONTHLY | C | 13,961.21 | 39.61% / 18.20% | -10.65% / 11.30% | 1.540 / 2.289 | 120 / 23 | 17,053.07 / 71.06% | 51.16 / 0.67 | -16.70 / -2.34 | -0.040 | 2024 / 16.03% | 66.67% |
| Val | S3_MONTHLY | D | 13,917.03 | 39.17% / 18.01% | -10.66% / 11.31% | 1.524 / 2.262 | 120 / 23 | 17,016.78 / 71.09% | 85.08 / 1.11 | -16.83 / -2.50 | -0.045 | 2024 / 15.96% | 66.67% |
| Val | S4_QUARTERLY | A | 13,975.15 | 39.75% / 18.26% | -10.61% / 11.27% | 1.548 / 2.300 | 40 / 7 | 13,221.64 / 54.94% | 0.00 / 0.00 | -17.03 / -2.62 | -0.047 | 2024 / 15.87% | 66.67% |
| Val | S4_QUARTERLY | B | 13,948.61 | 39.49% / 18.14% | -10.62% / 11.28% | 1.538 / 2.284 | 40 / 7 | 13,201.62 / 54.95% | 19.80 / 0.27 | -17.06 / -2.68 | -0.049 | 2024 / 15.84% | 66.67% |
| Val | S4_QUARTERLY | C | 13,922.16 | 39.22% / 18.03% | -10.62% / 11.29% | 1.529 / 2.268 | 40 / 7 | 13,181.66 / 54.96% | 39.54 / 0.53 | -17.09 / -2.73 | -0.051 | 2024 / 15.82% | 66.67% |
| Val | S4_QUARTERLY | D | 13,887.01 | 38.87% / 17.88% | -10.63% / 11.30% | 1.516 / 2.245 | 40 / 7 | 13,155.14 / 54.98% | 65.78 / 0.88 | -17.13 / -2.80 | -0.054 | 2024 / 15.79% | 66.67% |
| Val | S5_THRESHOLD | A | 14,075.02 | 40.75% / 18.68% | -10.47% / 11.35% | 1.570 / 2.331 | 10 / 1 | 11,318.95 / 46.85% | 0.00 / 0.00 | -16.03 / -1.63 | -0.025 | 2024 / 16.14% | 66.67% |
| Val | S5_THRESHOLD | B | 14,051.48 | 40.51% / 18.58% | -10.48% / 11.35% | 1.561 / 2.317 | 10 / 1 | 11,301.61 / 46.85% | 16.95 / 0.24 | -16.03 / -1.65 | -0.026 | 2024 / 16.14% | 66.67% |
| Val | S5_THRESHOLD | C | 14,028.00 | 40.28% / 18.48% | -10.50% / 11.36% | 1.553 / 2.303 | 10 / 1 | 11,284.31 / 46.86% | 33.85 / 0.47 | -16.03 / -1.67 | -0.027 | 2024 / 16.14% | 66.67% |
| Val | S5_THRESHOLD | D | 13,996.81 | 39.97% / 18.35% | -10.52% / 11.37% | 1.541 / 2.283 | 10 / 1 | 11,261.33 / 46.86% | 56.31 / 0.78 | -16.03 / -1.70 | -0.028 | 2024 / 16.14% | 66.67% |
| Test | S0_SPY_BH | A | 12,847.74 | 28.48% / 13.52% | -18.76% / 17.81% | 0.802 / 1.187 | 1 / 0 | 10,000.00 / 43.79% | 0.00 / 0.00 | +0.00 / +4.37 | -0.004 | 2026 / 9.76% | 62.50% |
| Test | S0_SPY_BH | B | 12,828.50 | 28.28% / 13.43% | -18.76% / 17.82% | 0.797 / 1.180 | 1 / 0 | 9,985.02 / 43.79% | 14.98 / 0.19 | +0.00 / +4.36 | -0.003 | 2026 / 9.76% | 62.50% |
| Test | S0_SPY_BH | C | 12,809.31 | 28.09% / 13.34% | -18.76% / 17.82% | 0.793 / 1.173 | 1 / 0 | 9,970.09 / 43.79% | 29.91 / 0.38 | +0.00 / +4.35 | -0.002 | 2026 / 9.76% | 62.50% |
| Test | S0_SPY_BH | D | 12,783.82 | 27.84% / 13.23% | -18.76% / 17.83% | 0.787 / 1.164 | 1 / 0 | 9,950.25 / 43.79% | 49.75 / 0.64 | +0.00 / +4.34 | -0.001 | 2026 / 9.76% | 62.50% |
| Test | S1_EQUAL_BH | A | 12,411.12 | 24.11% / 11.55% | -14.11% / 14.99% | 0.806 / 1.163 | 5 / 0 | 10,000.00 / 42.30% | 0.00 / 0.00 | -4.37 / +0.00 | +0.000 | 2026 / 0.95% | 62.50% |
| Test | S1_EQUAL_BH | B | 12,392.53 | 23.93% / 11.46% | -14.11% / 14.99% | 0.800 / 1.156 | 5 / 0 | 9,985.02 / 42.30% | 14.98 / 0.19 | -4.36 / +0.00 | +0.000 | 2026 / 0.95% | 62.50% |
| Test | S1_EQUAL_BH | C | 12,374.00 | 23.74% / 11.38% | -14.11% / 14.99% | 0.795 / 1.148 | 5 / 0 | 9,970.09 / 42.30% | 29.91 / 0.37 | -4.35 / +0.00 | +0.000 | 2026 / 0.95% | 62.50% |
| Test | S1_EQUAL_BH | D | 12,349.37 | 23.49% / 11.27% | -14.11% / 15.00% | 0.788 / 1.137 | 5 / 0 | 9,950.25 / 42.30% | 49.75 / 0.62 | -4.34 / +0.00 | +0.000 | 2026 / 0.95% | 62.50% |
| Test | S2_WEEKLY | A | 12,560.26 | 25.60% / 12.22% | -13.01% / 14.60% | 0.864 / 1.270 | 500 / 99 | 26,750.90 / 113.21% | 0.00 / 0.00 | -2.87 / +1.49 | +0.059 | 2026 / 2.63% | 62.50% |
| Test | S2_WEEKLY | B | 12,515.10 | 25.15% / 12.02% | -13.03% / 14.61% | 0.852 / 1.251 | 500 / 99 | 26,691.18 / 113.25% | 40.04 / 0.45 | -3.13 / +1.23 | +0.051 | 2026 / 2.52% | 62.50% |
| Test | S2_WEEKLY | C | 12,470.14 | 24.70% / 11.81% | -13.05% / 14.61% | 0.839 / 1.232 | 500 / 99 | 26,631.74 / 113.29% | 79.90 / 0.90 | -3.39 / +0.96 | +0.044 | 2026 / 2.40% | 62.50% |
| Test | S2_WEEKLY | D | 12,410.48 | 24.10% / 11.54% | -13.07% / 14.61% | 0.822 / 1.206 | 500 / 99 | 26,552.87 / 113.34% | 132.76 / 1.50 | -3.73 / +0.61 | +0.034 | 2026 / 2.24% | 62.50% |
| Test | S3_MONTHLY | A | 12,596.35 | 25.96% / 12.39% | -12.87% / 14.65% | 0.872 / 1.286 | 125 / 24 | 18,480.95 / 77.98% | 0.00 / 0.00 | -2.51 / +1.85 | +0.066 | 2026 / 2.60% | 62.50% |
| Test | S3_MONTHLY | B | 12,563.84 | 25.64% / 12.24% | -12.88% / 14.65% | 0.863 / 1.272 | 125 / 24 | 18,448.77 / 78.01% | 27.67 / 0.33 | -2.65 / +1.71 | +0.063 | 2026 / 2.55% | 62.50% |
| Test | S3_MONTHLY | C | 12,531.45 | 25.31% / 12.09% | -12.89% / 14.65% | 0.854 / 1.258 | 125 / 24 | 18,416.69 / 78.04% | 55.25 / 0.65 | -2.78 / +1.57 | +0.059 | 2026 / 2.49% | 62.50% |
| Test | S3_MONTHLY | D | 12,488.43 | 24.88% / 11.90% | -12.91% / 14.66% | 0.842 / 1.240 | 125 / 24 | 18,374.08 / 78.08% | 91.87 / 1.08 | -2.95 / +1.39 | +0.054 | 2026 / 2.42% | 62.50% |
| Test | S4_QUARTERLY | A | 12,751.59 | 27.52% / 13.08% | -12.81% / 14.58% | 0.918 / 1.358 | 45 / 8 | 15,914.89 / 66.47% | 0.00 / 0.00 | -0.96 / +3.40 | +0.112 | 2026 / 2.70% | 62.50% |
| Test | S4_QUARTERLY | B | 12,722.65 | 27.23% / 12.95% | -12.82% / 14.58% | 0.910 / 1.346 | 45 / 8 | 15,889.03 / 66.49% | 23.83 / 0.29 | -1.06 / +3.30 | +0.110 | 2026 / 2.66% | 62.50% |
| Test | S4_QUARTERLY | C | 12,693.81 | 26.94% / 12.83% | -12.83% / 14.59% | 0.902 / 1.333 | 45 / 8 | 15,863.26 / 66.51% | 47.59 / 0.58 | -1.16 / +3.20 | +0.107 | 2026 / 2.63% | 62.50% |
| Test | S4_QUARTERLY | D | 12,655.50 | 26.55% / 12.65% | -12.84% / 14.59% | 0.891 / 1.316 | 45 / 8 | 15,829.01 / 66.54% | 79.15 / 0.96 | -1.28 / +3.06 | +0.103 | 2026 / 2.59% | 62.50% |
| Test | S5_THRESHOLD | A | 12,653.89 | 26.54% / 12.65% | -12.92% / 14.65% | 0.888 / 1.301 | 15 / 2 | 12,564.61 / 52.79% | 0.00 / 0.00 | -1.94 / +2.43 | +0.082 | 2026 / 2.60% | 62.50% |
| Test | S5_THRESHOLD | B | 12,630.64 | 26.31% / 12.54% | -12.92% / 14.65% | 0.882 / 1.292 | 15 / 2 | 12,545.59 / 52.80% | 18.82 / 0.23 | -1.98 / +2.38 | +0.081 | 2026 / 2.59% | 62.50% |
| Test | S5_THRESHOLD | C | 12,607.47 | 26.07% / 12.44% | -12.92% / 14.65% | 0.875 / 1.282 | 15 / 2 | 12,526.63 / 52.81% | 37.58 / 0.46 | -2.02 / +2.33 | +0.080 | 2026 / 2.57% | 62.50% |
| Test | S5_THRESHOLD | D | 12,576.68 | 25.77% / 12.30% | -12.92% / 14.65% | 0.867 / 1.268 | 15 / 2 | 12,501.44 / 52.83% | 62.51 / 0.77 | -2.07 / +2.27 | +0.078 | 2026 / 2.55% | 62.50% |

## Reproduction and limits

Use Python 3.12 with the pinned project requirements and the preserved local `data/prices.csv` and `data/manifest.json`. The runner rejects input data with a different snapshot hash and accepts a new output directory so the committed result files remain intact.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python.exe -m unittest discover -s tests -v
$out = Join-Path $env:TEMP ('quantlab-exp004-' + [guid]::NewGuid())
.venv\Scripts\python.exe -m experiments.EXP_004.run $out
```

The evidence covers a small, retrospectively chosen ETF universe and already examined historical periods. Parameter choices were frozen for this run. Generalization, statistical significance and live performance are untested. Daily marks omit intraday drawdowns, and adjusted opens, fractional fills and a flat bps schedule abstract from executable prices, spreads, taxes and liquidity. Returns use USD with no investor-level FX conversion or liquidation cost. The raw data remain local. [Configuration](config.json)

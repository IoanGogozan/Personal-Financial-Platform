# EXP_005 — Strategy robustness and profit attribution

**Technical verdict — PASS. Diagnostic verdict — ROBUST WITHIN SAMPLE (6/7).**

The full continuous path weakens the case for adding threshold rebalancing to equal-weight buy-and-hold. S5 remained profitable across the fixed threshold and composition checks, but earned **10.58% net CAGR** versus **11.42%** for S1 and **13.68%** for SPY buy-and-hold. These are previously examined historical periods.

## Executive summary

- **Profit sources.** Continuous S5 earned **$14,675.62** net. QQQ contributed **$5,200.48** (35.4%), SPY **$3,965.69** (27.0%), GLD **$3,722.21** (25.4%) and IWM **$2,536.06** (17.3%). TLT detracted **$748.82**. The percentages include that negative contribution.
- **Value of rebalancing.** S5 ended **$1,722.40 below S1** and **$16.05 below five-session S2**. S5 and S2 had seven and 452 post-entry rebalances, respectively, costing **$36.81** and **$167.85** including entry. S5's maximum drawdown was 0.56 percentage points smaller than S1's.
- **Instrument dependence.** All five reduced S5 portfolios earned positive CAGR. Removing QQQ had the largest adverse effect, reducing S5 CAGR to **8.42%**, down **2.16 percentage points**. Positive results persisted under each omission, while the return magnitude was sensitive to composition.
- **Rebalance dependence.** Skipping each S5 event in isolation increased terminal value by **$43.91 to $257.22** in the tested path. No individual skip reduced terminal value. The paths may interact, so these changes cannot be added.
- **Threshold stability.** All four neighboring thresholds were within **0.53 percentage points** of S5 CAGR, inside the predefined 1.5-point band. Every tested threshold fell short of continuous S1 CAGR. S5 remains the fixed reference.
- **Effect of preserving capital and positions.** S5 finished at **$24,675.62** continuously versus **$24,218.24** when the three reset-window returns are compounded as a diagnostic. S1 finished at **$26,398.02** continuously versus **$23,788.96** using the reset-window returns. The S5 advantage over S1 in the linked reset comparison reverses on the continuous path.
- **Complexity.** S5 did not justify added trading complexity relative to S1 on the continuous sample. Its small drawdown improvement came with lower CAGR and Sharpe, higher fees, and a longer time underwater. The favorable retrospective EXP_004 result remains valid for that reset window.
- **Worst historical experience.** S5 fell **26.44%** from its 8 November 2021 peak to 14 October 2022 and recovered on 27 March 2024, after **870 calendar days** and **597 underwater sessions**. Its worst 12-month window returned **−21.22%**. An episode that began on 27 August 2026 remained underwater at the cutoff.

## Baseline verification

Baseline commit `2da1b9118424608b42d89a959ab02d669e1a758e` matched local and remote `main`. All 36 existing tests passed. The original CSV and manifest match their audited SHA-256 checksums. All reported metrics from the 12 EXP_004 scenario B replays of S0, S1, S2 and S5 reconciled within relative tolerance 10⁻¹² and absolute tolerance 10⁻⁹. [AUDIT_001](../../AUDIT_001.md), [EXP_004](../EXP_004/REPORT.md)

## Frozen design and continuous results

The runner uses the audited local ETF snapshot only and reuses the EXP_004 execution and metrics functions. Orders enter at the first eligible open after a precommitted allocation, and subsequent signals use the previous close. S2 uses the preserved 27 December 2016 global cadence anchor. Threshold signals fire at or beyond the corresponding absolute weight band and execute at the next open. Positions are fractional, fully funded and valued at adjusted closes. Fees are 15 bps per side on actual notional, including entry. Cash earns zero and terminal positions remain invested. USD 10,000 is invested once per simulation. Continuous paths preserve units, cash and signal state on the validation and retrospective boundary dates. [Frozen configuration](config.json)

| Window | First session | Last session | Sessions |
|---|---|---|---:|
| Continuous | 2018-01-02 | 2026-12-24 | 2,258 |
| Development | 2018-01-02 | 2022-12-30 | 1,259 |
| Validation | 2023-01-03 | 2024-12-31 | 502 |
| Retrospective test | 2025-01-02 | 2026-12-24 | 497 |

| Variant | Continuous terminal equity | CAGR | Sharpe | Maximum drawdown | Post-entry rebalances | Fees |
|---|---:|---:|---:|---:|---:|---:|
| S0 · SPY buy-and-hold | $31,614.31 | 13.68% | 0.768 | −33.72% | 0 | $14.98 |
| S1 · equal-weight buy-and-hold | $26,398.02 | 11.42% | 0.806 | −27.00% | 0 | $14.98 |
| S2 · five-session | $24,691.67 | 10.59% | 0.796 | −25.92% | 452 | $167.85 |
| T3 · 3 pp | $24,672.31 | 10.58% | 0.793 | −25.82% | 15 | $47.27 |
| T4 · 4 pp | $24,862.94 | 10.68% | 0.800 | −26.44% | 11 | $45.21 |
| S5 · 5 pp | $24,675.62 | 10.58% | 0.791 | −26.44% | 7 | $36.81 |
| T6 · 6 pp | $25,366.52 | 10.93% | 0.809 | −26.43% | 6 | $39.50 |
| T7 · 7 pp | $25,744.66 | 11.11% | 0.816 | −26.51% | 4 | $32.35 |

The 32 fixed primary simulations and ten reduced-universe simulations are in [results.csv](results.csv). Each reduced row compares with its corresponding five-asset continuous strategy. The linked reset diagnostic compounds the three independently funded percentage returns onto a common USD 10,000 reference. It applies the reset strategies' fresh allocation and fee at each boundary, while the continuous path carries holdings and captures overnight returns at those boundaries. It is a comparison of accounting paths, with the continuous series representing a single uninterrupted holding history.

![Continuous net equity for SPY, equal buy-and-hold, periodic and threshold portfolios](continuous_equity.png)

![Net CAGR and rebalance counts across fixed threshold settings](threshold_sensitivity.png)

## Leave-one-out composition

Each row removes one instrument and assigns 25% to each remaining original ETF. Changes are relative to the respective five-asset portfolio, in percentage points of net CAGR. Changed weights and trigger paths mean these are composition-sensitivity diagnostics.

| Omitted ETF | S1 CAGR | S1 change | S5 CAGR | S5 change |
|---|---:|---:|---:|---:|
| SPY | 10.79% | −0.63 pp | 9.74% | −0.84 pp |
| QQQ | 8.90% | −2.52 pp | 8.42% | −2.16 pp |
| IWM | 12.20% | +0.78 pp | 11.17% | +0.59 pp |
| TLT | 13.41% | +1.99 pp | 13.35% | +2.77 pp |
| GLD | 11.39% | −0.03 pp | 10.07% | −0.51 pp |

## Attribution and event diagnostics

Gross mark-to-market profit sums two legs per instrument and session. Units carried from the prior close earn the move from prior close to open. Units held after execution earn the move from open to close. Purchases and sales transfer capital, and the order journal allocates fees by instrument. Initial allocation is the post-fee opening notional. Actual close weights drive the weight summaries. Adjusted-price proxies already incorporate distributions and splits. With zero cash interest, the cash contribution is zero and the cash row reports the numerical reconciliation residual separately. All three absolute differences were below USD 0.000001, within the USD 0.01 limit. [asset_contributions.csv](asset_contributions.csv)

| Instrument | S1 net profit | S2 net profit | S5 net profit |
|---|---:|---:|---:|
| SPY | $4,322.86 | $4,009.26 | $3,965.69 |
| QQQ | $7,198.09 | $5,172.13 | $5,200.48 |
| IWM | $1,907.29 | $2,862.80 | $2,536.06 |
| TLT | −$355.79 | −$774.46 | −$748.82 |
| GLD | $3,325.56 | $3,421.94 | $3,722.21 |
| Total, before display rounding | $16,398.02 | $14,691.67 | $14,675.62 |

![Net USD contribution by instrument and portfolio](instrument_contributions.png)

Each counterfactual skips only the listed open fill, then applies the original rule starting at that session's close to the revised holdings. A later close may trigger a new fill. All seven results matched a separate verification that suppressed the corresponding close signal in the EXP_004 runner. The seven paths are separate from the 42 main runs. Changes below equal skipped path minus original path. Positive drawdown changes mean a shallower loss. [rebalance_events.csv](rebalance_events.csv), [counterfactuals.csv](counterfactuals.csv)

| Signal | Execution | Trigger | Terminal change | CAGR change | Drawdown change |
|---|---|---|---:|---:|---:|
| 2020-03-09 | 2020-03-10 | IWM | +$247.35 | +0.123 pp | +0.057 pp |
| 2020-12-02 | 2020-12-03 | TLT | +$257.22 | +0.128 pp | +0.077 pp |
| 2022-04-13 | 2022-04-14 | TLT | +$212.36 | +0.106 pp | −0.019 pp |
| 2024-03-13 | 2024-03-14 | TLT | +$203.27 | +0.101 pp | 0.000 pp |
| 2025-03-27 | 2025-03-28 | GLD | +$222.73 | +0.111 pp | 0.000 pp |
| 2026-01-26 | 2026-01-27 | GLD | +$96.86 | +0.048 pp | 0.000 pp |
| 2026-11-23 | 2026-11-24 | GLD | +$43.91 | +0.022 pp | 0.000 pp |

## Market conditions and investor experience

Annual returns are computed from uninterrupted daily equity and use the prior year's closing wealth when available. The 2026 calendar year is partial through 24 December. Rolling lengths use complete calendar month-end observations, ending in November 2026. The 12-month statistic is cumulative and the 36-month statistic is annualized. Benchmark win rates compare the same dated windows using strict outperformance. The 95 twelve-month and 71 thirty-six-month windows per strategy overlap and are dependent observations. [annual_results.csv](annual_results.csv), [rolling_returns.csv](rolling_returns.csv)

| Continuous S5 diagnostic | 12 months | 36 months |
|---|---:|---:|
| Worst return, cumulative or annualized as applicable | −21.22% | +1.99% annualized |
| Worst window, start and end observations | 2021-12-31 to 2022-12-30 | 2020-10-30 to 2023-10-31 |
| Windows beating S1 | 27.37% | 36.62% |
| Windows beating S0 | 35.79% | 2.82% |

S5's worst calendar year was 2022 at −21.22%. Its deepest drawdown was also its longest underwater episode. S1 recovered from its deepest loss 33 calendar days earlier, on 23 February 2024. SPY's deepest drawdown was larger at 33.72% in 2020. At cutoff, S5's 2026 episode had a 12.83% trough, spanned 119 calendar days and remained unrecovered. Peak-to-recovery days and sessions strictly below the prior high are recorded separately. Open episodes retain a blank recovery date and a censoring flag.

![Continuous drawdowns from each portfolio's high-water mark](continuous_drawdown.png)

![Calendar-year returns for the continuous benchmark and rebalanced sequences](calendar_year_returns.png)

## Predefined diagnostic gates

| Gate | Observation | Result |
|---|---:|---|
| S5 net CAGR ≥ 8% | 10.58% | PASS |
| S5 maximum drawdown magnitude ≤ 30% | 26.44% | PASS |
| S5 annualized Sharpe ≥ 0.70 | 0.791 | PASS |
| S5 net CAGR exceeds S1 | 10.58% vs 11.42% | FAIL |
| At least three neighboring CAGRs within 1.5 pp of S5 | 4 of 4 | PASS |
| No skipped event reduces terminal equity by more than 5% of original | Largest loss 0.00% | PASS |
| At least four reduced S5 universes with positive CAGR | 5 of 5 | PASS |

The diagnostic label counts fulfilled gates. Gate 4 is the direct comparison required to establish a continuous net CAGR advantage over the simpler equal-weight portfolio, and it failed. The gates are exploratory. The data are from a small retrospectively chosen universe, and the periods were previously examined. No independent out-of-sample validation or threshold reselection took place. Adjusted opening fills, fractional positions and flat fees also abstract from executable prices, market impact and taxes. [robustness_gates.csv](robustness_gates.csv)

## Reproduction and checks

From the repository root, with Python 3.12, pinned project dependencies and the original local data files:

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python.exe -m unittest discover -s tests -v
$out = Join-Path $env:TEMP ('quantlab-exp005-' + [guid]::NewGuid())
.venv\Scripts\python.exe -m experiments.EXP_005.run $out
```

The complete suite passed **45 tests**, including nine new tests covering uninterrupted state, 25% allocations, fixed thresholds, attribution, conditional rebalances, rolling returns, censored recoveries, deterministic CSVs and invariance to changed future prices. Historical checks reconciled all 42 main records, 72 annual slices, 1,328 rolling observations, the three attribution ledgers and seven separate paired counterfactuals. Figures use only simulated equity and derived metrics. No raw prices or prior artifacts were changed or added to Git.

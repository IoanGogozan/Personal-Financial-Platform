# EXP_002 — Nordnet Norway execution realism

**Date** 27 December 2026

**Technical verdict** BLOCKED

**Economic verdict** INCONCLUSIVE

The offline execution and comparison code passed its tests. The available sources did not establish a complete, verified Oslo corporate-action ledger or provide the history needed to run the frozen research periods. No historical performance is reported. [results.csv](results.csv) contains the output schema and zero result rows.

## Baseline and commits

The workspace had no Git history before the experiment. The audited baseline was imported and pushed as [d2acbfd](https://github.com/IoanGogozan/Personal-Financial-Platform/commit/d2acbfd7d887ff8215124908cb88325c9cb5cc8f). All 12 baseline tests passed before any changes. [AUDIT_001](../../AUDIT_001.md) records the earlier reproduction of all 42 archived simulations. The source files, UI, strategies and data were preserved. The public repository carries the source, audit and provenance while the original price file and archived exports remain on the local machine.

| Preserved local artifact | SHA-256 |
|---|---|
| Original price CSV | `e1ece472228fa96f71d7b0001392b3372f88ae693807fc8370c0c56b095106fa` |
| Original data manifest | `61437e636b99f0e472c727f285fd3a0249c18987c59978c1f4f2a7a1066f6f59` |
| Archived baseline metrics | `200390d98c1e6c266c880fd125611a553f40957069a254e9bb1d63070d71eeea` |
| Archived HTML report | `172aca2a42eb7c05d0c0e90356d17153d1dad8fc014b542cdec47e8e295059db` |

The pilot and fee assumptions were frozen in [9421faa](https://github.com/IoanGogozan/Personal-Financial-Platform/commit/9421faa), the execution model was introduced in [93a5645](https://github.com/IoanGogozan/Personal-Financial-Platform/commit/93a5645), and the tested comparison runner is [9f41b06](https://github.com/IoanGogozan/Personal-Financial-Platform/commit/9f41b0656115d941646a2e5de8f78be1501422c8).

## Broker fee and instruments

Nordnet Norway's official price list, accessed 27 December 2026, lists **0.049% with a NOK 79 minimum** per order for Normal on Oslo Børs. One simulated fill is one order on the buy or sell side. The commission is `max(fill_notional × 0.00049, 79)`. The percentage exceeds the minimum above approximately NOK 161,224.49. The published schedule is applied as a constant scenario. Historical fees were not verified. Other customer tiers and the separately listed surcharge for broker algorithmic order types are outside the simulated standard-order scenario. [Nordnet Norway price list](https://www.nordnet.no/kundeservice/prisliste)

The rule was frozen before strategy performance was calculated. It selects one established, liquid Norwegian issuer in each of banking, energy, metals, telecommunications and fertilizers from Nordnet's published Oslo stock list. The common shares are listed in NOK on Oslo Børs main market (XOSL) and appear on Nordnet. This is a present-day pilot drawn from surviving listings. Specific ASK eligibility was not confirmed through an account, and the simulation assumes no account type. [Nordnet Oslo stock list](https://www.nordnet.no/aksjer/kurser), [Nordnet ASK eligibility](https://www.nordnet.no/faq/kontotyper/aksjesparekonto/hva-kan-jeg-investere-i-pa-aksjesparekonto)

| Ticker | ISIN | Exchange listing | Nordnet |
|---|---|---|---|
| DNB | NO0010161896 | [Euronext](https://live.euronext.com/en/product/equities/NO0010161896-XOSL) | [DNB Bank](https://www.nordnet.no/aksjer/kurser/dnb-bank-dnb-xosl) |
| EQNR | NO0010096985 | [Euronext](https://live.euronext.com/en/product/equities/NO0010096985-XOSL) | [Equinor](https://www.nordnet.no/aksjer/kurser/equinor-eqnr-xosl) |
| NHY | NO0005052605 | [Euronext](https://live.euronext.com/en/product/equities/NO0005052605-XOSL) | [Norsk Hydro](https://www.nordnet.no/aksjer/kurser/norsk-hydro-nhy-xosl) |
| TEL | NO0010063308 | [Euronext](https://live.euronext.com/en/product/equities/NO0010063308-XOSL) | [Telenor](https://www.nordnet.no/aksjer/kurser/telenor-tel-xosl) |
| YAR | NO0010208051 | [Euronext](https://live.euronext.com/en/product/equities/NO0010208051-XOSL) | [Yara International](https://www.nordnet.no/aksjer/kurser/yara-international-yar-xosl) |

## Data available and blockers

- The exchange's public, non-adjusted CSV download returned 509 dated rows per current ISIN. Across all five securities, 499 dates from 30 December 2024 to 23 December 2026 had positive open, close and trade counts, with identical dates and no duplicates. Ten rows per instrument lacked a positive open. The 24 December 2026 row, for example, carried forward a close with zero trades, and the exchange calendar confirms Oslo was closed. The date checks do not independently establish an exhaustive session calendar for the full protocol. Raw response hashes and source URLs are in [data_manifest.json](data_manifest.json). [Exchange download form](https://live.euronext.com/en/popout-page/getHistoricalPrice/NO0010096985-XOSL), [Oslo trading calendar](https://www.euronext.com/en/trading/trading-hours-holidays)
- The export’s advertised two-year window left development uncovered and validation with one usable session. The 126-session momentum prerequisite first becomes available at the 4 July 2025 close in that window. The public export for predecessor DNB ASA, ISIN NO0010031479, contained zero prices. DNB Bank ASA began trading on 2 July 2021 following a one-for-one share exchange. A historical DNB series spanning that event requires independently sourced predecessor prices and a verified mapping. [DNB merger completion](https://www.ir.dnb.no/press-and-reports/press-releases/completion-intragroup-merger-1929984), [ICE ISIN and share ratio notice](https://www.ice.com/publicdocs/liffe/corporate_actions/2021/CA-2021-368-Lo.pdf)
- Issuer sources confirm cash distributions, but a complete ledger with NOK entitlements, ex-dates, pay dates and split or other capital-event terms across the five securities was not verified. The adjusted CSVs for DNB, NHY, TEL and YAR were byte-identical to the unadjusted downloads despite cash distributions. They cannot be used as verified dividend-adjusted signals. Euronext documents a separate corporate actions and dividends service. The raw exports inspected in this experiment are retained locally under `local_data/euronext/`. [Euronext corporate actions](https://live.euronext.com/en/datashop/corporate-actions), [Equinor dividend history](https://www.equinor.com/investors/our-dividend), [Hydro dividend history](https://www.hydro.com/en/global/investors/the-hydro-share/dividend-data/), [Telenor dividend history](https://www.telenor.com/investors/shareholder-centre/dividend/), [Yara dividend history](https://www.yara.com/investor-relations/share-and-debt-information/dividends/)

## Execution and comparison

The runner targets NOK 50,000, long-only whole shares and separate buy and sell commissions. It rounds target positions down using unadjusted opens, sells first, prioritizes buys in frozen ticker order and limits buys by remaining cash and fee. Slippage is adverse to each side and scales with the unadjusted open. Trades require positive quantities and nonnegative resulting cash. Splits apply before trading and preserve whole units for integral entitlements. The runner rejects fractional split settlements and ambiguous same-session split and dividend events unless handled by a verified treatment in a future data/model revision. Cash dividends are earned on ex-date from shares already held and become spendable on payment. Same-session sale proceeds can fund buys. Open fills and broker settlement availability are approximations. Taxation, currency conversion, interest, market impact and terminal liquidation are excluded.

The runner reuses the original Equal Weight and Momentum 126 + Trend implementations with a five-session cadence and two momentum slots. The comparator buys the five securities at equal target weights on the first eligible open and holds. Cash earns zero interest. Reset capital, source frames, date windows and sizing rules are shared across scenarios. Executed quantities may differ when the fees consume cash. The momentum challenger was identified retrospectively and remains exploratory. [Frozen configuration](config.json)

| Scenario | Commission | Slippage per side |
|---|---|---:|
| A | Zero | 0 bps |
| B | Nordnet Normal | 0 bps |
| C | Nordnet Normal | 10 bps |
| D | Nordnet Normal | 25 bps |

At NOK 10,000 per order, the minimum is 0.79% of order value per side. The simple round-trip hurdle for unchanged notional is approximately 1.58% in B, 1.78% in C and 2.08% in D, before any other frictions. That illustrates cost sensitivity at the proposed account size. The effect on each strategy's excess return remains unmeasured.

## Verification and reproduction

| Verification | Result |
|---|---|
| Baseline suite before experiment | 12 passed, 0 failed |
| New execution and comparison tests | 7 passed, 0 failed |
| Complete suite | 19 passed, 0 failed |
| Historical strategy performance | Blocked at data verification |

Tests cover minimum and proportional commission, entry and exit, rounding, insufficient cash, cash preservation, ex-date entitlement and payment, splits, slippage, next-session execution, invariance to altered future inputs and deterministic comparison export. The flat-price comparison fixture tests the calculations without contributing observations to the economic verdict.

Run the tests from the repository root with `python -m unittest discover -s tests -v` on Python 3.12 with the pinned requirements. The baseline tests require the preserved local `data/prices.csv` matching the SHA-256 above.

The offline runner accepts a verified local bundle and writes a new file, for example `python -m experiments.EXP_002.run PATH_TO_VERIFIED_BUNDLE PATH_TO_NEW_RESULTS.csv`. It requires the following bundle files.

| File | Required content |
|---|---|
| `manifest.json` | Human-verified status, exact ordered symbols from config, XOSL, NOK, sources, unadjusted price basis, corporate-action completeness, ordered verified sessions and SHA-256 for each CSV |
| `prices.csv` | `date,symbol,open,close,signal_close`. `open` and `close` are unadjusted. `signal_close` is an adjusted series verified for causal use. Supply pre-period sessions for signal warm-up. |
| `dividends.csv` | `symbol,ex_date,pay_date,nok_per_share`. Consolidate distributions for the same symbol and ex-date after verifying identical payment terms. |
| `splits.csv` | `symbol,date,ratio`, with exact ratios such as `2/1`. Supply a header-only file only if the source verifies no splits. |

Period and annual rows include equity, returns, risk, commission, slippage, order statistics, turnover, cash allocation and excess return against the same-scenario benchmark. The zero-cost return and the change from it quantify the cost impact, including any differences caused by affordability. Annual slices carry forward prior-year equity. Turnover divides traded notional by starting equity for the slice. The available source artifacts do not yet constitute a runnable bundle.

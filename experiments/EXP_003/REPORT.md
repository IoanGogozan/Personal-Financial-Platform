# EXP_003 — Free historical data feasibility

**Technical verdict** BLOCKED

**Economic verdict** NOT EVALUATED

No authorized free candidate was established for the complete frozen experiment. Euronext's preserved exports provide usable reference prices for 499 sessions per instrument. Development is uncovered, validation has one reference session per instrument, and no complete corporate-action ledger or historical DNB price mapping was verified. No dataset was approved and no historical strategy comparison was run.

Investigation date 27 December 2026, approximately 10 minutes of elapsed investigation and reporting time, within the 120-minute limit. Incremental expenditure was NOK 0. The baseline was commit [0f31a7f](https://github.com/IoanGogozan/Personal-Financial-Platform/commit/0f31a7f) and all 19 existing tests passed before changes. The frozen universe, XOSL main market, NOK currency, NOK 50,000 capital and all three original research periods remain in [config.json](config.json). [AUDIT_001](../../AUDIT_001.md) and [EXP_002](../EXP_002/REPORT.md) describe the preserved baseline.

## Provider investigation

| Source | Result |
|---|---|
| Yahoo Finance via yfinance 1.9.0 | Installed in a separate environment and checked the local history signature. The planned daily request was 2017-01-01 inclusive to 2026-12-24 exclusive for DNB.OL, EQNR.OL, NHY.OL, TEL.OL and YAR.OL, using `auto_adjust=False`, `actions=True`, `repair=False` and `keepna=True`. Yahoo's terms require express prior permission for automated collection and its supported historical CSV download requires a paid plan. No such permission or plan was available under the experiment constraints, so no yfinance requests were sent. [Yahoo terms](https://legal.yahoo.com/ie/en/yahoo/terms/otos/index.html), [Yahoo download requirements](https://help.yahoo.com/kb/account/account-security-sln2311.html), [yfinance history parameters](https://ranaroussi.github.io/yfinance/reference/yfinance.price_history.html) |
| Stooq | Sole fallback. Public catalog inspection encountered a JavaScript browser check. Standard browser inspection surfaced a consent interface and did not establish a usable XOSL history or permission for the five listed share classes. No bulk requests or workarounds were attempted. [Catalog](https://stooq.com/db/h/), [Equinor symbol probe](https://stooq.com/q/?s=eqnr.no) |
| Existing Euronext exports | Used the archived exchange downloads as the independent reference. The original current listings map to the exact ordinary share ISINs in the frozen configuration and the EXP_002 manifest. No candidate-provider share-class, venue or currency mapping could be accepted without an actual candidate. [Exchange download form](https://live.euronext.com/en/popout-page/getHistoricalPrice/NO0010096985-XOSL), [Reference provenance](../EXP_002/data_manifest.json) |

There are no Yahoo or Stooq upstream response files and no library-transformed candidate exports. The Euronext files are preserved original CSV responses. Their retrieval date, available timestamp precision and SHA-256 records are documented in [data_manifest.json](data_manifest.json). The local raw files and any candidate bundle remain ignored by Git. A future authorized Yahoo export still needs execution price verification. Disabling yfinance's adjustment leaves any upstream split normalization or other restatements in place. [Yahoo adjusted-close methodology](https://in.help.yahoo.com/kb/adjusted-close-sln28256.html)

## Coverage and price checks

The rule-based calendar covers 2,505 sessions from 2017-01-01 through the frozen cutoff. It includes half sessions and excludes full closures. It exactly matched the XOSL dates from exchange-calendars 4.13.4 over this window. Official schedules confirm Oslo was closed on 24 and 25 December 2026, making 23 December the last eligible session before the cutoff. The library cross-check corroborates the calendar rules. It is not a separately obtained historical session tape. [Oslo migration rules](https://connect2.euronext.com/sites/default/files/it-documentation/Oslo_Bors_Migration%20Guidelines%20-%20v2.4.1_1.pdf), [Euronext calendars](https://www.euronext.com/en/trading/trading-hours-holidays), [Oslo 2023–2025 calendar](https://live.euronext.com/en/media/521/download), [Oslo 2026–2028 calendar](https://live.euronext.com/en/media/1901/download)

Counts below are **per instrument** and apply equally to DNB, EQNR, NHY, TEL and YAR. [coverage.csv](coverage.csv) records each instrument and year separately.

| Period | Expected sessions | Eligible Euronext rows | Candidate rows |
|---|---:|---:|---:|
| Warm-up year 2017 | 251 | 0 | 0 |
| Development, 2018–2022 | 1,255 | 0 | 0 |
| Validation, 2023–2024 | 501 | 1 | 0 |
| Retrospective test, 2025–2026 cutoff | 498 | 498 | 0 |

The scan validated hashes and examined all 2,495 eligible instrument-date reference rows. Each instrument had ten exchange rows on closed days with no trades, no positive-trade rows off-calendar, and no non-trading placeholders on expected sessions within the archived reference span. The eligible dates are identical across the five symbols and have positive open and close prices. Independent candidate comparisons cover **0 of 2,495 reference rows** because no candidate prices were obtained. The result is missing validation evidence, with no measured candidate price agreement.

As a source diagnostic, all 2,495 adjusted and unadjusted exchange row pairs were checked at the NOK 0.01 absolute tolerance for open and close. DNB, NHY, TEL and YAR exports are byte-identical across the two settings despite documented dividends. EQNR has 31 differing sessions in both fields, from 30 December 2024 through 12 February 2025. The change ends immediately before the 13 February ex-date. This timing suggests an adjustment but does not establish the factor's complete semantics or provide a total-return history. [discrepancies.csv](discrepancies.csv) lists the 62 field differences and explicit blockers without publishing quote values. [Equinor ex-date notice](https://www.equinor.com/news/20250213-ex-dividend-third-quarter-2024)

## Corporate-action evidence

| Instrument | Verified examples and remaining gaps |
|---|---|
| DNB | The issuer confirms the predecessor traded last on 1 July 2021, temporarily as DNBH, and the successor first traded on 2 July under ISIN NO0010161896. The exchange ratio was one share for one share and VPS delivery was scheduled for 6 July. The predecessor export has zero price rows. Neither the unadjusted price mapping nor the simulated holding and sale treatment through delivery is verified. The issuer lists distribution of NOK 9 for FY2020 in November 2021. This establishes that fiscal-year labels cannot determine payment dates. A complete DNB event ledger is unavailable. [Merger and delivery terms](https://www.ir.dnb.no/press-and-reports/press-releases/information-regarding-intragroup-merger-and-listing-dnb-bank-asa), [FY2020 distribution](https://ir.dnb.no/press-and-reports/press-releases/dnb-bank-asa-cash-dividend-2020-key-information-1956486), [FY2025 distribution](https://live.euronext.com/en/products/equities/company-news/2026-04-22-shares-dnb-bank-asa-will-be-quoted-ex-dividend-today) |
| EQNR | The 2018 Statoil-to-Equinor ticker change retained the ISIN. The 13 February 2025 ex-date covered both ordinary and extraordinary components, totaling NOK 7.8274, published 20 February and payable 28 February. The final NOK amount was unavailable at the ex-date close. The 2017 scrip alternative also requires verified cash-election treatment across warm-up. Full ex-date, payment-date, capital-event and causal adjustment coverage remain unavailable. [Ticker notice](https://www.equinor.com/news/archive/16may2018-changes-name-equinor), [NOK entitlement](https://www.equinor.com/no/nyheter/20250220-kontantutbytte-per-aksje-q3-2024), [2017 scrip terms](https://www.equinor.com/news/archive/information-dividend-scrip-second-quarter-2017) |
| NHY | Issuer history identifies ordinary and special distributions, including concurrent ordinary and special payments in May 2022. The 2026 AGM approved NOK 3.00, ex 8 May and payable 19 May. This verifies individual cash events. Complete split and other capital-action coverage remains unverified. [Dividend history](https://www.hydro.com/en/global/investors/the-hydro-share/dividend-data/), [2026 AGM notice](https://live.euronext.com/en/products/equities/company-news/2026-05-07-norsk-hydro-minutes-annual-general-meeting-2026) |
| TEL | Issuer announcements identify the 2026 tranches of NOK 5.00 and NOK 4.70, with ex-dates 20 May and 15 October and scheduled payment dates 2 June and 27 October. A complete time-series ledger and capital-event reconciliation remain unavailable. [Issuer terms](https://live.euronext.com/en/products/equities/company-news/2026-02-06-key-information-relating-proposed-cash-dividend-telenor), [October ex-date](https://newsweb.oslobors.no/message/684103) |
| YAR | Issuer history and release identify the NOK 22.00 dividend, ex 13 May and payable 28 May 2026. The public summary supplies historical record and payment dates, but does not list each ex-date. Split, reverse-split and other capital-event coverage remain unverified. [Dividend history](https://www.yara.com/investor-relations/share-and-debt-information/dividends/), [2026 ex-date](https://www.yara.com/corporate-releases/key-information-related-to-proposed-cash-dividend-to-be-paid-by-yara-international-asa5/) |

No missing event was treated as proof of absence. No standalone signal prices were built. A verified candidate would keep unadjusted execution prices separate from signal prices and apply each documented share-count change and distribution once. Any signal adjustment requires evidence of when the relevant terms, including final NOK amounts, became available. The official exchange service is an additional corporate-action reference, but the complete historical ledger was not obtained for free. [Oslo corporate actions catalog](https://live.euronext.com/en/datashop/corporate-actions)

## Acceptance gate

| Required check | EXP_003 finding |
|---|---|
| Five frozen XOSL/NOK ordinary-share identities | Exchange reference verified. Candidate mapping unavailable. |
| Complete development, validation and retrospective periods | Blocked by source history and absent candidate. |
| 127 consecutive warm-up sessions immediately before development | Blocked by source history and absent candidate. |
| Positive finite execution prices, no missing or duplicate required rows, no fabricated or forward-filled quotes | Reference eligible rows pass the applicable structural checks. Candidate checks could not run. |
| No unresolved material candidate/reference price discrepancies | Zero candidate/reference overlaps were available for comparison. |
| Verified dividends, splits and other capital actions | Selected issuer events established. Complete reconciliation blocked. |
| DNB historical continuity and executable treatment | Issuer merger facts established. Price mapping and treatment blocked. |
| Candidate provenance, reproducible hashes and EXP_002 compatibility | Reference hashes reproduced. Compatible candidate absent. |

The standalone validator derives expected dates independently of the submitted session list and checks all three periods before checking continuous warm-up. It verifies hashes of input files and local source evidence, and independently compares the entire available exchange overlap. Corporate-action and causal-adjustment reviews require traceable evidence and human review of their substance. The validator accepts the EXP_002 input structure with status `CANDIDATE` and never writes `VERIFIED`. The EXP_002 loader requires `VERIFIED`, which is reserved for later manual approval. No research logic, UI or original runner was modified.

## Reproduction

From the repository root with the existing Python 3.12 environment and locally preserved input artifacts:

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python.exe -m unittest discover -s tests -v
$out = Join-Path $env:TEMP ('quantlab-exp003-review-' + [guid]::NewGuid())
New-Item -ItemType Directory $out | Out-Null
.venv\Scripts\python.exe -m experiments.EXP_003.compare experiments/EXP_002/local_data/euronext $out
Get-FileHash (Join-Path $out 'coverage.csv'), (Join-Path $out 'discrepancies.csv')
.venv\Scripts\python.exe -m experiments.EXP_003.validate experiments/EXP_003/local_data/candidate experiments/EXP_002/local_data/euronext
```

The last command returns exit code 2 for the current investigation because no candidate manifest exists. An authorized bundle may be placed at that ignored local path for future validation. The bundle requires the three CSVs and base manifest documented in EXP_002, supplemented by per-symbol `identities` and `action_reviews`, `dnb_continuity`, `evidence` entries with `file`, `sha256` and `source`, and the price and signal provenance fields documented by the gate. [Validator source](validate.py)

The calendar cross-check requires only `exchange-calendars==4.13.4` in a separate Python environment. Its reproduction compares the ordered outputs of `get_calendar("XOSL", start="2017-01-01", end="2026-12-26").sessions.strftime("%Y-%m-%d").tolist()` and `oslo_sessions("2017-01-01", "2026-12-26")`.

All **26 tests passed**, comprising 19 baseline tests and seven validator tests. The tests cover complete fixture acceptance, deleted sessions, a missing research period, incorrect share listing identity, a truncated warm-up, unresolved actions, reverse-split rejection, DNB continuity and an invalid price. Fixture acceptance tests the implementation only.

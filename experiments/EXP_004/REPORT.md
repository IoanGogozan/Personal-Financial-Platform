# EXP_004 — Portfolio rebalancing and cost efficiency

## Baseline verification

Baseline commit `91ede510fc1ab998df8eb4e97fa82a6b14e196ec` matched local and remote `main`. All 26 pre-existing tests passed. The preserved price CSV SHA-256 was `e1ece472228fa96f71d7b0001392b3372f88ae693807fc8370c0c56b095106fa` and the preserved manifest SHA-256 was `61437e636b99f0e472c727f285fd3a0249c18987c59978c1f4f2a7a1066f6f59`. Both match the audit. The experiment uses only the frozen ETF series. [AUDIT_001](../../AUDIT_001.md), [EXP_002](../EXP_002/REPORT.md), [EXP_003](../EXP_003/REPORT.md)

The audited engine sizes fractional positions from post-fee capital, executes scheduled close signals at the next open and marks positions at adjusted closes. The same accounting and price conventions apply here. Adjusted prices are historical total-return proxies. Execution at the reported open, fractional fills and flat transaction fees simplify execution. End-of-period positions are valued at the close without a liquidation trade.

## Verification

All 35 tests passed before the historical grid, including nine new tests for drift, the periodic schedules, both inclusive threshold boundaries, next-open timing, unchanged holdings, proportional costs, initial costs, nonnegative cash, future-price invariance, selection tie-breaks, annual continuity and deterministic CSV generation.

At 15 bps, the weekly implementation reproduces the audited Equal Weight equity curves, execution dates, signal dates and journal costs across all three periods when it uses the audited initial-entry policy. EXP_004 enters every strategy at the first available open using a precommitted initial allocation. The audit instead waits for the next scheduled weekly fill where needed. The comparison below isolates the entry policy difference. All later weekly signals keep the audited five-session anchor from the 27 December 2016 close.

| Period | Available ETF sessions | EXP_004 entry | Audited weekly entry |
|---|---:|---|---|
| Development | 1,259 | 2018-01-02 | 2018-01-03 |
| Validation | 502 | 2023-01-03 | 2023-01-05 |
| Retrospective test | 497 | 2025-01-02 | 2025-01-02 |

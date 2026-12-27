# EXP_007 — Relative momentum and asset rotation

## Baseline verification

Local and remote baseline `33041439f76945a12b271a1cc1c9ed22dafdd7f0` matched. All 54 tests passed and both original dataset hashes matched the audit. Independent EXP_006 scenario B replays on 2018-01-02 through 2026-12-24 reproduced the stored equity, CAGR, drawdown and Sharpe within numerical tolerance. SPY returned 13.68% CAGR at −33.72% drawdown and equal buy-and-hold returned 11.42% at −27.00%. [AUDIT_001](../../AUDIT_001.md), [EXP_004](../EXP_004/REPORT.md), [EXP_005](../EXP_005/REPORT.md), [EXP_006](../EXP_006/REPORT.md)

The original ETF momentum rules scheduled five-session decisions, accepted positive scores only, used two slots and could leave residual cash. The 126-session rule also required the asset to be above its 100-session moving average. EXP_007 ranks all five ETFs monthly, explicitly includes negative scores, uses fixed Top 1–3 or composite Top 2 allocations and targets fully invested exposure.

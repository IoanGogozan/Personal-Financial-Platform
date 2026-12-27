# EXP_004 — Portfolio rebalancing and cost efficiency

## Baseline verification

Baseline commit `91ede510fc1ab998df8eb4e97fa82a6b14e196ec` matched local and remote `main`. All 26 pre-existing tests passed. The preserved price CSV SHA-256 was `e1ece472228fa96f71d7b0001392b3372f88ae693807fc8370c0c56b095106fa` and the preserved manifest SHA-256 was `61437e636b99f0e472c727f285fd3a0249c18987c59978c1f4f2a7a1066f6f59`. Both match the audit. The experiment uses only the frozen ETF series. [AUDIT_001](../../AUDIT_001.md), [EXP_002](../EXP_002/REPORT.md), [EXP_003](../EXP_003/REPORT.md)

The audited engine sizes fractional positions from post-fee capital, executes scheduled close signals at the next open and marks positions at adjusted closes. The same accounting and price conventions apply here. Adjusted prices are historical total-return proxies. Execution at the reported open, fractional fills and flat transaction fees simplify execution. End-of-period positions are valued at the close without a liquidation trade.

# EXP_008 — Cryptocurrency spot strategy research

## Baseline and data verification

Local and remote main matched baseline `7287b4fa0bbf935e5071771f0583f48f9fde1727`. The complete baseline suite passed 62 tests. The local original price CSV and manifest matched the audited hashes. [AUDIT_001](../../AUDIT_001.md)

| Symbol | First observation | Last observation | Rows | Weekend rows | Missing days | Duplicates | Invalid or nonpositive opens or closes |
|---|---|---|---:|---:|---:|---:|---:|
| BTC-USD | 2016-12-27 | 2026-12-26 | 3,652 | 1,043 | 0 | 0 | 0 |
| ETH-USD | 2017-11-09 | 2026-12-26 | 3,335 | 953 | 0 | 0 | 0 |

Both CSV fields, open and close, are available for every day of each series. Their common segment has 3,335 consecutive dates including all weekends and holidays. The loader does not align crypto to the ETF calendar or fill missing prices. The snapshot converter retains the provider-adjusted close and multiplies raw open by the adjusted-to-raw close ratio, then normalizes the provider timestamp and stores only a date. The audit interprets the crypto date labels as UTC daily bars. Original JSON payloads, upstream timestamps, exchange-timezone metadata and raw prices are unavailable for independent verification. Yahoo bars are reference quotes with no venue-specific execution guarantee. [Source manifest](../../data/manifest.json)

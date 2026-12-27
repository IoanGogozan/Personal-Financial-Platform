import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from engine import simulate
from market_data import load_market


class AuditRegressions(unittest.TestCase):
    def setUp(self):
        self.dates = pd.date_range("2020-01-01", periods=5)
        prices = pd.DataFrame({"A": [100.0] * 5}, index=self.dates)
        self.data = {"open": prices, "close": prices}

    def test_stale_signal_is_not_replayed_at_period_start(self):
        weights = pd.DataFrame({"A": [1.0, 1.0]}, index=self.dates[[0, 3]])
        simulation = simulate(self.data, weights, self.dates[2], self.dates[4])
        self.assertEqual(simulation.curve.cash.iloc[0], 10000)
        self.assertEqual(simulation.trades.date.tolist(), [self.dates[4]])
        self.assertEqual(simulation.trades.signal_date.tolist(), [self.dates[3]])

    def test_benchmark_can_enter_at_first_available_open(self):
        simulation = simulate(self.data, None, self.dates[0], self.dates[-1],
                              benchmark=True)
        self.assertEqual(simulation.trades.date.tolist(), [self.dates[0]])
        self.assertTrue(pd.isna(simulation.trades.signal_date.iloc[0]))
        self.assertAlmostEqual(simulation.metrics["costs"], 10000 * .0015 / 1.0015)

    def test_loader_rejects_snapshot_truncated_against_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            csv = path / "prices.csv"
            csv.write_text(
                "date,symbol,open,close,volume\n"
                "2020-01-01,BTC-USD,100,100,10\n"
                "2020-01-01,ETH-USD,100,100,10\n"
                "2020-01-02,BTC-USD,100,100,10\n"
                "2020-01-02,ETH-USD,100,100,10\n"
                "2020-01-03,BTC-USD,100,100,10\n",
                encoding="utf-8",
            )
            manifest = {
                "csv_sha256": hashlib.sha256(csv.read_bytes()).hexdigest(),
                "cutoff": "2020-01-03",
                "assets": [
                    {"symbol": symbol, "rows": 3, "from": "2020-01-01",
                     "through": "2020-01-03", "currency": "USD"}
                    for symbol in ("BTC-USD", "ETH-USD")
                ],
            }
            (path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "ETH-USD"):
                load_market("Crypto", path)

import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from experiments.EXP_008.run import (
    CONFIG, run_experiment, simulate, target_weights, validate_calendar, weekly_signals, window_grid,
    write_results,
)


class CryptoSpotTests(unittest.TestCase):
    def setUp(self):
        self.config = copy.deepcopy(CONFIG)
        self.config["windows"] = {
            "Continuous": ["2019-09-01", "2020-04-30"],
            "Development": ["2019-09-01", "2019-10-31"],
            "Validation": ["2019-11-01", "2019-12-31"],
            "Retrospective test": ["2020-01-01", "2020-04-30"],
        }
        self.dates = pd.date_range("2019-01-01", "2020-04-30")
        prices = pd.DataFrame(100.0, index=self.dates, columns=CONFIG["universe"])
        self.data = {"open": prices.copy(), "close": prices.copy()}

    def test_seven_day_calendar_and_no_missing_quotes(self):
        validate_calendar(self.data, self.config)
        incomplete = {name: frame.drop(pd.Timestamp("2019-09-15")) for name, frame in self.data.items()}
        with self.assertRaisesRegex(ValueError, "uninterrupted"):
            validate_calendar(incomplete, self.config)
        self.data["open"].iloc[-1, 0] = np.nan
        with self.assertRaisesRegex(ValueError, "missing daily prices"):
            validate_calendar(self.data, self.config)

    def test_sunday_signal_full_bar_delay_and_exact_warmup(self):
        signals = weekly_signals(self.data, self.config)
        first = min(signals)
        self.assertGreaterEqual(first - 2, 199)
        self.assertLess(first - 2, 206)
        for i, (label, _, _, sma) in signals.items():
            self.assertEqual(label.dayofweek, 6)
            self.assertEqual(self.dates[i].dayofweek, 1)
            self.assertEqual(self.dates[i] - (label + pd.Timedelta(days=1)), pd.Timedelta(days=1))
            np.testing.assert_array_equal(sma, [100, 100])
        passive = simulate(self.data, "2019-01-01", "2019-11-30", "btc_passive", 30, 10000, signals)
        self.assertEqual(passive.curve.index[0], self.dates[first])
        self.assertTrue((passive.curve.index.diff().dropna() == pd.Timedelta(days=1)).all())

    def test_exact_returns_ties_negatives_and_no_dual_substitution(self):
        self.data["close"].loc["2019-09-01", "BTC-USD"] = 82
        self.data["close"].loc["2019-09-01", "ETH-USD"] = 71
        signals = weekly_signals(self.data, self.config)
        _, state, score, _ = signals[self.dates.get_loc("2019-09-03")]
        np.testing.assert_allclose(score, [82 / 100 - 1, 71 / 100 - 1])
        np.testing.assert_array_equal(target_weights("relative", state, score), [1, 0])
        np.testing.assert_array_equal(target_weights("relative", state, [-.4, -.4]), [1, 0])
        np.testing.assert_array_equal(target_weights("dual", [False, True], score), [0, 0])

    def test_equality_retains_state_and_cash_sleeves_remain_independent(self):
        self.data["close"].loc["2019-09-01", "BTC-USD"] = 150
        self.data["close"].loc["2019-09-02", "BTC-USD"] = 50
        signals = weekly_signals(self.data, self.config)
        index = self.dates.get_loc("2019-09-10")
        np.testing.assert_array_equal(signals[index][1], [True, False])
        sleeve = simulate(self.data, "2019-09-01", "2020-01-31", "independent", 30, 10000, signals)
        self.assertTrue((sleeve.curve.cash_eth_sleeve == 5000).all())
        self.assertAlmostEqual(sleeve.orders.iloc[0].notional, 5000 / 1.003, places=8)
        self.assertEqual(len(sleeve.orders), 1)
        self.assertEqual(len(sleeve.transitions), 1)

    def test_both_rotation_legs_cash_transitions_and_affordability(self):
        signals = weekly_signals(self.data, self.config)
        a, b = (self.dates.get_loc(date) for date in ("2019-09-03", "2019-09-10"))
        date, _, _, sma = signals[a]
        override = {**signals, a: (date, np.array([True, True]), np.array([1., 0.]), sma),
                    b: (signals[b][0], np.array([False, False]), np.array([0., 1.]), sma)}
        rotation = simulate(self.data, "2019-09-03", "2019-09-16", "relative", 100, 10000, override)
        executed = rotation.orders[rotation.orders.date == self.dates[b]]
        self.assertEqual(executed.symbol.tolist(), ["BTC-USD", "ETH-USD"])
        np.testing.assert_allclose(executed.cost, executed.notional * .01)
        self.assertAlmostEqual(executed.iloc[0].notional, 10000 / 1.01, places=8)
        self.assertAlmostEqual(executed.iloc[1].notional, 10000 / 1.01 * .99 / 1.01, places=8)
        self.assertTrue((rotation.curve.cash_pool >= 0).all())
        trend = simulate(self.data, "2019-09-03", "2019-09-16", "btc_trend", 100, 10000, override)
        self.assertAlmostEqual(trend.curve.loc["2019-09-10", "cash_weight"], 1)
        self.assertEqual(len(trend.orders), 2)

    def test_monday_and_later_prices_do_not_change_already_scheduled_execution(self):
        original = weekly_signals(self.data, self.config)
        changed = {key: frame.copy() for key, frame in self.data.items()}
        for frame in changed.values():
            frame.loc["2019-09-02":, "ETH-USD"] *= 3
        updated = weekly_signals(changed, self.config)
        i = self.dates.get_loc("2019-09-03")
        for a, b in zip(original[i][1:], updated[i][1:]):
            np.testing.assert_array_equal(a, b)
        old = simulate(self.data, "2019-08-01", "2019-10-31", "relative", 30, 10000, original)
        new = simulate(changed, "2019-08-01", "2019-10-31", "relative", 30, 10000, updated)
        pd.testing.assert_frame_equal(old.curve.loc[:"2019-09-01"], new.curve.loc[:"2019-09-01"])

    def test_uninterrupted_holdings_and_no_redundant_orders(self):
        signals = weekly_signals(self.data, self.config)
        hold = simulate(self.data, "2019-09-01", "2020-04-30", "relative", 30, 10000, signals)
        self.assertEqual(len(hold.transitions), 1)
        self.assertEqual(len(hold.orders), 1)
        self.assertAlmostEqual(hold.curve.loc["2020-01-01", "equity"], 10000 / 1.003, places=8)

    def test_mapped_benchmarks_alignment_checkpoint_and_determinism(self):
        sequence = []

        def track(data, window, signals, config):
            sequence.append(window)
            if window != "Validation":
                self.assertIn("saved", sequence)
            return window_grid(data, window, signals, config)

        with patch("experiments.EXP_008.run.window_grid", side_effect=track):
            first, _ = run_experiment(self.data, lambda _: sequence.append("saved"), self.config)
        self.assertEqual(sequence[:2], ["Validation", "saved"])
        result = first["results.csv"]
        self.assertEqual(len(result), 112)
        self.assertTrue((result.groupby("window")["from"].nunique() == 1).all())
        chosen = result.set_index(["window", "strategy", "scenario"])
        self.assertEqual(chosen.loc[("Continuous", "C3_BTC_TREND", "B")].mapped_benchmark, "C0_BTC_BH")
        self.assertEqual(chosen.loc[("Continuous", "C6_DUAL_MOMENTUM", "B")].mapped_benchmark, "C2_EQUAL_BH")
        second, _ = run_experiment(self.data, lambda _: None, self.config)
        with tempfile.TemporaryDirectory() as path:
            a, b = Path(path) / "a", Path(path) / "b"
            write_results(first, a)
            write_results(second, b)
            for name in first:
                self.assertEqual((a / name).read_bytes(), (b / name).read_bytes())

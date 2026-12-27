import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from engine import simulate as audited_simulate
from experiments.EXP_004.run import (
    CONFIG, choose_challenger, evaluate_challenger, run_experiment, simulate, threshold_hit,
    threshold_limits, verified_data, write_results,
)
from strategies import LabConfig, LabStrategy


class ETFRebalancingTests(unittest.TestCase):
    def setUp(self):
        self.dates = pd.bdate_range("2020-01-01", periods=135)
        self.prices = pd.DataFrame(100.0, index=self.dates, columns=CONFIG["universe"])
        self.data = {"open": self.prices.copy(), "close": self.prices.copy()}

    def run_rule(self, strategy, bps=0, start=0, end=-1):
        rule = CONFIG["strategies"][strategy]
        return simulate(self.data, self.dates[start], self.dates[end], 10000, bps, rule, .05)

    def test_buy_and_hold_drifts(self):
        self.data["close"].loc[self.dates[1]:, "SPY"] = 200
        result = self.run_rule("S1_EQUAL_BH")
        self.assertEqual(len(result.orders), 5)
        self.assertAlmostEqual(result.curve.weight_SPY.iloc[0], .20)
        self.assertAlmostEqual(result.curve.weight_SPY.iloc[-1], 1 / 3)

    def test_periodic_signals_have_exact_global_cadences(self):
        for frame in self.data.values():
            frame["SPY"] += np.arange(len(self.dates))
        for name, cadence in (("S2_WEEKLY", 5), ("S3_MONTHLY", 21), ("S4_QUARTERLY", 63)):
            with self.subTest(name=name):
                result = self.run_rule(name, start=3)
                subsequent = result.orders[~result.orders.initial]
                expected_signals = self.dates[cadence:len(self.dates) - 1:cadence]
                expected_fills = self.dates[cadence + 1::cadence]
                self.assertEqual(subsequent.signal_date.drop_duplicates().tolist(), expected_signals.tolist())
                self.assertEqual(subsequent.date.drop_duplicates().tolist(), expected_fills.tolist())
                self.assertEqual(result.orders.date.iloc[0], self.dates[3])

    def test_threshold_boundaries_and_next_open(self):
        lower, upper = threshold_limits([.2] * 5, .05)
        for weight, expected in ((np.nextafter(.25, 0), False), (.25, True),
                                 (np.nextafter(.25, 1), True),
                                 (np.nextafter(.15, 1), False), (.15, True),
                                 (np.nextafter(.15, 0), True)):
            with self.subTest(weight=weight):
                actual = np.array([weight] + [(1 - weight) / 4] * 4)
                self.assertEqual(threshold_hit(actual, lower, upper), expected)
        self.data["close"].loc[self.dates[1], "SPY"] = 140
        self.data["open"].loc[self.dates[2], "SPY"] = 140
        self.data["close"].loc[self.dates[2]:, "SPY"] = 140
        self.data["open"].loc[self.dates[3]:, "SPY"] = 140
        result = self.run_rule("S5_THRESHOLD")
        subsequent = result.orders[~result.orders.initial]
        self.assertEqual(subsequent.date.unique().tolist(), [self.dates[2]])
        self.assertTrue((subsequent.signal_date == self.dates[1]).all())

    def test_unchanged_holdings_are_free_and_gross_results_match(self):
        for strategy in CONFIG["strategies"]:
            for bps in (0, 15, 30, 50):
                with self.subTest(strategy=strategy, bps=bps):
                    result = self.run_rule(strategy, bps=bps)
                    self.assertTrue(result.orders.initial.all())
                    self.assertAlmostEqual(result.curve.equity.iloc[-1], 10000 / (1 + bps / 10000), places=8)
                    self.assertAlmostEqual(result.orders.cost.sum(), 10000 - result.curve.equity.iloc[-1], places=8)

    def test_costs_are_proportional_and_cash_is_nonnegative(self):
        for frame in self.data.values():
            frame.loc[self.dates[5]:, "QQQ"] = 210
        result = self.run_rule("S2_WEEKLY", bps=50)
        initial = result.orders[result.orders.initial]
        self.assertAlmostEqual(initial.notional.sum(), 10000 / 1.005, places=8)
        self.assertAlmostEqual(initial.cost.sum(), 10000 * .005 / 1.005, places=8)
        np.testing.assert_allclose(result.orders.cost, result.orders.notional * .005, rtol=1e-12)
        self.assertGreater(len(result.orders[~result.orders.initial]), 0)
        self.assertTrue((result.curve.cash >= 0).all())
        marked_value = result.curve.equity.loc[self.dates[5]]
        self.assertAlmostEqual(result.curve.equity.loc[self.dates[6]],
                               marked_value - result.orders.loc[result.orders.date == self.dates[6], "cost"].sum(),
                               places=8)

    def test_future_prices_do_not_change_prefix(self):
        for frame in self.data.values():
            frame["SPY"] += 5 * np.arange(len(self.dates))
        for strategy in ("S2_WEEKLY", "S5_THRESHOLD"):
            original = self.run_rule(strategy, bps=30)
            for frame in self.data.values():
                frame.loc[self.dates[15]:, "GLD"] *= 3
            revised = self.run_rule(strategy, bps=30)
            cutoff = self.dates[14]
            pd.testing.assert_frame_equal(original.curve.loc[:cutoff], revised.curve.loc[:cutoff])
            pd.testing.assert_frame_equal(original.orders[original.orders.date <= cutoff],
                                          revised.orders[revised.orders.date <= cutoff])

    def test_audited_weekly_parity_under_original_entry_policy(self):
        data = verified_data(CONFIG)
        strategy = LabStrategy(LabConfig(name="Ponderi egale", step=5, slots=2))
        weights = strategy.generate_weights(data).weights
        for start, end in CONFIG["periods"].values():
            legacy = audited_simulate(data, weights, start, end, bps=15, market="ETF")
            replay = simulate(data, start, end, 10000, 15, CONFIG["strategies"]["S2_WEEKLY"],
                              .05, align_initial_entry=False)
            np.testing.assert_allclose(legacy.curve.equity, replay.curve.equity, rtol=1e-12, atol=1e-8)
            self.assertEqual(replay.orders.date.tolist(), legacy.trades.date.tolist())
            self.assertEqual(replay.orders.signal_date.tolist(), legacy.trades.signal_date.tolist())
            np.testing.assert_allclose(replay.orders.cost, legacy.trades.cost_usd, rtol=1e-12, atol=1e-9)

    def test_selection_ties_and_retrospective_exclusion(self):
        policy = CONFIG["selection"]
        examples = [
            {"period": "Validation", "scenario": "B", "strategy": name, "sharpe": 1.0,
             "annualized_turnover": turnover}
            for name, turnover in zip(policy["eligible"], (2, 1, 1, 3))
        ]
        examples.append({**examples[-1], "period": "Retrospective test", "sharpe": 100})
        self.assertEqual(choose_challenger(examples, policy), "S3_MONTHLY")

    def test_frozen_economic_gates_include_the_cagr_and_sharpe_boundaries(self):
        common = {"period": "Retrospective test", "maximum_drawdown": -.25,
                  "cagr": .09, "sharpe": .9, "total_net_return": .2}
        results = pd.DataFrame([
            {**common, "strategy": "S5_THRESHOLD", "scenario": "B"},
            {**common, "strategy": "S5_THRESHOLD", "scenario": "D", "total_net_return": 0},
            {**common, "strategy": "S1_EQUAL_BH", "scenario": "B", "cagr": .10, "sharpe": .80},
        ])
        gates, verdict = evaluate_challenger(results, "S5_THRESHOLD")
        self.assertEqual(verdict, "MIXED")
        self.assertEqual(sum(gates.values()), 4)
        self.assertFalse(gates["positive_stress_return"])
        self.assertTrue(gates["advantage_vs_equal_buy_and_hold"])
        self.assertEqual(evaluate_challenger(results.iloc[:1], "S5_THRESHOLD"), ({}, "INCONCLUSIVE"))

    def test_deterministic_csvs_and_annual_capital_continuity(self):
        dates = pd.bdate_range("2019-12-16", "2020-01-31")
        frame = pd.DataFrame(100.0, index=dates, columns=CONFIG["universe"])
        frame["SPY"] += np.arange(len(dates))
        data = {"open": frame, "close": frame}
        config = json.loads(json.dumps(CONFIG))
        config["periods"] = {"Development": ["2019-12-16", "2019-12-20"],
                             "Validation": ["2019-12-23", "2020-01-10"],
                             "Retrospective test": ["2020-01-13", "2020-01-31"]}
        tables, _ = run_experiment(data, config)
        replay, _ = run_experiment(data, config)
        self.assertEqual(len(tables["results.csv"]), 72)
        annual = tables["annual_results.csv"]
        annual = annual[(annual.period == "Validation") & (annual.strategy == "S1_EQUAL_BH")
                        & (annual.scenario == "B")]
        self.assertEqual(annual.year.tolist(), [2019, 2020])
        self.assertEqual(annual.ending_capital_usd.iloc[0], annual.starting_capital_usd.iloc[1])
        self.assertEqual(annual.executed_orders.tolist(), [5, 0])
        with tempfile.TemporaryDirectory() as folder:
            left, right = Path(folder) / "one", Path(folder) / "two"
            write_results(tables, left)
            write_results(replay, right)
            for name in tables:
                self.assertEqual((left / name).read_bytes(), (right / name).read_bytes())

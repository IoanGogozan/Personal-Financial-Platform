import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from experiments.EXP_007.run import (
    CONFIG, SPY, EQUAL, contributions, decision_diagnostics, execution_positions,
    momentum, rank_correlation, ranked_target, run_experiment, score_panels, simulate,
    window_grid, write_results,
)


class RelativeMomentumTests(unittest.TestCase):
    def setUp(self):
        self.config = copy.deepcopy(CONFIG)
        self.config["windows"] = {
            "Continuous": ["2021-11-01", "2022-04-15"],
            "Development": ["2021-11-01", "2021-12-31"],
            "Validation": ["2022-01-01", "2022-02-28"],
            "Retrospective test": ["2022-03-01", "2022-04-15"],
        }
        self.dates = pd.bdate_range("2020-01-02", "2022-04-15")
        move = np.arange(len(self.dates))
        prices = pd.DataFrame(100 + move[:, None] * np.array([.13, .21, .05, .02, .04]),
                              index=self.dates, columns=CONFIG["universe"])
        self.data = {"open": prices.copy(), "close": prices.copy()}

    def run_rule(self, name, bps=15, data=None):
        data = self.data if data is None else data
        panels = score_panels(data["close"], self.config)
        eligible = execution_positions(self.dates, pd.concat(panels.values(), axis=1),
                                       *self.config["windows"]["Continuous"])
        return simulate(data, eligible, self.config["strategies"][name], bps, 10000, panels.get(name))

    def test_exact_momentum_composite_and_initial_warmup(self):
        closes = self.data["close"]
        single = momentum(closes, [126])
        multi = momentum(closes, [63, 126, 252])
        pd.testing.assert_series_equal(single.iloc[252], closes.iloc[252] / closes.iloc[126] - 1,
                                       check_names=False)
        np.testing.assert_allclose(multi.iloc[252],
                                   (closes.iloc[252] / closes.iloc[189] + closes.iloc[252] / closes.iloc[126]
                                    + closes.iloc[252] / closes.iloc[0] - 3) / 3)
        self.assertTrue(multi.iloc[251].isna().all())
        before = execution_positions(self.dates, multi, "2020-01-02", "2022-01-31")
        self.assertEqual(before[0], 253)

    def test_negative_scores_stable_ties_and_fixed_targets(self):
        scores = np.array([-5., -2., -2., -3., -4.])
        for size in (1, 2, 3):
            order, target = ranked_target(scores, size)
            self.assertEqual(order.tolist(), [1, 2, 3, 4, 0])
            np.testing.assert_allclose(target[order[:size]], np.full(size, 1 / size))
            self.assertTrue((target[order[size:]] == 0).all())

    def test_calendar_decision_next_open_no_annual_reset(self):
        name = "M3_MOMENTUM_TOP2"
        result = self.run_rule(name)
        signals = [item["signal_date"] for item in result.decisions]
        expected = [self.dates[self.dates.get_loc(result.curve.index[0]) - 1]]
        expected += [previous for previous, day in zip(result.curve.index, result.curve.index[1:])
                     if previous.month != day.month]
        self.assertEqual(signals, expected)
        for decision in result.decisions:
            i = self.dates.get_loc(decision["signal_date"])
            self.assertEqual(decision["execution_date"], self.dates[i + 1])
        self.assertEqual(sum(item["initial"] for item in result.decisions), 1)

    def test_post_cost_targets_net_orders_and_affordability(self):
        name = "M3_MOMENTUM_TOP2"
        result = self.run_rule(name, bps=50)
        first, second = result.decisions[:2]
        self.assertAlmostEqual(first["open_equity_after_usd"], 10000 / 1.005, places=8)
        self.assertAlmostEqual(first["transaction_costs_usd"], 10000 * .005 / 1.005, places=8)
        self.assertGreater(second["traded_notional_usd"], 0.0)
        self.assertLess(second["traded_notional_usd"], 0.1 * second["open_equity_before_usd"])
        self.assertTrue((result.curve.cash >= 0).all())
        np.testing.assert_allclose(result.orders.cost, result.orders.notional * .005)
        for decision in result.decisions:
            self.assertAlmostEqual(decision["open_equity_before_usd"] - decision["open_equity_after_usd"],
                                   decision["transaction_costs_usd"], places=8)
        flat = {key: frame * 0 + 100 for key, frame in self.data.items()}
        self.assertEqual(len(self.run_rule(name, data=flat).orders), 2)

    def test_future_prices_do_not_change_signals_or_execution_prefix(self):
        name = "M5_MULTI_PERIOD_MOMENTUM"
        original = self.run_rule(name)
        changed = {key: frame.copy() for key, frame in self.data.items()}
        for frame in changed.values():
            frame.loc["2022-02-01":, "SPY"] *= 3
        revised = self.run_rule(name, data=changed)
        pd.testing.assert_frame_equal(original.curve.loc[:"2022-01-31"], revised.curve.loc[:"2022-01-31"])
        for a, b in zip(original.decisions, revised.decisions):
            if a["execution_date"] <= pd.Timestamp("2022-01-31"):
                np.testing.assert_array_equal(a["target"], b["target"])

    def test_rank_diagnostics_use_future_data_only_for_evaluation(self):
        self.assertAlmostEqual(rank_correlation([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertTrue(np.isnan(rank_correlation([2, 2, 2], [1, 2, 3])))
        name = "M2_MOMENTUM_TOP1"
        result = self.run_rule(name)
        rows, summary = decision_diagnostics(self.data, result,
                                             [self.run_rule(SPY), self.run_rule(EQUAL)], name)
        self.assertEqual(summary["completed_periods"], len(rows) - 1)
        self.assertEqual(rows[-1]["spearman_status"], "INCOMPLETE_PERIOD")
        self.assertEqual(summary["retained_selection_pct"], 100)
        first = rows[0]
        self.assertAlmostEqual(first["subsequent_portfolio_return"],
                               result.curve.at[first["evaluation_end"], "open_before"] / 10000 - 1)

    def test_profit_attribution_and_passive_alignment(self):
        panels = score_panels(self.data["close"], self.config)
        grid = window_grid(self.data, "Continuous", panels, self.config)
        rows = contributions(self.data, grid, self.config)
        initial_dates = set()
        for name, group in rows.groupby("strategy"):
            result = grid[("Continuous", name, "B")]
            self.assertAlmostEqual(group.net_profit_usd.sum(),
                                   result.curve.equity.iloc[-1] - 10000, places=8)
            self.assertAlmostEqual(group.transaction_costs_usd.sum(), result.orders.cost.sum(), places=8)
            initial_dates.add(result.curve.index[0])
        self.assertEqual(len(initial_dates), 1)

    def test_selection_checkpoint_and_deterministic_exports(self):
        sequence = []

        def track(data, window, scores, config):
            sequence.append(window)
            if window != "Validation":
                self.assertIn("persisted", sequence)
            return window_grid(data, window, scores, config)

        with patch("experiments.EXP_007.run.window_grid", side_effect=track):
            tables, _ = run_experiment(self.data, lambda _: sequence.append("persisted"), self.config)
        self.assertEqual(sequence[:2], ["Validation", "persisted"])
        self.assertEqual(len(tables["results.csv"]), 96)
        repeated, _ = run_experiment(self.data, lambda _: None, self.config)
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "a", Path(folder) / "b"
            write_results(tables, a)
            write_results(repeated, b)
            for filename in tables:
                self.assertEqual((a / filename).read_bytes(), (b / filename).read_bytes())

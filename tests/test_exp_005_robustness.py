import copy
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from experiments.EXP_004.run import write_results
from experiments.EXP_005.run import (
    CONFIG, asset_attribution, drawdown_episodes, leave_one_out_grid,
    rebalance_events, replay, rolling_returns, run_experiment, skip_rebalance,
)


class ETFRobustnessTests(unittest.TestCase):
    def setUp(self):
        self.config = copy.deepcopy(CONFIG)
        self.dates = pd.bdate_range("2022-12-26", "2023-02-03")
        self.config["windows"] = {
            "Continuous": ["2022-12-26", "2023-02-03"],
            "Development": ["2022-12-26", "2022-12-30"],
            "Validation": ["2023-01-02", "2023-01-13"],
            "Retrospective test": ["2023-01-16", "2023-02-03"],
        }
        self.config["known_snapshot_cutoff"] = "2023-02-03"
        prices = pd.DataFrame(100.0, index=self.dates, columns=self.config["universe"])
        self.data = {"open": prices.copy(), "close": prices.copy()}

    def inject_drift(self, amount=140):
        self.data["close"].loc[self.dates[4]:, "SPY"] = amount
        self.data["open"].loc[self.dates[5]:, "SPY"] = amount

    def test_continuous_positions_and_pending_signal_cross_boundary(self):
        self.inject_drift()
        result = replay(self.data, "Continuous", "S5", self.config)
        boundary = self.dates[5]
        orders = result.orders[result.orders.date == boundary]
        self.assertTrue((orders.signal_date == self.dates[4]).all())
        self.assertFalse(orders.initial.any())
        self.assertEqual(result.orders[result.orders.initial].date.nunique(), 1)
        standalone = replay(self.data, "Validation", "S5", self.config)
        self.assertTrue(standalone.orders[standalone.orders.date == boundary].initial.all())
        self.assertGreater(result.curve.equity.at[boundary], standalone.curve.equity.at[boundary])

    def test_buy_and_hold_never_resets_and_reduced_targets_are_twenty_five_percent(self):
        self.inject_drift()
        continuous = replay(self.data, "Continuous", "S1", self.config)
        self.assertEqual(len(continuous.orders), 5)
        self.assertAlmostEqual(continuous.curve.equity.iloc[-1], 10000 / 1.0015 * 1.08, places=8)
        reduced = leave_one_out_grid(self.data, self.config)
        self.assertEqual(len(reduced), 10)
        for (_, _, omitted), portfolio in reduced.items():
            self.assertNotIn(f"weight_{omitted}", portfolio.curve)
            np.testing.assert_allclose(portfolio.curve.filter(like="weight_").iloc[0], [.25] * 4)

    def test_fixed_thresholds_trigger_only_when_their_own_band_is_crossed(self):
        self.inject_drift(129)
        variants = ("T3", "T4", "S5", "T6", "T7")
        counts = []
        for variant in variants:
            result = replay(self.data, "Continuous", variant, self.config)
            counts.append(result.orders[~result.orders.initial].date.nunique())
        self.assertEqual(counts, [1, 1, 0, 0, 0])

    def test_attribution_conserves_equity_and_excludes_order_cashflows(self):
        self.inject_drift()
        for strategy in ("S1", "S2", "S5"):
            portfolio = replay(self.data, "Continuous", strategy, self.config)
            rows = pd.DataFrame(asset_attribution(self.data, portfolio, strategy, 10000, .01))
            self.assertAlmostEqual(rows.gross_mark_to_market_usd.sum(), 10000 / 1.0015 * .08, places=8)
            self.assertAlmostEqual(rows.net_profit_usd.sum(), portfolio.curve.equity.iloc[-1] - 10000, places=8)
            self.assertAlmostEqual(rows.transaction_costs_usd.sum(), portfolio.orders.cost.sum(), places=8)
            self.assertAlmostEqual(rows.profit_share_pct.sum(), 100, places=8)

    def test_counterfactual_skips_one_open_and_resumes_next_close_decision(self):
        self.inject_drift()
        base = replay(self.data, "Continuous", "S5", self.config)
        event, = rebalance_events(self.data, base, .05, .01)
        skip_date = event["execution_date"]
        revised = skip_rebalance(self.data, base, skip_date, .05, 15)
        pd.testing.assert_series_equal(base.curve.equity.iloc[:5], revised.iloc[:5])
        self.assertAlmostEqual(revised.loc[skip_date], event["equity_before_execution_usd"], places=8)
        self.assertAlmostEqual(event["equity_before_execution_usd"] - base.curve.equity.loc[skip_date],
                               event["transaction_costs_usd"], places=8)
        self.assertAlmostEqual(revised.iloc[6], base.curve.equity.iloc[6], places=8)

    def test_rolling_returns_use_compounded_month_ends_and_drop_partial_month(self):
        dates = pd.date_range("2018-01-31", periods=40, freq="ME")
        values = pd.Series(100 * 1.01 ** np.arange(40), index=dates)
        cutoff = dates[-1] - pd.Timedelta(days=7)
        rolling = rolling_returns({"S0": values, "S1": values, "S5": values}, (12, 36), cutoff)
        self.assertEqual(rolling.through_month_end.max(), dates[-2])
        np.testing.assert_allclose(rolling.return_or_annualized_return, 1.01 ** 12 - 1)
        self.assertFalse(rolling.beats_s0.any())
        self.assertEqual(len(rolling[(rolling.strategy == "S5") & (rolling.months == 36)]), 3)

    def test_drawdown_duration_and_censored_recovery(self):
        dates = pd.date_range("2020-01-01", periods=7)
        equity = pd.Series([100, 90, 80, 100, 110, 108, 103], index=dates)
        recovered, censored = drawdown_episodes(equity, 100)
        self.assertEqual((recovered["peak"], recovered["trough"], recovered["recovery"]),
                         (dates[0], dates[2], dates[3]))
        self.assertEqual((recovered["days"], recovered["sessions"]), (3, 2))
        self.assertFalse(recovered["censored"])
        self.assertTrue(censored["censored"])
        self.assertIsNone(censored["recovery"])
        self.assertEqual(censored["observed_to"], dates[-1])

    def test_future_perturbations_leave_original_and_counterfactual_prefixes_unchanged(self):
        self.inject_drift()
        original = replay(self.data, "Continuous", "S5", self.config)
        cutoff = self.dates[9]
        revised_data = {key: frame.copy() for key, frame in self.data.items()}
        for frame in revised_data.values():
            frame.loc[self.dates[10]:, "TLT"] *= 1.8
        changed = replay(revised_data, "Continuous", "S5", self.config)
        pd.testing.assert_frame_equal(original.curve.loc[:cutoff], changed.curve.loc[:cutoff])
        original_skip = skip_rebalance(self.data, original, self.dates[5], .05, 15)
        changed_skip = skip_rebalance(revised_data, changed, self.dates[5], .05, 15)
        pd.testing.assert_series_equal(original_skip.loc[:cutoff], changed_skip.loc[:cutoff])

    def test_output_is_deterministic_and_counterfactuals_are_separate(self):
        self.inject_drift()
        left, _, left_verdict = run_experiment(self.data, self.config)
        right, _, right_verdict = run_experiment(self.data, self.config)
        self.assertEqual(left_verdict, right_verdict)
        self.assertEqual(left["results.csv"].scope.value_counts().to_dict(), {"primary": 32, "leave_one_out": 10})
        self.assertEqual(len(left["rebalance_events.csv"]), len(left["counterfactuals.csv"]))
        with tempfile.TemporaryDirectory() as folder:
            first, second = Path(folder) / "first", Path(folder) / "second"
            write_results(left, first)
            write_results(right, second)
            for name in left:
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())

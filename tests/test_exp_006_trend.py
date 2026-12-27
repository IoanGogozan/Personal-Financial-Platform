import copy
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from experiments.EXP_004.run import write_results
from experiments.EXP_006.run import (
    CONFIG, EQUAL, SPY, economic_gates, execution_positions, moving_average,
    run_experiment, simulate, trend_state, worst_rolling,
)


class TrendProtectionTests(unittest.TestCase):
    def setUp(self):
        self.dates = pd.bdate_range("2021-01-04", "2022-06-30")
        prices = pd.DataFrame(100.0, index=self.dates, columns=CONFIG["universe"])
        self.data = {"open": prices.copy(), "close": prices.copy()}
        self.config = copy.deepcopy(CONFIG)
        self.config["windows"] = {
            "Continuous": ["2021-12-01", "2022-06-30"],
            "Development": ["2021-12-01", "2021-12-31"],
            "Validation": ["2022-01-01", "2022-03-31"],
            "Retrospective test": ["2022-04-01", "2022-06-30"],
        }

    def reversal(self):
        self.data["close"].loc["2021-12-31", "SPY"] = 80
        self.data["close"].loc["2022-01-04":, "SPY"] = 120
        self.data["open"].loc["2022-01-04":, "SPY"] = 120

    def run_rule(self, strategy, bps=15, window="Continuous"):
        averages = moving_average(self.data["close"], 200)
        positions = execution_positions(self.dates, averages, *self.config["windows"][window])
        return simulate(self.data, averages, positions, strategy, bps, self.config)

    def test_exact_sma_and_warmup_alignment(self):
        source = pd.DataFrame({"SPY": np.arange(1, len(self.dates) + 1)}, index=self.dates)
        average = moving_average(source, 200)
        self.assertTrue(average.iloc[198].isna().all())
        self.assertEqual(average.iloc[199, 0], 100.5)
        self.assertEqual(average.iloc[200, 0], 101.5)
        positions = execution_positions(self.dates, average, "2021-01-01", "2022-03-31")
        self.assertEqual(positions[0], 200)

    def test_equality_keeps_both_invested_and_defensive_states(self):
        np.testing.assert_array_equal(trend_state(np.array([100., 100., 90., 110.]),
                                                np.full(4, 100.),
                                                np.array([True, False, True, False])),
                                      [True, False, False, True])
        result = self.run_rule("P3_INDIVIDUAL_TREND")
        self.assertEqual(len(result.orders), 5)
        self.assertTrue(result.orders.initial.all())

    def test_month_end_trades_next_open_and_restores_only_after_next_month_end(self):
        self.reversal()
        result = self.run_rule("P2_SPY_TREND")
        changed = result.orders[~result.orders.initial]
        self.assertEqual(changed.signal_date.dt.strftime("%Y-%m-%d").tolist(), ["2021-12-31", "2022-01-31"])
        self.assertEqual(changed.date.dt.strftime("%Y-%m-%d").tolist(), ["2022-01-03", "2022-02-01"])
        self.assertEqual(changed.new_target.tolist(), [0.0, 1.0])
        self.assertAlmostEqual(result.curve.loc["2022-01-31", "cash_weight"], 1.0)
        self.assertAlmostEqual(result.curve.loc["2022-02-01", "invested_weight"], 1.0)

    def test_individual_sleeves_and_common_market_sleeves_are_distinct(self):
        self.reversal()
        individual = self.run_rule("P3_INDIVIDUAL_TREND")
        common = self.run_rule("P4_MARKET_FILTER")
        date = pd.Timestamp("2022-01-03")
        self.assertEqual(individual.orders.loc[individual.orders.date == date, "symbol"].tolist(), ["SPY"])
        self.assertEqual(common.orders.loc[common.orders.date == date, "symbol"].tolist(), ["SPY", "QQQ", "IWM"])
        self.assertTrue((common.orders.loc[~common.orders.initial, "symbol"].isin(["SPY", "QQQ", "IWM"])).all())
        for symbol in ("QQQ", "IWM", "TLT", "GLD"):
            self.assertAlmostEqual(individual.curve.at[date, f"equity_{symbol}"], 2000 / 1.0015, places=9)

    def test_partial_reduction_drifts_and_restores_without_repeated_orders(self):
        self.reversal()
        result = self.run_rule("P5_PARTIAL_RISK", bps=50)
        curve = result.curve
        off = "2022-01-03"
        self.assertAlmostEqual(curve.at[off, "cash_SPY"] / curve.at[off, "equity_SPY"], .5)
        self.assertLess(curve.at["2022-01-04", "cash_SPY"] / curve.at["2022-01-04", "equity_SPY"], .5)
        self.assertAlmostEqual(curve.at["2022-02-01", "cash_SPY"], 0.0, places=8)
        changed = result.orders[~result.orders.initial]
        self.assertEqual(len(changed), 6)
        self.assertEqual(changed.new_target.tolist(), [.5] * 3 + [1.0] * 3)

    def test_affordability_conservation_and_continuous_state(self):
        self.reversal()
        result = self.run_rule("P5_PARTIAL_RISK", bps=50)
        curve = result.curve
        self.assertTrue((curve.filter(like="cash_") >= 0).all().all())
        np.testing.assert_allclose(curve.filter(like="equity_").drop(columns="equity_weight").sum(axis=1),
                                   curve.equity, atol=1e-8)
        np.testing.assert_allclose(curve.open_before - curve.open_after,
                                   result.orders.groupby("date").cost.sum().reindex(curve.index, fill_value=0),
                                   atol=1e-8)
        self.assertAlmostEqual(curve.equity.iloc[0], 10000 / 1.005, places=8)
        boundary = pd.Timestamp("2022-01-03")
        self.assertFalse(result.orders[result.orders.date == boundary].initial.any())
        reset = self.run_rule("P5_PARTIAL_RISK", bps=50, window="Validation")
        self.assertTrue(reset.orders[reset.orders.date == boundary].initial.all())

    def test_no_future_prices_change_prefix(self):
        self.reversal()
        original = self.run_rule("P3_INDIVIDUAL_TREND")
        for frame in self.data.values():
            frame.loc["2022-02-01":, "QQQ"] *= 2
        changed = self.run_rule("P3_INDIVIDUAL_TREND")
        end = "2022-01-31"
        pd.testing.assert_frame_equal(original.curve.loc[:end], changed.curve.loc[:end])
        pd.testing.assert_frame_equal(original.orders[original.orders.date <= end],
                                      changed.orders[changed.orders.date <= end])

    def test_rolling_unavailable_and_censored_gate_cannot_pass(self):
        equity = pd.Series([100.0, 90.0], index=pd.to_datetime(["2021-01-29", "2021-02-26"]))
        self.assertTrue(np.isnan(worst_rolling(equity, "2021-02-28")["worst_rolling_12m"]))
        rows = []
        for name in self.config["strategies"]:
            for scenario in ("B", "D"):
                rows.append({"window": "Continuous", "strategy": name, "scenario": scenario,
                             "cagr": .11, "maximum_drawdown": -.15, "sharpe": 1,
                             "drawdown_reduction_vs_mapped": .3, "longest_underwater_days": 300,
                             "open_drawdown_censored": True})
        gates = economic_gates(pd.DataFrame(rows), self.config)
        self.assertTrue((gates.loc[gates.gate == 4, "status"] == "CENSORED").all())

    def test_mapped_benchmarks_and_deterministic_outputs(self):
        self.reversal()
        first, _ = run_experiment(self.data, self.config)
        second, _ = run_experiment(self.data, self.config)
        table = first["results.csv"].set_index(["window", "scenario", "strategy"])
        self.assertEqual(len(table), 96)
        p2 = table.loc[("Continuous", "B", "P2_SPY_TREND")]
        p5 = table.loc[("Continuous", "B", "P5_PARTIAL_RISK")]
        self.assertEqual(p2.mapped_benchmark, SPY)
        self.assertEqual(p5.mapped_benchmark, EQUAL)
        s1 = table.loc[("Continuous", "B", EQUAL)]
        self.assertAlmostEqual(p5.cagr_difference_vs_mapped, p5.cagr - s1.cagr)
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "a", Path(folder) / "b"
            write_results(first, a)
            write_results(second, b)
            for filename in first:
                self.assertEqual((a / filename).read_bytes(), (b / filename).read_bytes())

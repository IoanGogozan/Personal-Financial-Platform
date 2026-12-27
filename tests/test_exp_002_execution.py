import unittest
from decimal import Decimal
from fractions import Fraction
import json

import pandas as pd

from experiments.EXP_002.execution import Dividend, Fees, Split, rebalance, simulate
from experiments.EXP_002.run import DIRECTORY, compare


ZERO = Fees(Decimal("0"), Decimal("0"), 0)
NORMAL = Fees(Decimal("0.00049"), Decimal("79"), 0)


class OsloExecutionTests(unittest.TestCase):
    def test_minimum_and_percentage_commissions(self):
        self.assertEqual(NORMAL.commission(Decimal("10000")), Decimal("79"))
        self.assertEqual(NORMAL.commission(Decimal("200000")), Decimal("98"))
        self.assertEqual(NORMAL.commission(Decimal("0")), Decimal("0"))

    def test_entry_and_exit_commissions_and_whole_shares(self):
        shares = {"A": 0}
        opens = {"A": Decimal("100")}
        cash, buy = rebalance(Decimal("1000"), shares, opens, {"A": 1}, NORMAL)
        self.assertEqual(shares, {"A": 9})
        self.assertEqual(cash, Decimal("21"))
        cash, sell = rebalance(cash, shares, opens, {"A": 0}, NORMAL)
        self.assertEqual(shares, {"A": 0})
        self.assertEqual(cash, Decimal("842"))
        self.assertEqual([buy[0]["side"], sell[0]["side"]], ["buy", "sell"])
        self.assertEqual([buy[0]["commission_nok"], sell[0]["commission_nok"]],
                         [Decimal("79"), Decimal("79")])

    def test_insufficient_cash_preserves_cash_without_zero_orders(self):
        shares = {"A": 0, "B": 0}
        opens = dict.fromkeys(shares, Decimal("100"))
        cash, orders = rebalance(Decimal("120"), shares, opens,
                                 {"A": 1, "B": 0}, NORMAL)
        self.assertEqual(cash, Decimal("120"))
        self.assertEqual(orders, [])
        cash, orders = rebalance(Decimal("1000"), shares, opens,
                                 {"A": Decimal(".5"), "B": 0}, NORMAL)
        self.assertEqual(cash, Decimal("421"))
        self.assertEqual(len(orders), 1)

    def test_slippage_on_each_side(self):
        fees = Fees(Decimal("0"), Decimal("0"), 10)
        shares = {"A": 0}
        prices = {"A": Decimal("100")}
        cash, buy = rebalance(Decimal("101"), shares, prices, {"A": 1}, fees)
        cash, sell = rebalance(cash, shares, prices, {"A": 0}, fees)
        self.assertEqual(cash, Decimal("100.8"))
        self.assertEqual(buy[0]["slippage_nok"], Decimal(".1"))
        self.assertEqual(sell[0]["slippage_nok"], Decimal(".1"))

    def test_split_and_dividend_entitlement_before_trade_and_credit_on_pay_date(self):
        date = pd.date_range("2024-01-01", periods=6)
        prices = pd.DataFrame({"A": [100, 100, 50, 48, 48, 48]}, index=date)
        weights = pd.DataFrame({"A": [1, 0]}, index=date[[0, 2]])
        split = Split("A", date[2], Fraction(2))
        dividend = Dividend("A", date[3], date[5], Decimal("2"))
        curve, journal = simulate(prices, prices, weights, date[0], date[-1], 1000, ZERO,
                                  dividends=[dividend], splits=[split])
        self.assertEqual([order["quantity"] for order in journal], [10, 20])
        self.assertEqual(curve.loc[date[2], "equity"], 1000)
        self.assertEqual(curve.loc[date[3], "cash"], 960)
        self.assertEqual(curve.loc[date[3], "receivable"], 40)
        self.assertEqual(curve.loc[date[5], "cash"], 1000)
        self.assertEqual(curve.loc[date[5], "receivable"], 0)

    def test_future_data_does_not_change_prefix_and_runs_are_reproducible(self):
        date = pd.date_range("2024-01-01", periods=6)
        prices = pd.DataFrame({"A": [100.0] * 6}, index=date)
        weights = pd.DataFrame({"A": [1, 0]}, index=date[[1, 4]])
        curve, orders = simulate(prices, prices, weights, date[0], date[-1], 1000, NORMAL)
        self.assertEqual(orders[0]["date"], date[2])
        self.assertEqual(orders[0]["signal_date"], date[1])
        changed = prices.copy()
        changed.loc[date[4]:] *= 2
        changed_weights = weights.copy()
        changed_weights.loc[date[4]] = 1
        revised, _ = simulate(changed, changed, changed_weights, date[0], date[-1], 1000, NORMAL)
        pd.testing.assert_frame_equal(curve.loc[:date[3]], revised.loc[:date[3]])
        repeated, repeat_orders = simulate(prices, prices, weights, date[0], date[-1], 1000, NORMAL)
        pd.testing.assert_frame_equal(curve, repeated)
        self.assertEqual(orders, repeat_orders)

    def test_frozen_comparison_reports_every_strategy_and_scenario(self):
        config = json.loads((DIRECTORY / "config.json").read_text(encoding="utf-8"))
        config["periods"] = {"Test fixture": ["2025-01-06", "2025-01-17"]}
        dates = pd.bdate_range("2024-12-30", "2025-01-17")
        prices = pd.DataFrame(100.0, index=dates, columns=config["universe"])
        panels = {"open": prices, "close": prices, "signal_close": prices}
        report = compare(config, panels, [], [])
        self.assertEqual(len(report), 32)
        free = report[(report.strategy == "Equal Weight") & (report.scenario == "A")]
        paid = report[(report.strategy == "Equal Weight") & (report.scenario == "C")]
        self.assertTrue((free.total_net_return.abs() < 1e-12).all())
        self.assertTrue((paid.return_change_vs_zero_cost < 0).all())
        self.assertTrue((paid.commissions_nok > 0).all())
        self.assertTrue((paid.slippage_nok > 0).all())
        benchmark = report[report.strategy == "Equal-weight Buy and Hold"]
        self.assertTrue((benchmark.excess_return_vs_buy_and_hold.abs() < 1e-12).all())

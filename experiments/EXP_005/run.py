"""Reproduce the frozen ETF robustness diagnostics without external data."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from engine import execute
from experiments.EXP_004.run import (
    CONFIG as BASELINE, NOTIONAL_EPSILON, observations, segment_metrics,
    simulate, threshold_hit, threshold_limits, verified_data, write_results,
)


DIRECTORY = Path(__file__).resolve().parent
CONFIG = json.loads((DIRECTORY / "config.json").read_text(encoding="utf-8"))
CONTINUOUS = "Continuous"


def replay(data, window, variant, config, omitted=""):
    spec = config["variants"][variant]
    rule = BASELINE["strategies"][spec["base"]]
    if omitted:
        columns = [symbol for symbol in config["universe"] if symbol != omitted]
        data = {name: panel[columns] for name, panel in data.items()}
        rule = {**rule, "target": [1 / len(columns)] * len(columns)}
    return simulate(data, *config["windows"][window], config["initial_capital_usd"],
                    config["cost_bps_per_side"], rule, spec["threshold"])


def primary_grid(data, config):
    return {(window, variant, ""): replay(data, window, variant, config)
            for window in config["windows"] for variant in config["variants"]}


def leave_one_out_grid(data, config):
    settings = config["leave_one_out"]
    window = settings["window"]
    return {(window, variant, omitted): replay(data, window, variant, config, omitted)
            for omitted in config["universe"] for variant in settings["variants"]}


def close_units(portfolio, closes):
    weights = portfolio.curve[[f"weight_{symbol}" for symbol in closes.columns]].to_numpy()
    return weights * portfolio.curve.equity.to_numpy()[:, None] / closes.to_numpy()


def asset_attribution(data, portfolio, variant, initial, tolerance):
    curve = portfolio.curve
    opens = data["open"].loc[curve.index]
    closes = data["close"].loc[curve.index]
    units = close_units(portfolio, closes)
    old_units = np.vstack([np.zeros(units.shape[1]), units[:-1]])
    prior_close = np.vstack([opens.iloc[0], closes.to_numpy()[:-1]])
    open_values, close_values = opens.to_numpy(), closes.to_numpy()
    gross = (old_units * (open_values - prior_close) + units * (close_values - open_values)).sum(axis=0)
    fees = portfolio.orders.groupby("symbol").cost.sum().reindex(closes.columns, fill_value=0)
    net = gross - fees.to_numpy()
    total = float(curve.equity.iloc[-1] - initial)
    residual = float(total - net.sum())
    if abs(residual) > tolerance:
        raise ArithmeticError(f"Attribution did not reconcile within {tolerance:.2f} USD: {variant}, {residual:.6f}")
    weights = curve[[f"weight_{symbol}" for symbol in closes.columns]].to_numpy()
    rows = []
    for i, symbol in enumerate(closes.columns):
        rows.append({"strategy": variant, "instrument": symbol,
                     "initial_allocated_usd": units[0, i] * open_values[0, i],
                     "average_weight": weights[:, i].mean(), "minimum_weight": weights[:, i].min(),
                     "maximum_weight": weights[:, i].max(), "gross_mark_to_market_usd": gross[i],
                     "transaction_costs_usd": fees.iloc[i], "net_profit_usd": net[i],
                     "profit_share_pct": 100 * net[i] / total if abs(total) >= tolerance else np.nan,
                     "reconciliation_difference_usd": 0.0})
    cash_weights = curve.cash / curve.equity
    rows.append({"strategy": variant, "instrument": "CASH",
                 "initial_allocated_usd": curve.cash.iloc[0],
                 "average_weight": cash_weights.mean(), "minimum_weight": cash_weights.min(),
                 "maximum_weight": cash_weights.max(), "gross_mark_to_market_usd": 0.0,
                 "transaction_costs_usd": 0.0, "net_profit_usd": 0.0,
                 "profit_share_pct": 0.0 if abs(total) >= tolerance else np.nan,
                 "reconciliation_difference_usd": residual})
    return rows


def rebalance_events(data, portfolio, threshold, tolerance):
    curve = portfolio.curve
    symbols = data["close"].columns
    target = np.full(len(symbols), 1 / len(symbols))
    lower, upper = threshold_limits(target, threshold)
    units = close_units(portfolio, data["close"].loc[curve.index])
    def weights_json(values):
        return json.dumps(dict(zip(symbols, map(float, values))), separators=(",", ":"))

    events = []
    for date, orders in portfolio.orders[~portfolio.orders.initial].groupby("date"):
        i = curve.index.get_loc(date)
        signal = orders.signal_date.iloc[0]
        if signal != curve.index[i - 1] or not (orders.signal_date == signal).all():
            raise ArithmeticError("Rebalance did not execute on the session after its signal.")
        signal_weights = curve.loc[signal, [f"weight_{symbol}" for symbol in symbols]].to_numpy()
        triggered = symbols[(signal_weights <= lower) | (signal_weights >= upper)]
        if triggered.empty:
            raise ArithmeticError("A threshold rebalance had no trigger.")
        opens = data["open"].loc[date].to_numpy()
        before, after = units[i - 1] * opens, units[i] * opens
        equity_before = before.sum() + curve.cash.iloc[i - 1]
        equity_after = after.sum() + curve.cash.iloc[i]
        costs = orders.cost.sum()
        signed = after - before
        if (abs(equity_before - equity_after - costs) > tolerance
                or abs(np.abs(signed).sum() - orders.notional.sum()) > tolerance):
            raise ArithmeticError("Rebalance equity or traded notional did not reconcile.")
        events.append({
            "event_id": len(events) + 1, "signal_date": signal, "execution_date": date,
            "triggering_instruments": ",".join(triggered),
            "signal_close_weights": weights_json(signal_weights),
            "pre_execution_weights": weights_json(before / equity_before),
            "target_weights": weights_json(target), "post_execution_weights": weights_json(after / equity_after),
            "bought_notional_usd": np.maximum(signed, 0).sum(),
            "sold_notional_usd": -np.minimum(signed, 0).sum(),
            "transaction_costs_usd": costs,
            "equity_before_execution_usd": equity_before, "equity_after_execution_usd": equity_after,
        })
    return events


def skip_rebalance(data, original, execution_date, threshold, bps):
    """Reuse the observed prefix, suppress one open fill and resume close evaluations."""
    equity = original.curve.equity
    i = equity.index.get_loc(execution_date)
    if i < 1:
        raise ValueError("Only a post-entry rebalance can be skipped.")
    previous, remaining = equity.index[i - 1], equity.index[i:]
    closes = data["close"]
    units = close_units(original, closes.loc[equity.index])[i - 1].copy()
    cash = original.curve.at[previous, "cash"]
    target = np.full(len(units), 1 / len(units))
    lower, upper = threshold_limits(target, threshold)
    rate = bps / 10000
    pending = False
    marks = []
    opens = data["open"].loc[remaining].to_numpy()
    for opening, closing in zip(opens, closes.loc[remaining].to_numpy()):
        if pending:
            holdings = units * opening
            value = cash + holdings.sum()
            if np.any(np.abs(value * target - holdings) > NOTIONAL_EPSILON):
                new_cash, new_units, deltas, costs = execute(cash, units, opening, target, rate)
                traded = np.abs(deltas) > NOTIONAL_EPSILON
                cash = max(0.0, float(new_cash + deltas[~traded].sum() + costs[~traded].sum()))
                units[traded] = new_units[traded]
        holdings = units * closing
        mark = float(cash + holdings.sum())
        marks.append(mark)
        pending = threshold_hit(holdings / mark, lower, upper)
    return pd.concat([equity.iloc[:i], pd.Series(marks, index=remaining, name="equity")])


def counterfactuals(data, original, events, config):
    initial, annualizer = config["initial_capital_usd"], config["annualization_sessions"]
    reference = segment_metrics(original.curve.equity, original.orders, initial, annualizer)
    rows = []
    for event in events:
        revised = skip_rebalance(data, original, event["execution_date"],
                                 config["variants"]["S5"]["threshold"], config["cost_bps_per_side"])
        metrics = segment_metrics(revised, original.orders.iloc[:0], initial, annualizer)
        original_terminal = reference["ending_capital_usd"]
        change = metrics["ending_capital_usd"] - original_terminal
        rows.append({
            "event_id": event["event_id"], "skipped_execution_date": event["execution_date"],
            "original_terminal_equity_usd": original_terminal,
            "skipped_terminal_equity_usd": metrics["ending_capital_usd"],
            "terminal_equity_change_usd": change,
            "terminal_equity_change_fraction": change / original_terminal,
            "original_cagr": reference["cagr"], "skipped_cagr": metrics["cagr"],
            "cagr_change": metrics["cagr"] - reference["cagr"],
            "original_maximum_drawdown": reference["maximum_drawdown"],
            "skipped_maximum_drawdown": metrics["maximum_drawdown"],
            "maximum_drawdown_change": metrics["maximum_drawdown"] - reference["maximum_drawdown"],
        })
    return rows

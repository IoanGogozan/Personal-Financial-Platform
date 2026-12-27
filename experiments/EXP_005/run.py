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

"""Replay frozen monthly trend controls over the audited ETF snapshot."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pandas as pd

from engine import execute
from experiments.EXP_004.run import segment_metrics, verified_data, write_results
from experiments.EXP_005.run import drawdown_episodes, drawdown_summary


DIRECTORY = Path(__file__).resolve().parent
CONFIG = json.loads((DIRECTORY / "config.json").read_text(encoding="utf-8"))
SPY = "P0_SPY_BH"
EQUAL = "P1_EQUAL_BH"
CONTINUOUS = "Continuous"
ORDER_FIELDS = ["date", "signal_date", "symbol", "initial", "old_target", "new_target", "notional", "cost"]


@dataclass
class Portfolio:
    curve: pd.DataFrame
    orders: pd.DataFrame


def moving_average(closes, sessions):
    return closes.rolling(sessions, min_periods=sessions).mean()


def trend_state(closes, averages, previous):
    return np.where(closes > averages, True, np.where(closes < averages, False, previous))


def execution_positions(dates, averages, start, end):
    positions = np.flatnonzero((dates >= pd.Timestamp(start)) & (dates <= pd.Timestamp(end)))
    positions = positions[positions > 0]
    eligible = positions[np.isfinite(averages.iloc[positions - 1]).all(axis=1).to_numpy()]
    if len(eligible) < 2:
        raise ValueError("Fewer than two executions can follow a fully warmed close.")
    # Trim only the pre-warm-up prefix. A later gap is a data error.
    if not np.array_equal(eligible, positions[positions >= eligible[0]]):
        raise ValueError("A signal input is missing after warm-up.")
    return eligible


def target_weights(rule, state, equity_symbols):
    if rule in ("spy_passive", "equal_passive"):
        return np.ones(len(state))
    if rule == "spy_trend":
        return np.full(len(state), float(state[0]))
    if rule == "individual":
        return state.astype(float)
    if rule in ("market_full", "market_partial"):
        risk_off = .5 if rule == "market_partial" else 0.0
        return np.where(equity_symbols, 1.0 if state[0] else risk_off, 1.0)
    raise ValueError(f"Unknown exposure rule: {rule}")


def simulate(data, averages, positions, strategy, bps, config=CONFIG):
    opens, closes = data["open"], data["close"]
    dates, symbols = closes.index, closes.columns
    prices_open, prices_close = opens.to_numpy(), closes.to_numpy()
    sma = averages.to_numpy()
    equity_symbols = symbols.isin(config["equity_symbols"])
    rule = config["strategies"][strategy]["rule"]
    capital = config["initial_capital_usd"]
    count = len(symbols)
    cash = np.full(count, capital / count, dtype=float)
    if rule.startswith("spy_"):
        cash[:] = 0.0
        cash[0] = capital
    units = np.zeros(count)
    state, old_target = np.ones(count, dtype=bool), np.zeros(count)
    rate = bps / 10000
    rows, orders = [], []
    for i in positions:
        date, prior = dates[i], dates[i - 1]
        initial = i == positions[0]
        opening, closing = prices_open[i], prices_close[i]
        before = float((cash + units * opening).sum())
        fees = 0.0
        # The prior session is a month-end only when this open starts a new calendar month.
        if initial or date.month != prior.month:
            state = trend_state(prices_close[i - 1], sma[i - 1], state)
            target = target_weights(rule, state, equity_symbols)
            for j in np.flatnonzero(target != old_target):
                if cash[j] == 0 and units[j] == 0:
                    continue
                new_cash, new_units, delta, cost = execute(
                    cash[j], units[j:j + 1], opening[j:j + 1],
                    target[j:j + 1], rate,
                )
                cash[j], units[j] = new_cash, new_units[0]
                fees += cost[0]
                if abs(delta[0]) > 1e-8:
                    orders.append((date, prior, symbols[j], initial, old_target[j], target[j],
                                   abs(delta[0]), cost[0]))
            old_target = target
        after = float((cash + units * opening).sum())
        if abs(before - after - fees) > 1e-7:
            raise ArithmeticError("Open equity does not reconcile to transaction costs.")
        holdings = units * closing
        sleeve_equity = cash + holdings
        total = float(sleeve_equity.sum())
        cash_weight = float(cash.sum() / total)
        rows.append((date, total, before, after, cash_weight, holdings.sum() / total,
                     holdings[equity_symbols].sum() / total, *cash, *sleeve_equity))
    columns = ["date", "equity", "open_before", "open_after", "cash_weight", "invested_weight", "equity_weight",
               *(f"cash_{symbol}" for symbol in symbols), *(f"equity_{symbol}" for symbol in symbols)]
    return Portfolio(pd.DataFrame(rows, columns=columns).set_index("date"),
                     pd.DataFrame(orders, columns=ORDER_FIELDS))


def primary_grid(data, config):
    closes = data["close"]
    averages = moving_average(closes, config["sma_sessions"])
    grid = {}
    for window, (start, end) in config["windows"].items():
        positions = execution_positions(closes.index, averages, start, end)
        for strategy in config["strategies"]:
            for scenario, bps in config["cost_bps"].items():
                key = window, strategy, scenario
                grid[key] = simulate(data, averages, positions, strategy, bps, config)
    return grid

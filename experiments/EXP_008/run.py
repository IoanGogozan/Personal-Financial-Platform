"""Replay the frozen BTC/ETH spot research on the audited local snapshot."""

import argparse
from dataclasses import dataclass
from decimal import Decimal
import json
from pathlib import Path

import numpy as np
import pandas as pd

from engine import execute
from experiments.EXP_004.run import NOTIONAL_EPSILON, segment_metrics, verified_data, write_results
from experiments.EXP_005.run import drawdown_episodes, drawdown_summary
from experiments.EXP_006.run import worst_rolling


DIRECTORY = Path(__file__).resolve().parent
CONFIG = json.loads((DIRECTORY / "config.json").read_text(encoding="utf-8"))
BTC = "C0_BTC_BH"
CONTINUOUS = "Continuous"
ORDER_FIELDS = ["date", "initial", "symbol", "notional", "cost"]


@dataclass
class Portfolio:
    curve: pd.DataFrame
    orders: pd.DataFrame
    transitions: list


def validate_calendar(data, config):
    opens, closes = data["open"], data["close"]
    dates = closes.index
    if (list(closes.columns) != config["universe"] or not opens.columns.equals(closes.columns)
            or not opens.index.equals(dates) or len(dates) == 0
            or not dates.equals(pd.date_range(dates[0], dates[-1], name=dates.name))
            or not dates.equals(dates.normalize()) or dates.tz is not None):
        raise ValueError("Expected uninterrupted, aligned UTC daily labels in frozen symbol order.")
    for frame in (opens, closes):
        values = frame.to_numpy()
        if not np.isfinite(values).all() or (values <= 0).any():
            raise ValueError("Nonpositive or missing daily prices. No forward fills are allowed.")


def weekly_signals(data, config):
    validate_calendar(data, config)
    close = data["close"]
    average = close.rolling(config["sma_days"], min_periods=config["sma_days"]).mean().to_numpy()
    momentum = (close / close.shift(config["momentum_days"]) - 1).to_numpy()
    prices = close.to_numpy()
    delay = 1 + config["complete_bar_delay_after_close"]
    states = np.zeros(len(close.columns), dtype=bool)
    signals = {}
    for i in np.flatnonzero(close.index.dayofweek == config["signal_weekday"]):
        if i + delay >= len(close) or not np.isfinite(np.r_[average[i], momentum[i]]).all():
            continue
        states = np.where(prices[i] > average[i], True, np.where(prices[i] < average[i], False, states))
        signals[i + delay] = (close.index[i], states, momentum[i], average[i])
    return signals


def target_weights(rule, trend, momentum):
    if rule == "independent":
        return trend.astype(float)
    if rule == "equal_passive":
        return np.array([.5, .5])
    if rule == "btc_trend":
        return np.array([float(trend[0]), 0.0])
    winner = 0 if rule == "btc_passive" else 1 if rule == "eth_passive" else int(np.argmax(momentum))
    target = np.zeros(2)
    if rule != "dual" or trend[winner]:
        target[winner] = 1.0
    return target


def simulate(data, start, end, rule, bps, initial, signals):
    dates = data["close"].index
    first, stop = dates.searchsorted(pd.Timestamp(start)), dates.searchsorted(pd.Timestamp(end), side="right")
    first = next((i for i in signals if first <= i < stop), stop)
    if stop - first < 2:
        raise ValueError("Window has fewer than two sessions after common weekly warm-up.")
    opens, closes = data["open"].to_numpy(), data["close"].to_numpy()
    symbols = data["close"].columns
    independent = rule == "independent"
    cash = np.full(2, initial / 2) if independent else np.array([float(initial)])
    scopes = (slice(0, 1), slice(1, 2)) if independent else (slice(0, 2),)
    units, previous_target = np.zeros(2), np.zeros(2)
    rate = bps / 10000
    rows, orders, transitions = [], [], []
    for i in range(first, stop):
        date = dates[i]
        entry = i == first
        opening = opens[i]
        previous_values = units * opening
        before = float(cash.sum() + previous_values.sum())
        if i in signals and (entry or not rule.endswith("_passive")):
            signal, trend, momentum, sma = signals[i]
            target = target_weights(rule, trend, momentum)
            if entry or np.any(target != previous_target):
                notional, fees = 0.0, 0.0
                for account, sleeve in enumerate(scopes):
                    if not np.any(target[sleeve] != previous_target[sleeve]):
                        continue
                    balance, held, deltas, costs = execute(
                        cash[account], units[sleeve], opening[sleeve], target[sleeve], rate,
                    )
                    cash[account], units[sleeve] = balance, held
                    fees += costs.sum()
                    notional += np.abs(deltas).sum()
                    for symbol, delta, cost in zip(symbols[sleeve], deltas, costs):
                        if abs(delta) > NOTIONAL_EPSILON:
                            orders.append((date, entry, symbol, abs(delta), cost))
                current_values = units * opening
                after = float(cash.sum() + current_values.sum())
                if abs(before - after - fees) > 1e-7:
                    raise ArithmeticError("Open equity does not reconcile to costs.")
                transitions.append({
                    "signal_bar_date": signal, "signal_close_utc": signal + pd.Timedelta(days=1),
                    "execution_utc": date, "initial": entry, "momentum": momentum, "sma": sma,
                    "trend": trend, "old_target": previous_target, "new_target": target,
                    "old_weights": previous_values / before, "new_weights": current_values / after,
                    "notional": notional, "fees": fees, "equity_before": before, "equity_after": after,
                })
                previous_target = target
        opening_after = float(cash.sum() + np.dot(units, opening))
        holdings = units * closes[i]
        equity = float(cash.sum() + holdings.sum())
        rows.append((date, equity, before, cash.sum() / opening_after, *list(holdings / equity),
                     cash.sum() / equity, *cash))
    columns = ["date", "equity", "open_before", "open_cash_weight", "btc_weight", "eth_weight", "cash_weight",
               *(["cash_btc_sleeve", "cash_eth_sleeve"] if independent else ["cash_pool"])]
    return Portfolio(pd.DataFrame(rows, columns=columns).set_index("date"),
                     pd.DataFrame(orders, columns=ORDER_FIELDS), transitions)


def window_grid(data, window, signals, config):
    start, end = config["windows"][window]
    return {(window, name, scenario): simulate(
        data, start, end, spec["rule"], bps, config["initial_capital_usd"], signals
    ) for name, spec in config["strategies"].items() for scenario, bps in config["cost_bps"].items()}


def measure(curve, orders, transitions, initial, cutoff, config):
    row = segment_metrics(curve.equity, orders, initial, config["annualization_sessions"])
    dd = abs(row["maximum_drawdown"])
    row["calmar"] = row["cagr"] / dd if dd else np.nan
    row.update(drawdown_summary(curve.equity, initial))
    row["longest_underwater_days"] = row["longest_underwater_days"] or 0
    row.update(worst_rolling(curve.equity, cutoff))
    row["exposure_changes"] = sum(not event["initial"] for event in transitions)
    row["average_btc_allocation"] = curve.btc_weight.mean()
    row["average_eth_allocation"] = curve.eth_weight.mean()
    row["average_cash_allocation"] = curve.cash_weight.mean()
    row["time_invested_fraction"] = ((curve.btc_weight + curve.eth_weight) > 1e-12).mean()
    row.pop("rebalance_events")
    return row


def benchmark_comparisons(rows, keys, config):
    frame = pd.DataFrame(rows)
    reference = frame.set_index([*keys, "strategy"])
    comparisons = []
    for row in rows:
        lookup = tuple(row[field] for field in keys)
        benchmark = config["strategies"][row["strategy"]]["benchmark"]
        measures = {"mapped_benchmark": benchmark}
        for label, identifier in (("mapped", benchmark), ("btc", BTC)):
            peer = reference.loc[(*lookup, identifier)]
            measures[f"cagr_difference_vs_{label}"] = row["cagr"] - peer.cagr
            measures[f"sharpe_difference_vs_{label}"] = row["sharpe"] - peer.sharpe
            measures[f"relative_drawdown_reduction_vs_{label}"] = (
                1 - abs(row["maximum_drawdown"]) / abs(peer.maximum_drawdown)
                if peer.maximum_drawdown else np.nan
            )
        comparisons.append(measures)
    return pd.concat([frame, pd.DataFrame(comparisons)], axis=1)


def assemble_metrics(grid, selected, config):
    primary, annual = [], []
    initial = config["initial_capital_usd"]
    for (window, strategy, scenario), portfolio in grid.items():
        start, cutoff = config["windows"][window]
        curve, orders, transitions = portfolio.curve, portfolio.orders, portfolio.transitions
        labels = {"window": window, "strategy": strategy, "scenario": scenario,
                  "validation_selected": strategy == selected, "cost_bps_per_side": config["cost_bps"][scenario],
                  "initial_signal_bar_date": transitions[0]["signal_bar_date"]}
        row = measure(curve, orders, transitions, initial, cutoff, config)
        opening, years = initial, []
        for year, part in curve.groupby(curve.index.year):
            first, last = part.index[0], part.index[-1]
            year_end = min(cutoff, f"{year}-12-31")
            year_trades = orders[orders.date.between(first, last)]
            year_changes = [event for event in transitions if first <= event["execution_utc"] <= last]
            partial = first > pd.Timestamp(f"{year}-01-01") or last < pd.Timestamp(f"{year}-12-31")
            metrics = measure(part, year_trades, year_changes, opening, year_end, config)
            years.append({**labels, "year": year, "partial_year": partial, **metrics})
            opening = part.equity.iloc[-1]
        worst = min(years, key=lambda item: item["total_net_return"])
        primary.append({**labels, **row, "worst_calendar_year": worst["year"],
                        "worst_calendar_year_return": worst["total_net_return"]})
        annual.extend(years)
    return (benchmark_comparisons(primary, ["window", "scenario"], config),
            benchmark_comparisons(annual, ["window", "scenario", "year"], config))

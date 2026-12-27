"""Replay the frozen relative momentum experiment on the audited ETF snapshot."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pandas as pd

from engine import execute
from experiments.EXP_004.run import NOTIONAL_EPSILON, segment_metrics, verified_data, write_results
from experiments.EXP_005.run import asset_attribution, drawdown_summary
from experiments.EXP_006.run import execution_positions, worst_rolling


DIRECTORY = Path(__file__).resolve().parent
CONFIG = json.loads((DIRECTORY / "config.json").read_text(encoding="utf-8"))
SPY = "M0_SPY_BH"
EQUAL = "M1_EQUAL_BH"
CONTINUOUS = "Continuous"
ORDER_FIELDS = ["date", "signal_date", "symbol", "initial", "notional", "cost"]


@dataclass
class Portfolio:
    curve: pd.DataFrame
    orders: pd.DataFrame
    decisions: list


def momentum(closes, lookbacks):
    return sum(closes / closes.shift(horizon) - 1 for horizon in lookbacks) / len(lookbacks)


def ranked_target(scores, top):
    if not np.isfinite(scores).all():
        raise ValueError("All ranked assets must have finite scores.")
    ranking = np.argsort(-scores, kind="stable")
    target = np.zeros(len(scores))
    target[ranking[:top]] = 1 / top
    return ranking, target


def simulate(data, positions, rule, bps, initial, scores=None):
    closes = data["close"]
    dates, symbols = closes.index, closes.columns
    opens, marks = data["open"].to_numpy(), closes.to_numpy()
    score_values = scores.to_numpy() if scores is not None else None
    cash, units = float(initial), np.zeros(len(symbols))
    membership = np.zeros(len(symbols), dtype=bool)
    active = "top" in rule
    rate = bps / 10000
    rows, orders, decisions = [], [], []
    for i in positions:
        date, signal = dates[i], dates[i - 1]
        before = cash + np.dot(units, opens[i])
        entry = i == positions[0]
        if entry or (active and date.month != signal.month):
            previous = units * opens[i] / before
            ranking = None
            if active:
                ranking, target = ranked_target(score_values[i - 1], rule["top"])
            else:
                target = np.full(len(symbols), 1 / len(symbols))
                if rule["passive"] == "spy":
                    target[:] = 0.0
                    target[0] = 1.0
            current = units * opens[i]
            notional, fee = 0.0, 0.0
            if np.any(np.abs(before * target - current) > NOTIONAL_EPSILON):
                new_cash, new_units, deltas, fees = execute(cash, units, opens[i], target, rate)
                traded = np.abs(deltas) > NOTIONAL_EPSILON
                cash = max(0.0, float(new_cash + deltas[~traded].sum() + fees[~traded].sum()))
                units[traded] = new_units[traded]
                notional, fee = np.abs(deltas[traded]).sum(), fees[traded].sum()
                for j in np.flatnonzero(traded):
                    orders.append((date, signal, symbols[j], entry, abs(deltas[j]), fees[j]))
            post = cash + np.dot(units, opens[i])
            if abs(before - post - fee) > 1e-7:
                raise ArithmeticError("Transaction costs do not reconcile to open equity.")
            selected = target > 0
            decisions.append({"signal_date": signal, "execution_date": date, "initial": entry,
                              "ranking": ranking, "scores": score_values[i - 1] if active else None,
                              "previous_weights": previous, "target": target,
                              "membership_changed": not entry and bool(np.any(selected != membership)),
                              "traded_notional_usd": notional, "transaction_costs_usd": fee,
                              "open_equity_before_usd": before, "open_equity_after_usd": post})
            membership = selected
        holdings = units * marks[i]
        equity = float(cash + holdings.sum())
        rows.append((date, equity, cash, before, *list(holdings / equity)))
    columns = ["date", "equity", "cash", "open_before", *(f"weight_{symbol}" for symbol in symbols)]
    return Portfolio(pd.DataFrame(rows, columns=columns).set_index("date"),
                     pd.DataFrame(orders, columns=ORDER_FIELDS), decisions)


def score_panels(closes, config):
    return {name: momentum(closes, rule["lookbacks"])
            for name, rule in config["strategies"].items() if "lookbacks" in rule}


def window_grid(data, window, scores, config):
    dates = data["close"].index
    # The longest lookback enforces the common eligibility even for the passive benchmarks.
    combined = pd.concat(scores.values(), axis=1)
    combined.iloc[:config["minimum_closes"] - 1] = np.nan
    positions = execution_positions(dates, combined, *config["windows"][window])
    return {(window, name, scenario): simulate(data, positions, rule, bps,
                                               config["initial_capital_usd"], scores.get(name))
            for name, rule in config["strategies"].items()
            for scenario, bps in config["cost_bps"].items()}


def portfolio_weights(curve):
    return curve.filter(like="weight_")


def average_holding_duration(weights):
    held = weights.to_numpy() > 1e-12
    changes = np.diff(np.pad(held.astype(int), ((1, 1), (0, 0))), axis=0)
    durations = []
    for column in changes.T:
        durations.extend(np.flatnonzero(column < 0) - np.flatnonzero(column > 0))
    return np.mean(durations) if durations else np.nan


def measure(curve, orders, decisions, initial, cutoff, config):
    row = segment_metrics(curve.equity, orders, initial, config["annualization_sessions"])
    drawdown = abs(row["maximum_drawdown"])
    weights = portfolio_weights(curve)
    row.update(drawdown_summary(curve.equity, initial))
    row.update(worst_rolling(curve.equity, cutoff))
    row["calmar"] = row["cagr"] / drawdown if drawdown else np.nan
    row["scheduled_decisions"] = len(decisions)
    row["membership_changes"] = sum(item["membership_changed"] for item in decisions)
    row["average_holding_duration_sessions"] = average_holding_duration(weights)
    row["average_concentration_hhi"] = weights.pow(2).sum(axis=1).mean()
    row["mean_spy_qqq_weight"] = (weights.weight_SPY + weights.weight_QQQ).mean()
    return row


def benchmark_differences(rows, keys):
    frame = pd.DataFrame(rows)
    index = pd.MultiIndex.from_frame(frame[keys])
    for identifier, label in ((SPY, "m0"), (EQUAL, "m1")):
        benchmark = frame[frame.strategy == identifier].set_index(keys).reindex(index)
        for field in ("cagr", "sharpe", "ending_capital_usd"):
            frame[f"{field}_difference_vs_{label}"] = frame[field] - benchmark[field].to_numpy()
    return frame


def assemble_metrics(grid, selected, config):
    results, annual = [], []
    for (window, strategy, scenario), portfolio in grid.items():
        _, cutoff = config["windows"][window]
        initial = config["initial_capital_usd"]
        curve, orders, decisions = portfolio.curve, portfolio.orders, portfolio.decisions
        labels = {"window": window, "strategy": strategy, "scenario": scenario,
                  "validation_selected": strategy == selected, "cost_bps_per_side": config["cost_bps"][scenario],
                  "initial_signal_date": decisions[0]["signal_date"]}
        row = measure(curve, orders, decisions, initial, cutoff, config)
        years, opening = [], initial
        for year, part in curve.groupby(curve.index.year):
            first, last = part.index[0], part.index[-1]
            yearly_orders = orders[orders.date.between(first, last)]
            yearly_decisions = [item for item in decisions if first <= item["execution_date"] <= last]
            year_end = min(cutoff, f"{year}-12-31")
            metrics = measure(part, yearly_orders, yearly_decisions, opening, year_end, config)
            years.append({**labels, "year": year, "partial_terminal_year": year_end < f"{year}-12-31", **metrics})
            opening = part.equity.iloc[-1]
        worst = min(years, key=lambda item: item["total_net_return"])
        results.append({**labels, **row, "worst_calendar_year": worst["year"],
                        "worst_calendar_year_return": worst["total_net_return"]})
        annual.extend(years)
    return (benchmark_differences(results, ["window", "scenario"]),
            benchmark_differences(annual, ["window", "scenario", "year"]))

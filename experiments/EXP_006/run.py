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


def worst_rolling(equity, cutoff):
    marks = equity.groupby(equity.index.to_period("M")).tail(1)
    end = pd.Timestamp(cutoff)
    if end != end + pd.offsets.MonthEnd(0):
        marks = marks[marks.index.to_period("M") < end.to_period("M")]
    return {f"worst_rolling_{months}m": ((marks / marks.shift(months)) ** (12 / months) - 1).min()
            for months in (12, 36)}


def measure(curve, orders, initial, annualizer, cutoff):
    row = segment_metrics(curve.equity, orders, initial, annualizer)
    drawdown = abs(row["maximum_drawdown"])
    row["calmar"] = row["cagr"] / drawdown if drawdown else np.nan
    row.update(drawdown_summary(curve.equity, initial))
    row["longest_underwater_days"] = row["longest_underwater_days"] or 0
    row.update(worst_rolling(curve.equity, cutoff))
    row["average_cash_allocation"] = curve.cash_weight.mean()
    row["average_invested_allocation"] = curve.invested_weight.mean()
    row["average_equity_etf_exposure"] = curve.equity_weight.mean()
    row["exposure_changes"] = row.pop("rebalance_events")
    row["exposure_sleeve_changes"] = int((~orders.initial.astype(bool)).sum())
    return row


def with_benchmarks(rows, key_fields, config):
    frame = pd.DataFrame(rows)
    lookup = frame.set_index([*key_fields, "strategy"])
    benchmark_rows = []
    for row in rows:
        mapped = config["strategies"][row["strategy"]]["benchmark"]
        keys = tuple(row[key] for key in key_fields)
        references = {"mapped": lookup.loc[(*keys, mapped)], "spy": lookup.loc[(*keys, SPY)]}
        comparisons = {"mapped_benchmark": mapped}
        for label, benchmark in references.items():
            magnitude = abs(benchmark.maximum_drawdown)
            comparisons[f"cagr_difference_vs_{label}"] = row["cagr"] - benchmark.cagr
            comparisons[f"drawdown_reduction_vs_{label}"] = (
                1 - abs(row["maximum_drawdown"]) / magnitude if magnitude else np.nan
            )
            comparisons[f"sharpe_difference_vs_{label}"] = row["sharpe"] - benchmark.sharpe
            comparisons[f"terminal_equity_difference_vs_{label}"] = (
                row["ending_capital_usd"] - benchmark.ending_capital_usd
            )
        benchmark_rows.append(comparisons)
    return pd.concat([frame, pd.DataFrame(benchmark_rows)], axis=1)


def assemble_metrics(grid, config):
    primary, annual = [], []
    initial, annualizer = config["initial_capital_usd"], config["annualization_sessions"]
    for (window, strategy, scenario), portfolio in grid.items():
        start, cutoff = config["windows"][window]
        curve, orders = portfolio.curve, portfolio.orders
        labels = {"window": window, "strategy": strategy, "scenario": scenario,
                  "cost_bps_per_side": config["cost_bps"][scenario]}
        full = measure(curve, orders, initial, annualizer, cutoff)
        opening_equity, years = initial, []
        for year, portion in curve.groupby(curve.index.year):
            year_orders = orders[orders.date.between(portion.index[0], portion.index[-1])]
            year_end = min(cutoff, f"{year}-12-31")
            row = measure(portion, year_orders, opening_equity, annualizer, year_end)
            partial = start > f"{year}-01-01" or cutoff < f"{year}-12-31" or (
                portion.index[0] == curve.index[0] and portion.index[0].month > 1
            )
            years.append({**labels, "year": year, "partial_year": partial, **row})
            opening_equity = portion.equity.iloc[-1]
        worst = min(years, key=lambda year: year["total_net_return"])
        primary.append({**labels, **full, "worst_calendar_year": worst["year"],
                        "worst_calendar_year_return": worst["total_net_return"]})
        annual.extend(years)
    return (with_benchmarks(primary, ["window", "scenario"], config),
            with_benchmarks(annual, ["window", "scenario", "year"], config))

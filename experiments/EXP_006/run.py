"""Replay frozen monthly trend controls over the audited ETF snapshot."""

import argparse
from dataclasses import dataclass
from decimal import Decimal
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


def defensive_events(orders, strategy, window, scenario):
    changed = orders[~orders.initial.astype(bool)].copy()
    changed["reduced"] = changed.new_target < changed.old_target
    rows = []
    for (date, reduced), trades in changed.groupby(["date", "reduced"], sort=True):
        rows.append({"strategy": strategy, "window": window, "scenario": scenario,
                     "signal_date": trades.signal_date.iloc[0], "execution_date": date,
                     "direction": "reduce" if reduced else "restore",
                     "affected_instruments": ",".join(trades.symbol),
                     "target_before": trades.old_target.iloc[0], "target_after": trades.new_target.iloc[0],
                     "traded_notional_usd": trades.notional.sum(), "transaction_costs_usd": trades.cost.sum()})
    return rows


def defensive_cycles(active, passive, strategy, benchmark, config):
    nonentry = active.orders[~active.orders.initial.astype(bool)]
    market_rule = config["strategies"][strategy]["rule"].startswith("market_")
    series = [("SPY,QQQ,IWM", nonentry[nonentry.symbol == "SPY"])] if market_rule else list(nonentry.groupby("symbol"))
    rows = []
    dates = active.curve.index
    for instruments, transitions in series:
        opening = None
        for row in transitions.itertuples(index=False):
            if row.new_target < row.old_target:
                opening = row.date
            elif opening is not None:
                closes = row.date
                duration = dates.get_loc(closes) - dates.get_loc(opening)
                active_return = active.curve.at[closes, "open_after"] / active.curve.at[opening, "open_before"] - 1
                benchmark_return = passive.curve.at[closes, "open_before"] / passive.curve.at[opening, "open_before"] - 1
                rows.append({"strategy": strategy, "benchmark": benchmark, "instruments": instruments,
                             "exit_execution": opening, "reentry_execution": closes, "observed_to": closes,
                             "censored": False, "trading_sessions": duration,
                             "short_cycle": duration < config["short_cycle_sessions_exclusive"],
                             "active_return": active_return, "benchmark_return": benchmark_return,
                             "active_excess_return": active_return - benchmark_return,
                             "missed_rebound": benchmark_return > 0 and active_return < benchmark_return})
                opening = None
        if opening is not None:
            end = dates[-1]
            active_return = active.curve.at[end, "equity"] / active.curve.at[opening, "open_before"] - 1
            benchmark_return = passive.curve.at[end, "equity"] / passive.curve.at[opening, "open_before"] - 1
            rows.append({"strategy": strategy, "benchmark": benchmark, "instruments": instruments,
                         "exit_execution": opening, "reentry_execution": None, "observed_to": end,
                         "censored": True, "trading_sessions": len(dates) - 1 - dates.get_loc(opening),
                         "short_cycle": None, "active_return": active_return, "benchmark_return": benchmark_return,
                         "active_excess_return": active_return - benchmark_return, "missed_rebound": None})
    return rows


def episode_rows(active, passive, strategy, benchmark, events, initial):
    passive_equity = passive.curve.equity
    biggest = sorted(drawdown_episodes(passive_equity, initial), key=lambda episode: episode["drawdown"])[:3]
    rows = []
    for rank, episode in enumerate(biggest, 1):
        peak, trough, end = (episode[key] for key in ("peak", "trough", "observed_to"))
        path = active.curve.equity.loc[peak:end]
        reductions = sorted({event["execution_date"] for event in events
                             if event["direction"] == "reduce" and peak < event["execution_date"] <= end})
        benchmark_return = passive_equity.at[end] / passive_equity.at[peak] - 1
        active_return = path.iloc[-1] / path.iloc[0] - 1
        benchmark_rebound = passive_equity.at[end] / passive_equity.at[trough] - 1
        active_rebound = path.iloc[-1] / path.at[trough] - 1
        recovery_marks = path.loc[trough:]
        recovered = recovery_marks[recovery_marks >= path.iloc[0]]
        rows.append({
            "strategy": strategy, "benchmark": benchmark, "benchmark_episode_rank": rank,
            "peak": peak, "trough": trough, "benchmark_recovery": episode["recovery"],
            "observed_to": end, "recovery_censored": episode["censored"],
            "active_recovery_to_episode_start_equity": recovered.index[0] if len(recovered) else None,
            "active_recovery_censored_at_episode_end": recovered.empty,
            "benchmark_peak_to_trough_return": episode["drawdown"],
            "active_return_peak_to_trough": path.at[trough] / path.iloc[0] - 1,
            "active_maximum_drawdown_within_episode": (path / path.cummax() - 1).min(),
            "reduction_execution_dates": ",".join(str(date.date()) for date in reductions),
            "calendar_days_peak_to_first_reduction": (reductions[0] - peak).days if reductions else None,
            "active_cash_allocation_at_benchmark_trough": active.curve.at[trough, "cash_weight"],
            "benchmark_return_peak_to_episode_end": benchmark_return,
            "active_return_peak_to_episode_end": active_return,
            "active_excess_return_peak_to_episode_end": active_return - benchmark_return,
            "benchmark_rebound_trough_to_episode_end": benchmark_rebound,
            "active_rebound_trough_to_episode_end": active_rebound,
            "active_rebound_shortfall": benchmark_rebound - active_rebound,
        })
    return rows


def protection_diagnostics(grid, config):
    events, episodes, cycles = [], [], []
    for (window, strategy, scenario), active in grid.items():
        spec = config["strategies"][strategy]
        if spec["rule"].endswith("_passive"):
            continue
        changes = defensive_events(active.orders, strategy, window, scenario)
        events.extend(changes)
        if window != CONTINUOUS or scenario != config["primary_scenario"]:
            continue
        benchmark = spec["benchmark"]
        passive = grid[(CONTINUOUS, benchmark, scenario)]
        labels = {"window": window, "scenario": scenario}
        episodes.extend({**labels, **row} for row in episode_rows(
            active, passive, strategy, benchmark, changes, config["initial_capital_usd"]
        ))
        cycles.extend({**labels, **row} for row in defensive_cycles(active, passive, strategy, benchmark, config))
    return pd.DataFrame(events), pd.DataFrame(episodes), pd.DataFrame(cycles)


def economic_gates(results, config):
    rules = config["gates"]
    continuous = results[results.window == CONTINUOUS].set_index(["strategy", "scenario"])
    primary, stress = config["primary_scenario"], config["stress_scenario"]
    rows = []
    for strategy, spec in config["strategies"].items():
        if spec["rule"].endswith("_passive"):
            continue
        benchmark_name = spec["benchmark"]
        row = continuous.loc[(strategy, primary)]
        benchmark = continuous.loc[(benchmark_name, primary)]
        stress_cagr = continuous.loc[(strategy, stress), "cagr"]
        shortfall = Decimal(str(benchmark.cagr)) - Decimal(str(row.cagr))
        underwater = row.longest_underwater_days
        open_episode = row.open_drawdown_censored
        censored = pd.notna(open_episode) and bool(open_episode)
        tests = [
            ("Net CAGR", row.cagr, ">=", rules["minimum_cagr"]),
            ("Maximum drawdown magnitude", abs(row.maximum_drawdown), "<=", rules["maximum_drawdown_magnitude"]),
            ("Annualized Sharpe", row.sharpe, ">=", rules["minimum_sharpe"]),
            ("Longest underwater duration (days)", underwater, "<=", rules["maximum_underwater_days"]),
            ("Relative drawdown reduction", row.drawdown_reduction_vs_mapped, ">=", rules["minimum_relative_drawdown_reduction"]),
            ("CAGR shortfall versus mapped benchmark", shortfall, "<=", rules["maximum_cagr_shortfall"]),
            ("Scenario D net CAGR", stress_cagr, ">=", rules["minimum_stress_cagr"]),
        ]
        evaluated = []
        for i, (label, observed, comparison, threshold) in enumerate(tests, 1):
            if not np.isfinite(float(observed)):
                status = "UNAVAILABLE"
            else:
                limit = Decimal(str(threshold))
                value = Decimal(str(observed))
                meets_limit = value >= limit if comparison == ">=" else value <= limit
                status = "PASS" if meets_limit else "FAIL"
                if i == 4 and meets_limit and censored:
                    status = "CENSORED"
            evaluated.append({"strategy": strategy, "benchmark": benchmark_name, "gate": i,
                              "diagnostic": label, "observed": float(observed), "operator": comparison,
                              "threshold": threshold, "status": status, "mandatory": i in rules["mandatory"],
                              "underwater_episode_censored": censored if i == 4 else None})
        passed = sum(item["status"] == "PASS" for item in evaluated)
        mandatory = all(item["status"] == "PASS" for item in evaluated if item["mandatory"])
        if any(item["status"] == "UNAVAILABLE" for item in evaluated):
            verdict = "INCONCLUSIVE"
        elif passed >= 6 and mandatory:
            verdict = "PROMISING WITHIN SAMPLE"
        elif passed >= 4:
            verdict = "MIXED"
        else:
            verdict = "NOT PROMISING"
        rows.extend({**item, "gates_passed": passed, "economic_verdict": verdict} for item in evaluated)
    return pd.DataFrame(rows)


def run_experiment(data, config=CONFIG):
    grid = primary_grid(data, config)
    results, annual = assemble_metrics(grid, config)
    events, episodes, cycles = protection_diagnostics(grid, config)
    return ({
        "results.csv": results, "annual_results.csv": annual,
        "defensive_events.csv": events, "drawdown_episodes.csv": episodes,
        "defensive_cycles.csv": cycles, "economic_gates.csv": economic_gates(results, config),
    }, grid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    arguments = parser.parse_args()
    tables, grid = run_experiment(verified_data(CONFIG))
    write_results(tables, arguments.output_directory)
    from experiments.EXP_006.charts import render_charts
    render_charts(tables, grid, arguments.output_directory, CONFIG)
    gates = tables["economic_gates.csv"]
    print(f"Primary simulations: {len(tables['results.csv'])}")
    print(gates[["strategy", "gates_passed", "economic_verdict"]].drop_duplicates().to_string(index=False))


if __name__ == "__main__":
    main()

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
        previous_cash = cash.sum()
        before = float(previous_cash + previous_values.sum())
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
                    "old_cash_weight": previous_cash / before, "new_cash_weight": cash.sum() / after,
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
        _, cutoff = config["windows"][window]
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


def risk_changes(event, independent):
    change = event["new_target"] - event["old_target"]
    if independent:
        return bool((change < 0).any()), bool((change > 0).any())
    return change.sum() < 0, change.sum() > 0


def exported_transitions(grid, config):
    rows = []
    for (window, strategy, scenario), portfolio in grid.items():
        rule = config["strategies"][strategy]["rule"]
        if rule.endswith("_passive"):
            continue
        for event in portfolio.transitions:
            exit_risk, restore = risk_changes(event, rule == "independent")
            def weights(values):
                return json.dumps(dict(zip(config["universe"], map(float, values))), separators=(",", ":"))

            rows.append({
                "window": window, "strategy": strategy, "scenario": scenario,
                "signal_bar_date": str(event["signal_bar_date"].date()),
                "signal_close_utc": event["signal_close_utc"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                "execution_utc": event["execution_utc"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                "initial": event["initial"], "defensive_exit": bool(exit_risk and not event["initial"]),
                "reentry": bool(restore and not event["initial"]),
                "momentum_btc": event["momentum"][0], "momentum_eth": event["momentum"][1],
                "sma_btc": event["sma"][0], "sma_eth": event["sma"][1],
                "prior_open_weights": weights(event["old_weights"]),
                "new_open_weights": weights(event["new_weights"]),
                "prior_cash_weight": event["old_cash_weight"],
                "new_cash_weight": event["new_cash_weight"],
                "new_policy_targets": weights(event["new_target"]),
                "traded_notional_usd": event["notional"], "transaction_costs_usd": event["fees"],
                "equity_before_execution_usd": event["equity_before"],
                "equity_after_execution_usd": event["equity_after"],
            })
    return pd.DataFrame(rows)


def cash_rebound_proxy(active, benchmark, trough, end):
    """Cash-weighted positive passive returns over subsequent observed open intervals."""
    path = benchmark.loc[trough:end]
    dates = path.index[1:]
    opens = path.loc[dates, "open_before"].to_numpy()
    next_marks = np.r_[opens[1:], path.equity.iloc[-1]] if len(opens) else np.array([])
    positive = np.maximum(next_marks / opens - 1, 0)
    cash = active.loc[dates, "open_cash_weight"].to_numpy()
    return float(np.dot(cash, positive)), int((cash > 1e-12).sum())


def market_episodes(grid, config):
    rows = []
    scenario, initial = config["primary_scenario"], config["initial_capital_usd"]
    for strategy, spec in config["strategies"].items():
        if spec["rule"].endswith("_passive"):
            continue
        reference = spec["benchmark"]
        active = grid[(CONTINUOUS, strategy, scenario)]
        benchmark = grid[(CONTINUOUS, reference, scenario)].curve
        episodes = sorted(drawdown_episodes(benchmark.equity, initial),
                          key=lambda item: item["drawdown"])[:3]
        for rank, episode in enumerate(episodes, 1):
            peak, trough, end = (episode[key] for key in ("peak", "trough", "observed_to"))
            path = active.curve.loc[peak:end]
            opening = initial if peak == benchmark.index[0] and benchmark.equity.iloc[0] < initial else path.equity.iloc[0]
            active_loss = path.at[trough, "equity"] / opening - 1
            active_rebound = path.equity.iloc[-1] / path.at[trough, "equity"] - 1
            benchmark_rebound = benchmark.at[end, "equity"] / benchmark.at[trough, "equity"] - 1
            after_trough = path.loc[trough:, "equity"]
            recovered = after_trough[after_trough >= opening]
            recovery = recovered.index[0] if len(recovered) else None
            exits, entries = [], []
            for event in active.transitions:
                date = event["execution_utc"]
                if event["initial"] or not (peak < date <= end):
                    continue
                exit_risk, restore = risk_changes(event, spec["rule"] == "independent")
                if exit_risk:
                    exits.append(date)
                if restore:
                    entries.append(date)
            proxy, cash_days = cash_rebound_proxy(active.curve, benchmark, trough, end)
            reentry = next((date for date in entries if exits and date > exits[0]), None)
            rows.append({
                "strategy": strategy, "benchmark": reference, "benchmark_episode_rank": rank,
                "benchmark_peak": peak, "benchmark_trough": trough,
                "benchmark_recovery": episode["recovery"], "observed_to": end,
                "benchmark_recovery_censored": episode["censored"],
                "benchmark_underwater_days": episode["days"], "benchmark_peak_to_trough": episode["drawdown"],
                "strategy_peak_to_trough": active_loss, "loss_avoided": active_loss - episode["drawdown"],
                "strategy_cash_at_peak": path.at[peak, "cash_weight"],
                "strategy_cash_at_trough": path.at[trough, "cash_weight"],
                "strategy_btc_at_peak": path.at[peak, "btc_weight"], "strategy_eth_at_peak": path.at[peak, "eth_weight"],
                "strategy_btc_at_trough": path.at[trough, "btc_weight"], "strategy_eth_at_trough": path.at[trough, "eth_weight"],
                "first_defensive_exit": exits[0] if exits else None, "first_reentry_after_exit": reentry,
                "all_exit_dates": ",".join(str(date.date()) for date in exits),
                "all_reentry_dates": ",".join(str(date.date()) for date in entries),
                "strategy_return_peak_to_end": path.equity.iloc[-1] / opening - 1,
                "strategy_rebound": active_rebound, "benchmark_rebound": benchmark_rebound,
                "fraction_of_benchmark_rebound_captured": active_rebound / benchmark_rebound if benchmark_rebound > 0 else np.nan,
                "strategy_recovery_to_episode_peak_equity": recovery,
                "strategy_recovery_censored": recovery is None,
                "strategy_recovery_duration_days": ((recovery if recovery is not None else end) - peak).days,
                "rebound_days_with_cash": cash_days, "cash_weighted_positive_passive_rebound_proxy": proxy,
            })
    return pd.DataFrame(rows)


def select_candidate(grid, config):
    selection = config["selection"]
    window, scenario = selection["window"], selection["scenario"]
    candidates = []
    for strategy, spec in config["strategies"].items():
        if spec["rule"].endswith("_passive"):
            continue
        portfolio = grid[(window, strategy, scenario)]
        metrics = segment_metrics(portfolio.curve.equity, portfolio.orders, config["initial_capital_usd"],
                                  config["annualization_sessions"])
        candidates.append({"strategy": strategy, "sharpe": float(metrics["sharpe"]),
                           "drawdown_magnitude": float(abs(metrics["maximum_drawdown"])),
                           "annualized_turnover": float(metrics["annualized_turnover"])})
    winner = min(candidates, key=lambda row: (-row["sharpe"], row["drawdown_magnitude"],
                                             row["annualized_turnover"], row["strategy"]))
    return {"selected_strategy": winner["strategy"], **selection, "candidates": candidates}


def run_grid(data, persist_selection, config):
    signals = weekly_signals(data, config)
    validation = config["selection"]["window"]
    grid = window_grid(data, validation, signals, config)
    selection = select_candidate(grid, config)
    persist_selection(selection)
    for window in config["windows"]:
        if window != validation:
            grid.update(window_grid(data, window, signals, config))
    return grid, selection["selected_strategy"]


def economic_gates(results, selected, config):
    indexed = results.set_index(["window", "strategy", "scenario"])
    limits, scenario = config["gates"], config["primary_scenario"]
    benchmark = config["strategies"][selected]["benchmark"]
    rows, verdicts = [], []
    for window in ("Retrospective test", CONTINUOUS):
        candidate = indexed.loc[(window, selected, scenario)]
        passive = indexed.loc[(window, benchmark, scenario)]
        stress = indexed.loc[(window, selected, limits["stress_scenario"]), "cagr"]
        shortfall = Decimal(str(passive.cagr)) - Decimal(str(candidate.cagr))
        rules = [
            ("Net CAGR", candidate.cagr, ">=", limits["minimum_cagr"]),
            ("Maximum drawdown magnitude", abs(candidate.maximum_drawdown), "<=", limits["maximum_drawdown_magnitude"]),
            ("Annualized Sharpe", candidate.sharpe, ">=", limits["minimum_sharpe"]),
            ("Relative drawdown reduction", candidate.relative_drawdown_reduction_vs_mapped, ">=",
             limits["minimum_relative_drawdown_reduction"]),
            ("CAGR shortfall versus mapped benchmark", shortfall, "<=", limits["maximum_cagr_shortfall"]),
            ("Sharpe difference versus mapped benchmark", candidate.sharpe - passive.sharpe, ">", 0),
            ("Scenario D net CAGR", stress, ">=", limits["minimum_stress_cagr"]),
        ]
        outcomes = []
        for i, (label, value, operator, limit) in enumerate(rules, 1):
            if not np.isfinite(float(value)):
                status = "UNAVAILABLE"
            else:
                a, b = Decimal(str(value)), Decimal(str(limit))
                status = "PASS" if {">=": a >= b, "<=": a <= b, ">": a > b}[operator] else "FAIL"
            outcomes.append({"window": window, "strategy": selected, "benchmark": benchmark,
                             "gate": i, "diagnostic": label, "observed": float(value),
                             "operator": operator, "threshold": limit, "status": status,
                             "mandatory": i in limits["mandatory"]})
        passed = sum(row["status"] == "PASS" for row in outcomes)
        required = all(row["status"] == "PASS" for row in outcomes if row["mandatory"])
        if any(row["status"] == "UNAVAILABLE" for row in outcomes):
            verdict = "INCONCLUSIVE"
        elif passed >= 6 and required:
            verdict = "PROMISING"
        elif passed >= 4:
            verdict = "MIXED"
        else:
            verdict = "NOT PROMISING"
        rows.extend({**row, "gates_passed": passed, "verdict": verdict} for row in outcomes)
        verdicts.append(verdict)
    decision = ("STOP", "REVIEW", "ADVANCE")[verdicts.count("PROMISING")]
    return pd.DataFrame({**row, "research_decision": decision} for row in rows)


def run_experiment(data, persist_selection, config=CONFIG):
    grid, selected = run_grid(data, persist_selection, config)
    results, annual = assemble_metrics(grid, selected, config)
    return {
        "results.csv": results, "annual_results.csv": annual,
        "strategy_transitions.csv": exported_transitions(grid, config),
        "drawdown_episodes.csv": market_episodes(grid, config),
        "economic_gates.csv": economic_gates(results, selected, config),
    }, grid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    directory = args.output_directory
    directory.mkdir(parents=True, exist_ok=True)

    def persist(selection):
        with (directory / "selected_candidate.json").open("x", encoding="utf-8", newline="\n") as file:
            json.dump(selection, file, indent=2, allow_nan=False)
            file.write("\n")

    tables, grid = run_experiment(verified_data(CONFIG), persist)
    write_results(tables, directory)
    from experiments.EXP_008.charts import render_charts
    render_charts(tables, grid, directory, CONFIG)
    print(f"Primary simulations: {len(tables['results.csv'])}")
    gates = tables["economic_gates.csv"]
    print(gates[["window", "strategy", "gates_passed", "verdict", "research_decision"]]
          .drop_duplicates().to_string(index=False))


if __name__ == "__main__":
    main()

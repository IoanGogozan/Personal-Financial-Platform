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


def drawdown_episodes(equity, initial):
    peak, peak_date = initial, equity.index[0]
    active = None
    episodes = []
    for date, mark in equity.items():
        if mark >= peak:
            if active is not None:
                episodes.append({**active, "recovery": date, "observed_to": date, "censored": False,
                                 "days": (date - peak_date).days})
                active = None
            peak, peak_date = mark, date
            continue
        drawdown = mark / peak - 1
        if active is None:
            active = {"peak": peak_date, "trough": date, "drawdown": drawdown, "sessions": 0}
        if drawdown < active["drawdown"]:
            active["drawdown"], active["trough"] = drawdown, date
        active["sessions"] += 1
    if active is not None:
        end = equity.index[-1]
        episodes.append({**active, "recovery": None, "observed_to": end, "censored": True,
                         "days": (end - peak_date).days})
    return episodes


def drawdown_summary(equity, initial):
    episodes = drawdown_episodes(equity, initial)
    worst = min(episodes, key=lambda event: event["drawdown"], default={})
    longest = max(episodes, key=lambda event: (event["days"], event["sessions"]), default={})
    open_episode = episodes[-1] if episodes and episodes[-1]["censored"] else {}
    fields = ("peak", "trough", "recovery", "observed_to", "censored", "days", "sessions", "drawdown")
    return {f"{label}_{field}": episode.get(field)
            for label, episode in (("max_dd", worst), ("longest_underwater", longest),
                                   ("open_drawdown", open_episode)) for field in fields}


def rolling_returns(curves, horizons, cutoff):
    """Use complete month-end marks and equal horizon comparisons."""
    equity = pd.DataFrame(curves)
    months = equity.groupby(equity.index.to_period("M")).tail(1)
    end = pd.Timestamp(cutoff)
    if end < end + pd.offsets.MonthEnd(0):
        months = months[months.index.to_period("M") < end.to_period("M")]
    rows = []
    for horizon in horizons:
        change = months / months.shift(horizon)
        returns = change ** (12 / horizon) - 1
        for index, (date, values) in enumerate(returns.iloc[horizon:].iterrows()):
            for name, value in values.items():
                rows.append({"strategy": name, "months": horizon,
                             "from_month_end": months.index[index], "through_month_end": date,
                             "return_or_annualized_return": value,
                             "beats_s0": value > values["S0"], "beats_s1": value > values["S1"]})
    return pd.DataFrame(rows, columns=["strategy", "months", "from_month_end", "through_month_end",
                                      "return_or_annualized_return", "beats_s0", "beats_s1"])


def assemble_metrics(grid, config):
    initial, annualizer = config["initial_capital_usd"], config["annualization_sessions"]
    curves = {variant: grid[(CONTINUOUS, variant, "")].curve.equity for variant in config["variants"]}
    rolling = rolling_returns(curves, config["rolling_months"], config["known_snapshot_cutoff"])
    metrics = {}
    annual = []
    for key, portfolio in grid.items():
        window, strategy, omitted = key
        full, years = observations(portfolio, initial, annualizer)
        metrics[key] = {
            "scope": "leave_one_out" if omitted else "primary",
            "window": window, "strategy": strategy, "omitted_instrument": omitted,
            "cost_bps_per_side": config["cost_bps_per_side"],
            "threshold": config["variants"][strategy]["threshold"],
            **full,
        }
        if window == CONTINUOUS and not omitted:
            metrics[key].update(drawdown_summary(portfolio.curve.equity, initial))
            for horizon in config["rolling_months"]:
                subset = rolling[(rolling.strategy == strategy) & (rolling.months == horizon)]
                metrics[key].update({
                    f"worst_rolling_{horizon}m": subset.return_or_annualized_return.min(),
                    f"rolling_{horizon}m_beats_s0_pct": 100 * subset.beats_s0.mean(),
                    f"rolling_{horizon}m_beats_s1_pct": 100 * subset.beats_s1.mean(),
                    f"rolling_{horizon}m_windows": len(subset),
                })
            for year in years:
                label = year["year"]
                start, end = config["windows"][CONTINUOUS]
                partial = start > f"{label}-01-01" or end < f"{label}-12-31"
                annual.append({"strategy": strategy, "partial_year": partial, **year})
    for (window, strategy, omitted), row in metrics.items():
        reference = metrics[(window, strategy if omitted else "S1", "")]
        row["comparison_reference"] = reference["strategy"]
        for field in ("total_net_return", "cagr", "sharpe", "maximum_drawdown", "ending_capital_usd"):
            row[f"{field}_difference_vs_reference"] = row[field] - reference[field]
    return pd.DataFrame(metrics.values()), pd.DataFrame(annual), rolling


def robustness_gates(results, skipped, config):
    continuous = results[(results.window == CONTINUOUS) & (results.scope == "primary")].set_index("strategy")
    reduced = results[(results.scope == "leave_one_out") & (results.strategy == "S5")]
    if not continuous.index.is_unique or not set(config["variants"]) <= set(continuous.index):
        return pd.DataFrame(), "INCONCLUSIVE"
    original, equal = continuous.loc["S5"], continuous.loc["S1"]
    neighbors = continuous.loc[["T3", "T4", "T6", "T7"], "cagr"]
    if (len(reduced) != len(config["universe"])
            or not np.isfinite([original.cagr, original.maximum_drawdown, original.sharpe,
                                equal.cagr, *neighbors, *reduced.cagr,
                                *(row["terminal_equity_change_fraction"] for row in skipped)]).all()):
        return pd.DataFrame(), "INCONCLUSIVE"
    rules = config["gates"]
    eligible = int(((neighbors - original.cagr).abs() <= rules["neighbor_cagr_tolerance"]).sum())
    largest_loss = max([0.0, *(-row["terminal_equity_change_fraction"] for row in skipped)])
    positives = int((reduced.cagr > 0).sum())
    tests = [
        ("Net CAGR", original.cagr, ">=", rules["minimum_cagr"]),
        ("Maximum drawdown magnitude", abs(original.maximum_drawdown), "<=", rules["maximum_drawdown_magnitude"]),
        ("Annualized Sharpe", original.sharpe, ">=", rules["minimum_sharpe"]),
        ("Net CAGR minus S1 net CAGR", original.cagr - equal.cagr, ">", 0.0),
        ("Neighbor thresholds inside CAGR tolerance", eligible, ">=", rules["required_neighbors"]),
        ("Largest single-skip terminal loss fraction", largest_loss, "<=", rules["maximum_single_skip_loss_fraction"]),
        ("Reduced S5 universes with positive CAGR", positives, ">=", rules["required_positive_reduced_universes"]),
    ]
    rows = []
    for i, (name, value, comparator, threshold) in enumerate(tests, 1):
        passed = {">=": value >= threshold, "<=": value <= threshold, ">": value > threshold}[comparator]
        rows.append({"gate": i, "diagnostic": name, "observed": value, "comparator": comparator,
                     "threshold": threshold, "passed": bool(passed)})
    count = sum(row["passed"] for row in rows)
    verdict = "ROBUST WITHIN SAMPLE" if count >= 6 else "MIXED" if count >= 4 else "FRAGILE"
    return pd.DataFrame(rows), verdict


def run_experiment(data, config=CONFIG):
    grid = primary_grid(data, config)
    grid.update(leave_one_out_grid(data, config))
    results, annual, rolling = assemble_metrics(grid, config)
    original = grid[(CONTINUOUS, "S5", "")]
    tolerance = config["reconciliation_tolerance_usd"]
    attribution = [
        row for variant in ("S1", "S2", "S5")
        for row in asset_attribution(data, grid[(CONTINUOUS, variant, "")], variant,
                                     config["initial_capital_usd"], tolerance)
    ]
    events = rebalance_events(data, original, config["variants"]["S5"]["threshold"], tolerance)
    skipped = counterfactuals(data, original, events, config)
    gates, verdict = robustness_gates(results, skipped, config)
    frames = {"results.csv": results, "annual_results.csv": annual, "rolling_returns.csv": rolling,
              "asset_contributions.csv": pd.DataFrame(attribution),
              "rebalance_events.csv": pd.DataFrame(events), "counterfactuals.csv": pd.DataFrame(skipped),
              "robustness_gates.csv": gates}
    return frames, grid, verdict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    tables, grid, verdict = run_experiment(verified_data(CONFIG))
    write_results(tables, args.output_directory)
    from experiments.EXP_005.charts import render_charts
    render_charts(tables, grid, args.output_directory, CONFIG["initial_capital_usd"])
    print(f"Main simulations: {len(tables['results.csv'])}")
    print(f"Counterfactuals: {len(tables['counterfactuals.csv'])}")
    print(f"Diagnostic verdict: {verdict}")


if __name__ == "__main__":
    main()

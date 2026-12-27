"""Replay the frozen ETF rebalancing experiment on the local audited snapshot."""

import argparse
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from engine import execute
from market_data import ROOT, load_market


DIRECTORY = Path(__file__).resolve().parent
CONFIG = json.loads((DIRECTORY / "config.json").read_text(encoding="utf-8"))
SPY = "S0_SPY_BH"
EQUAL_BH = "S1_EQUAL_BH"
NOTIONAL_EPSILON = 1e-8
ORDER_COLUMNS = ["date", "signal_date", "symbol", "notional", "cost", "initial"]


@dataclass
class Portfolio:
    curve: pd.DataFrame
    orders: pd.DataFrame


def threshold_limits(target, band):
    # Form the inclusive cutoffs before converting to floating point.
    centers = [Decimal(str(value)) for value in target]
    distance = Decimal(str(band))
    return (np.array([float(center - distance) for center in centers]),
            np.array([float(center + distance) for center in centers]))


def threshold_hit(weights, lower, upper):
    return bool(np.any((weights <= lower) | (weights >= upper)))


def simulate(data, start, end, capital, bps, rule, threshold, *, align_initial_entry=True):
    """Apply close decisions to the next open, using audited fill accounting."""
    opens, closes = data["open"], data["close"]
    dates = closes.index
    positions = np.flatnonzero((dates >= pd.Timestamp(start)) & (dates <= pd.Timestamp(end)))
    if len(positions) < 2:
        raise ValueError("A period must contain at least two sessions.")
    if not (opens.index.equals(dates) and opens.columns.equals(closes.columns)
            and dates.is_unique and dates.is_monotonic_increasing):
        raise ValueError("Price panels must have identical ordered sessions and symbols.")
    open_values, close_values = opens.to_numpy(), closes.to_numpy()
    for values in (open_values, close_values):
        if not np.isfinite(values).all() or (values <= 0).any():
            raise ValueError("Price panels must contain positive finite values.")

    rate = bps / 10000
    cash = float(capital)
    target = np.array(rule["target"], dtype=float)
    units = np.zeros(len(target))
    cadence = rule["cadence"]
    periodic = isinstance(cadence, int)
    band_rule = cadence == "threshold"
    lower, upper = threshold_limits(target, threshold) if band_rule else (None, None)
    pending = False
    entered = False
    rows, orders = [], []
    for current in positions:
        date = dates[current]
        previous = dates[current - 1] if current > 0 else pd.NaT
        scheduled = periodic and current > 0 and (current - 1) % cadence == 0
        entry = align_initial_entry and current == positions[0]
        if entry or scheduled or pending:
            prices = open_values[current]
            holdings = units * prices
            value = cash + holdings.sum()
            if np.any(np.abs(value * target - holdings) > NOTIONAL_EPSILON):
                new_cash, new_units, deltas, costs = execute(cash, units, prices, target, rate)
                traded = np.abs(deltas) > NOTIONAL_EPSILON
                # Restore any leg moved solely by floating-point noise.
                cash = max(0.0, float(new_cash + deltas[~traded].sum() + costs[~traded].sum()))
                units[traded] = new_units[traded]
                for asset in np.flatnonzero(traded):
                    orders.append((date, previous, closes.columns[asset],
                                   abs(deltas[asset]), costs[asset], not entered))
                entered |= bool(traded.any())
        holdings = units * close_values[current]
        equity = float(cash + holdings.sum())
        weights = holdings / equity
        rows.append((date, equity, cash, *weights))
        pending = band_rule and threshold_hit(weights, lower, upper)
    columns = ["date", "equity", "cash", *(f"weight_{symbol}" for symbol in closes.columns)]
    return Portfolio(pd.DataFrame(rows, columns=columns).set_index("date"),
                     pd.DataFrame(orders, columns=ORDER_COLUMNS))


def segment_metrics(equity, orders, initial, annualizer):
    wealth = np.r_[initial, equity.to_numpy()]
    returns = wealth[1:] / wealth[:-1] - 1
    days = (equity.index[-1] - equity.index[0]).days + 1
    years = days / 365.25
    mean = returns.mean()
    sd = returns.std(ddof=1) if len(returns) > 1 else float("nan")
    downside = np.sqrt(np.mean(np.minimum(returns, 0) ** 2))
    monthly_close = equity.groupby(equity.index.to_period("M")).last().to_numpy()
    monthly_return = monthly_close / np.r_[initial, monthly_close[:-1]] - 1
    traded = float(orders.notional.sum())
    return {
        "from": str(equity.index[0].date()),
        "through": str(equity.index[-1].date()),
        "sessions": len(equity),
        "starting_capital_usd": initial,
        "ending_capital_usd": wealth[-1],
        "total_net_return": wealth[-1] / initial - 1,
        "cagr": (wealth[-1] / initial) ** (1 / years) - 1,
        "maximum_drawdown": (wealth / np.maximum.accumulate(wealth) - 1).min(),
        "annualized_volatility": sd * np.sqrt(annualizer),
        "sharpe": mean * np.sqrt(annualizer) / sd if sd > 1e-12 else 0.0,
        "sortino": mean * np.sqrt(annualizer) / downside if downside > 1e-12 else float("nan"),
        "executed_orders": len(orders),
        "rebalance_events": orders.loc[~orders.initial.astype(bool), "date"].nunique(),
        "traded_notional_usd": traded,
        "annualized_turnover": traded / equity.mean() / years,
        "transaction_costs_usd": float(orders.cost.sum()),
        "profitable_month_pct": float(np.mean(monthly_return > 0) * 100),
    }


def observations(portfolio, initial, annualizer):
    equity, orders = portfolio.curve.equity, portfolio.orders
    full = segment_metrics(equity, orders, initial, annualizer)
    years = []
    starting_equity = initial
    for year, values in equity.groupby(equity.index.year):
        annual_orders = orders[orders.date.between(values.index[0], values.index[-1])]
        years.append({"year": year, **segment_metrics(values, annual_orders, starting_equity, annualizer)})
        starting_equity = values.iloc[-1]
    worst = min(years, key=lambda row: row["total_net_return"])
    full["worst_calendar_year"] = worst["year"]
    full["worst_calendar_year_return"] = worst["total_net_return"]
    return full, years


def comparisons(rows, primary_keys):
    frame = pd.DataFrame(rows)
    index = [*primary_keys, "strategy", "scenario"]
    base = frame.set_index(index)
    frame["zero_cost_return"] = [base.loc[(*key[:-1], "A"), "total_net_return"]
                                 for key in frame[index].itertuples(index=False, name=None)]
    frame["cost_impact_vs_a"] = frame.zero_cost_return - frame.total_net_return
    keys = [*primary_keys, "scenario"]
    comparison_index = pd.MultiIndex.from_frame(frame[keys])
    for strategy, label in ((SPY, "s0"), (EQUAL_BH, "s1")):
        benchmark = frame[frame.strategy == strategy].set_index(keys).reindex(comparison_index)
        frame[f"excess_return_vs_{label}"] = frame.total_net_return - benchmark.total_net_return.to_numpy()
        if strategy == EQUAL_BH:
            frame["sharpe_difference_vs_s1"] = frame.sharpe - benchmark.sharpe.to_numpy()
    return frame


def choose_challenger(results, selection):
    eligible = [row for row in results if row["period"] == selection["period"]
                and row["scenario"] == selection["scenario"] and row["strategy"] in selection["eligible"]]
    return min(eligible, key=lambda row: (-row["sharpe"], row["annualized_turnover"], row["strategy"]))["strategy"]


def run_experiment(data, config=CONFIG):
    results, annual = [], []
    validation = config["selection"]["period"]
    order = [validation, *(period for period in config["periods"] if period != validation)]
    selected = None
    for period in order:
        start, end = config["periods"][period]
        for strategy, rule in config["strategies"].items():
            for scenario, bps in config["cost_bps"].items():
                initial = config["initial_capital_usd"]
                portfolio = simulate(data, start, end, initial, bps, rule, config["threshold_absolute_weight"])
                full, years = observations(portfolio, initial, config["annualization_sessions"])
                labels = {"period": period, "strategy": strategy, "scenario": scenario, "cost_bps": bps}
                results.append({**labels, **full})
                annual.extend({**labels, **year} for year in years)
        if period == validation:
            # Freeze the decision before any retrospective period is simulated.
            selected = choose_challenger(results, config["selection"])
    full = comparisons(results, ["period"])
    years = comparisons(annual, ["period", "year"])
    for frame in (full, years):
        frame["validation_selected"] = frame.strategy == selected
    cost = full[["period", "strategy", "scenario", "cost_bps", "traded_notional_usd",
                 "annualized_turnover", "transaction_costs_usd", "total_net_return",
                 "zero_cost_return", "cost_impact_vs_a"]]
    return {"results.csv": full, "annual_results.csv": years, "cost_impact.csv": cost}, selected


def evaluate_challenger(results, selected, config=CONFIG):
    """Apply the frozen gates to the validation-selected strategy only."""
    test = results[results.period == "Retrospective test"].set_index(["strategy", "scenario"])
    primary_scenario = config["primary_scenario"]
    thresholds = config["gates"]
    keys = [(selected, primary_scenario), (selected, thresholds["stress_scenario"]),
            (EQUAL_BH, primary_scenario)]
    if not test.index.is_unique or any(key not in test.index for key in keys):
        return {}, "INCONCLUSIVE"
    primary, stress, benchmark = (test.loc[key] for key in keys)
    inputs = [primary.cagr, primary.maximum_drawdown, primary.sharpe, stress.total_net_return,
              benchmark.cagr, benchmark.sharpe]
    if not np.isfinite(inputs).all():
        return {}, "INCONCLUSIVE"
    required_sharpe = Decimal(str(benchmark.sharpe)) + Decimal(str(thresholds["minimum_sharpe_improvement_vs_equal_bh"]))
    minimum_cagr = Decimal(str(benchmark.cagr)) - Decimal(str(thresholds["maximum_cagr_shortfall_vs_equal_bh"]))
    gates = {
        "net_cagr": primary.cagr >= thresholds["minimum_net_cagr"],
        "maximum_drawdown": abs(primary.maximum_drawdown) <= thresholds["maximum_drawdown_magnitude"],
        "sharpe": primary.sharpe >= thresholds["minimum_sharpe"],
        "positive_stress_return": stress.total_net_return > thresholds["stress_minimum_total_net_return_exclusive"],
        "advantage_vs_equal_buy_and_hold": (
            primary.cagr > benchmark.cagr
            or (Decimal(str(primary.sharpe)) >= required_sharpe
                and Decimal(str(primary.cagr)) >= minimum_cagr)
        ),
    }
    passed = sum(gates.values())
    verdict = "PROMISING" if passed == 5 else "MIXED" if passed >= 3 else "NOT PROMISING"
    return {gate: bool(value) for gate, value in gates.items()}, verdict


def verified_data(config):
    for name, digest in (("prices.csv", "prices_sha256"), ("manifest.json", "manifest_sha256")):
        payload = (ROOT / "data" / name).read_bytes()
        if hashlib.sha256(payload).hexdigest() != config[digest]:
            raise ValueError(f"Unexpected SHA-256 for the original {name}.")
    data, _ = load_market(config["market"])
    if list(data["close"].columns) != config["universe"]:
        raise ValueError("ETF universe does not match the frozen configuration.")
    return data


def write_results(frames, directory):
    directory.mkdir(parents=True, exist_ok=True)
    destinations = {name: directory / name for name in frames}
    if any(path.exists() for path in destinations.values()):
        raise FileExistsError("Output directory already contains experiment results.")
    for name, frame in frames.items():
        with destinations[name].open("x", encoding="utf-8", newline="") as file:
            frame.to_csv(file, index=False, lineterminator="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    arguments = parser.parse_args()
    tables, challenger = run_experiment(verified_data(CONFIG))
    write_results(tables, arguments.output_directory)
    gates, verdict = evaluate_challenger(tables["results.csv"], challenger)
    print(f"Validation-selected challenger: {challenger}")
    print(f"Primary simulations: {len(tables['results.csv'])}")
    print(f"Economic gates: {json.dumps(gates)}")
    print(f"Economic verdict: {verdict}")


if __name__ == "__main__":
    main()
